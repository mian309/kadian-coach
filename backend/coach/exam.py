"""Explainable, bounded exam planning; self-reported reading never becomes mastery."""
from copy import deepcopy
from datetime import date, datetime, timedelta, timezone
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select, update, func
from sqlalchemy.exc import IntegrityError

from .exam_content import CARDS, FORMS, public_questions, grade
from .storage import ExamAttempt, StudyPlan, LearningSession, Variant, now


def local_day(value=None):
    value = value or now()
    if value.tzinfo is None: value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone(timedelta(hours=8))).date()


def iso(value):
    return value.isoformat(timespec='seconds') + 'Z' if value else None


class Answer(BaseModel):
    model_config = ConfigDict(extra='forbid')
    choice: int = Field(ge=0, le=3, strict=True)
    confidence: Literal['sure', 'unsure', 'guess']


class AnswerCommand(BaseModel):
    model_config = ConfigDict(extra='forbid')
    expected_version: int = Field(ge=1)
    answers: dict[str, Answer] = Field(max_length=10)
    submit: bool = False


class PlanCommand(BaseModel):
    model_config = ConfigDict(extra='forbid')
    expected_version: int = Field(ge=0)
    exam_date: date
    daily_minutes: Literal[20, 30, 45, 60]
    scope: list[str] = Field(min_length=1, max_length=5)

    @field_validator('scope')
    @classmethod
    def validate_scope(cls, value):
        if len(set(value)) != len(value) or any(key not in CARDS for key in value):
            raise ValueError('请选择有效且不重复的专题。')
        return value


class Acknowledge(BaseModel):
    model_config = ConfigDict(extra='forbid')
    expected_version: int = Field(ge=1)
    task_id: str = Field(max_length=80)
    done: bool


def conflict():
    raise HTTPException(409, '这份记录已在另一处更新，请刷新后再操作。')


def attempt_json(row):
    return {'id': row.id, 'form': row.form, 'version': row.version, 'answers': row.answers,
            'questions': public_questions(row.form), 'report': row.report,
            'created_at': iso(row.created_at), 'updated_at': iso(row.updated_at)}


def begin_attempt(db, owner):
    draft = db.scalar(select(ExamAttempt).where(ExamAttempt.owner_id == owner, ExamAttempt.active_key == owner))
    if draft: return attempt_json(draft)
    count = db.scalar(select(func.count()).select_from(ExamAttempt).where(ExamAttempt.owner_id == owner))
    if count >= 50: raise HTTPException(409, '近 30 天的检测已达 50 次，请先复习已有错题。')
    latest = db.scalar(select(ExamAttempt).where(ExamAttempt.owner_id == owner).order_by(ExamAttempt.created_at.desc()))
    row = ExamAttempt(owner_id=owner, active_key=owner, form='B' if latest and latest.form == 'A' else 'A')
    db.add(row)
    try: db.commit()
    except IntegrityError:
        db.rollback()
        row = db.scalar(select(ExamAttempt).where(ExamAttempt.owner_id == owner, ExamAttempt.active_key == owner))
        if not row: conflict()
    return attempt_json(row)


def save_attempt(db, owner, attempt_id, body):
    row = db.scalar(select(ExamAttempt).where(ExamAttempt.id == attempt_id, ExamAttempt.owner_id == owner))
    if not row: raise HTTPException(404, '检测不存在。')
    if row.report is not None or row.version != body.expected_version: conflict()
    answers = {key: value.model_dump() for key, value in body.answers.items()}
    expected = {q['id'] for q in FORMS[row.form]}
    if not set(answers) <= expected: raise HTTPException(422, '答案中包含本套检测以外的题目。')
    if body.submit and set(answers) != expected: raise HTTPException(422, '请完成全部 10 题，并选择每题的把握程度。')
    values = dict(answers=answers, version=row.version + 1, updated_at=now())
    if body.submit: values.update(report=grade(row.form, answers), active_key=None)
    changed = db.execute(update(ExamAttempt).where(ExamAttempt.id == row.id, ExamAttempt.owner_id == owner,
                            ExamAttempt.version == body.expected_version, ExamAttempt.active_key == owner)
                         .values(**values).execution_options(synchronize_session=False))
    if changed.rowcount != 1:
        db.rollback()
        conflict()
    db.commit()
    db.refresh(row)
    return attempt_json(row)


