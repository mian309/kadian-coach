from datetime import date, datetime
from collections import Counter
import pytest

from coach.exam_content import CARDS, FORMS, public_questions, grade
from coach.exam import schedule, local_day


def test_forms_have_two_questions_per_concept_and_hide_keys():
    for form in FORMS:
        public = public_questions(form)
        assert len(public) == 10
        assert Counter(q['concept_id'] for q in public) == {key: 2 for key in CARDS}
        assert all(set(q) == {'id', 'concept_id', 'prompt', 'options'} for q in public)
        assert all(len(q['options']) == len(set(q['options'])) == 4 for q in public)
        answers = {q['id']: {'choice': q['correct'], 'confidence': 'sure'} for q in FORMS[form]}
        result = grade(form, answers)
        assert result['correct'] == 10
        assert all(row['priority'] == 0 for row in result['concepts'])


def test_confident_error_is_prioritized_above_guessed_correct():
    answers = {q['id']: {'choice': q['correct'], 'confidence': 'sure'} for q in FORMS['A']}
    first, second = FORMS['A'][0], FORMS['A'][2]
    answers[first['id']] = {'choice': (first['correct'] + 1) % 4, 'confidence': 'sure'}
    answers[second['id']]['confidence'] = 'guess'
    result = grade('A', answers)
    assert result['correct'] == 9
    by_id = {row['id']: row for row in result['concepts']}
    assert by_id[first['concept_id']]['priority'] > by_id[second['concept_id']]['priority'] > 0
    assert result['items'][0]['signal'] == 'confident_error'
    assert result['items'][2]['signal'] == 'fragile_correct'


def test_schedule_never_exceeds_budget_or_exam_date_and_keeps_order():
    tasks = [{'id': str(i), 'minutes': m, 'done': False} for i, m in enumerate([5, 10, 8, 4, 10])]
    result = schedule(tasks, date(2026, 12, 3), date(2026, 12, 4), 20)
    totals = Counter()
    for task in result:
        if task['date']: totals[task['date']] += task['minutes']
    assert all(minutes <= 20 for minutes in totals.values())
    assert all('2026-12-03' <= day <= '2026-12-04' for day in totals)
    assert [task['id'] for task in result] == [str(i) for i in range(5)]
    assert result[-1]['date'] is None


def test_replanning_preserves_finished_date_but_reschedules_unfinished():
    tasks = [{'id': 'done', 'minutes': 10, 'done': True, 'date': '2026-12-01'},
             {'id': 'pending', 'minutes': 10, 'done': False, 'date': '2026-12-01'}]
    result = schedule(tasks, date(2026, 12, 3), date(2026, 12, 3), 20)
    assert result[0]['date'] == '2026-12-01'
    assert result[1]['date'] == '2026-12-03'
    with pytest.raises(ValueError): schedule(tasks, date(2026, 12, 3), date(2026, 12, 2), 20)


def test_local_day_uses_beijing_midnight():
    assert local_day(datetime(2026, 12, 3, 15, 59)) == date(2026, 12, 3)
    assert local_day(datetime(2026, 12, 3, 16, 0)) == date(2026, 12, 4)


def test_numerical_questions_have_independently_computed_answers():
    from sympy import Matrix, eye, zeros
    by_id = {q['id']: q for rows in FORMS.values() for q in rows}
    computed = {
        'a1': Matrix([[3,1],[2,4]]).det(), 'a2': -(-2),
        'a4': (Matrix([[1,-2]]) * Matrix([3,4]))[0],
        'a9': Matrix([[1,2],[2,4]]).rank(),
        'b1': Matrix([[2,-1],[3,2]]).det(), 'b2': (2 * Matrix.diag(1,1,3)).det(),
        'b9': 3-2,
    }
    for key, value in computed.items():
        question = by_id[key]
        assert int(question['options'][question['correct']].replace('−', '-')) == value
    assert Matrix.diag(1,0) * Matrix.diag(0,1) == zeros(2)
    assert Matrix.diag(1,0).det() == 0
    assert Matrix([[2,1],[0,0]]).det() == 0
    a, b = Matrix([[1,2],[0,1]]), Matrix([[2,0],[1,3]])
    assert (a*b).inv() == b.inv()*a.inv()
    assert (a*b).inv() != a.inv()*b.inv()
    assert Matrix([[2,3,8]]) - 2*Matrix([[1,1,3]]) == Matrix([[0,1,2]])
    assert Matrix([[2,7]]) - 2*Matrix([[1,3]]) == Matrix([[0,1]])


def test_cards_have_original_recalls_and_valid_exercise_links():
    from coach.curriculum import get_exercise
    assert sum(len(c['recall']) for c in CARDS.values()) == 15
    for key, card in CARDS.items():
        assert get_exercise(card['exercise_id'])['concept_id'] == key
        assert len(card['conditions']) == len(card['pitfalls']) == 3
        assert all(len(item['answer']) > 18 for item in card['recall'])
