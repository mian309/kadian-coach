"""Choose a relevant exercise once; replanning never silently switches it."""
from collections import Counter
from .curriculum import EXERCISES
from .exam_content import CARDS as LEGACY_CARDS


def task_exercise(task):
    concept = task['concept_id']
    return task.get('exercise_id') or (LEGACY_CARDS[concept]['exercise_id'] if concept in LEGACY_CARDS else concept + '-01')


def choose_practice(concept_id, sessions):
    pool = [e for e in EXERCISES if e['concept_id'] == concept_id]
    if not pool: raise ValueError('Unknown practice topic')
    ids = {e['id'] for e in pool}
    real = [s for s in sessions if s.input_mode != 'sample' and s.exercise_id in ids]
    latest = {}
    # An old session receiving a hint must not replace a newer attempt.
    for row in sorted(real, key=lambda s: (s.created_at, s.id), reverse=True):
        latest.setdefault(row.exercise_id, row)
    unresolved = sorted((s for s in latest.values() if s.diagnosis['status'] != 'verified'),
                        key=lambda s: (s.updated_at, s.created_at, s.id), reverse=True)
    if unresolved:
        selected = unresolved[0].exercise_id
        reason = '最近这道题尚未核验通过，本轮重新尝试并集中处理已有卡点。'
    else:
        counts = Counter(s.exercise_id for s in real)
        untried = [e for e in pool if e['id'] not in counts]
        order = {e['id']: i for i,e in enumerate(pool)}
        level = {'基础':0,'概念':1,'进阶':2}
        selected = min(untried or pool, key=lambda e: (counts[e['id']],level.get(e['difficulty'],1),order[e['id']]))['id']
        reason = '这道题尚未练过，在未练题中优先按难度安排。' if untried else '本专题各题都已有记录，选择尝试较少的一道继续巩固。'
    return {'exercise_id':selected,'selection_reason':reason}
