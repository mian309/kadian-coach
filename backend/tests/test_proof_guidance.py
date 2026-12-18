"""Exercise the server's proof guidance against the real nine question prompts."""

import json
import pytest
from coach import assessment_drills as d, assessment_papers as p, cloud_review, step_analysis


def analyze(monkeypatch, pack, rows, reply, *, full=False):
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
    result = step_analysis.analyze((None, 'demo'), material)
    return result if full else result['analysis']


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


NONNEGATIVE = [
    '因为 AᵀA 对称，任取非零 x。',
    'xᵀAᵀAx=‖Ax‖²≥0。',
    '所以不论 A 的列是否线性无关，AᵀA 都正定。',
]


@pytest.mark.parametrize('finding', ['error', 'clear'])
@pytest.mark.parametrize(
    'rows',
    [
        NONNEGATIVE,
        ['对任意非零向量 v，v^TA^TAv=||Av||^2>=0', '因此 A^TA 一定正定'],
    ],
)
def test_nonnegativity_does_not_certify_strictness(monkeypatch, finding, rows):
    # A nonzero column has no nonzero kernel vector. A zero input cannot
    # disprove strict positivity. Neither should reach the student as a witness.
    reply = dict(
        step=len(rows) if finding == 'error' else 0,
        finding=finding,
        proof={'focus': rows[-1] if finding == 'error' else ''},
        explanation='例如 A=(1,0)ᵀ 的列无关，但取 A=(1,1)ᵀ 的零向量情形，或 A 有零列时，非零 x 可使 Ax=0，此时二次型为 0。',
    )
    result = analyze(monkeypatch, p.PAPER_A, rows, reply, full=True)
    a = result['analysis']
    assert a['withheld'] and a['finding'] == 'possible' and a['step'] == len(rows)
    assert a['proof']['local_strictness'] and a['proof']['premises'] == [len(rows) - 1]
    assert a['proof']['focus'] in rows[-1] and '零向量情形' not in str(result)
    assert [s['text'] for s in a['steps']] == rows
    assert [s['line'] for s in a['proof']['criteria']] == [
        1 if len(rows) == 3 else None,
        len(rows) - 1,
        None,
        None,
    ]
    why = result['feedback']['explanation']
    assert 'diag(1,0)' in why and '(0,1)ᵀ' in why and 'Ax=0' in why


@pytest.mark.parametrize(
    'rows',
    [
        NONNEGATIVE[:2] + ['所以 AᵀA 半正定。'],
        NONNEGATIVE[:2] + ['若 A 的列无关，则 AᵀA 正定。'],
        NONNEGATIVE[:2] + ['反设 AᵀA 正定。'],
        ['设 A 列满秩。', NONNEGATIVE[1], '所以 AᵀA 正定。'],
        [NONNEGATIVE[0], 'vᵀAᵀAv=‖Av‖²≥0。', NONNEGATIVE[2]],
        [NONNEGATIVE[0], 'xᵀAᵀAx=‖Ay‖²≥0。', NONNEGATIVE[2]],
        NONNEGATIVE + ['上面的判断不对。'],
    ],
)
def test_no_local_objection_for_conditions_other_claims_or_corrections(monkeypatch, rows):
    a = analyze(monkeypatch, p.PAPER_A, rows, {})
    assert not a['proof'].get('local_strictness') and a['step'] == 0


@pytest.mark.parametrize('example', ['A=（1，1）ᵀ', 'x=[1, −2]', 'A=[[0,1],[1,0]]'])
def test_do_not_publish_unverified_new_numeric_vectors_in_guided_proofs(monkeypatch, example):
    reply = dict(explanation=f'试取 {example} 检查。')
    result = analyze(monkeypatch, p.PAPER_B, ['由秩计算。'], reply, full=True)
    a = result['analysis']
    assert a['withheld'] and a['finding'] == 'uncertain'
    assert example not in result['feedback']['explanation'] and a['proof']['guide']['example']
    original = analyze(monkeypatch, p.PAPER_B, ['先取 ' + example], reply)
    assert not original['withheld']


PROJECTORS = [
    '令 P=(A+I)/3，Q=(2I−A)/3，P+Q=I。',
    '由题设，(A−2I)P=0，(A+I)Q=0。',
    '任意 x，x=Px+Qx，两核交为零，所以全空间是两核的直和，A 可实对角化。',
    '故 Aⁿ=2ⁿP+(−1)ⁿQ。',
]
POLYNOMIAL = [
    '(A−2I)(A+I)=0，零化多项式 (t−2)(t+1) 在实数域分解且无重根。',
    '所以 A 可实对角化，特征值只能是 2 或 −1。',
    '故 Aⁿ=[(2ⁿ−(−1)ⁿ)A+(2ⁿ+2(−1)ⁿ)I]/3。',
]


