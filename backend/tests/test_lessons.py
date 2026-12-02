import pytest
import sympy as sp
from coach.lessons import LESSONS
from coach.curriculum import KNOWLEDGE, EXERCISES, get_exercise
from coach.engine import parse_value, equal, get_hints

@pytest.mark.parametrize('key',list(LESSONS))
def test_lessons_cover_real_concepts_and_valid_practice_links(key):
    lesson=LESSONS[key]
    assert key in KNOWLEDGE
    assert len(lesson['steps'] if 'steps' in lesson else lesson['example']['steps'])==3
    assert len(lesson['questions'])==3 and len(lesson['faqs'])==2
    for question in lesson['questions']:
        assert 0<=question['answer']<len(question['options'])
        assert question['explanation']
    for exercise_id in lesson['practice']: assert get_exercise(exercise_id)

@pytest.mark.parametrize('key',list(LESSONS))
def test_worked_example_equations_are_mathematically_valid(key):
    example=LESSONS[key]['example']
    context={name:sp.Matrix(rows) for name,rows in example['matrices'].items()}
    for step in example['steps']:
        if 'check' in step:
            values=[parse_value(part,context) for part in step['check'].split('=')]
            assert all(equal(a,b) for a,b in zip(values,values[1:])),step

@pytest.mark.parametrize('exercise',EXERCISES,ids=lambda e:e['id'])
def test_every_exercise_has_three_hints_without_mutating_templates(exercise):
    before=get_hints(exercise['concept_id'])
    hints=get_hints(exercise['concept_id'],exercise)
    assert len(hints)==3 and all(hints)
    assert get_hints(exercise['concept_id'])==before

def test_rectangular_product_hints_explain_dimensions():
    hints=get_hints('matrix-product',get_exercise('product-05'))
    assert '2 行 3 列' in hints[0] and '3 行 2 列' in hints[0]
    assert '2 行 2 列' in hints[1]

def test_zero_matrix_rank_does_not_direct_student_to_unnecessary_elimination():
    hints=get_hints('rank',get_exercise('rank-02'))
    assert '零矩阵' in hints[0] and '非零行数' in hints[2]
    assert 'rank(A)' not in ''.join(hints)

def test_three_column_row_operation_mentions_all_columns():
    hints=get_hints('row-operation',get_exercise('row-05'))
    assert '3 列' in hints[1] and '2 倍' in hints[1]