def schedule(tasks, today, deadline, budget, reserved_today=0):
    if deadline < today or deadline > today + timedelta(days=30):
        raise ValueError('考试日期需在今天至未来 30 天之间。')
    result, used = [], {today.isoformat(): reserved_today}
    for task in tasks:
        if task.get('done') and task.get('date'):
            used[task['date']] = used.get(task['date'], 0) + task['minutes']
    cursor = today
    for source in tasks:
        task = deepcopy(source)
        if not task.get('done'):
            while cursor <= deadline and used.get(cursor.isoformat(), 0) + task['minutes'] > budget:
                cursor += timedelta(days=1)
            task['date'] = cursor.isoformat() if cursor <= deadline else None
            if task['date']: used[task['date']] = used.get(task['date'], 0) + task['minutes']
        result.append(task)
    return result


def records_for(db, owner):
    sessions = list(db.scalars(select(LearningSession).where(LearningSession.owner_id == owner,
                        LearningSession.input_mode != 'sample').order_by(LearningSession.updated_at.desc())))
    session_ids = {row.id for row in sessions}
    variants = [row for row in db.scalars(select(Variant).where(Variant.owner_id == owner).order_by(Variant.created_at.desc())) if row.session_id in session_ids]
    return sessions, variants


def decorate(tasks, plan, sessions, variants):
    output = []
    for source in tasks:
        task = deepcopy(source)
        task.update(done=False, evidence='', completed_at=None, action={'kind': 'card', 'id': task.get('concept_id', '')})
        kind, concept = task['kind'], task.get('concept_id')
        if kind in ('read', 'recall'):
            task['done'] = task['id'] in plan.acknowledgements
            task['completed_at'] = plan.acknowledgements.get(task['id'])
            task['evidence'] = '本人确认已读' if kind == 'read' else '本人确认已回忆'
        elif kind == 'check':
            task['action'] = {'kind': 'check', 'id': ''}
        else:
            exercise = CARDS[concept]['exercise_id']
            # A hint/read event also changes updated_at; it must not turn an old
            # solved example into new evidence for this plan.
            session = next((s for s in sessions if s.exercise_id == exercise and s.created_at >= plan.created_at), None)
            task['action'] = {'kind': 'session', 'id': session.id} if session else {'kind': 'exercise', 'id': exercise}
            if kind == 'exercise':
                task['done'] = bool(session and session.diagnosis['status'] == 'verified')
                if task['done']:
                    task['completed_at'] = next((e['at'] for e in session.events if e['kind'] == 'verified'), iso(session.updated_at))
                task['evidence'] = '推导已核验，可含提示帮助'
            elif kind == 'independent':
                candidates = [v for v in variants if not v.is_retest and v.payload['exercise_id'] == exercise and v.created_at >= plan.created_at]
                variant = next((v for v in candidates if v.completed), next(iter(candidates), None))
                task['done'] = bool(variant and variant.completed)
                if task['done']:
                    task['completed_at'] = next((s['at'] for s in variant.submissions if s['correct']), None)
                task['evidence'] = '独立首答正确' if variant and variant.first_correct else '独立练习已改对，首答未对'
                if variant: task['action'] = {'kind': 'variant', 'id': variant.id}
                elif session and session.diagnosis['status'] == 'verified': task['action'] = {'kind': 'generate', 'id': session.id}
        output.append(task)
    return output


def due_tasks(variants):
    result = []
    retests = {v.session_id: v for v in variants if v.is_retest}
    for row in variants:
        if row.is_retest or not row.completed or not row.due_at or row.due_at > now(): continue
        retest = retests.get(row.session_id)
        if retest and retest.completed: continue
        result.append({'id': row.id, 'concept_id': row.payload['concept_id'], 'title': CARDS[row.payload['concept_id']]['title'] + ' · 三日复测',
                       'minutes': 8, 'due_at': iso(row.due_at), 'action': {'kind': 'variant' if retest else 'retest', 'id': retest.id if retest else row.id}})
    return sorted(result, key=lambda task: task['due_at'])


