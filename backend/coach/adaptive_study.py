"""Derive today's order from learning evidence, without changing a saved assignment."""
from collections import defaultdict
from .course_catalog import TOPICS, ordered_topics
from .curriculum import get_exercise
from .practice_selection import can_answer_variant, can_revise_session, last_submission_at, utc_time


def variant_activity(variant):
    return (utc_time(variant.submissions[-1]['at']) if variant.submissions else variant.created_at,
            variant.created_at, variant.id)


def prioritize(tasks, scope, attempts, sessions, variants):
    pending = {t['concept_id'] for t in tasks if not t['done'] and t.get('concept_id')}
    tests = {}
    for row in sorted((a for a in attempts if a.report), key=lambda a:a.updated_at, reverse=True):
        for c in row.report['concepts']:
            tests.setdefault(c['id'], c)

    # Reading a hint updates updated_at but is not a new attempt.
    latest = {}
    for s in sorted(sessions, key=lambda s:(last_submission_at(s), s.created_at, s.id), reverse=True):
        if s.input_mode != 'sample':
            latest.setdefault(s.exercise_id, s)
    repairs = []
    unfinished = defaultdict(set)
    for s in latest.values():
        status = s.diagnosis['status']
        if status == 'verified':
            continue
        exercise = get_exercise(s.exercise_id)
        key = exercise['concept_id']
        if key not in scope:
            continue
        unfinished[key].add(status)
        issue = s.diagnosis.get('first_issue')
        kind = {'needs_revision': 'revision', 'uncertain': 'uncertain', 'in_progress': 'continue'}[status]
        repairs.append({'concept_id': key, 'exercise_id': s.exercise_id, 'title': exercise['title'],
                        'step': issue + 1 if issue is not None else None, 'kind': kind,
                        'action': ({'kind': 'session', 'id': s.id} if can_revise_session(s)
                                   else {'kind': 'exercise', 'id': s.exercise_id})})

    # Each generated variant is a different problem. A newer success on the
    # same source exercise must not hide an earlier, still answerable variant.
    seen = set()
    mistakes, corrected = set(), set()
    for v in sorted(variants, key=variant_activity, reverse=True):
        key = v.payload['concept_id']
        if not v.attempts or key not in scope:
            continue
        exercise_id, retest = v.payload['exercise_id'], v.is_retest
        latest_attempt = (exercise_id, retest) not in seen
        seen.add((exercise_id, retest))
        if not v.completed:
            if not can_answer_variant(v) and not latest_attempt:
                continue
            mistakes.add((key, retest))
            repairs.append({'concept_id': key, 'exercise_id': exercise_id, 'title': get_exercise(exercise_id)['title'],
                            'step': None, 'kind': 'retest' if retest else 'variant',
                            'action': ({'kind': 'variant', 'id': v.id} if can_answer_variant(v)
                                       else {'kind': 'exercise', 'id': exercise_id})})
        elif latest_attempt and v.first_correct is False:
            corrected.add((key, retest))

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
            if 'needs_revision' in work:
                score += 8
                reason = '还有推导需要修正。先找出第一处错误，再代回原题验算。'
            elif 'in_progress' in work:
                score += 2
                reason = '有一道推导还没写完，继续补全并核验。'
            elif not score:
                reason = '有一步暂时无法核验。请对照原稿，或把等式拆开再试。'
        for retest, label in ((False, '独立练习'), (True, '三日复测')):
            if (key, retest) in mistakes:
                score += 10
                reason = f'{label}尚未改对。回看上次的卡点，再独立试一次。'
            elif (key, retest) in corrected and score < 3:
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
    # Optional links use the same evidence as the order, without replacing assigned tasks.
    priority = {'retest': 0, 'variant': 1, 'revision': 2, 'continue': 3, 'uncertain': 4}
    repairs.sort(key=lambda r: (r['kind'] == 'uncertain', positions[r['concept_id']], priority[r['kind']]))
    unique = {}
    for item in repairs:
        # Exhausted attempts can point to the same new exercise.
        unique.setdefault((item['action']['kind'], item['action']['id']), item)
    return ranked, list(unique.values())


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
