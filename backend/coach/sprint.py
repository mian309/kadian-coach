"""Compare exam strategies using the saved plan's daily scheduler as the fit test."""
from datetime import timedelta

from .course_catalog import TOPICS, ordered_topics


def priorities(scope, plan, attempts, due):
    """Distinguish real errors from partial work and unverified recognition."""
    reasons = {}
    weights = dict.fromkeys(scope, 0)

    def prefer(key, weight, reason):
        if key in weights and weight > weights[key]:
            weights[key], reasons[key] = weight, reason

    seen = set()
    for paper in sorted((a for a in attempts if a.report), key=lambda a: a.updated_at, reverse=True):
        for topic in paper.report['concepts']:
            key = topic['id']
            if key not in seen:
                seen.add(key)
                prefer(key, topic['priority'], topic['reason'])

    for task in due:
        prefer(task['concept_id'], 5, '已到三日复测时间，换题检查能否独立完成。')
    repair_priority = {
        'retest': (11, '三日复测还未通过，先回看错题。'),
        'variant': (10, '独立练习还未通过，需重新核对方法。'),
        'revision': (9, '原题还有推导需要订正。'),
        'continue': (1, '上次的推导尚未完成。'),
    }
    for item in plan['repairs']:
        if item['kind'] in repair_priority:
            prefer(item['concept_id'], *repair_priority[item['kind']])
    return weights, reasons


def focus_order(scope, weights, reasons):
    """Try the weak target and its prerequisites before general foundations."""
    ancestors = {}
    for key in ordered_topics(scope):
        chain = set()
        for parent in TOPICS[key]['prerequisites']:
            if parent in ancestors:
                chain.update(ancestors[parent], [parent])
        ancestors[key] = chain
    reach = {key: sum(key in chain for chain in ancestors.values()) for key in scope}
    priority = sorted(ancestors, key=lambda key: (-weights[key], -reach[key]))
    result, labels = [], dict(reasons)
    for key in priority:
        if key in result:
            continue
        result.append(key)
        if key not in labels:
            labels[key] = (f'所选范围内有 {reach[key]} 个后续专题用到这项基础。'
                           if reach[key] else '巩固所选范围内的应用题。')
        # Select the target first when time is short. The actual schedule
        # always puts selected prerequisites before it and exposes omissions.
        for parent in ordered_topics(ancestors[key]):
            if parent not in result:
                result.append(parent)
                labels.setdefault(parent, f'先补「{TOPICS[key]["title"]}」的基础。')
    return result, labels


def fit(order, project, *, one_per_chapter=False):
    chosen, chapters = [], set()
    for key in order:
        chapter = TOPICS[key]['chapter_id']
        if one_per_chapter and chapter in chapters:
            continue
        candidate = chosen + [key]
        if not project(candidate)['deferred']:
            chosen.append(key)
            chapters.add(chapter)
    # Even a single topic can exceed a one-day budget. Keep its unscheduled
    # tasks visible, rather than proposing an empty or overbooked plan.
    if not chosen:
        return order[:1]
    plan = project(chosen)
    if not plan['adjustment']['reserved'] and all(task['done'] for task in plan['tasks']):
        # Do not offer only completed subjects if today's short budget can
        # still accommodate the first steps of a new one.
        for key in order:
            if key not in chosen and any(not t['done'] for t in project([key])['tasks']):
                return [key]
    return chosen


def describe(strategy, reason, labels, requested, plan, today, deadline, due):
    first = today.isoformat()
    days = {}
    for offset in range((deadline - today).days + 1):
        key = (today + timedelta(days=offset)).isoformat()
        days[key] = {'date': key, 'minutes': 0, 'spent': 0, 'reserved': 0, 'tasks': []}
    days[first]['spent'] = plan['spent_today']
    reserved = plan['adjustment']['reserved']
    days[first]['reserved'] = days[first]['minutes'] = reserved
    selected = plan['scope']
    for task in due:
        if task['concept_id'] in selected and task['minutes'] <= reserved:
            days[first]['tasks'].append(task['title'])
            reserved -= task['minutes']
    covered = set()
    checks = 0
    for task in plan['tasks']:
        if not task['done'] and not task['date']:
            continue
        if task['kind'] == 'check':
            checks += 1
            covered.update(task['scope'])
        else:
            covered.add(task['concept_id'])
        if not task['done']:
            day = days[task['date']]
            day['minutes'] += task['minutes']
            day['tasks'].append(task['title'])
    return {
        'id': strategy, 'scope': selected, 'reason': reason,
        'topics': [{'id': key, 'reason': labels.get(key, '保留所选专题，按前置关系安排。')} for key in selected],
        'days': list(days.values()),
        'chapters': len({TOPICS[key]['chapter_id'] for key in covered}),
        'checks': checks, 'deferred': plan['deferred'],
        'minutes': sum(day['minutes'] for day in days.values()),
        'remaining_topics': [key for key in requested if key not in selected],
        'gaps': plan['prerequisite_gaps'],
    }


def compare_sprints(scope, today, deadline, attempts, due, project):
    """Read-only comparison. Reuse identical projections within this request only."""
    cache = {}

    def projected(keys):
        ordered = tuple(ordered_topics(keys))
        if ordered not in cache:
            cache[ordered] = project(scope if len(ordered) == len(scope) else list(ordered))
        return cache[ordered]

    full = projected(scope)
    weights, reasons = priorities(scope, full, attempts, due)
    pending = {t['concept_id'] for t in full['tasks'] if not t['done'] and t.get('concept_id')}
    breadth = sorted(ordered_topics(scope), key=lambda key: (-weights[key], key not in pending))
    balanced = fit(breadth, projected, one_per_chapter=True)
    focus, focus_reasons = focus_order(scope, weights, reasons)
    # Do not let the fit test replace an urgent topic with an unrelated one
    # just because the latter has no retest consuming part of today's time.
    first = focus[0]
    if weights[first] and projected([first])['deferred']:
        focused = [first]
    else:
        focused = fit(focus, projected)
    balanced_reasons = {key: reasons.get(key, '选作本章的代表专题，留时间做章节检测。') for key in balanced}
    options = [
        ('balanced', '每章最多选一个专题，优先照顾错题，尽量为每章留出检测时间。', balanced_reasons, balanced),
        ('focus', '优先补错题、到期复测和前置知识，再练习后续章节常用的基础。'
         if reasons else '暂缺薄弱项记录，优先练习后续专题常用的基础。', focus_reasons, focused),
        ('full', '保留全部所选专题，按作答情况调整顺序，考前放不下的任务单独列出。', reasons, scope),
    ]
    return [describe(key, reason, labels, scope, projected(keys), today, deadline, due)
            for key, reason, labels, keys in options]