def completed_tasks(row, sessions, variants, attempts):
    tasks = decorate(row.tasks, row, sessions, variants)
    for task in tasks:
        if task['kind'] == 'check':
            completed = sorted((a for a in attempts if a.report and a.created_at >= row.created_at), key=lambda a: a.updated_at)
            task['done'] = bool(completed)
            task['completed_at'] = iso(completed[0].updated_at) if completed else None
            task['evidence'] = '完成章节检测；不等于考试成绩'
    return tasks


def completion_day(value):
    return local_day(datetime.fromisoformat(value.replace('Z', '+00:00'))).isoformat() if value else None


def retest_minutes(variants, scope):
    return sum(8 for v in variants if v.is_retest and v.completed and v.payload['concept_id'] in scope
               and any(s['correct'] and completion_day(s['at']) == local_day().isoformat() for s in v.submissions))


def plan_json(row, sessions, variants, attempts):
    if row is None: return None
    tasks = completed_tasks(row, sessions, variants, attempts)
    today = local_day().isoformat()
    return {'version': row.version, 'exam_date': row.exam_date, 'daily_minutes': row.daily_minutes,
            'scope': row.scope, 'tasks': tasks, 'created_at': iso(row.created_at), 'updated_at': iso(row.updated_at),
            'expired': row.exam_date < today,
            'overdue': sum(not t['done'] and bool(t.get('date')) and t['date'] < today for t in tasks),
            'deferred': sum(not t['done'] and not t.get('date') for t in tasks)}


def dashboard(db, owner):
    sessions, variants = records_for(db, owner)
    attempts = list(db.scalars(select(ExamAttempt).where(ExamAttempt.owner_id == owner).order_by(ExamAttempt.created_at.desc())))
    plan = db.get(StudyPlan, owner)
    latest_report = next((a for a in attempts if a.report), None)
    latest_per_exercise = {}
    for session in sessions: latest_per_exercise.setdefault(session.exercise_id, session)
    evidence = {key: {'steps': 0, 'independent': 0, 'retest': 0} for key in CARDS}
    from .curriculum import get_exercise
    for session in latest_per_exercise.values():
        if session.diagnosis['status'] == 'verified': evidence[get_exercise(session.exercise_id)['concept_id']]['steps'] += 1
    for variant in variants:
        if variant.first_correct: evidence[variant.payload['concept_id']]['retest' if variant.is_retest else 'independent'] += 1
    public_plan = plan_json(plan, sessions, variants, attempts)
    spent = sum(t['minutes'] for t in public_plan['tasks'] if t['done'] and completion_day(t['completed_at']) == local_day().isoformat()) if public_plan else 0
    spent += retest_minutes(variants, plan.scope if plan else list(CARDS))
    return {'today': local_day().isoformat(), 'cards': deepcopy(CARDS), 'plan': public_plan, 'spent_today': spent,
            'draft': attempt_json(next(a for a in attempts if a.active_key)) if any(a.active_key for a in attempts) else None,
            'latest': attempt_json(latest_report) if latest_report else None,
            'history': [{'id': a.id, 'form': a.form, 'correct': a.report['correct'], 'total': a.report['total'], 'updated_at': iso(a.updated_at)} for a in attempts if a.report][:6],
            'evidence': evidence, 'due': due_tasks(variants)}


