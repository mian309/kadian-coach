"""Explainable, bounded exam planning; self-reported reading never becomes mastery."""
from copy import deepcopy
from hashlib import sha256
import json
from datetime import date, datetime, timedelta, timezone
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select, update, func
from sqlalchemy.exc import IntegrityError

from .exam_content import CARDS as LEGACY_CARDS
from .course_content import COURSE_CARDS
from .course_catalog import CHAPTERS, TOPICS, LEGACY_TOPICS, ordered_topics
from .course_exam import BeginCommand, AnswerCommand, CancelCommand, begin_attempt, save_attempt, cancel_attempt, attempt_json

CARDS = {**LEGACY_CARDS, **COURSE_CARDS}
from .storage import ExamAttempt, StudyPlan, LearningSession, Variant, now
from .practice_selection import can_answer_variant, can_revise_session, choose_practice, last_submission_at, task_exercise
from .remediation import build_remediation
from .adaptive_study import prioritize, summarize, variant_activity
from .sprint import compare_sprints


def local_day(value=None):
    value = value or now()
    if value.tzinfo is None: value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone(timedelta(hours=8))).date()


def iso(value):
    return value.isoformat(timespec='seconds') + 'Z' if value else None


class TopicScope(BaseModel):
    model_config = ConfigDict(extra='forbid')
    scope: list[str] = Field(min_length=1, max_length=17)

    @field_validator('scope')
    @classmethod
    def validate_scope(cls, value):
        if len(set(value)) != len(value) or any(key not in CARDS for key in value):
            raise ValueError('请选择有效且不重复的专题。')
        return value


class SprintConfirmation(TopicScope):
    strategy: Literal['balanced', 'focus', 'full']
    key: str = Field(pattern=r'^[a-f0-9]{64}$')


class PlanCommand(TopicScope):
    expected_version: int = Field(ge=0)
    exam_date: date
    daily_minutes: Literal[20, 30, 45, 60]
    preview: SprintConfirmation | None = None


class Adjustment(BaseModel):
    expected_version: int = Field(ge=1)
    paused: bool


class Acknowledge(BaseModel):
    model_config = ConfigDict(extra='forbid')
    expected_version: int = Field(ge=1)
    task_id: str = Field(max_length=80)
    done: bool


def conflict():
    raise HTTPException(409, '这份记录已在另一处更新，请刷新后再操作。')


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
                        LearningSession.input_mode != 'sample').order_by(LearningSession.created_at.desc(), LearningSession.id.desc())))
    session_ids = {row.id for row in sessions}
    variants = [row for row in db.scalars(select(Variant).where(Variant.owner_id == owner).order_by(Variant.created_at.desc())) if row.session_id in session_ids]
    return sessions, variants


def first_credit(records, since, passed, event_times):
    """Credit the earliest qualifying submission, even if the work started before this plan."""
    credits = {}
    for record in records:
        if not passed(record):
            continue
        for stamp in event_times(record):
            at = datetime.fromisoformat(stamp.replace('Z', '+00:00'))
            if at.tzinfo is not None:
                at = at.astimezone(timezone.utc).replace(tzinfo=None)
            # Older records stored events only to the second. Creation can also
            # occur a few microseconds after the first verification event.
            if max(at, record.created_at) >= since:
                credits[record.id] = (at, stamp)
                break
        else:
            # Legacy verified work with no recorded timestamp. A hint can
            # advance updated_at, so only creation itself is reliable here.
            if record.created_at >= since:
                credits[record.id] = (record.created_at, iso(record.created_at))
    return credits


