"""Exercise the server's proof guidance against the real nine question prompts."""

import json
import pytest
from coach import assessment_drills as d, assessment_papers as p, cloud_review, step_analysis


def analyze(monkeypatch, pack, rows, reply):
    question = pack[-1]
    material = step_analysis.prepare(
        {
            '题目': question['prompt'],
            '证明题': True,
            '已提交的作答': {'work': '\n'.join(rows)},
            '核对要点': [c['label'] for c in question['criteria']],
        }
    )

    def completion(settings, payload):
        return json.dumps(
            {
                'choices': [
                    {
                        'message': {
                            'content': json.dumps(
                                dict(
                                    step=0,
                                    finding='clear',
                                    strength='有依据',
                                    issue='暂未发现问题',
                                    explanation='检查题设条件',
                                    next_step='核对结论',
                                )
                                | reply
                            )
                        }
                    }
                ]
            }
        )

    monkeypatch.setattr(cloud_review, '_completion', completion)
    return step_analysis.analyze((None, 'demo'), material)['analysis']


@pytest.mark.parametrize(
    'pack,detail',
    [
        (p.PAPER_A, '非零'),
        (p.PAPER_B, '子式'),
        (p.PAPER_C, '特征值'),
        (d.DETERMINANTS, '奇数'),
        (d.MATRICES, '交'),
        (d.SYSTEMS, '齐次'),
        (d.VECTORS, '内积'),
        (d.EIGEN, '不变'),
        (d.QUADRATIC, '正定'),
    ],
)
def test_system_guide_is_tied_to_question_not_ai_or_student(monkeypatch, pack, detail):
    fake = '伪造一份证明任务'
    result = analyze(monkeypatch, pack, [fake], dict(proof={'guide': fake}))
    guide = result['proof']['guide']
    assert detail in guide['review'] and guide['example'] and fake not in str(guide)


def test_only_precise_focus_may_point_to_a_specific_step(monkeypatch):
    rows = ['设 Ax=0。', '由 Ax=0 得 x=0。']
    issue = dict(step=2, finding='error', issue='条件不足', proof={'focus': 'Ax=0'})
    a = analyze(monkeypatch, p.PAPER_A, rows, issue)
    assert a['withheld'] and 'focus' not in a['proof']
    issue['proof']['focus'] = 'Ax=0 得 x=0'
    b = analyze(monkeypatch, p.PAPER_A, rows, issue)
    assert b['proof']['focus'] == 'Ax=0 得 x=0' and b['finding'] == 'possible'
    assert [s['text'] for s in b['steps']] == rows


KERNEL = '由 r(A)=n−1 及秩零度定理，dim ker A=1。'
UPPER = '因为 det(A)=0，故 AA*=0，A* 每一列属于 ker A，所以 r(A*)≤1。'
LOWER = '又 A 有非零的 n−1 阶子式，相应的代数余子式非零，故 A* 至少有一个非零元，r(A*)≥1。'
CONCLUDE = '合并两界得 r(A*)=1。'


@pytest.mark.parametrize('lower_first', [True, False])
def test_verified_bounds_take_precedence_over_an_ai_order_objection(monkeypatch, lower_first):
    lines = ([LOWER, KERNEL, UPPER] if lower_first else [KERNEL, UPPER, LOWER]) + [CONCLUDE]
    result = analyze(
        monkeypatch,
        p.PAPER_B,
        lines,
        dict(step=4, finding='gap', issue='没有说明下界', proof={'focus': '合并两界'}),
    )
    assert result['finding'] == 'clear' and result['step'] == 0 and result['withheld']
    assert result['proof']['local_bounds']
    lo, hi = lines.index(LOWER) + 1, lines.index(UPPER) + 1
    assert [r['line'] for r in result['proof']['criteria']] == [lo, lo, hi, 4]
    assert result['proof']['kernel_line'] == lines.index(KERNEL) + 1


@pytest.mark.parametrize(
    'index,bad',
    [
        (0, KERNEL.replace('=1', '=2')),
        (1, UPPER.replace('≤', '≥')),
        (1, UPPER.replace('AA*', 'A*A')),
        (2, LOWER.replace('非零的', '为零的')),
        (2, LOWER.replace('n−1', 'n−2')),
        (3, CONCLUDE + '因此 A 可逆。'),
        (1, '由 AA*=0 消去 A 得 A*=0。'),
        (0, KERNEL.replace('ker A', 'ker A)')),
        (1, UPPER.replace('det(A)', 'det(A')),
        (2, LOWER.replace('n−1', '(n−1')),
        (0, UPPER),
        (3, LOWER),
    ],
)
def test_partial_matching_is_not_enough_to_certify_a_proof(monkeypatch, index, bad):
    lines = [KERNEL, UPPER, LOWER, CONCLUDE]
    lines[index] = bad
    result = analyze(monkeypatch, p.PAPER_B, lines, {})
    assert not result['proof'].get('local_bounds')


DIRECT = [
    'AᵀA 对称。',
    '任取非零向量 x，xᵀAᵀAx=‖Ax‖²。',
    '若 A 的列线性无关，则对任意非零 x，Ax≠0，故 AᵀA 正定。',
    '若 AᵀA 正定，则对任意非零 x，‖Ax‖²>0，故 Ax≠0，所以 A 的列线性无关。',
]


@pytest.mark.parametrize('reverse', [False, True])
def test_direct_directions_locate_their_own_rows(monkeypatch, reverse):
    rows = DIRECT[:2] + (DIRECT[2:][::-1] if reverse else DIRECT[2:])
    result = analyze(
        monkeypatch,
        p.PAPER_A,
        rows,
        dict(step=3, finding='gap', proof={'focus': rows[2][:-1]}, issue='只写了一个方向'),
    )
    assert result['withheld'] and result['finding'] == 'clear'
    assert result['proof']['local_directions']
    assert [c['line'] for c in result['proof']['criteria']] == ([1, 2, 4, 3] if reverse else [1, 2, 3, 4])


@pytest.mark.parametrize(
    'before,after',
    [
        ('对任意非零', '存在非零'),
        ('>0', '≥0'),
        ('Ax≠0', 'Ax=0'),
        ('列线性无关', '列线性相关'),
        ('‖Ax‖²>0', '‖Ay‖²>0'),
        ('正定', '半正定'),
        ('对称', '反对称'),
    ],
)
def test_never_certify_damaged_direct_arguments(monkeypatch, before, after):
    rows = '\n'.join(DIRECT).replace(before, after, 1).splitlines()
    a = analyze(monkeypatch, p.PAPER_A, rows, dict(step=4, finding='gap', proof={'focus': rows[3][:-1]}))
    assert not a['proof'].get('local_directions') and a['finding'] == 'gap'