def save_plan(db, owner, body):
    row = db.get(StudyPlan, owner)
    if (row.version if row else 0) != body.expected_version: conflict()
    today = local_day()
    if body.exam_date < today or body.exam_date > today + timedelta(days=30):
        raise HTTPException(422, '考试日期需在今天至未来 30 天之间。')
    latest = db.scalar(select(ExamAttempt).where(ExamAttempt.owner_id == owner, ExamAttempt.active_key.is_(None)).order_by(ExamAttempt.updated_at.desc()))
    priorities = {c['id']: c for c in latest.report['concepts']} if latest and latest.report else {}
    sessions, variants = records_for(db, owner)
    # Prefer an unresolved recent written attempt when the short quiz is inconclusive.
    from .curriculum import get_exercise
    recent = {}
    for s in sessions: recent.setdefault(get_exercise(s.exercise_id)['concept_id'], s)
    def score(key):
        return priorities.get(key, {}).get('priority', 0) + (3 if key in recent and recent[key].diagnosis['status'] != 'verified' else 0)
    scope = sorted(body.scope, key=lambda key: -score(key))
    tasks = []
    for key in scope:
        card = CARDS[key]
        reason = priorities.get(key, {}).get('reason', '尚无摸底结果，先按章节基础顺序建立学习证据。')
        if key in recent and recent[key].diagnosis['status'] != 'verified': reason = '最近一次推导还需修正；先核对条件，再用一道基础题检验。'
        for kind, minutes, title in [('read', 5, '梳理条件'), ('exercise', 10, '写出推导'), ('independent', 8, '换题独立做'), ('recall', 4, '合上资料回忆')]:
            tasks.append({'id': f'{kind}:{key}', 'kind': kind, 'concept_id': key, 'title': card['title'] + ' · ' + title, 'minutes': minutes, 'reason': reason})
    tasks.append({'id': 'check:chapter', 'kind': 'check', 'title': '章节混合检测', 'minutes': 10, 'reason': '交叉检查五个专题；含未勾选专题，结果按专题分别展示。'})
    if row:
        previous = {task['id']: task for task in row.tasks}
        for task in tasks:
            if task['id'] in previous: task['date'] = previous[task['id']].get('date')
        decorated = decorate(tasks, row, sessions, variants)
        attempts = list(db.scalars(select(ExamAttempt).where(ExamAttempt.owner_id == owner)))
        check = next(t for t in completed_tasks(row, sessions, variants, attempts) if t['kind'] == 'check')
        next(t for t in decorated if t['kind'] == 'check').update(done=check['done'], completed_at=check['completed_at'])
        for task in decorated:
            if task.get('done') and task.get('completed_at'): task['date'] = completion_day(task['completed_at'])
    else: decorated = tasks
    tasks = schedule(decorated, today, body.exam_date, body.daily_minutes, reserved_today=retest_minutes(variants, body.scope))
    # Store only instructions and dates. Completion is always derived again on read.
    tasks = [{k: v for k, v in task.items() if k not in {'done', 'evidence', 'action', 'completed_at'}} for task in tasks]
    values = dict(exam_date=body.exam_date.isoformat(), daily_minutes=body.daily_minutes, scope=body.scope, tasks=tasks, updated_at=now())
    if row:
        changed = db.execute(update(StudyPlan).where(StudyPlan.owner_id == owner, StudyPlan.version == body.expected_version)
                             .values(**values, version=row.version + 1).execution_options(synchronize_session=False))
        if changed.rowcount != 1:
            db.rollback()
            conflict()
    else:
        db.add(StudyPlan(owner_id=owner, **values))
    try: db.commit()
    except IntegrityError:
        db.rollback()
        conflict()
    db.expire_all()
    return dashboard(db, owner)


def acknowledge(db, owner, body):
    row = db.get(StudyPlan, owner)
    if row is None: raise HTTPException(404, '请先创建复习计划。')
    task = next((t for t in row.tasks if t['id'] == body.task_id), None)
    if not task or task['kind'] not in ('read', 'recall'): raise HTTPException(422, '只有阅读和主动回忆可以手动确认，练习由实际作答核验。')
    values = dict(row.acknowledgements)
    if body.done: values[body.task_id] = iso(now())
    else: values.pop(body.task_id, None)
    changed = db.execute(update(StudyPlan).where(StudyPlan.owner_id == owner, StudyPlan.version == body.expected_version)
                         .values(acknowledgements=values, version=body.expected_version + 1, updated_at=now()).execution_options(synchronize_session=False))
    if changed.rowcount != 1:
        db.rollback()
        conflict()
    db.commit()
    db.expire_all()
    return dashboard(db, owner)


def export_exam(db, owner):
    plan = db.get(StudyPlan, owner)
    return {'plan': None if plan is None else {'exam_date': plan.exam_date, 'daily_minutes': plan.daily_minutes,
            'scope': plan.scope, 'tasks': plan.tasks, 'acknowledgements': plan.acknowledgements,
            'version': plan.version, 'created_at': iso(plan.created_at), 'updated_at': iso(plan.updated_at)},
            'attempts': [attempt_json(a) for a in db.scalars(select(ExamAttempt).where(ExamAttempt.owner_id == owner))]}
