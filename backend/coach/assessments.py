"""Timed mock finals and single-question higher-level practice, separate from quick diagnosis."""

from typing import Annotated

from fastapi import Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError

from .assessment_bank import PACKS
from .assessment_items import grade, public_question
from .storage import AssessmentAttempt as Attempt
from .storage import now

ROOT = '/api/assessments'
STALE = '这份答卷已在其他页面更新或交卷。请先读取最新进度，本页内容没有覆盖它。'


class StrictBody(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)


class Start(StrictBody):
    pack_id: str = Field(max_length=48)
    retry_of: str | None = Field(default=None, max_length=32)


class Answer(StrictBody):
    cells: list[Annotated[list[Annotated[str, Field(max_length=80)]], Field(max_length=16)]] = Field(
        default_factory=list, max_length=8
    )
    work: str = Field(default='', max_length=3000)


class Save(StrictBody):
    version: int = Field(ge=1)
    answers: dict[str, Answer] = Field(max_length=18)
    flags: list[int] = Field(default_factory=list, max_length=18)
    position: int = Field(default=0, ge=0)
    submit: bool = False


class SelfCheck(StrictBody):
    version: int = Field(ge=1)
    checks: list[int] = Field(max_length=8)


def brief(pack):
    questions = pack['questions']
    q = questions[0]
    return {
        'pack_id': pack['id'],
        'mode': pack['mode'],
        'title': pack['title'],
        'level': pack['level'],
        'minutes': pack['minutes'],
        'count': len(questions),
        'total': sum(item['points'] for item in questions),
        'manual': sum(item['points'] for item in questions if item['kind'] == 'proof'),
        'topic': q['topic'] if len(questions) == 1 else None,
        'chapter': q['chapter'] if len(questions) == 1 else None,
        'kind': q['kind'] if len(questions) == 1 else None,
    }


def _stamp(value):
    return value.isoformat(timespec='milliseconds') + 'Z'


def summary(row):
    return {'id': row.id, 'version': row.version, 'updated_at': _stamp(row.updated_at), **row.summary}


def _elapsed(row):
    return max(0, int((now() - row.created_at).total_seconds()))


def detail(row):
    snap = row.snapshot
    return {
        **summary(row),
        'created_at': _stamp(row.created_at),
        'questions': [public_question(q, guided=snap['mode'] == 'drill') for q in snap['questions']],
        'numbers': snap['numbers'],
        'answers': row.answers,
        'position': row.position,
        'flags': row.flags,
        'elapsed_seconds': row.report['elapsed_seconds'] if row.report else _elapsed(row),
        'report': row.report,
        'self_checks': row.self_checks,
        'redo': row.report['redo'] if row.report else [],
    }


def export(db, owner):
    return [
        detail(row)
        for row in db.scalars(
            select(Attempt).where(Attempt.owner_id == owner).order_by(Attempt.updated_at.desc())
        )
    ]


def home_mock(db, owner):
    # A short, privacy-preserving resume link does not need to load the answer sheet.
    row = db.execute(
        select(Attempt.id, Attempt.version, Attempt.updated_at, Attempt.summary)
        .where(
            Attempt.owner_id == owner,
            Attempt.pack_id.in_(p['id'] for p in PACKS.values() if p['mode'] == 'mock'),
        )
        .order_by(Attempt.active_key.is_(None), Attempt.updated_at.desc(), Attempt.id.desc())
        .limit(1)
    ).first()
    return summary(row) if row else None


def catalog(db, owner):
    # Never deserialize all private papers and all worked solutions just to draw the shelf.
    overview = (
        select(Attempt.id, Attempt.version, Attempt.updated_at, Attempt.summary)
        .where(Attempt.owner_id == owner)
        .order_by(Attempt.updated_at.desc(), Attempt.id.desc())
    )
    return {
        'packs': [dict(brief(p), focus=p['focus']) for p in PACKS.values()],
        'active': [summary(row) for row in db.execute(overview.where(Attempt.active_key.is_not(None)))],
        'history': [
            summary(row) for row in db.execute(overview.where(Attempt.active_key.is_(None)).limit(80))
        ],
    }


def find(db, owner, attempt_id):
    row = db.scalar(select(Attempt).where(Attempt.owner_id == owner, Attempt.id == attempt_id))
    if not row:
        raise HTTPException(404, '未找到这份答卷，可能已经被删除。')
    return row


def _new_snapshot(db, owner, body):
    source = PACKS.get(body.pack_id)
    if not source:
        raise HTTPException(404, '没有这个练习或试卷。')
    if body.retry_of is None:
        return {**source, 'numbers': list(range(1, len(source['questions']) + 1))}
    previous = find(db, owner, body.retry_of)
    old = previous.snapshot
    if (
        previous.pack_id != body.pack_id
        or not previous.report
        or not previous.report['redo']
        or old['mode'] == 'drill'
    ):
        raise HTTPException(409, '请从已交卷的错题或未完成题中重练。')
    indexes = previous.report['redo']
    return {
        **old,
        'title': source['title'] + ' · 重练',
        'mode': 'retry',
        'minutes': 0,
        'numbers': [old['numbers'][i] for i in indexes],
        'questions': [old['questions'][i] for i in indexes],
        'retry_of': previous.id,
    }


