from copy import deepcopy
from datetime import datetime,timedelta
from types import SimpleNamespace
from coach.remediation import build_remediation

DAY=datetime(2026,12,3)
def question(id='a1',correct=False,confidence='sure',prompt='计算行列式',concept='determinant'):
    return {'id':id,'concept_id':concept,'prompt':prompt,'options':['0','1','2','3'],'correct':2,'choice':2 if correct else 0,'confidence':confidence,'is_correct':correct,'explanation':'由对角线乘积之差得到。','signal':'unused'}
def attempt(id, offset, items=None, draft=False):
    return SimpleNamespace(id=id,form='A',created_at=DAY,updated_at=DAY+timedelta(seconds=offset),report=None if draft else {'items':items or [question()]})

def test_latest_same_question_result_closes_then_reopens_without_mutation():
    first=attempt('one',1); latest=attempt('two',2,[question(correct=True)])
    old=deepcopy(first.report)
    result=build_remediation([first,latest],[],[])
    assert result['items']==[] and result['reviewed_count']==1 and result['total_questions']==1
    result=build_remediation([attempt('three',3),first,latest],[],[])
    assert len(result['items'])==1 and result['items'][0]['attempt_id']=='three'
    assert first.report==old

def test_updated_question_text_or_options_are_independent_and_drafts_excluded():
    changed=question(correct=True,prompt='一份修订后的题干')
    result=build_remediation([attempt('old',1),attempt('changed',2,[changed]),attempt('draft',3,draft=True)],[],[])
    assert len(result['items'])==1 and result['total_questions']==2
    assert result['attempt_count']==2
    changed['options']=['3','2','1','0']
    result=build_remediation([attempt('old',1),attempt('changed',2,[changed])],[],[])
    assert len(result['items'])==1

def test_signal_sort_and_counts_are_computed_from_actual_answers():
    result=build_remediation([attempt('set',1,[question('a',False,'guess'),question('b',True,'unsure'),question('c',False,'sure')])],[],[])
    assert [x['signal'] for x in result['items']]==['confident_error','needs_review','fragile_correct']
    assert result['counts']=={'confident_error':1,'needs_review':1,'fragile_correct':1}
    assert result['topics'][0]['count']==3

def test_equal_timestamps_sort_deterministically_by_record_id():
    a=attempt('a',1); z=attempt('z',1,[question(correct=True)])
    assert build_remediation([a,z],[],[])==build_remediation([z,a],[],[])
    assert build_remediation([z,a],[],[])['items']==[]

def test_later_independent_evidence_does_not_erase_an_exam_mistake():
    sessions=[SimpleNamespace(id='real',exercise_id='det-01',input_mode='text',diagnosis={'status':'verified'},created_at=DAY,updated_at=DAY),SimpleNamespace(id='sample',exercise_id='det-02',input_mode='sample',diagnosis={'status':'verified'},created_at=DAY,updated_at=DAY)]
    def variant(id,at,first=True,retest=False,session_id='real'):
        return SimpleNamespace(id=id,session_id=session_id,payload={'concept_id':'determinant'},first_correct=first,is_retest=retest,submissions=[{'at':(DAY+timedelta(seconds=at)).isoformat()+'Z','correct':first}])
    variants=[variant('old',0),variant('new',3),variant('retry',3,False),variant('sample',3,session_id='sample'),variant('retest',4,retest=True)]
    result=build_remediation([attempt('exam',2)],sessions,variants)
    assert len(result['items'])==1
    topic=result['topics'][0]
    assert topic['independent_after']==1 and topic['retest_after']==1

def test_empty_history_is_not_claimed_to_be_mastered():
    result=build_remediation([],[],[])
    assert result['items']==[] and result['reviewed_count']==0 and result['attempt_count']==0
