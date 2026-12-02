import pytest
import sympy as sp
from fastapi.testclient import TestClient
from coach.app import create_app
from coach.extensions import EXTENSIONS, public_extension
from coach.curriculum import KNOWLEDGE, get_exercise
from coach.engine import parse_value, equal


@pytest.mark.parametrize('concept', list(EXTENSIONS))
def test_extension_has_learning_path_and_valid_links(concept):
    content=EXTENSIONS[concept]
    assert len(content['principles'])==2 and len(content['cases'])==2
    assert len(content['questions'])==6
    assert {q['level'] for q in content['questions']}=={'基础','应用','迁移'}
    assert len({q['id'] for q in content['questions']})==6
    for q in [*content['questions'],content['repair']]:
        assert 0<=q['answer']<len(q['options']) and q['explanation']
        assert 0<=q['reference']<len(content['principles'])
    for example in content['cases']:
        assert len(example['steps'])==4 and example['takeaway']
    for problem in content['practice']: assert get_exercise(problem)
    assert all(s['url'].startswith('https://textbooks.math.gatech.edu/ila/') for s in content['sources'])


@pytest.mark.parametrize('concept', list(EXTENSIONS))
def test_authored_examples_have_valid_exact_equations(concept):
    for example in [*EXTENSIONS[concept]['cases'],EXTENSIONS[concept]['repair']]:
        context={name:sp.Matrix(rows) for name,rows in example['verification']['matrices'].items()}
        checks=example['verification']['checks']
        assert checks
        for equation in checks:
            values=[parse_value(part,context) for part in equation.split('=')]
            assert all(equal(a,b) for a,b in zip(values,values[1:])),(concept,example.get('title'),equation)


def test_parameter_and_consistency_branches():
    t=sp.symbols('t',real=True)
    a=sp.Matrix([[1,1],[1,t]])
    assert a.det()==t-1
    for value in [-2,0,1,2,3]:
        matrix=a.subs(t,value)
        for rhs,expected in [(sp.Matrix([2,2]),'infinite'),(sp.Matrix([2,3]),'none')]:
            aug=matrix.row_join(rhs)
            classification='none' if matrix.rank()<aug.rank() else 'unique' if matrix.rank()==2 else 'infinite'
            assert classification==(expected if value==1 else 'unique')
    a=sp.Matrix([[1,2,1],[0,1,1]])
    p=sp.Matrix([1,1,0]);v=sp.Matrix([1,-1,1])
    assert a*p==sp.Matrix([3,1]) and a*v==sp.zeros(2,1)
    assert a.rank()+len(a.nullspace())==a.cols


def test_api_delivers_extension_without_internal_verification_data(tmp_path):
    with TestClient(create_app(tmp_path,testing=True)) as client:
        response=client.get('/api/knowledge')
        assert response.status_code==200
        legacy = [item for item in response.json() if item['id'] in EXTENSIONS]
        assert len(legacy) == 5
        for item in legacy:
            assert item['extension']==public_extension(item['id'])
            assert 'verification' not in str(item['extension'])
            assert item['lesson'] and item['guide']
