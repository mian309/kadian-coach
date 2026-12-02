import pytest
from fractions import Fraction
from coach.elimination import evaluate, parse_number, TASKS


def add(target, source, factor):
    return {'kind': 'add', 'target': target, 'source': source, 'factor': factor}


def test_wrong_arithmetic_does_not_advance():
    result = evaluate('unique', [], add(1, 0, '-2'), ['0', '1', '3'])
    assert not result['accepted'] and result['error_kind'] == 'arithmetic'
    assert result['mismatch'] == [2]
    assert result['history'] == [] and result['matrix'][1] == ['2', '3', '8']


def test_exact_fraction_answer_and_correct_progress():
    op = {'kind': 'scale', 'target': 0, 'factor': '1/2'}
    result = evaluate('unique', [], op, ['0.5', '1/2', '3/2'])
    assert result['accepted'] and result['matrix'][0] == ['1/2', '1/2', '3/2']


@pytest.mark.parametrize('history', [
    [add(1, 0, '-2'), add(0, 1, '-1')],
    [{'kind':'swap','target':0,'source':1}, {'kind':'scale','target':0,'factor':'1/2'}, add(1,0,'-1'), {'kind':'scale','target':1,'factor':'-2'}, add(0,1,'-3/2')],
])
def test_different_valid_paths_reach_same_solution(history):
    result = evaluate('unique', history)
    assert result['summary']['is_reduced']
    assert result['summary']['classification'] == 'unique'
    assert result['summary']['solution'] == ['1', '2']


@pytest.mark.parametrize('task_id', list(TASKS))
def test_suggestions_terminate_and_classify_all_tasks(task_id):
    result = evaluate(task_id, [])
    for _ in range(20):
        if result['summary']['is_reduced']: break
        hint = result['next_hint']
        assert hint and hint['reason']
        result = evaluate(task_id, result['history'], hint['operation'], demonstrate=True)
        assert result['accepted']
    assert result['summary']['is_reduced']
    assert result['summary']['classification'] == {'unique':'unique','infinite':'infinite','none':'none','swap':'unique'}[task_id]
    if task_id == 'swap': assert result['summary']['solution'] == ['1','1','2']
    if task_id == 'infinite': assert result['summary']['free_variables'] == [1]


@pytest.mark.parametrize('operation', [
    {'kind':'scale','target':0,'factor':'0'},
    add(0,0,'2'), add(2,0,'1'), add(1,0,'1/0'),
    {'kind':'swap','target':0,'source':0},
    {'kind':'remove','target':0}, add(1,0,'__import__("os")'),
])
def test_illegal_operation_is_rejected_without_changing_state(operation):
    result = evaluate('unique', [], operation, demonstrate=True)
    assert not result['accepted'] and result['error_kind'] == 'operation'
    assert result['matrix'] == [['1','1','3'],['2','3','8']]


@pytest.mark.parametrize('text', ['nan','inf','1e100','2**20','1/0','999999999999','1.23456789'])
def test_number_parser_rejects_unbounded_or_non_numeric_input(text):
    with pytest.raises(ValueError): parse_number(text)


def test_number_parser_uses_exact_arithmetic():
    assert parse_number('0.1') == Fraction(1,10)
    assert parse_number('-3/4') == Fraction(-3,4)


def test_history_cannot_contain_invalid_operations_or_overflow():
    with pytest.raises(ValueError): evaluate('unique', [{'kind':'scale','target':0,'factor':'0'}])
    with pytest.raises(ValueError): evaluate('unique', [add(1,0,'1')]*41)
    result = evaluate('unique', [{'kind':'scale','target':0,'factor':'9999'}], {'kind':'scale','target':0,'factor':'9999'}, demonstrate=True)
    assert not result['accepted']


def test_undo_replay_and_missing_result():
    history = [add(1,0,'-2'), add(0,1,'-1')]
    result = evaluate('unique', history[:-1])
    assert result['matrix'] == [['1','1','3'],['0','1','2']]
    assert len(result['trace']) == 2
    result = evaluate('unique', [], add(1,0,'-2'))
    assert not result['accepted'] and result['history'] == []