def begin(db, owner, body):
    snap = _new_snapshot(db, owner, body)
    slot = owner + ':' + body.pack_id + ':' + snap['mode']

    def existing():
        active = db.scalar(select(Attempt).where(Attempt.owner_id == owner, Attempt.active_key == slot))
        if active and active.snapshot.get('retry_of') != body.retry_of:
            raise HTTPException(409, '这套卷还有一份未完成的重练，请先从模拟卷列表继续或删除它。')
        return active

    row = existing()
    if not row:
        row = Attempt(
            owner_id=owner,
            pack_id=body.pack_id,
            snapshot=snap,
            active_key=slot,
            summary={**brief(snap), 'answered': 0, 'earned': None, 'redo_count': 0, 'review_topics': []},
        )
        db.add(row)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            row = existing()
            if not row:
                raise HTTPException(409, STALE)
    return detail(row)


def _validate(q, answer):
    if len(answer.cells) > len(q['parts']) or (answer.work and q['kind'] not in ('proof', 'work')):
        raise HTTPException(422, '作答与题型不一致。')
    for part, cells in zip(q['parts'], answer.cells):
        if len(cells) > len(part['expected']):
            raise HTTPException(422, '请检查填写的行列数。')
        if part['kind'] == 'choice' and cells and cells[0] not in ('', *'ABCD'[: len(part['options'])]):
            raise HTTPException(422, '请使用题目中的选项。')


def _score(questions, answers, elapsed):
    items = [grade(q, answers.get(str(i), {})) for i, q in enumerate(questions)]
    redo = [
        i
        for i, (item, q) in enumerate(zip(items, questions))
        if (not item['manual'] and item['earned'] < q['points']) or (item['manual'] and str(i) not in answers)
    ]
    return {
        'total': sum(q['points'] for q in questions),
        'earned': sum(item['earned'] for item in items),
        'manual': sum(item['manual'] for item in items),
        'items': items,
        'redo': redo,
        'elapsed_seconds': elapsed,
        'submitted_at': _stamp(now()),
    }


def _change(db, row, version, **fields):
    result = db.execute(
        update(Attempt)
        .where(Attempt.owner_id == row.owner_id, Attempt.id == row.id, Attempt.version == version)
        .values(**fields, updated_at=now(), version=version + 1)
        .execution_options(synchronize_session=False)
    )
    if result.rowcount != 1:
        db.rollback()
        raise HTTPException(409, STALE)
    db.refresh(row)
    db.commit()
    return detail(row)


def save(db, row, body):
    if row.report or row.version != body.version:
        raise HTTPException(409, STALE)
    questions = row.snapshot['questions']
    valid = range(len(questions))
    if (
        body.position not in valid
        or any(i not in valid for i in body.flags)
        or len(set(body.flags)) != len(body.flags)
        or body.answers.keys() - {str(i) for i in valid}
    ):
        raise HTTPException(422, '题号或标记不正确。')
    answers = {}
    for key, answer in body.answers.items():
        _validate(questions[int(key)], answer)
        if answer.work.strip() or any(cell.strip() for cells in answer.cells for cell in cells):
            answers[key] = answer.model_dump()
    progress = dict(row.summary, answered=len(answers))
    fields = {'answers': answers, 'position': body.position, 'flags': sorted(body.flags)}
    if body.submit:
        report = _score(questions, answers, _elapsed(row))
        fields.update(report=report, active_key=None)
        topics = list(dict.fromkeys(questions[i]['topic'] for i in report['redo']))
        mistakes = list(
            dict.fromkeys(
                q['topic']
                for q, item in zip(questions, report['items'])
                if any(p['state'] == 'wrong' for p in item['parts'])
            )
        )
        progress.update(
            earned=report['earned'],
            redo_count=len(report['redo']),
            review_topics=topics,
            mistake_topics=mistakes,
        )
    return _change(db, row, body.version, summary=progress, **fields)


def check_proof(db, row, body):
    if not row.report or body.version != row.version:
        raise HTTPException(409, STALE)
    for i, item in enumerate(row.report['items']):
        if not item['manual'] or not row.answers.get(str(i), {}).get('work', '').strip():
            continue
        if len(set(body.checks)) != len(body.checks) or any(
            j not in range(len(item['criteria'])) for j in body.checks
        ):
            raise HTTPException(422, '请按本题列出的评分点核对。')
        return _change(db, row, body.version, self_checks=sorted(body.checks))
    raise HTTPException(409, '本次没有已作答的证明题可供自评。')


def install(app, current_user, db_session):
    @app.get(ROOT)
    def assessments(user=Depends(current_user), db=Depends(db_session)):
        return catalog(db, user.id)

    @app.post(ROOT)
    def open_pack(body: Start, user=Depends(current_user), db=Depends(db_session)):
        return begin(db, user.id, body)

    @app.get(ROOT + '/{attempt_id}')
    def read_attempt(attempt_id: str, user=Depends(current_user), db=Depends(db_session)):
        return detail(find(db, user.id, attempt_id))

    @app.put(ROOT + '/{attempt_id}')
    def edit_attempt(attempt_id: str, body: Save, user=Depends(current_user), db=Depends(db_session)):
        return save(db, find(db, user.id, attempt_id), body)

    @app.put(ROOT + '/{attempt_id}/self-check')
    def update_check(attempt_id: str, body: SelfCheck, user=Depends(current_user), db=Depends(db_session)):
        return check_proof(db, find(db, user.id, attempt_id), body)

    @app.delete(ROOT + '/{attempt_id}')
    def remove_attempt(
        attempt_id: str, version: int = Query(ge=1), user=Depends(current_user), db=Depends(db_session)
    ):
        find(db, user.id, attempt_id)
        result = db.execute(
            delete(Attempt).where(
                Attempt.owner_id == user.id, Attempt.id == attempt_id, Attempt.version == version
            )
        )
        if result.rowcount != 1:
            raise HTTPException(409, STALE)
        db.commit()
        return {'ok': True}