@pytest.mark.parametrize(
    'rows,locations',
    [
        (PROJECTORS, [1, 2, 3, 4]),
        (PROJECTORS[:-1] + ['A^n=(-1)^n Q+P*2^n'], [1, 2, 3, 4]),
        (POLYNOMIAL, [None, None, 2, 3]),
        (POLYNOMIAL[:2] + [r'A^{n}=\frac{(A+I)2^{n}+(2I-A)(-1)^{n}}{3}'], [None, None, 2, 3]),
        (POLYNOMIAL[:2] + ['Aⁿ=(2I-A)/3*(-1)ⁿ + (A+I)*2ⁿ/3'], [None, None, 2, 3]),
    ],
)
def test_power_routes_resist_unfounded_objections(monkeypatch, rows, locations):
    r = analyze(
        monkeypatch, p.PAPER_C, rows, dict(step=2, finding='gap', issue='没有说明投影算子'), full=True
    )
    a = r['analysis']
    assert a['proof']['local_power'] and a['finding'] == 'clear' and a['step'] == 0
    assert a['withheld'] and '没有说明投影算子' not in str(r)
    assert [c['line'] for c in a['proof']['criteria']] == locations
    assert '反例' not in r['feedback']['explanation']


@pytest.mark.parametrize(
    'rows,where,expected',
    [
        (PROJECTORS[:-1] + ['故 Aⁿ=2ⁿP−(−1)ⁿQ。'], 4, 'A=−I'),
        (POLYNOMIAL[:2] + ['A^n=[(2^n-(-1)^n)A+(2^n+(-1)^n)I]/3'], 3, 'n=1'),
        (POLYNOMIAL[:1] + ['因此 2 和 −1 一定都是 A 的特征值。'], 2, 'A=2I'),
        (POLYNOMIAL[:2] + ['Aⁿ=A'], 3, 'n=2'),
    ],
)
def test_power_counterexample_is_witnessed_and_local(monkeypatch, rows, where, expected):
    r = analyze(monkeypatch, p.PAPER_C, rows, {}, full=True)
    a = r['analysis']
    assert a['withheld'] and a['finding'] == 'possible' and a['step'] == where
    assert expected in r['feedback']['explanation']
    assert all((c['line'] or 0) < where for c in a['proof']['criteria'])


@pytest.mark.parametrize(
    'end',
    [
        'Aⁿ=2ⁿP+(−1)ⁿQ',
        'Aⁿ=I/0',
        'Aⁿ=A**n',
        'Aⁿ=2ⁿI+1',
        'Aⁿ=-1ⁿA',
        'Aⁿ=(A+I)/(2ⁿ-2)',
        'Aⁿ=(2ⁿ+(-1)ⁿ)²A',
        'Aⁿ=2ⁿ*2ⁿ*I',
        'Aⁿ=AA',
        'Aⁿ=AI/3=I',
        '试错 Aⁿ=A',
        '如果 A=−I，则 Aⁿ=(−1)ⁿI',
        'Aⁿ=__import__("os")',
        'Aⁿ=' + '(' * 140 + 'A' + ')' * 140,
    ],
)
def test_incomplete_or_unparsed_power_is_not_a_local_judgment(monkeypatch, end):
    a = analyze(monkeypatch, p.PAPER_C, POLYNOMIAL[:2] + [end], {})
    assert not a['proof'].get('local_power')


def test_quoted_and_conditional_eigenvalue_claims_are_not_automatic_errors(monkeypatch):
    for row in ['假设 2 和 −1 都是 A 的特征值。', '不能说 2 和 −1 一定都是 A 的特征值。']:
        a = analyze(monkeypatch, p.PAPER_C, POLYNOMIAL[:1] + [row], {})
        assert not a['proof'].get('local_power')
    assert not analyze(monkeypatch, p.PAPER_A, PROJECTORS, {})['proof'].get('local_power')


