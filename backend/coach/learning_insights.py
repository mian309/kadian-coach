"""Read-only learning evidence for one learner. Never export an answer or a raw submission."""
from collections import defaultdict
from datetime import datetime, timezone

from .course_catalog import TOPICS
from .curriculum import EXERCISES
from .practice_selection import choose_practice
from .remediation import fingerprint, stamp
from .storage import now


# A check the learner can do, not a guess about why their answer was wrong.
ADVICE = {
    'determinant': '先分开算两个对角乘积，负数加括号，再做主对角乘积减副对角乘积。',
    'determinant-properties': '记录每次交换行和提出公因子的影响，展开时逐项检查代数余子式的符号。',
    'matrix-product': '先写两个矩阵的行列数，再单独取左边一行、右边一列配对求和。',
    'row-operation': '圈出被替换的行，逐列做同一个运算，核对其他行有没有误改。',
    'invertibility': '先判断是否为方阵，再用满秩或行列式非零判断可逆。试着验算乘积是否为单位阵。',
    'rank': '化成阶梯形再数主元。原矩阵的非零行数未必等于秩。',
    'linear-systems': '对照系数矩阵和增广矩阵的秩，再把求出的解逐行代回原方程。',
    'homogeneous-systems': '用未知数个数减去秩，核对自由变量个数。把每个基础解代回原方程。',
    'linear-combination': '把向量按原顺序排成列，用系数乘回去，逐个坐标核对。',
    'linear-independence': '把向量排成列，看对应的齐次方程组是否只有零解。',
    'basis-dimension': '分别检查向量属于目标空间、线性无关且能张成整个空间。',
    'orthogonality': '分别检查投影向量是否在目标空间内，以及残差是否与该空间正交。',
    'eigenvalues': '先写特征多项式，列出全部根并标明代数重数，再用迹核对根的和。',
    'eigenvectors': '检查向量非零，分别计算 Av 和 λv，逐项比较。',
    'diagonalization': '检查特征向量是否线性无关，再按列核对 AP 和 PD 是否相等。',
    'quadratic-form': '先写对称矩阵，把交叉项系数分到两个对称位置，再展开核对。',
    'positive-definite': '先确认矩阵实对称。判断正定时逐阶检查顺序主子式，不能只看行列式。',
}
_EXERCISES = {e['id']: e for e in EXERCISES}


def _utc(value):
    if isinstance(value, str):
        value = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if value.tzinfo:
        value = value.astimezone(timezone.utc).replace(tzinfo=None)
    return value


def _history(row):
    """Replay snapshots in revision order. Looking up hints also touches updated_at."""
    passed = iter(event['at'] for event in row.events if event['kind'] == 'verified')
    at = _utc(row.created_at)
    snapshots = [*row.revisions, {'diagnosis': row.diagnosis, 'at': row.updated_at}]
    for index, snapshot in enumerate(snapshots):
        diagnosis = snapshot['diagnosis']
        verified = diagnosis['status'] == 'verified'
        event = next(passed, None) if verified else None
        if index:
            # A revision stores the prior version, with the submission time of its
            # replacement. Older snapshots only have the prior last-update time.
            revised_at = row.revisions[index - 1].get('revised_at')
            at = max(at, _utc(revised_at or event or snapshot['at']))
        yield stamp(at), diagnosis


def _category(exercise, item):
    if item['channel'] == 'rule':
        return '行变换不符' if exercise['kind'] == 'row' else '前提未满足'
    check = exercise.get('_check')
    if check and item['text'].replace('＝', '=').split('=', 1)[0].strip() == check['target']:
        return {
            'basis': '基与张成条件', 'eigenvector': '特征向量条件', 'nonzero-null': '非零解条件',
            'diagonalizer': '对角化条件', 'solution': '方程代回不符',
            'least-squares': '正规方程不符', 'spectrum': '特征值或重数',
        }.get(check['mode'], '目标结果不符')
    return '等式不成立'


