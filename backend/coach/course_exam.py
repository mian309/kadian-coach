"""Scoped diagnostics with immutable private paper snapshots and legacy compatibility."""
from copy import deepcopy
from typing import Literal
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select, update, delete, func
from sqlalchemy.exc import IntegrityError
from .course_catalog import TOPICS, LEGACY_TOPICS
from .course_content import COURSE_QUESTIONS
from .exam_content import FORMS
from .storage import ExamAttempt, ExamPaper, now


class BeginCommand(BaseModel):
    model_config = ConfigDict(extra='forbid')
    scope: list[str] = Field(default_factory=lambda: list(LEGACY_TOPICS), min_length=1, max_length=17)

    @field_validator('scope')
    @classmethod
    def valid_scope(cls, value):
        if len(set(value)) != len(value) or any(key not in TOPICS for key in value):
            raise ValueError('请选择有效且不重复的专题。')
        return value


class Answer(BaseModel):
    model_config = ConfigDict(extra='forbid')
    # A learner may pause between choosing an option and rating confidence.
    choice: int | None = Field(default=None, ge=0, le=3, strict=True)
    confidence: Literal['sure', 'unsure', 'guess'] | None = None


class AnswerCommand(BaseModel):
    model_config = ConfigDict(extra='forbid')
    expected_version: int = Field(ge=1)
    answers: dict[str, Answer] = Field(max_length=34)
    submit: bool = False


class CancelCommand(BaseModel):
    expected_version: int = Field(ge=1)


def conflict():
    raise HTTPException(409, '这份检测已在另一处更新，请刷新后继续。')


def stamp(value):
    return value.isoformat(timespec='seconds') + 'Z'


def paper_questions(row, db):
    paper = db.get(ExamPaper, row.id)
    return deepcopy(paper.questions if paper else FORMS[row.form])


def attempt_json(row, db):
    questions = paper_questions(row, db)
    scope = list(dict.fromkeys(q['concept_id'] for q in questions))
    public = [{k: deepcopy(q[k]) for k in ('id','concept_id','prompt','options')} for q in questions]
    return {'id': row.id, 'form': row.form, 'version': row.version, 'answers': row.answers,
            'questions': public, 'scope': scope, 'report': row.report,
            'created_at': stamp(row.created_at), 'updated_at': stamp(row.updated_at)}


def begin_attempt(db, owner, body=None):
    draft = db.scalar(select(ExamAttempt).where(ExamAttempt.owner_id == owner, ExamAttempt.active_key == owner))
    if draft:
        actual = attempt_json(draft, db)
        if body and set(body.scope) != set(actual['scope']):
            raise HTTPException(409, '你有一份其他范围的检测尚未完成。请先继续作答，或清除未提交检测后重新选择。')
        return actual
    count = db.scalar(select(func.count()).select_from(ExamAttempt).where(ExamAttempt.owner_id == owner))
    if count >= 50: raise HTTPException(409, '近 30 天的检测已达 50 次，请先复习已有错题。')
    latest = db.scalar(select(ExamAttempt).where(ExamAttempt.owner_id == owner).order_by(ExamAttempt.created_at.desc()))
    row = ExamAttempt(owner_id=owner, active_key=owner, form='B' if latest and latest.form == 'A' else 'A')
    scope = set(body.scope if body else LEGACY_TOPICS)
    bank = [*FORMS[row.form], *COURSE_QUESTIONS[row.form]]
    questions = [deepcopy(q) for key in TOPICS if key in scope for q in bank if q['concept_id'] == key]
    if len(questions) != len(scope) * 2: raise HTTPException(503, '所选专题的题目暂不完整，请稍后再试。')
    try:
        db.add(row)
        db.flush()
        db.add(ExamPaper(attempt_id=row.id, questions=questions))
        db.commit()
    except IntegrityError:
        db.rollback()
        row = db.scalar(select(ExamAttempt).where(ExamAttempt.owner_id == owner, ExamAttempt.active_key == owner))
        if not row: conflict()
        if set(attempt_json(row, db)['scope']) != scope: conflict()
    return attempt_json(row, db)


def grade_questions(questions, answers):
    items, concepts = [], []
    weights = {'confident_error':4, 'needs_review':3, 'fragile_correct':2, 'secure_correct':0}
    for q in questions:
        answer = answers[q['id']]
        correct = answer['choice'] == q['correct']
        signal = ('secure_correct' if answer['confidence']=='sure' else 'fragile_correct') if correct else ('confident_error' if answer['confidence']=='sure' else 'needs_review')
        items.append({**deepcopy(q), **answer, 'is_correct':correct, 'signal':signal})
    for key in dict.fromkeys(q['concept_id'] for q in questions):
        rows = [q for q in items if q['concept_id']==key]
        priority = sum(weights[q['signal']] for q in rows)
        reason = '先核对适用条件：有把握的答案也出现错误。' if any(q['signal']=='confident_error' for q in rows) else '先补错题涉及的概念，再独立推导。' if any(not q['is_correct'] for q in rows) else '答案正确但把握不足，换题检查。' if priority else '本次答对且有把握，继续检验独立推导。'
        concepts.append({'id':key,'title':TOPICS[key]['title'],'correct':sum(q['is_correct'] for q in rows),
                         'total':len(rows),'priority':priority,'reason':reason,'prerequisites':TOPICS[key]['prerequisites'] if priority else []})
    return {'correct':sum(q['is_correct'] for q in items),'total':len(items),'items':items,'concepts':concepts}


def save_attempt(db, owner, attempt_id, body):
    row = db.scalar(select(ExamAttempt).where(ExamAttempt.id==attempt_id, ExamAttempt.owner_id==owner))
    if not row: raise HTTPException(404, '检测不存在。')
    if row.report is not None or row.version != body.expected_version: conflict()
    questions = paper_questions(row, db)
    answers = {key:value.model_dump(exclude_none=True) for key,value in body.answers.items()}
    expected = {q['id'] for q in questions}
    if not set(answers) <= expected: raise HTTPException(422, '答案中包含本套检测以外的题目。')
    if any(not answer for answer in answers.values()):
        raise HTTPException(422, '每题草稿至少要有一个选择。')
    if body.submit and (set(answers)!=expected or any(len(answer)!=2 for answer in answers.values())): raise HTTPException(422, f'请完成全部 {len(expected)} 题，并选择每题的把握程度。')
    values = dict(answers=answers,version=row.version+1,updated_at=now())
    if body.submit: values.update(report=grade_questions(questions,answers),active_key=None)
    changed = db.execute(update(ExamAttempt).where(ExamAttempt.id==row.id,ExamAttempt.owner_id==owner,
        ExamAttempt.version==body.expected_version,ExamAttempt.active_key==owner).values(**values).execution_options(synchronize_session=False))
    if changed.rowcount != 1:
        db.rollback()
        conflict()
    db.commit()
    db.refresh(row)
    return attempt_json(row, db)


def cancel_attempt(db, owner, attempt_id, body):
    row = db.scalar(select(ExamAttempt).where(ExamAttempt.id==attempt_id,ExamAttempt.owner_id==owner))
    if not row: raise HTTPException(404, '检测不存在。')
    changed = db.execute(delete(ExamAttempt).where(ExamAttempt.id==row.id,ExamAttempt.owner_id==owner,
        ExamAttempt.version==body.expected_version,ExamAttempt.active_key==owner).execution_options(synchronize_session=False))
    if changed.rowcount != 1:
        db.rollback()
        conflict()
    db.commit()
    return {'ok':True}