def decorate(tasks, plan, sessions, variants):
    # A later edit can reopen a mistake but must not refund the time already
    # spent or move a first pass to the next day. Only current passes unlock
    # a new independent variant.
    written = first_credit(sessions, plan.created_at,
                           lambda s: s.diagnosis['status'] == 'verified' or any(e['kind'] == 'verified' for e in s.events),
                           lambda s: (e['at'] for e in s.events if e['kind'] == 'verified'))
    independent = first_credit(variants, plan.created_at, lambda v: not v.is_retest and v.completed,
                               lambda v: (a['at'] for a in v.submissions if a['correct']))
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
            task['action'] = {'kind': 'check', 'id': task['id'], 'scope': task.get('scope', list(LEGACY_TOPICS))}
        else:
            exercise = task_exercise(task)
            # A repeat attempt must not move a completion to a later day.
            matching = [s for s in sessions if s.exercise_id == exercise]
            credited = min((s for s in matching if s.id in written),
                           key=lambda s: (written[s.id][0], s.created_at, s.id), default=None)
            latest = max(matching, key=lambda s: (last_submission_at(s), s.created_at, s.id), default=None)
            # Preserve the original proof while it is valid. If that session
            # was edited, a later correction can live in a different session.
            session = credited
            if not credited or credited.diagnosis['status'] != 'verified':
                session = latest
                if latest and (last_submission_at(latest) < plan.created_at or
                               (latest.diagnosis['status'] != 'verified' and not can_revise_session(latest))):
                    session = None
            task['action'] = {'kind': 'session', 'id': session.id} if session else {'kind': 'exercise', 'id': exercise}
            if kind == 'exercise':
                task['done'] = credited is not None
                if credited:
                    task['completed_at'] = written[credited.id][1]
                    task['evidence'] = credited.diagnosis.get('coach', {}).get('label', '结果已核对') + '，可含提示帮助'
                else:
                    task['evidence'] = '完成指定练习后记录核对结果'
                if credited and latest.diagnosis['status'] != 'verified':
                    task['evidence'] = ('此前已通过，最新作答待订正' if latest.diagnosis['status'] == 'needs_revision'
                                        else '此前已通过，最新作答尚未核验通过')
            elif kind == 'independent':
                candidates = [v for v in variants if not v.is_retest and v.payload['exercise_id'] == exercise]
                variant = min((v for v in candidates if v.id in independent),
                              key=lambda v: (independent[v.id][0], v.created_at, v.id), default=None)
                if variant is None:
                    variant = max((v for v in candidates if can_answer_variant(v)
                                   and variant_activity(v)[0] >= plan.created_at),
                                  key=lambda v: (bool(v.attempts), variant_activity(v)), default=None)
                task['done'] = bool(variant and variant.id in independent)
                if task['done']:
                    task['completed_at'] = independent[variant.id][1]
                    task['evidence'] = '独立首答正确' if variant.first_correct else '独立练习已改对，首答未对'
                if variant: task['action'] = {'kind': 'variant', 'id': variant.id}
                elif credited:
                    # A session can only generate one independent variant. A
                    # completed pre-plan variant cannot be submitted again.
                    used = {v.session_id for v in candidates if not can_answer_variant(v)}
                    available = next((s for s in matching if s.id in written and s.id not in used
                                      and s.diagnosis['status'] == 'verified'), None)
                    if available:
                        task['action'] = {'kind':'generate', 'id':available.id}
                    elif session and session.diagnosis['status'] == 'verified':
                        task['action'] = {'kind':'exercise', 'id':exercise}
        output.append(task)
    return output


def due_tasks(variants):
    result = []
    instant = now()
    retests = {v.session_id: v for v in variants if v.is_retest}
    for row in variants:
        if row.is_retest or not row.completed or not row.due_at or row.due_at > instant: continue
        retest = retests.get(row.session_id)
        if retest and not can_answer_variant(retest): continue
        result.append({'id': row.id, 'concept_id': row.payload['concept_id'], 'title': CARDS[row.payload['concept_id']]['title'] + ' · 三日复测',
                       'minutes': 8, 'due_at': iso(row.due_at), 'action': {'kind': 'variant' if retest else 'retest', 'id': retest.id if retest else row.id}})
    return sorted(result, key=lambda task: task['due_at'])


def completed_tasks(row, sessions, variants, attempts, source_tasks=None):
    tasks = decorate(row.tasks if source_tasks is None else source_tasks, row, sessions, variants)
    for task in tasks:
        if task['kind'] == 'check':
            required = set(task.get('scope', LEGACY_TOPICS))
            # Submitted reports are immutable. Their last update is the hand-in time.
            completed = sorted((a for a in attempts if a.report and a.updated_at >= row.created_at
                                and required <= {c['id'] for c in a.report['concepts']}), key=lambda a: a.updated_at)
            task['done'] = bool(completed)
            task['completed_at'] = iso(completed[0].updated_at) if completed else None
            task['evidence'] = '已完成本项范围的检测；不等于考试成绩'
    return tasks


def completion_day(value):
    return local_day(datetime.fromisoformat(value.replace('Z', '+00:00'))).isoformat() if value else None


def retest_minutes(variants, scope, today=None):
    today = today or local_day().isoformat()
    return sum(8 for v in variants if v.is_retest and v.completed and v.payload['concept_id'] in scope
               and any(s['correct'] and completion_day(s['at']) == today for s in v.submissions))