def _record(archive, key, concept, source, category, title, reason, at, action, step=None):
    previous = archive.get(key)
    archive[key] = {
        'id': key, 'concept_id': concept, 'source': source, 'category': category,
        'title': title, 'step': step, 'reason': reason, 'advice': ADVICE[concept],
        'at': at, 'corrected_at': None, 'count': previous['count'] + 1 if previous else 1,
        'action': action,
    }


def _correct(item, at):
    if item and item['corrected_at'] is None:
        item['corrected_at'] = at
        item['action'].pop('focusIssue', None)


def _written(rows, archive, stats):
    events, keys = [], defaultdict(set)
    for row in rows:
        previous = None
        for index, (at, diagnosis) in enumerate(_history(row)):
            status = diagnosis['status']
            step = diagnosis['first_issue']
            issue = diagnosis['steps'][step] if status == 'needs_revision' and step is not None else None
            # Editing later lines without changing the first failed line is still one mistake.
            identity = (step, issue['text'].strip(), issue['reason']) if issue else None
            if identity and identity == previous:
                continue
            previous = identity
            events.append((at, row.created_at, row.id, index, row, diagnosis, issue))
    latest = {}
    for at, _, _, _, row, diagnosis, issue in sorted(events):
        exercise = _EXERCISES[row.exercise_id]
        topic = exercise['concept_id']
        stats[topic]['times'].append(at)
        latest[row.exercise_id] = (at, row)
        if diagnosis['status'] == 'verified':
            for key in keys.pop(row.exercise_id, ()):
                _correct(archive[key], at)
        elif issue and issue['status'] == 'incorrect':
            step = diagnosis['first_issue'] + 1
            category = _category(exercise, issue)
            key = f'session:{row.exercise_id}:{step}:{category}'
            keys[row.exercise_id].add(key)
            action = {'kind': 'session', 'id': row.id, 'focusIssue': True}
            _record(archive, key, topic, 'session', category, exercise['title'], issue['reason'], at, action, step)
    for at, row in latest.values():
        concept = _EXERCISES[row.exercise_id]['concept_id']
        stats[concept][row.diagnosis['status']].append((at, row.id))


def _variants(rows, archive, stats):
    generated = {row.session_id: row for row in rows if not row.is_retest}
    retests = {row.session_id: row for row in rows if row.is_retest}
    instant = now()
    for row in rows:
        topic = row.payload['concept_id']
        target = stats[topic]
        source = 'retest' if row.is_retest else 'variant'
        key = f'{source}:{row.id}'
        action = {'kind': 'variant', 'id': row.id}
        if not row.completed and row.attempts >= 30:
            action = {'kind': 'exercise', 'id': row.payload['exercise_id']}
        for index, submission in enumerate(row.submissions):
            at = stamp(_utc(submission['at']))
            target['times'].append(at)
            if submission['correct']:
                _correct(archive.get(key), at)
                if index == 0 and row.first_correct:
                    target['retest' if row.is_retest else 'independent'].append(at)
            else:
                category = '复测未通过' if row.is_retest else '独立作答未通过'
                exercise = _EXERCISES[row.payload['exercise_id']]
                _record(archive, key, topic, source, category, exercise['title'],
                        '提交的结果与题目要求不符。只有最终答案，暂时无法定位具体步骤。', at, action)
        if not row.is_retest and row.completed and row.due_at and row.due_at <= instant:
            followup = retests.get(row.session_id)
            if not followup or not followup.completed:
                if followup and followup.attempts >= 30:
                    continue
                next_action = {'kind': 'variant', 'id': followup.id} if followup else {'kind': 'retest', 'id': row.id}
                target['due'].append((row.due_at, row.id, next_action))
    return generated


def _exams(rows, archive, stats, exercises):
    for row in sorted((r for r in rows if r.report), key=lambda r: (r.updated_at, r.created_at, r.id)):
        at = stamp(_utc(row.updated_at))
        for question in row.report['items']:
            concept = question['concept_id']
            key = 'exam:' + fingerprint(question)
            stats[concept]['times'].append(at)
            stats[concept]['quiz'].append(at)
            if question['choice'] == question['correct']:
                stats[concept]['correct'].append(at)
                _correct(archive.get(key), at)
                continue
            sure = question['confidence'] == 'sure'
            _record(archive, key, concept, 'exam', '有把握却答错' if sure else '把握不足且答错',
                    question['prompt'], '当时选择了「有把握」。请重新核对适用条件。' if sure else
                    '当时对选项没有把握。先独立写下依据，再逐项排除。', at, exercises[concept])


