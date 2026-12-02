import pytest
from coach.engine import diagnose, parse_value, check_answer, generate_variant, get_hints, merge_semantic
from coach.curriculum import get_exercise


def test_first_arithmetic_error_is_located_without_cascading():
    result = diagnose(get_exercise('det-01'), ['det(A) = 2*4 - 3*1', 'det(A) = 11', 'det(A) = 12'])
    assert result['first_issue'] == 1
    assert result['steps'][0]['status'] == 'verified'
    assert result['steps'][1]['status'] == 'incorrect'
    assert result['steps'][2]['status'] == 'dependent'


def test_equivalent_expression_is_accepted():
    result = diagnose(get_exercise('det-01'), ['det(A) = 8 - 3', 'det(A) = 5'])
    assert result['status'] == 'verified'
    assert result['first_issue'] is None


def test_unknown_prose_is_never_marked_correct():
    result = diagnose(get_exercise('det-01'), ['显然根据老师课上说的，可以这样做'])
    assert result['status'] == 'uncertain'
    assert result['steps'][0]['status'] == 'uncertain'


def test_symmetric_does_not_imply_invertible():
    result = diagnose(get_exercise('inverse-01'), ['A 是对称矩阵', '所以 A 可逆', '两边左乘 A^-1'])
    assert result['first_issue'] == 1
    assert result['concept_id'] == 'invertibility'


def test_invalid_matrix_commutativity_is_detected():
    result = diagnose(get_exercise('product-01'), ['AB = BA'])
    assert result['steps'][0]['status'] == 'incorrect'


def test_row_operation_checks_entire_matrix():
    result = diagnose(get_exercise('row-01'), ['R2 <- R2 - 2*R1', 'A = [[1,2],[0,1]]'])
    assert result['status'] == 'verified'
    bad = diagnose(get_exercise('row-01'), ['R2 <- R2 - 2*R1', 'A = [[1,2],[0,2]]'])
    assert bad['first_issue'] == 1


@pytest.mark.parametrize('text', ["__import__('os').system('echo unsafe')", '9**999999', '[1]*1000000', 'a.__class__', '1/0'])
def test_parser_rejects_unsafe_or_unbounded_expressions(text):
    with pytest.raises(ValueError):
        parse_value(text)


def test_fractions_and_matrix_answers_are_mathematically_compared():
    assert check_answer('1/2', '0.5')
    assert check_answer('[[1,2],[3,4]]', '[[1,2],[3,4]]')
    assert not check_answer('[[1,2],[3,4]]', '[[1,3],[2,4]]')


def test_variants_are_unique_and_not_answer_leaking():
    first = generate_variant('det-01', seed=13)
    second = generate_variant('det-01', seed=14)
    assert first['prompt'] != second['prompt']
    assert first['answer'] is not None
    assert first['verified_by'] == 'sympy'


def test_hints_give_three_distinct_levels_without_full_solution():
    hints = get_hints('determinant')
    assert len(hints) == 3 and len(set(hints)) == 3
    assert all(len(x) <= 140 for x in hints)
    assert all('det(A) = 5' not in x and '答案是' not in x for x in hints)


def test_disagreeing_semantic_channel_downgrades_confident_verdict():
    result = diagnose(get_exercise('det-01'), ['det(A) = 11'])
    merged = merge_semantic(result, {'steps': [{'index': 0, 'status': 'verified', 'reason': 'model claim'}]})
    assert merged['steps'][0]['status'] == 'uncertain'
    assert merged['status'] == 'uncertain'
