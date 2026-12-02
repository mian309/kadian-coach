import pytest
import sympy as sp
from coach.curriculum import EXERCISES
from coach.engine import diagnose
from coach.engine import generate_variant, parse_value

@pytest.mark.parametrize('exercise', [e for e in EXERCISES if e['kind'] != 'course'], ids=lambda e:e['id'])
def test_every_exercise_accepts_an_independently_computed_result(exercise):
    kind=exercise['kind']
    if kind=='assumption':
        steps=['不能推出A可逆']
    else:
        a=sp.Matrix(exercise['matrices']['A'])
        if kind=='det': steps=[f'det(A)={a.det()}']
        elif kind=='rank': steps=[f'rank(A)={a.rank()}']
        elif kind=='product': steps=[f'AB={(a*sp.Matrix(exercise["matrices"]["B"])).tolist()}']
        else:
            k=exercise['factor']
            a[1,:]=a[1,:]+k*a[0,:]
            steps=[f'R2 <- R2 - {abs(k)}*R1',f'A={a.tolist()}']
    assert diagnose(exercise,steps)['status']=='verified'

@pytest.mark.parametrize('exercise', EXERCISES, ids=lambda e:e['id'])
def test_teaching_examples_contain_a_detectable_mistake(exercise):
    assert diagnose(exercise,exercise['sample_steps'])['first_issue'] is not None

def test_exercise_ids_are_stable_and_unique():
    ids=[e['id'] for e in EXERCISES]
    assert len(ids)==len(set(ids))==72
    assert sum(e['kind'] != 'course' for e in EXERCISES) == 24
    assert {'det-01','det-02','product-01','row-01','inverse-01','rank-01'} <= set(ids)

@pytest.mark.parametrize('exercise', [e for e in EXERCISES if e['kind'] in ('product','row')], ids=lambda e:e['id'])
def test_independent_variants_preserve_the_exercise_dimensions(exercise):
    a=exercise['matrices']['A']
    expected=(len(a),len(exercise['matrices']['B'][0]) if exercise['kind']=='product' else len(a[0]))
    for seed in range(5):
        assert parse_value(generate_variant(exercise['id'],seed)['answer']).shape==expected
