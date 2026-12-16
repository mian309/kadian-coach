"""Read-only learning evidence for one learner. Never export an answer or a raw submission."""
from collections import defaultdict

from .course_catalog import TOPICS
from .curriculum import EXERCISES
from .engine import normalize
from .practice_selection import (can_answer_variant, can_revise_session, choose_practice,
                                 last_submission_at, utc_time)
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


def _history(row):
    """Replay snapshots in revision order. Looking up hints also touches updated_at."""
    passed = iter(event['at'] for event in row.events if event['kind'] == 'verified')
    at = utc_time(row.created_at)
    snapshots = [*row.revisions, {'diagnosis': row.diagnosis, 'at': row.updated_at}]
    for index, snapshot in enumerate(snapshots):
        diagnosis = snapshot['diagnosis']
        verified = diagnosis['status'] == 'verified'
        event = next(passed, None) if verified else None
        if index == len(row.revisions):
            at = max(at, last_submission_at(row))
        elif index:
            # A revision stores the prior version, with the submission time of its
            # replacement. Older snapshots only have the prior last-update time.
            revised_at = row.revisions[index - 1].get('revised_at')
            at = max(at, utc_time(revised_at or event or snapshot['at']))
        yield stamp(at), diagnosis


def _category(exercise, item, diagnosis):
    feedback = diagnosis.get('coach', {}).get('feedback')
    if feedback == 'recognition':
        return '自报识别有误'
    if feedback == 'arithmetic':
        return '自报计算错误'
    if feedback == 'method':
        return '其他解法待核对'
    # Keep established course categories stable. The reason holds the more specific condition.
    if item.get('issue_label') and exercise['kind'] != 'course':
        return item['issue_label']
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


def _notation(step):
    return ''.join(normalize(step['text']).split())


def _equation_target(step):
    # A deleted line, an unrelated true equation or a tautology does not
    # demonstrate that the calculation originally attempted was corrected.
    left, sep, right = _notation(step).partition('=')
    if sep and left and right and left not in right:
        return left
    return None


def _written(rows, archive, stats):
    events, pending = [], defaultdict(dict)
    for row in rows:
        previous = None
        for index, (at, diagnosis) in enumerate(_history(row)):
            status = diagnosis['status']
            step = diagnosis['first_issue']
            issue = diagnosis['steps'][step] if status == 'needs_revision' and step is not None else None
            # Editing later lines without changing the first failed line is still one mistake.
            identity = (step, _notation(issue), issue['reason']) if issue else None
            repeated = identity is not None and identity == previous
            previous = identity
            events.append((at, row.created_at, row.id, index, row, diagnosis, issue, repeated))
    latest = {}
    for at, _, _, _, row, diagnosis, issue, repeated in sorted(events):
        exercise = _EXERCISES[row.exercise_id]
        topic = exercise['concept_id']
        stats[topic]['times'].append(at)
        latest[row.exercise_id] = (at, row)
        unanswered = pending[row.exercise_id]
        prefix = diagnosis['first_issue']
        if prefix is None:
            prefix = len(diagnosis['steps'])
        for key, (session_id, index, target) in list(unanswered.items()):
            # A complete solution settles earlier attempts on the same exercise.
            # For partial revisions require the very same session, line and target
            # plus a fully verified prefix, never a check after an uncertain line.
            repaired = (session_id == row.id and target and index < prefix
                        and diagnosis['steps'][index]['status'] == 'verified'
                        and _equation_target(diagnosis['steps'][index]) == target)
            if diagnosis['status'] == 'verified' or repaired:
                _correct(archive[key], at)
                archive[key]['action'] = {'kind': 'session', 'id': row.id}
                del unanswered[key]
        if issue and issue['status'] == 'incorrect':
            step = diagnosis['first_issue'] + 1
            category = _category(exercise, issue, diagnosis)
            key = f'session:{row.exercise_id}:{step}:{category}'
            if repeated and key in unanswered:
                continue
            unanswered[key] = (row.id, step - 1, _equation_target(issue))
            action = {'kind': 'session', 'id': row.id}
            current = row.diagnosis
            if not can_revise_session(row):
                action = {'kind': 'exercise', 'id': row.exercise_id}
            elif (current['status'] == 'needs_revision' and current['first_issue'] == step - 1
                  and _category(exercise, current['steps'][step - 1], current) == category):
                action['focusIssue'] = True
            _record(archive, key, topic, 'session', category, exercise['title'], issue['reason'], at, action, step)
            archive[key]['feedback'] = diagnosis.get('coach', {}).get('feedback')
            if category == '自报识别有误':
                archive[key]['reason'] = '请先对照原稿，再核验修改后的这一行。'
                archive[key]['advice'] = '先对照原稿修正识别结果。这里记录的是你的反馈，不代表概念没学会。'
    for at, row in latest.values():
        concept = _EXERCISES[row.exercise_id]['concept_id']
        stats[concept][row.diagnosis['status']].append((at, row.id))
        if not can_revise_session(row):
            stats[concept]['locked'].append(row.id)