def _topic(stat, items, generated, exercise):
    unresolved = [item for item in items if not item['corrected_at']]
    last_miss = max((item['at'] for item in items), default='')
    last_retest = max(stat['retest'], default='')
    last_independent = max(stat['independent'], default='')
    partial = sorted(stat['uncertain'] + stat['in_progress'], reverse=True)
    if last_retest > last_miss:
        status, reason = 'retained', '最近一次明确失误之后，三日复测首答正确。' if last_miss else '三日复测首答正确。'
    elif last_independent > last_miss:
        status = 'independent'
        reason = '独立练习首答正确。' + ('已到三日复测时间。' if stat['due'] else '三日后再换题检验。')
    elif unresolved:
        status, reason = 'needs_repair', '还有未订正的记录。' + unresolved[0]['reason']
    elif stat['verified']:
        status, reason = 'verified', '推导已核验，可能用过提示。下一步尝试独立完成新题。'
    elif stat['times']:
        status = 'in_progress'
        reason = ('有步骤暂时不能核验，请对照原稿或拆开重写。' if stat['uncertain'] else
                  '已有部分推导，请继续写出题目要求的结果。' if partial else
                  '已参加章节检测。再写一次完整推导，检验解题过程。')
    else:
        status, reason = 'unpracticed', '还没有作答记录。先试一道分步练习。'
    if unresolved and status in ('independent', 'retained'):
        reason += '另有旧题待订正。'

    action = exercise
    if unresolved:
        action = unresolved[0]['action']
    elif stat['due']:
        action = min(stat['due'])[2]
    elif partial:
        action = {'kind': 'session', 'id': partial[0][1], 'focusIssue': True}
    else:
        for _, session_id in sorted(stat['verified'], reverse=True):
            variant = generated.get(session_id)
            if not variant:
                action = {'kind': 'generate', 'id': session_id}
                break
            if not variant.completed:
                action = {'kind': 'variant', 'id': variant.id}
                break
    return {
        'status': status, 'reason': reason, 'action': action, 'last_at': max(stat['times'], default=None),
        'steps': len(stat['verified']), 'independent': len(stat['independent']), 'retest': len(stat['retest']),
        'uncertain': len(stat['uncertain']), 'exam_total': len(stat['quiz']), 'exam_correct': len(stat['correct']),
        'mistakes': len(items), 'open': len(unresolved),
    }


def build_insights(sessions, variants, attempts):
    """Inputs are pre-scoped by the dashboard. Ignore samples and detached variants."""
    real = [s for s in sessions if s.input_mode != 'sample' and s.exercise_id in _EXERCISES]
    owners = {s.id: s.owner_id for s in real}
    related = [v for v in variants if v.session_id in owners and v.owner_id == owners[v.session_id]]
    stats = {concept: defaultdict(list) for concept in TOPICS}
    archive = {}
    exercises = {concept: {'kind': 'exercise', 'id': choose_practice(concept, real)['exercise_id']}
                 for concept in TOPICS}
    _written(real, archive, stats)
    generated = _variants(related, archive, stats)
    _exams(attempts, archive, stats, exercises)
    mistakes = sorted(archive.values(), key=lambda item: (item['at'], item['id']), reverse=True)
    mistakes.sort(key=lambda item: item['corrected_at'] is not None)
    by_topic = defaultdict(list)
    for item in mistakes:
        by_topic[item['concept_id']].append(item)
    topics = {key: _topic(stat, by_topic[key], generated, exercises[key]) for key, stat in stats.items()}
    return {'topics': topics, 'mistakes': mistakes, 'total': len(mistakes),
            'open': sum(item['corrected_at'] is None for item in mistakes)}