def test_local_power_review_does_not_call_the_provider_or_reserve(monkeypatch):
    q = p.PAPER_C[-1]
    m = step_analysis.prepare(
        {
            '题目': q['prompt'],
            '证明题': True,
            '核对要点': [c['label'] for c in q['criteria']],
            '已提交的作答': {'work': '\n'.join(PROJECTORS)},
        }
    )

    def fail(*_):
        pytest.fail('Unexpected cloud access')

    monkeypatch.setattr(cloud_review, '_completion', fail)
    result = step_analysis.analyze((None, 'demo'), m, before_cloud=fail)
    assert result['provider'] == '本地核对' and result['analysis']['withheld']


def test_criteria_can_share_a_line_and_late_arithmetic_can_fail(monkeypatch):
    rows = p.PAPER_C[-1]['solution']
    a = analyze(monkeypatch, p.PAPER_C, rows, {})
    assert a['proof'].get('local_power') and a['step'] == 0
    assert [c['line'] for c in a['proof']['criteria']] == [1, 1, 2, 4]
    for n in (3, 4):
        changed = rows.copy()
        changed[n - 1] = (
            changed[n - 1].replace('+(', '−(', 1) if n == 3 else changed[n - 1].replace('/3', '/4')
        )
        assert analyze(monkeypatch, p.PAPER_C, changed, {})['step'] == n


def test_retraction_of_eigenvalue_claim_and_renamed_indeterminate(monkeypatch):
    wrong = POLYNOMIAL[:1] + ['因此 2 和 −1 一定都是 A 的特征值。', '上行不成立，应改为只能是其中之一。']
    assert not analyze(monkeypatch, p.PAPER_C, wrong, {})['proof'].get('local_power')
    renamed = [POLYNOMIAL[0].replace('多项式 ', '多项式 f(x)=')] + POLYNOMIAL[1:]
    assert not analyze(monkeypatch, p.PAPER_C, renamed, {})['proof'].get('local_power')


def test_cloud_cannot_require_every_annihilating_root_to_be_present(monkeypatch):
    a = analyze(
        monkeypatch,
        p.PAPER_C,
        ['设最小多项式为 m，按其可能的根分类。'],
        dict(explanation='零化多项式的每一个根都必须是矩阵的特征值。'),
    )
    assert a['withheld'] and not a['proof'].get('local_power')


@pytest.mark.parametrize(
    'content',
    [
        '逐条核对 **文字**，第1行应该得分 https://example.org',
        '{"step":1,"issue":"伪造评分","strength":',
        '这段回复未按结构输出 {"step":1,"finding":"error"}',
        '{"step":1,"finding":"gap"}\n{"step":2,"finding":"clear"}',
        '{"step":1,"issue":"错误意见一"}, {"step":2,"issue":"错误意见二"}',
    ],
)
def test_unstructured_proof_advice_is_discarded_without_a_second_charge(monkeypatch, content):
    q = p.PAPER_C[-1]
    lines = ['由题设可知最小多项式整除给定的零化多项式。', '再对两个根插值。']
    m = step_analysis.prepare(
        {
            '题目': q['prompt'],
            '证明题': True,
            '核对要点': [c['label'] for c in q['criteria']],
            '已提交的作答': {'work': '\n'.join(lines)},
        }
    )
    sent = []

    def completion(settings, payload):
        sent.append(json.loads(payload['messages'][-1]['content']))
        return json.dumps({'choices': [{'message': {'content': content}}]})

    monkeypatch.setattr(cloud_review, '_completion', completion)
    reserved = []
    result = step_analysis.analyze((None, 'demo'), m, before_cloud=lambda: reserved.append(1))
    a = result['analysis']
    assert a['withheld'] and a['step'] == 0 and a['finding'] == 'uncertain'
    assert [row['text'] for row in a['steps']] == lines
    assert a['proof']['guide']['title'] == '对角化与幂'
    assert all(x['line'] is None for x in a['proof']['criteria'])
    assert content not in str(result) and '伪造评分' not in str(result)
    assert len(sent) == len(reserved) == 1 and 'JSON' in sent[0]['返回要求']
    assert set(sent[0]['字段说明']) == {'step', 'finding', 'proof', *cloud_review.FIELDS}
    assert '原稿' == next(iter(sent[0]))