def _variants(rows, archive, stats):
    generated = {row.session_id: row for row in rows if not row.is_retest}
    retests = {row.session_id: row for row in rows if row.is_retest}
    exhausted, passed = [], defaultdict(list)
    instant = now()
    for row in rows:
        topic = row.payload['concept_id']
        target = stats[topic]
        source = 'retest' if row.is_retest else 'variant'
        group = (row.owner_id, row.payload['exercise_id'], source)
        key = f'{source}:{row.id}'
        action = {'kind': 'variant', 'id': row.id}
        if not row.completed and not can_answer_variant(row):
            action = {'kind': 'exercise', 'id': row.payload['exercise_id']}
        if row.completed and row.first_correct and not row.submissions:
            # Some early records only have the first-answer flag. Count it,
            # but do not fabricate a submission time that could hide a later miss.
            target['undated_' + ('retest' if row.is_retest else 'independent')].append(row.id)
        for index, submission in enumerate(row.submissions):
            # Older variants stored whole seconds, even when a wrong step,
            # its correction and the independent answer all occurred in one second.
            at = stamp(max(utc_time(submission['at']), utc_time(row.created_at)))
            target['times'].append(at)
            if submission['correct']:
                _correct(archive.get(key), at)
                if row.completed:
                    passed[group].append((stamp(utc_time(row.created_at)), at))
                if index == 0 and row.first_correct:
                    target['retest' if row.is_retest else 'independent'].append(at)
            else:
                category = '复测未通过' if row.is_retest else '独立作答未通过'
                exercise = _EXERCISES[row.payload['exercise_id']]
                reason = ('这道题已达到尝试上限，请重练原题后再做新变式。' if action['kind'] == 'exercise'
                          else '提交的结果与题目要求不符。只有最终答案，暂时无法定位具体步骤。')
                _record(archive, key, topic, source, category, exercise['title'], reason, at, action)
        if action['kind'] == 'exercise' and key in archive:
            exhausted.append((group, key, row.id))
        if not row.is_retest and row.completed and row.due_at and row.due_at <= instant:
            followup = retests.get(row.session_id)
            if not followup or can_answer_variant(followup):
                next_action = {'kind': 'variant', 'id': followup.id} if followup else {'kind': 'retest', 'id': row.id}
                target['due'].append((row.due_at, row.id, next_action))

    # A locked exercise cannot be answered again. Only a fresh question created
    # after its last miss can repair it. Keep the earliest actual pass regardless
    # of query order and leave the original first-answer evidence untouched.
    for group, key, original in exhausted:
        item = archive[key]
        recovered = min((at for created, at in passed[group] if created > item['at']), default=None)
        if recovered:
            _correct(item, recovered)
            item['recovered_by_retry'] = True
            item['reason'] = '原题已达到尝试上限，后续已换题补练并答对。原有错误次数保留。'
            item['action'] = {'kind': 'variant', 'id': original}
    return generated


