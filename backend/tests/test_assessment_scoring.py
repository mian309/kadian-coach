"""New free-response marking must be conservative and completely model independent."""

import pytest
from coach.assessment_items import (
    choice,
    grade,
    grid,
    number,
    proof,
    public_question,
    value_of,
    work,
)


@pytest.mark.parametrize(
    'value', ['-1/2', '−0.5', '(-2)/4', r'-\frac{3}{6}', '-1÷2', '－１／２', '(-2)^(-1)', '(−2)⁻¹', '－２÷４']
)
def test_exact_equivalence(value):
    assert value_of(value) == value_of('-1/2')


@pytest.mark.parametrize(
    'text',
    [
        '',
        '[2]',
        '1/0',
        '1 +',
        'z',
        '9^100000',
        '2^^5',
        '3//2',
        '1,2',
        '1 2',
        '2₄',
        '1₂',
        '3⁹',
        '²',
        '3²⁴',
        '1④',
        'sin(0)',
        '2#1',
        '0.5' + '0' * 120,
    ],
)
def test_reject_unrecognized_values(text):
    with pytest.raises(ValueError):
        value_of(text)


def test_pasted_exponents_never_turn_into_decimal_digits():
    assert value_of('2⁴') == 16
    assert value_of('2⁻³') == value_of('1/8')
    assert value_of('（−３）²') == 9


def item():
    return work(
        'rank',
        '线性子空间',
        '求维数，再给出一组基。',
        'V',
        [number('维数', 2, 2), grid('基矩阵', [[1, 0], [0, 1], [1, 1]], 6, basis=True)],
        '先确定两个主元。',
        ['两个自由度。', '满足 z=x+y。'],
        '基向量应线性无关。',
    )


def test_spanning_the_same_space_earns_points_but_dependent_or_wrong_vectors_do_not():
    q = item()
    public = public_question(q)
    assert public['parts'][1]['kind'] == 'basis'
    assert public['parts'][1]['shape'] == [3, 2]
    assert 'solution' not in public and 'expected' not in str(public) and 'trap' not in public
    # Every matrix is entered in row-major order, regardless of symbol or variable names.
    assert grade(q, {'cells': [['1+1'], ['2', '1', '1', '-1', '3', '0']]})['earned'] == 8
    for other in (['1', '2', '0', '0', '1', '2'], ['1', '0', '0', '1', '1', '0']):
        result = grade(q, {'cells': [['2'], other]})
        assert result['earned'] == 2
        assert [x['state'] for x in result['parts']] == ['correct', 'wrong']


def test_do_not_treat_format_errors_as_wrong_or_partly_empty_matrices_as_complete():
    result = grade(item(), {'cells': [['1/0'], ['1', '', '0', '1', '1', '1']]})
    assert result['earned'] == 0
    assert [x['state'] for x in result['parts']] == ['format', 'incomplete']
    assert [x['state'] for x in grade(item(), {})['parts']] == ['blank', 'blank']
    assert grade(item(), {'cells': [['2.000000000001']]})['parts'][0]['state'] == 'wrong'


def test_proofs_have_no_automatic_score_and_no_model_output_can_change_that():
    q = proof('rank', '证明', '说明为什么', 'A', [(4, '构造'), (6, '证明')], '提示', ['步骤'], '注意')
    assert 'criteria' not in public_question(q)
    checked = grade(q, {'work': '证明成立。', 'score': 10})
    assert checked['earned'] == 0 and checked['manual'] == 10
    assert checked['parts'] == [] and checked['criteria'][0]['points'] == 4
    single = choice('rank', '选出结论', 'A', ['0', '1', '2', '3'], 'B', '理由', '注意')
    assert grade(single, {'cells': [['B']]})['earned'] == 3
    assert grade(single, {'cells': [['A']]})['earned'] == 0
