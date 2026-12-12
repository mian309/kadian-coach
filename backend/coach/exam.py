"""Explainable, bounded exam planning; self-reported reading never becomes mastery."""
from copy import deepcopy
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
from .practice_selection import choose_practice, task_exercise
from .remediation import build_remediation
from .adaptive_study import prioritize, summarize


def local_day(value=None):
    value = value or now()
    if value.tzinfo is None: value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone(timedelta(hours=8))).date()


def iso(value):
    return value.isoformat(timespec='seconds') + 'Z' if value else None


class PlanCommand(BaseModel):
    model_config = ConfigDict(extra='forbid')
    expected_version: int = Field(ge=0)
    exam_date: date
    daily_minutes: Literal[20, 30, 45, 60]
    scope: list[str] = Field(min_length=1, max_length=17)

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
            task['action'] = {'kind': 'check', 'id': task['id'], 'scope': task.get('scope', list(LEGACY_TOPICS))}
        else:
            exercise = task_exercise(task)
            # A hint/read event also changes updated_at; it must not turn an old
            # solved example into new evidence for this plan.
            matching = sorted((s for s in sessions if s.exercise_id == exercise and s.created_at >= plan.created_at),
                              key=lambda s:(s.created_at, s.id))
            # Once earned, credit survives an additional wrong attempt on the same exercise.
            session = next((s for s in matching if s.diagnosis['status'] == 'verified'),
                           matching[-1] if matching else None)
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


def completed_tasks(row, sessions, variants, attempts, source_tasks=None):
    tasks = decorate(row.tasks if source_tasks is None else source_tasks, row, sessions, variants)
    for task in tasks:
        if task['kind'] == 'check':
            required = set(task.get('scope', LEGACY_TOPICS))
            completed = sorted((a for a in attempts if a.report and a.created_at >= row.created_at
                                and required <= {c['id'] for c in a.report['concepts']}), key=lambda a: a.updated_at)
            task['done'] = bool(completed)
            task['completed_at'] = iso(completed[0].updated_at) if completed else None
            task['evidence'] = '已完成本项范围的检测；不等于考试成绩'
    return tasks


def completion_day(value):
    return local_day(datetime.fromisoformat(value.replace('Z', '+00:00'))).isoformat() if value else None


def retest_minutes(variants, scope):
    return sum(8 for v in variants if v.is_retest and v.completed and v.payload['concept_id'] in scope
               and any(s['correct'] and completion_day(s['at']) == local_day().isoformat() for s in v.submissions))


def plan_json(row, sessions, variants, attempts):
    if row is None: return None
    tasks = completed_tasks(row, sessions, variants, attempts)
    day = local_day()
    today = day.isoformat()
    adjustment = None
    repairs = []
    if row.exam_date >= today:
        ranked, repairs = prioritize(tasks, row.scope, attempts, sessions, variants)
        for task in ranked:
            if task['done'] and task['completed_at']:
                task['date'] = completion_day(task['completed_at'])
        spent_retest = retest_minutes(variants, row.scope)
        spent = spent_retest + sum(t['minutes'] for t in tasks if t['done'] and t.get('date') == today)
        due = sum(t['minutes'] for t in due_tasks(variants) if t['concept_id'] in row.scope)
        reserved = min(due, max(0, row.daily_minutes - spent) // 8 * 8)
        # A read-only projection keeps other tabs' version checks and task IDs valid.
        scheduled = schedule(ranked, day, date.fromisoformat(row.exam_date), row.daily_minutes,
                             reserved_today=spent_retest + reserved)
        adjustment = summarize(tasks, scheduled, today, reserved)
        tasks = scheduled
    return {'adjustment': adjustment, 'repairs': repairs, 'version': row.version, 'exam_date': row.exam_date, 'daily_minutes': row.daily_minutes,
            'scope': row.scope, 'tasks': tasks, 'created_at': iso(row.created_at), 'updated_at': iso(row.updated_at),
            'prerequisite_gaps': [{'id': key, 'needs': [p for p in TOPICS[key]['prerequisites'] if p not in row.scope]} for key in row.scope if any(p not in row.scope for p in TOPICS[key]['prerequisites'])],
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
    return {'today': local_day().isoformat(), 'cards': deepcopy(CARDS), 'plan': public_plan, 'spent_today': spent, 'chapters': CHAPTERS, 'topics': TOPICS,
            'draft': attempt_json(next(a for a in attempts if a.active_key), db) if any(a.active_key for a in attempts) else None,
            'latest': attempt_json(latest_report, db) if latest_report else None,
            'history': [{'id': a.id, 'form': a.form, 'correct': a.report['correct'], 'total': a.report['total'], 'updated_at': iso(a.updated_at)} for a in attempts if a.report][:6],
            'evidence': evidence, 'due': due_tasks(variants), 'remediation': build_remediation(attempts, sessions, variants)}


def save_plan(db, owner, body):
    row = db.get(StudyPlan, owner)
    if (row.version if row else 0) != body.expected_version: conflict()
    today = local_day()
    if body.exam_date < today or body.exam_date > today + timedelta(days=30):
        raise HTTPException(422, '考试日期需在今天至未来 30 天之间。')
    sessions, variants = records_for(db, owner)
    # Keep a stable baseline for date comparisons. The public view applies current evidence.
    scope = ordered_topics(body.scope)
    tasks = []
    for key in scope:
        card = CARDS[key]
        previous_practice = next((t for t in row.tasks if t.get('concept_id') == key and t['kind'] == 'exercise'), None) if row else None
        practice = {'exercise_id': task_exercise(previous_practice),
                    'selection_reason': previous_practice.get('selection_reason', '保留本轮已经安排的练习，历史进度继续有效。')} if previous_practice else choose_practice(key, sessions)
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
    if row:
        previous = {task['id']: task for task in row.tasks}
        for task in tasks:
            if task['id'] in previous: task['date'] = previous[task['id']].get('date')
        attempts = list(db.scalars(select(ExamAttempt).where(ExamAttempt.owner_id == owner)))
        decorated = completed_tasks(row, sessions, variants, attempts, tasks)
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
    attempts = list(db.scalars(select(ExamAttempt).where(ExamAttempt.owner_id == owner)))
    public = plan_json(plan, *records_for(db, owner), attempts) if plan else None
    if public:
        public['acknowledgements'] = plan.acknowledgements
    return {'plan': public, 'attempts': [attempt_json(a, db) for a in attempts]}