def _exams(rows, archive, stats, exercises):
    for row in sorted((r for r in rows if r.report), key=lambda r: (r.updated_at, r.created_at, r.id)):
        at = stamp(utc_time(row.updated_at))
        for question in row.report['items']:
            concept = question['concept_id']
            key = 'exam:' + fingerprint(question)
            stats[concept]['times'].append(at)
            stats[concept]['quiz'].append(at)
            if question['choice'] == question['correct']:
                stats[concept]['correct'].append(at)
                if question['confidence'] != 'sure':
                    stats[concept]['fragile'].append(at)
                _correct(archive.get(key), at)
                continue
            sure = question['confidence'] == 'sure'
            _record(archive, key, concept, 'exam', '有把握却答错' if sure else '把握不足且答错',
                    question['prompt'], '当时选择了「有把握」。请重新核对适用条件。' if sure else
                    '当时对选项没有把握。先独立写下依据，再逐项排除。', at, exercises[concept])


def _topic(stat, items, generated, exercise):
    pending = [item for item in items if not item['corrected_at']]
    # Keep a route back to the scan, but don't treat a reported OCR problem as
    # evidence against an earlier independent answer or a successful retest.
    mistakes = [item for item in items if item.get('feedback') != 'recognition']
    unresolved = [item for item in mistakes if not item['corrected_at']]
    last_miss = max((item['at'] for item in mistakes), default='')
    last_retest = max(stat['retest'], default='')
    last_independent = max(stat['independent'], default='')
    partial = stat['uncertain'] + stat['in_progress']
    if last_retest > last_miss or (not last_miss and stat['undated_retest']):
        status, reason = 'retained', '最近一次明确失误之后，三日复测首答正确。' if last_miss else '三日复测首答正确。'
    elif last_independent > last_miss or (not last_miss and stat['undated_independent']):
        status = 'independent'
        reason = '独立练习首答正确。' + ('已到三日复测时间。' if stat['due'] else '三日后再换题检验。')
    elif unresolved:
        status, reason = 'needs_repair', '还有未订正的记录。' + unresolved[0]['reason']
    elif pending and not stat['verified']:
        status, reason = 'in_progress', '有识别结果待核对，请对照原稿后再提交。'
    elif stat['verified']:
        status, reason = 'verified', '结果已核对，可能用过提示。请回看过程依据，再独立完成新题。'
    elif stat['times']:
        status = 'in_progress'
        if partial:
            reason = '已有未完成的推导，可以继续练习。'
        elif stat['fragile'] and stat['fragile'][-1] == stat['quiz'][-1]:
            reason = '最近一次摸底有题答对但把握不足。试着独立写出推导，再核对依据。'
        else:
            reason = '已参加章节检测。再写一次完整推导，检验解题过程。'
    else:
        status, reason = 'unpracticed', '还没有作答记录。先试一道分步练习。'
    if unresolved and status in ('independent', 'retained'):
        reason += '另有旧题待订正。'

    action = exercise
    if pending and not (stat['due'] and status in ('independent', 'retained')):
        action = (unresolved or pending)[0]['action']
        if not unresolved and status in ('verified', 'independent', 'retained'):
            reason += '另有原稿待核对。'
    elif stat['due']:
        action = min(stat['due'])[2]
    else:
        # Prefer the most recent actionable work. In particular, an old photo
        # awaiting verification must not hide a freshly unlocked independent test.
        for record in sorted(stat['verified'] + partial, reverse=True):
            _, session_id = record
            if record in partial:
                if session_id in stat['locked']:
                    continue
                action = {'kind': 'session', 'id': session_id, 'focusIssue': True}
                prefix = '本专题已有核对正确的结果。' if status == 'verified' else ''
                if status in ('independent', 'retained'):
                    prefix = reason
                reason = prefix + ('有步骤暂时不能核验，请对照原稿或拆开重写。' if record in stat['uncertain']
                                   else '另有推导还未完成，请继续写出题目要求的结果。')
                break
            variant = generated.get(session_id)
            if not variant:
                action = {'kind': 'generate', 'id': session_id}
                break
            if can_answer_variant(variant):
                action = {'kind': 'variant', 'id': variant.id}
                break
    return {
        'status': status, 'reason': reason, 'action': action, 'last_at': max(stat['times'], default=None),
        'steps': len(stat['verified']),
        'independent': len(stat['independent']) + len(stat['undated_independent']),
        'retest': len(stat['retest']) + len(stat['undated_retest']),
        'uncertain': len(stat['uncertain']), 'exam_total': len(stat['quiz']), 'exam_correct': len(stat['correct']),
        'mistakes': len(items), 'open': len(pending),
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
