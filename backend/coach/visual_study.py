"""Short visual questions are a separate practice stream, never exam evidence."""
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from .course_catalog import TOPICS
from .storage import VisualProgress, now
from .visual_content import QUESTIONS


class Answer(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    choice: int = Field(ge=0, le=2)
    expected_attempts: int = Field(ge=0, lt=2_147_483_647)


def records(db, owner):
    return {r.question_id: r for r in db.scalars(
        select(VisualProgress).where(VisualProgress.owner_id == owner))}


def export(row):
    return dict(question_id=row.question_id, attempts=row.attempts,
                first_choice=row.first_choice, latest_choice=row.latest_choice,
                updated_at=row.updated_at.isoformat() + 'Z')


def result(q, row):
    return {**export(row), 'correct': q.correct, 'is_correct': row.latest_choice == q.correct,
            'feedback': q.feedback[row.latest_choice], 'formula': q.formula, 'reasoning': q.reasoning}


def catalog(saved):
    return [dict(id=q.id, concept_id=q.concept, exercise_id=q.exercise,
                 chapter_id=TOPICS[q.concept]['chapter_id'], topic=TOPICS[q.concept]['title'],
                 title=q.title, prompt=q.prompt, options=q.options, kind=q.kind,
                 frames=[dict(label=label, caption=caption, data=data)
                         for label, caption, data in (q.before, q.after)],
                 result=result(q, saved[q.id]) if q.id in saved else None)
            for q in QUESTIONS]


def submit(db, owner, key, body):
    question = next((q for q in QUESTIONS if q.id == key), None)
    if question is None:
        raise HTTPException(404, '没有找到这道图解题。')
    conflict = '这道题的进度已更新，请重新读取后再试。'
    if body.expected_attempts:
        # Compare and update in one statement, including on PostgreSQL.
        row = db.scalar(update(VisualProgress).where(
            VisualProgress.owner_id == owner, VisualProgress.question_id == key,
            VisualProgress.attempts == body.expected_attempts
        ).values(latest_choice=body.choice, attempts=body.expected_attempts + 1,
                 updated_at=now()).returning(VisualProgress))
        if row is None:
            raise HTTPException(409, conflict)
    else:
        row = VisualProgress(owner_id=owner, question_id=key, attempts=1,
                             first_choice=body.choice, latest_choice=body.choice)
        db.add(row)
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        if db.get(VisualProgress, (owner, key)) is None:
            raise
        raise HTTPException(409, conflict) from error
    return result(question, row)
