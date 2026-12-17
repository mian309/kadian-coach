import pytest

from coach.course_exercises import check_course_answer
from coach.curriculum import get_exercise
from coach.engine import diagnose, normalize
from coach.process_coach import _expansion
from coach.step_analysis import verified_condition


@pytest.mark.parametrize(
    'name,target,valid,invalid',
    [
        ('eigenvectors-01', 'v', '[[-3],[-3]]', '[[0],[0]]'),
        ('eigenvalues-01', 'L', '[[3],[1]]', '[[3],[3]]'),
        ('homogeneous-systems-03', 'B', '[[-2,-1],[1,1],[-1,0],[1,0]]', '[[-1,-2],[1,2],[0,0],[0,0]]'),
        ('diagonalization-01', 'P', '[[-2,3],[-2,0]]', '[[1,1],[1,1]]'),
        ('linear-systems-01', 'x', '[[1],[2]]', '[[2],[1]]'),
        ('orthogonality-04', 'x', '[[5/6],[3/2]]', '[[1],[1]]'),
    ],
)
def test_equalities_allow_both_orders_but_check_every_condition(name, target, valid, invalid):
    ex = get_exercise(name)
    for line in [target + '=' + valid, valid + '=' + target]:
        result = diagnose(ex, [line])
        assert result['status'] == 'verified', result
        assert verified_condition(ex, result)['等价性核对']
        assert check_course_answer(ex['_check'], line)
        assert result['steps'][0]['text'] == line
    for line in [invalid + '=' + target, valid + '=wrong', target + '=' + valid + '=' + invalid]:
        result = diagnose(ex, [line])
        assert result['status'] != 'verified'
        assert not verified_condition(ex, result)
        assert not check_course_answer(ex['_check'], line)


@pytest.mark.parametrize('expression', ['-3*1+4*2', '2*4+(-3)*1', '-(3-8)', '-(1*3)+8', '8+(-3)'])
def test_signed_diagonals(expression):
    assert _expansion(expression, [[2, 3], [1, 4]]) == 'sub'


def test_coincidental_result_does_not_establish_an_expansion():
    assert _expansion('5*1-0*1', [[2, 3], [1, 4]]) is None
    assert _expansion('2*4+0*1', [[2, 0], [1, 4]]) == 'coincidence'
    assert _expansion('2*4+3*1', [[2, -3], [1, 4]]) == 'sub'
    assert _expansion('foo(1)+2*4', [[2, 3], [1, 4]]) is None


@pytest.mark.parametrize('power', ['ᵀ', '^{T}', r'^{\mathrm{T}}', r'^\top'])
def test_transpose_spellings(power):
    assert normalize('A' + power) == 'A.T'
    assert normalize(r'\left\lvert A\right\rvert') == 'det(A)'


def test_diagonalization_certificate_preserves_column_order():
    exercise = get_exercise('diagonalization-01')
    result = diagnose(exercise, ['P=[[-2,3],[-2,0]]'])
    assert 'P⁻¹AP=[[3,0],[0,1]]' in verified_condition(exercise, result)['等价性核对']
