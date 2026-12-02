import pytest
import sympy as sp
from coach.curriculum import KNOWLEDGE
from coach.knowledge_guides import GUIDES
from coach.engine import parse_value, equal


@pytest.mark.parametrize('key', list(KNOWLEDGE))
def test_every_concept_has_conditions_and_valid_related_links(key):
    guide = GUIDES[key]
    assert len(guide['rules']) == 3
    assert all(rule['condition'] and rule['explanation'] for rule in guide['rules'])
    assert len(guide['method']) == 3 and len(guide['notation']) == 3
    assert all(link['id'] in KNOWLEDGE and link['id'] != key for link in guide['connections'])


@pytest.mark.parametrize('key', list(KNOWLEDGE))
def test_counterexample_equations_are_correct(key):
    example = GUIDES[key]['counterexample']
    context = {name: sp.Matrix(rows) for name, rows in example['matrices'].items()}
    for equation in example['checks']:
        values = [parse_value(part, context) for part in equation.split('=')]
        assert all(equal(a, b) for a, b in zip(values, values[1:]))


def matrices(key):
    return {name: sp.Matrix(rows) for name, rows in GUIDES[key]['counterexample']['matrices'].items()}


def test_negative_determinant_does_not_imply_singular():
    a = matrices('determinant')['A']
    assert a.det() < 0 and a.inv() == a


def test_nonzero_matrices_can_have_zero_product():
    a, b = (matrices('matrix-product')[name] for name in ['A', 'B'])
    assert not a.is_zero_matrix and not b.is_zero_matrix
    assert (a*b).is_zero_matrix


def test_equal_rank_does_not_imply_equal_matrices():
    a, b = (matrices('row-operation')[name] for name in ['A', 'B'])
    assert a != b and a.rank() == b.rank()
    a.row_op(1, lambda value, column: value - 3*a[0, column])
    assert a == b


def test_sum_of_invertible_matrices_can_be_singular():
    a, b = (matrices('invertibility')[name] for name in ['A', 'B'])
    assert a.det() != 0 and b.det() != 0 and (a+b).det() == 0


def test_pairwise_independence_does_not_imply_joint_independence():
    a = matrices('rank')['A']
    for i, j in [(0, 1), (0, 2), (1, 2)]:
        assert sp.Matrix.vstack(a.row(i), a.row(j)).rank() == 2
    assert a.row(2) == a.row(0) + a.row(1)
    assert a.rank() == 2