def daily_credits(tasks, today):
    """Split a chapter check by topic so a change of scope never bills it twice."""
    credits = {}
    for task in tasks:
        if not task['done'] or completion_day(task['completed_at']) != today:
            continue
        if task['kind'] == 'check':
            for key in task.get('scope', LEGACY_TOPICS):
                credits['check:' + key] = 2
        else:
            credits[task['id']] = task['minutes']
    return credits


def extra_minutes(row, credits, variants, today):
    # A smaller scope cannot refund minutes already spent on other topics.
    history = row.acknowledgements.get('_sprint', {})
    prior = history.get('spent', {}) if history.get('day') == today else {}
    return (sum(minutes for key, minutes in prior.items() if key not in credits)
            + retest_minutes(variants, CARDS, today))


def plan_json(row, sessions, variants, attempts, *, day=None, due_today=None):
    if row is None: return None
    tasks = completed_tasks(row, sessions, variants, attempts)
    day = day or local_day()
    today = day.isoformat()
    adjustment = None
    repairs = []
    credits = daily_credits(tasks, today)
    extra = extra_minutes(row, credits, variants, today)
    spent = extra + sum(credits.values())
    paused = bool(row.acknowledgements.get('_paused'))
    if row.exam_date >= today and not paused:
        ranked, repairs = prioritize(tasks, row.scope, attempts, sessions, variants)
        for task in ranked:
            if task['done'] and task['completed_at']:
                task['date'] = completion_day(task['completed_at'])
        if due_today is None:
            due_today = due_tasks(variants)
        due = sum(t['minutes'] for t in due_today if t['concept_id'] in row.scope)
        reserved = min(due, max(0, row.daily_minutes - spent) // 8 * 8)
        # A read-only projection keeps other tabs' version checks and task IDs valid.
        scheduled = schedule(ranked, day, date.fromisoformat(row.exam_date), row.daily_minutes,
                             reserved_today=extra + reserved)
        adjustment = summarize(tasks, scheduled, today, reserved)
        tasks = scheduled
    return {'paused': paused, 'adjustment': adjustment, 'spent_today': spent, 'repairs': repairs, 'version': row.version, 'exam_date': row.exam_date, 'daily_minutes': row.daily_minutes,
            'scope': row.scope, 'tasks': tasks, 'created_at': iso(row.created_at), 'updated_at': iso(row.updated_at),
            'prerequisite_gaps': [{'id': key, 'needs': [p for p in TOPICS[key]['prerequisites'] if p not in row.scope]} for key in row.scope if any(p not in row.scope for p in TOPICS[key]['prerequisites'])],
            'expired': row.exam_date < today,
            'overdue': sum(not t['done'] and bool(t.get('date')) and t['date'] < today for t in tasks),
            'deferred': sum(not t['done'] and not t.get('date') for t in tasks)}


def dashboard(db, owner):
    from .assessments import home_mock
    from .learning_insights import build_insights
    sessions, variants = records_for(db, owner)
    attempts = list(db.scalars(select(ExamAttempt).where(ExamAttempt.owner_id == owner).order_by(ExamAttempt.created_at.desc())))
    plan = db.get(StudyPlan, owner)
    latest_report = next((a for a in attempts if a.report), None)
    insights = build_insights(sessions, variants, attempts)
    evidence = {key: {metric: insights['topics'][key][metric] for metric in ('steps', 'independent', 'retest')}
                for key in CARDS}
    today, due = local_day(), due_tasks(variants)
    public_plan = plan_json(plan, sessions, variants, attempts, day=today, due_today=due)
    spent = public_plan['spent_today'] if public_plan else retest_minutes(variants, CARDS, today.isoformat())
    return {'today': today.isoformat(), 'cards': deepcopy(CARDS), 'plan': public_plan, 'spent_today': spent, 'chapters': CHAPTERS, 'topics': TOPICS,
            'insights': insights, 'mock': home_mock(db,owner),
            'draft': attempt_json(next(a for a in attempts if a.active_key), db) if any(a.active_key for a in attempts) else None,
            'latest': attempt_json(latest_report, db) if latest_report else None,
            'history': [{'id': a.id, 'form': a.form, 'correct': a.report['correct'], 'total': a.report['total'], 'updated_at': iso(a.updated_at)} for a in attempts if a.report][:6],
            'evidence': evidence, 'due': due, 'remediation': build_remediation(attempts, sessions, variants)}


def planning_context(db, owner, body):
    row = db.get(StudyPlan, owner)
    if (row.version if row else 0) != body.expected_version: conflict()
    today = local_day()
    if body.exam_date < today or body.exam_date > today + timedelta(days=30):
        raise HTTPException(422, '考试日期需在今天至未来 30 天之间。')
    sessions, variants = records_for(db, owner)
    attempts = list(db.scalars(select(ExamAttempt).where(ExamAttempt.owner_id == owner)
                               .order_by(ExamAttempt.created_at.desc())))
    # Keep bounded metadata in the existing JSON, alongside manual confirmations.
    # Re-selecting a temporarily omitted topic must recover its assigned exercise.
    confirmations = dict(row.acknowledgements) if row else {}
    previous = confirmations.pop('_sprint', {})
    assignments = dict(previous.get('assignments', {}))
    spent = dict(previous.get('spent', {})) if previous.get('day') == today.isoformat() else {}
    if row:
        assignments.update({task['concept_id']: task_exercise(task)
                            for task in row.tasks if task['kind'] == 'exercise'})
        spent.update(daily_credits(completed_tasks(row, sessions, variants, attempts), today.isoformat()))
    practices = {
        key: ({'exercise_id': assignments[key], 'selection_reason': '保留本轮已经安排的练习，历史进度继续有效。'}
              if key in assignments else choose_practice(key, sessions))
        for key in body.scope
    }
    created = row.created_at if row else now()

    def candidate(scope):
        tasks = plan_instructions(scope, practices)
        # Active credits will be recomputed on every read, including undone
        # reading. Tests can change scope, so deduplicate those per topic.
        active = {task['id'] for task in tasks if task['kind'] != 'check'}
        history = {'day': today.isoformat(),
                   'assignments': {k: v for k, v in assignments.items() if k not in scope},
                   'spent': {key: value for key, value in spent.items() if key not in active}}
        return StudyPlan(owner_id=owner, scope=scope, tasks=tasks, version=body.expected_version + 1,
                         exam_date=body.exam_date.isoformat(), daily_minutes=body.daily_minutes,
                         acknowledgements={**confirmations, '_sprint': history},
                         created_at=created, updated_at=now())

    return today, candidate, sessions, variants, attempts


def plan_instructions(scope, practices):
    scope = ordered_topics(scope)
    tasks = []
    for key in scope:
        card = CARDS[key]
        practice = practices[key]
        reason = '按章节基础顺序建立学习证据。'
        for kind, minutes, title in [('read', 5, '梳理条件'), ('exercise', 10, '写出推导'), ('independent', 8, '换题独立做'), ('recall', 4, '合上资料回忆')]:
            tasks.append({'id': f'{kind}:{key}', 'kind': kind, 'concept_id': key, 'title': card['title'] + ' · ' + title, 'minutes': minutes, 'reason': reason,
                          **(practice if kind in ('exercise','independent') else {})})
    if set(scope) == set(LEGACY_TOPICS):
        tasks.append({'id': 'check:chapter', 'kind': 'check', 'title': '基础专题混合检测', 'scope': list(LEGACY_TOPICS), 'minutes': 10, 'reason': '交叉检查已选的五个基础专题，结果按专题分别展示。'})
    else:
        for chapter in CHAPTERS:
            covered = [key for key in scope if TOPICS[key]['chapter_id'] == chapter['id']]
            if covered:
                tasks.append({'id': 'check:' + chapter['id'], 'kind': 'check', 'title': chapter['title'] + ' · 章节检测',
                              'scope': covered, 'minutes': len(covered) * 2,
                              'reason': f'检测本章已选 {len(covered)} 个专题，共 {len(covered) * 2} 题；其他章节另行检查。'})
    return tasks


def preview_sprint(db, owner, body):
    return _comparison(body, *planning_context(db, owner, body))


def _comparison(body, today, candidate, sessions, variants, attempts):
    # Use one clock boundary for all alternatives, including a retest coming
    # due or a local midnight during comparison.
    due = due_tasks(variants)

    def project(scope):
        # Transient SQLAlchemy instances never enter the session. Use exactly
        # the same evidence and priority projection as the persisted plan.
        return plan_json(candidate(scope), sessions, variants, attempts, day=today, due_today=due)

    options = compare_sprints(body.scope, today, body.exam_date, attempts, due, project)
    # The plan version alone does not change on new answers or when a retest becomes due.
    # Bind confirmation to all alternatives so newly urgent topics outside the
    # narrow selection are considered before replacing a saved plan.
    assignments = [(t['concept_id'], t['exercise_id']) for t in candidate(body.scope).tasks
                   if t['kind'] == 'exercise']
    reviews = sorted((t['action']['kind'], t['action']['id']) for t in due if t['concept_id'] in body.scope)
    snapshot = [today.isoformat(), body.exam_date.isoformat(), body.daily_minutes,
                body.expected_version, body.scope, assignments, reviews, options]
    key = sha256(json.dumps(snapshot, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    return {'today': today.isoformat(), 'version': body.expected_version, 'options': options,
            'preview_key': key}


def save_plan(db, owner, body):
    # Manual plans and pre-1.15.1 clients keep their existing contract.
    preview = body.preview
    request = body.model_copy(update={'scope': preview.scope}) if preview else body
    today, candidate, sessions, variants, attempts = planning_context(db, owner, request)
    if preview:
        current = _comparison(request, today, candidate, sessions, variants, attempts)
        choice = next(option for option in current['options'] if option['id'] == preview.strategy)
        if current['preview_key'] != preview.key or choice['scope'] != body.scope:
            raise HTTPException(409, '学习进度、日期或选题已变化，原日程未修改。请刷新进度并重新对比冲刺方案。')
    proposal = candidate(body.scope)
    decorated = completed_tasks(proposal, sessions, variants, attempts)
    for task in decorated:
        if task['done']:
            task['date'] = completion_day(task['completed_at'])
    credits = daily_credits(decorated, today.isoformat())
    extra = extra_minutes(proposal, credits, variants, today.isoformat())
    tasks = schedule(decorated, today, body.exam_date, body.daily_minutes, reserved_today=extra)
    # Store only instructions and dates. Completion is always derived again on read.
    tasks = [{k: v for k, v in task.items() if k not in {'done', 'evidence', 'action', 'completed_at'}} for task in tasks]
    values = dict(exam_date=proposal.exam_date, daily_minutes=proposal.daily_minutes, scope=proposal.scope,
                  tasks=tasks, acknowledgements=proposal.acknowledgements, updated_at=proposal.updated_at)
    if body.expected_version:
        changed = db.execute(update(StudyPlan).where(StudyPlan.owner_id == owner, StudyPlan.version == body.expected_version)
                             .values(**values, version=proposal.version).execution_options(synchronize_session=False))
        if changed.rowcount != 1:
            db.rollback()
            conflict()
    else:
        db.add(StudyPlan(owner_id=owner, created_at=proposal.created_at, **values))
    try: db.commit()
    except IntegrityError:
        db.rollback()
        conflict()
    db.expire_all()
    return dashboard(db, owner)


def set_adjustment(db, owner, body):
    """Freeze the visible order and dates, never freeze the evidence of completion."""
    row = db.get(StudyPlan, owner)
    if not row or row.version != body.expected_version:
        conflict()
    flags = dict(row.acknowledgements)
    if bool(flags.get('_paused')) == body.paused:
        return dashboard(db, owner)
    tasks = row.tasks
    if body.paused:
        visible = dashboard(db, owner)['plan']['tasks']
        original = {t['id']: t for t in row.tasks}
        tasks = [{**original[t['id']], 'date': t.get('date')} for t in visible]
        flags['_paused'] = True
    else:
        flags.pop('_paused', None)
    changed = db.execute(update(StudyPlan).where(
        StudyPlan.owner_id == owner, StudyPlan.version == body.expected_version
    ).values(tasks=tasks, acknowledgements=flags, version=body.expected_version+1, updated_at=now())
      .execution_options(synchronize_session=False))
    if changed.rowcount != 1:
        db.rollback()
        conflict()
    db.commit()
    db.expire_all()
    return dashboard(db, owner)


def acknowledge(db, owner, body):
    row = db.get(StudyPlan, owner)
    if row is None: raise HTTPException(404, '请先创建复习计划。')
    if row.version != body.expected_version: conflict()
    task = next((t for t in row.tasks if t['id'] == body.task_id), None)
    if not task or task['kind'] not in ('read', 'recall'): raise HTTPException(422, '只有阅读和主动回忆可以手动确认，练习由实际作答核验。')
    values = dict(row.acknowledgements)
    if body.done: values.setdefault(body.task_id, iso(now()))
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
    attempts = list(db.scalars(select(ExamAttempt).where(ExamAttempt.owner_id == owner)))
    public = plan_json(plan, *records_for(db, owner), attempts) if plan else None
    if public:
        public['acknowledgements'] = {key: value for key, value in plan.acknowledgements.items() if not key.startswith('_')}
    return {'plan': public, 'attempts': [attempt_json(a, db) for a in attempts]}
