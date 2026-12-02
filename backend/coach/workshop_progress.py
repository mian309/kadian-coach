"""Server-owned training history with optimistic concurrency and per-user scope."""
from typing import Literal
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from .elimination import TASKS, RowOperation, evaluate
from .storage import WorkshopProgress, now

Mode = Literal['guided', 'independent']


class ProgressCommand(BaseModel):
    model_config = ConfigDict(extra='forbid')
    task_id: str = Field(max_length=24)
    mode: Mode = 'guided'
    expected_version: int = Field(ge=0)
    action: Literal['step', 'undo', 'reset', 'hint']
    operation: RowOperation | None = None
    row_result: list[str] | None = Field(default=None, max_length=4)
    demonstrate: bool = False


def find_progress(db, owner, task, mode):
    if task not in TASKS:
        raise HTTPException(404, '没有找到这道训练题。')
    return db.scalar(select(WorkshopProgress).where(WorkshopProgress.owner_id == owner,
                     WorkshopProgress.task_id == task, WorkshopProgress.mode == mode))


def snapshot(row, task, mode, result=None, reveal_hint=False):
    result = result or evaluate(('challenge-' if mode == 'independent' else '') + task, row.history if row else [])
    result.update(task_id=task, mode=mode, version=row.version if row else 0,
                  saved_at=row.updated_at.isoformat(timespec='seconds')+'Z' if row else None,
                  stats={'attempts': row.attempts if row else 0,
                         'errors': row.errors if row else {'arithmetic':0,'operation':0,'answer':0},
                         'hints_used': row.hints_used if row else 0},
                  can_hint=mode == 'guided' and not result['summary']['is_reduced'])
    if mode == 'independent' or not reveal_hint:
        result['next_hint'] = None
    return result


def execute(db, owner, body):
    row = find_progress(db, owner, body.task_id, body.mode)
    conflict = '进度已在其他窗口更新，请重新载入保存进度后继续。'
    if (row.version if row else 0) != body.expected_version:
        raise HTTPException(409, conflict)
    if body.mode == 'independent' and (body.action == 'hint' or body.demonstrate):
        raise HTTPException(400, '独立挑战不提供提示或演示。')
    history = list(row.history) if row else []
    attempts, hints = (row.attempts, row.hints_used) if row else (0, 0)
    errors = {**{'arithmetic':0,'operation':0,'answer':0}, **(row.errors if row else {})}
    task = ('challenge-' if body.mode == 'independent' else '') + body.task_id
    if body.action == 'reset':
        history, attempts, hints, errors = [], 0, 0, dict.fromkeys(errors, 0)
    elif body.action == 'undo':
        history = history[:-1]
    result = evaluate(task, history)
    if body.action == 'step':
        if body.operation is None:
            raise HTTPException(400, '请先选择行变换。')
        result = evaluate(task, history, body.operation.model_dump(), body.row_result, body.demonstrate)
        attempts += 1
        if result['error_kind']:
            errors[result['error_kind']] += 1
    elif body.action == 'hint' and result['next_hint']:
        hints += 1
    values = dict(history=result['history'], attempts=attempts, hints_used=hints, errors=errors,
                  version=body.expected_version+1, updated_at=now())
    try:
        if row:
            changed = db.execute(update(WorkshopProgress).where(WorkshopProgress.id == row.id,
                WorkshopProgress.owner_id == owner, WorkshopProgress.version == body.expected_version)
                .values(**values).execution_options(synchronize_session=False))
            if changed.rowcount != 1:
                db.rollback()
                raise HTTPException(409, conflict)
        else:
            row = WorkshopProgress(owner_id=owner, task_id=body.task_id, mode=body.mode, **values)
            db.add(row)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, conflict) from None
    # Return this command's committed revision, even if another window has since updated it.
    return snapshot(WorkshopProgress(**values), body.task_id, body.mode, result, reveal_hint=body.action == 'hint')
