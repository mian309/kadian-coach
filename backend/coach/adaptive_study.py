"""Derive today's order from learning evidence, without changing a saved assignment."""
from .course_catalog import TOPICS, ordered_topics
from .curriculum import get_exercise


def prioritize(tasks, scope, attempts, sessions, variants):
    pending = {t['concept_id'] for t in tasks if not t['done'] and t.get('concept_id')}
    tests = {}
    for row in sorted((a for a in attempts if a.report), key=lambda a:a.updated_at, reverse=True):
        for c in row.report['concepts']:
            tests.setdefault(c['id'], c)

    # Reading a hint updates updated_at but is not a new attempt.
    latest = {}
    for s in sorted(sessions, key=lambda s:(s.created_at, s.id), reverse=True):
        if s.input_mode != 'sample':
            latest.setdefault(s.exercise_id, s)
    unfinished = {}
    for s in latest.values():
        if s.diagnosis['status'] != 'verified':
            key = get_exercise(s.exercise_id)['concept_id']
            unfinished.setdefault(key, []).append(s)
    practice = {}
    for v in variants:  # Most recent assignment first, ignoring untouched variants.
        if v.attempts:
            practice.setdefault((v.payload['concept_id'], v.is_retest), v)

    scores, reasons = {}, {}
    started = {t.get('concept_id') for t in tasks if t['done'] and t['kind'] in ('exercise','independent')}
    for key in scope:
        report = tests.get(key, {})
        score = report.get('priority', 0)
        reason = report.get('reason', '按章节顺序学习，先梳理条件，再试着独立推导。')
        if not score and key in started:
            score, reason = 1, '本轮已通过部分练习，接着完成剩余步骤。'
        if key in unfinished:
            work = unfinished[key]
            if any(s.diagnosis.get('first_issue') is not None for s in work):
                score += 8
                reason = '还有推导需要修正。先找出第一处错误，再代回原题验算。'
            else:
                score += 2
                reason = '有一道推导还没写完，继续补全并核验。'
        for retest, label in ((False, '独立练习'), (True, '三日复测')):
            result = practice.get((key, retest))
            if result and not result.completed:
                score += 10
                reason = f'{label}尚未改对。回看上次的卡点，再独立试一次。'
            elif result and result.first_correct is False and score < 3:
                score, reason = 3, f'{label}在修改后通过。合上资料，再回忆一次关键条件。'
        scores[key] = score if key in pending else 0
        reasons[key] = reason

    # A weak topic can pull forward its selected prerequisites, never expand the syllabus.
    for key in reversed(ordered_topics(scope)):
        for parent in TOPICS[key]['prerequisites']:
            if parent in scores and scores[key] > scores[parent]:
                scores[parent] = scores[key]
                reasons[parent] = f'先补这一节，再练习「{TOPICS[key]["title"]}」需要的基础。'
    order = ordered_topics(scope, scores)
    positions = {key:i for i,key in enumerate(order)}
    ranked = sorted(tasks, key=lambda t:positions.get(t.get('concept_id'), len(order)))
    for task in ranked:
        if task.get('concept_id') and not task['done']:
            task['reason'] = reasons[task['concept_id']]
    return ranked


def summarize(original, scheduled, today, reserved):
    """Show changes relative to the persisted plan, never to a previous page load."""
    base = [t for t in original if not t['done']]
    positions = {t['id']: (i, t.get('date')) for i,t in enumerate(base)}
    pending = [t for t in scheduled if not t['done']]
    advanced = 0
    moved = 0
    for index, task in enumerate(pending):
        i, before = positions[task['id']]
        after = task['date']
        if before != after:
            moved += 1
        if index < i or (after and (not before or after < before)):
            advanced += 1
            task['advanced'] = True
        if before != after:
            task['original_date'] = before
    return {
        'advanced': advanced, 'rescheduled': moved, 'reserved': reserved,
        'carried': sum(bool(t.get('date')) and t['date'] < today for t in base),
        'next_id': pending[0]['id'] if pending and pending[0]['date'] else None,
    }