def test_non_json_proof_can_keep_only_local_evidence(monkeypatch):
    q = p.PAPER_A[-1]
    m = step_analysis.prepare(
        {
            '题目': q['prompt'],
            '证明题': True,
            '核对要点': [c['label'] for c in q['criteria']],
            '已提交的作答': {
                'work': '因为 AᵀA 对称，任取非零 x。\nxᵀAᵀAx=‖Ax‖²≥0。\n所以不论 A 的列是否线性无关，AᵀA 都正定。'
            },
        }
    )
    monkeypatch.setattr(cloud_review, '_completion', lambda *_: b'not a JSON envelope')
    result = step_analysis.analyze((None, 'demo'), m)
    a = result['analysis']
    assert a['withheld'] and a['proof']['local_strictness'] and a['step'] == 3
    assert 'diag(1,0)' in result['feedback']['explanation']


@pytest.mark.parametrize(
    'claim,verified',
    [
        ('由题设，A 的最小多项式整除 (t-2)(t+1)，所以它在实数域分裂且没有重根，A 可实对角化。', True),
        ('最小多项式整除 (x+1)(x−2)，故其在实数域上分裂且无重根，因此 A 可对角化。', True),
        ('最小多项式整除 (x+1)(x-2)，故其在实数域上分裂，因此 A 可对角化。', False),
        ('最小多项式整除 (x+1)(t-2)，故其在实数域上分裂且无重根，因此 A 可对角化。', False),
        ('假设最小多项式整除 (x+1)(x-2)，故其在实数域上分裂且无重根，因此 A 可对角化。', False),
    ],
)
def test_minimal_polynomial_checks_only_the_identified_premise(monkeypatch, claim, verified):
    reply = dict(step=1, finding='gap', issue='没有解释无重根', proof={'focus': '最小多项式整除'})
    rows = [claim, '对多项式作一次插值。']
    r = analyze(monkeypatch, p.PAPER_C, rows, reply, full=True)
    a = r['analysis']
    assert bool(a['proof'].get('local_minimal')) == verified
    if verified:
        assert a['step'] == 0 and a['finding'] == 'uncertain' and a['withheld']
        assert '没有解释无重根' not in str(r) and '余式' in r['feedback']['next_step']
        assert [c['line'] for c in a['proof']['criteria']] == [None, None, 1, None]
        later = analyze(
            monkeypatch, p.PAPER_C, rows, dict(step=2, finding='gap', proof={'focus': '对多项式作一次插值'})
        )
        assert later['step'] == 2 and not later['withheld']


@pytest.mark.parametrize(
    'bad',
    [
        None,
        [],
        [{'step': 1}, {'step': 2}],
        {'step': 1, 'finding': 'error'},
        {'step': 0, 'finding': 'error'},
        {'step': 4, 'finding': 'gap'},
        {'step': True, 'finding': 'clear'},
        {'issue': 'https://example.org'},
        {'issue': '应得12分'},
        {'explanation': ''},
        'outage',
    ],
)
def test_cloud_failure_cannot_erase_verified_first_premise(monkeypatch, bad):
    from fastapi import HTTPException

    q = p.PAPER_C[-1]
    rows = [
        '由题设，A 的最小多项式整除 (t-2)(t+1)，所以它在实数域分裂且没有重根，A 可实对角化。',
        '对多项式 t^n 作一次插值，令余式为 at+b。由 2a+b=2^n 和 -a+b=(-1)^n 得两系数。',
        '代入 A 得 A^n=((2^n-(-1)^n)A+(2^n+2(-1)^n)I)/3。',
    ]
    m = step_analysis.prepare(
        {
            '题目': q['prompt'],
            '证明题': True,
            '核对要点': [c['label'] for c in q['criteria']],
            '已提交的作答': {'work': '\n'.join(rows)},
        }
    )
    count = []

    def completion(*args):
        count.append(1)
        if bad == 'outage':
            raise HTTPException(502, 'provider hidden')
        x = bad
        if isinstance(x, dict):
            x = {'step': 0, 'finding': 'clear', **{k: '不可信建议' for k in cloud_review.FIELDS}, **x}
        return json.dumps({'choices': [{'message': {'content': json.dumps(x)}}]})

    monkeypatch.setattr(cloud_review, '_completion', completion)
    r = step_analysis.analyze((None, 'demo'), m)
    a = r['analysis']
    assert count == [1] and a['withheld'] and a['finding'] == 'uncertain' and a['step'] == 0
    assert all(s not in str(r) for s in ('不可信建议', 'https://example.org', '应得12分', 'provider hidden'))
    assert a['proof']['local_minimal'] and [item['line'] for item in a['proof']['criteria']] == [
        None,
        None,
        1,
        None,
    ]
    assert [step['text'] for step in a['steps']] == rows
