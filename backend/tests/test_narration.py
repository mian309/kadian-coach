"""Process narration must not be mistaken for the first mathematical issue."""
import sympy as sp

from coach.course_exercises import COURSE_EXERCISES
from coach.curriculum import get_exercise
from coach.engine import diagnose, is_narration


BY_ID = {item['id']: item for item in COURSE_EXERCISES}


def test_prose_lines_do_not_become_first_issue():
    result = diagnose(get_exercise('det-01'), ['先展开第一行', 'det(A)=2*4-3*1', 'det(A)=5'])
    assert result['status'] == 'verified'
    assert result['first_issue'] is None
    assert result['goal_reached'] is True
    assert [step['status'] for step in result['steps']] == ['narration', 'verified', 'verified']


def test_narration_in_middle_is_skipped():
    result = diagnose(get_exercise('det-01'), ['det(A)=2*4-3*1', '这里把符号搞错了', 'det(A)=5'])
    assert result['status'] == 'verified'
    assert result['first_issue'] is None
    assert result['steps'][1]['status'] == 'narration'


def test_unknown_claim_prose_stays_uncertain():
    result = diagnose(get_exercise('det-01'), ['显然根据老师课上说的，可以这样做'])
    assert result['status'] == 'uncertain'
    assert result['first_issue'] == 0
    assert result['steps'][0]['status'] == 'uncertain'


def test_claim_words_and_math_block_narration():
    for text in ('先说明A可逆', '然后得到det(A)=5', '先看第1行', '于是成立', '先展开第一行=5'):
        assert not is_narration(text)


def test_narration_alone_cannot_reach_goal():
    result = diagnose(get_exercise('det-01'), ['先展开第一行'])
    assert result['status'] == 'in_progress'
    assert result['first_issue'] is None
    assert result['goal_reached'] is False
    assert result['steps'][0]['status'] == 'narration'
    assert '过程说明' in result['summary']


def test_error_before_narration_keeps_dependent_status():
    result = diagnose(get_exercise('det-01'), ['det(A)=11', '先展开第一行'])
    assert result['first_issue'] == 0
    assert result['steps'][1]['status'] == 'dependent'


def test_invertibility_claim_after_narration_is_still_located():
    result = diagnose(get_exercise('inverse-01'), ['先检查题设条件', 'A 是对称矩阵', '所以 A 可逆'])
    assert result['steps'][0]['status'] == 'narration'
    assert result['steps'][1]['status'] == 'verified'
    assert result['first_issue'] == 2
    assert result['steps'][2]['status'] == 'incorrect'


def test_course_narration_is_skipped():
    exercise = BY_ID['determinant-properties-01']
    determinant = sp.Matrix(exercise['matrices']['A']).det()
    result = diagnose(exercise, ['先展开第一行', f'd = {determinant}'])
    assert result['status'] == 'verified'
    assert result['first_issue'] is None
    assert result['steps'][0]['status'] == 'narration'


def test_unicode_and_natural_language_conclusions_are_not_skipped():
    for text in ('先看 A≠B', '先看 x²−y²', '先看 α≤β', '这里矩阵奇异', '这里三行成比例', '先看Ａ＝Ｂ', '然后向量垂直'):
        result = diagnose(get_exercise('det-01'), [text, 'det(A)=5'])
        assert result['status'] == 'uncertain' and result['first_issue']==0, text
    assert is_narration('先按第一行展开。')
    notes = diagnose(get_exercise('det-01'), ['先按第一行展开。'])
    assert notes['confidence']==0 and not notes['goal_reached']
