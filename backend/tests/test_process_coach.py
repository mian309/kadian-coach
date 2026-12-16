"""A correct value need not establish the student's method."""
from datetime import timedelta
import pytest
from fastapi.testclient import TestClient
from coach.app import create_app
from coach.exam import local_day


@pytest.fixture
def api(tmp_path):
    with TestClient(create_app(data_dir=tmp_path, testing=True)) as c:
        token = c.post('/api/auth/guest', json={'name': '试算'}).json()['token']
        c.headers['Authorization'] = 'Bearer ' + token
        yield c


def write(api, *steps, ex='det-01', mode='text'):
    response = api.post('/api/sessions', json={'exercise_id': ex, 'steps': list(steps), 'input_mode': mode})
    response.raise_for_status()
    return response.json()


@pytest.mark.parametrize('steps, state', [
    (['det(A)=5'], 'result_only'),
    (['先展开第一行', 'det(A)=2+3=5'], 'result_only'),
    (['2*4+3*1=11', 'det(A)=5'], 'gap'),
    (['det(A)=2×4−3×1=5'], 'supported'),
    (['det(A)=8-3', 'det(A)=5'], 'supported'),
    (['det(A)=(4*2)-(1*3)'], 'supported'),
    (['det(A)=2*4-3*1', 'det(A)=2*4+3*1'], 'error'),
    (['无法确认的推理', 'det(A)=5'], 'uncertain'),
])
def test_process_evidence_does_not_overstate_result(api, steps, state):
    d = write(api, *steps)['diagnosis']
    assert d.get('coach', {}).get('process') == state
    if state in ('gap', 'result_only'):
        assert d['status'] == 'verified' and '过程' in d['summary']


def test_symbolic_method_and_arithmetic_get_distinct_hints_on_revision(api):
    s = write(api, '先展开第一行', 'det(A)=2*4+3*1=11', 'det(A)=5')
    path = '/api/sessions/' + s['id']
    assert s['diagnosis']['first_issue'] == 1
    h1 = api.post(path+'/hints', json={'level': 1}).json()
    updated = api.post(path+'/revise', json={'expected_revision': 0, 'steps': ['det(A)=2*4-3*1=6']}).json()
    h2 = api.post(path+'/hints', json={'level': 1, 'expected_revision': 1}).json()
    assert h1['text'] != h2['text'] and '减法' in h2['text']
    assert updated['max_hint'] == 0 and updated['revisions'][0]['hints'] == [h1]
    assert api.post(path+'/hints', json={'level': 2, 'expected_revision': 0}).status_code == 409
    fixed = api.post(path+'/revise', json={'expected_revision': 1, 'steps': ['det(A)=8-3=5']}).json()
    assert fixed['diagnosis']['coach']['process'] == 'supported'
    p = api.get('/api/progress').json()
    assert p['hint_count'] == 2 and p['learning']['hint_repaired'] == 1
    assert p['learning']['hint_attempted'] == 1
    assert p['independent_attempted'] == 0
    assert len({m['category'] for m in api.get('/api/exam').json()['insights']['mistakes']}) == 2


def test_coincidence_triggers_single_change_probe_and_keeps_first_attempt(api):
    s = write(api, 'det(A)=4*3+2*0=12', ex='det-04')
    d = s['diagnosis']
    assert d['status'] == 'verified'
    assert d.get('coach', {}).get('process') == 'coincidence'
    assert 'answer' not in d['coach']['probe'] and '10' not in d['coach']['probe']['question']
    path = '/api/sessions/'+s['id']+'/coach'
    action = {'revision': 0, 'version': 0, 'reply': '14'}
    assert api.post(path,json=action,headers={'Authorization':'Bearer '+api.post('/api/auth/guest',json={'name':'其他'}).json()['token']}).status_code == 404
    assert api.post(path,json={**action,'reply':'x'}).status_code == 422
    first = api.post(path,json=action).json()['diagnosis']['coach']
    assert first['probe']['first_correct'] is False and not first['probe']['solved']
    assert api.post(path,json=action).status_code == 409
    second = api.post(path,json={**action,'version':1,'reply':'12-2'}).json()['diagnosis']['coach']
    assert second['probe']['solved'] and second['probe']['first_correct'] is False
    assert api.post(path,json={**action,'version':2}).status_code == 409
    p = api.get('/api/progress').json()
    assert p['learning']['probe_attempted'] == 1 and p['learning']['probe_first'] == 0
    assert p['learning']['supported'] == 0 and p['independent_attempted'] == 0
    assert write(api, 'det(A)=4*3-2*0=12', ex='det-04')['diagnosis']['coach']['process'] == 'supported'


@pytest.mark.parametrize('ex, line, kind', [
    ('product-01','AB=BA','order'), ('inverse-01','所以A可逆','condition'),
    ('eigenvectors-01','v=[[0],[0]]','zero_vector'),
    ('det-01','det(A)=2*4+3*1=11','sign'),
    ('det-02','det(A)=3*1+(-2)*4','sign'),
    ('det-01','det(A)=2*4-3*1=6','arithmetic'),
    ('det-01','det(A)=11','unclassified'),
])
def test_only_claim_error_cause_when_there_is_evidence(api,ex,line,kind):
    d = write(api, line, ex=ex)['diagnosis']
    assert d.get('coach',{}).get('kind') == kind
    assert d['status'] == 'needs_revision'


def test_student_can_correct_cause_without_changing_score_or_losing_old_hints(api):
    s = write(api, 'det(A)=2*4+3*1')
    path = '/api/sessions/'+s['id']
    api.post(path+'/hints', json={'level':1}).raise_for_status()
    resp = api.post(path+'/coach', json={'revision':0,'version':0,'feedback':'recognition'})
    assert resp.status_code == 200
    assert resp.json()['diagnosis']['status'] == 'needs_revision'
    assert '识别' in api.get('/api/exam').json()['insights']['mistakes'][0]['category']
    topic = api.get('/api/exam').json()['insights']['topics']['determinant']
    assert topic['status'] == 'in_progress' and topic['action']['id'] == s['id']
    assert '原稿' in topic['reason']
    assert '原稿' in api.post(path+'/hints',json={'level':2}).json()['text']
    api.post(path+'/revise',json={'expected_revision':0,'steps':['det(A)=5']}).raise_for_status()
    assert api.post(path+'/coach',json={'revision':0,'version':1,'feedback':'agree'}).status_code == 409
    assert api.get('/api/progress').json()['learning']['hint_repaired'] == 0


def test_samples_and_unsupported_or_unknown_steps_are_not_reasoning_evidence(api):
    write(api,'det(A)=2*4-3*1',mode='sample')
    write(api,'det(A)=5')
    write(api,'我觉得应该这样')
    good = write(api,'v=[[-7],[-7]]',ex='eigenvectors-01')
    assert good['diagnosis']['status'] == 'verified'
    progress = api.get('/api/progress').json()
    assert progress.get('learning',{}).get('supported') == 0
    assert progress['learning']['result_only'] == 2
    assert progress['sessions'] == 3


def test_evidence_limits_and_same_mistake_on_next_revision(api):
    s=write(api,'det(A)=2*4+3*1')
    path='/api/sessions/'+s['id']
    first=api.post(path+'/hints',json={'level':1}).json()
    api.post(path+'/revise',json={'expected_revision':0,'steps':['det(A)=4*2+1*3=11']}).raise_for_status()
    again=api.post(path+'/hints',json={'level':1}).json()
    assert first['text'] != again['text']
    other=write(api,'v=[[0],[0]]',ex='eigenvectors-01')
    api.post('/api/sessions/'+other['id']+'/hints',json={'level':1}).raise_for_status()
    evidence=api.get('/api/progress').json()['learning']
    assert evidence['hint_attempted']==1  # exclude tasks with no checkable full method
    api.post(path+'/revise',json={'expected_revision':1,'steps':['det(A)=5']}).raise_for_status()
    topic=api.get('/api/exam').json()['insights']['topics']['determinant']
    assert '结果' in topic['reason'] and '推导已核验' not in topic['reason']


def test_pause_freezes_actual_schedule_but_keeps_real_progress_and_conflict_checks(api):
    body = {'scope':['determinant','matrix-product'], 'daily_minutes':30,
            'exam_date':str(local_day()+timedelta(days=5)), 'expected_version':0}
    before = api.post('/api/exam/plan',json=body).json()['plan']
    order = lambda plan: [(t['id'],t.get('date')) for t in plan['tasks']]
    path='/api/exam/plan/adjustment'
    switch={'paused':True,'expected_version':1}
    r=api.put(path,json=switch)
    assert r.status_code == 200
    assert r.json()['plan']['paused']
    write(api,'AB=BA',ex='product-01')
    after = api.get('/api/exam').json()['plan']
    assert after['adjustment'] is None and order(after)==order(before)
    assert api.put(path,json=switch).status_code==409
    assert api.get('/api/export').json()['exam_review']['plan']['paused']
    resumed=api.put(path,json={'paused':False,'expected_version':2}).json()['plan']
    assert not resumed['paused'] and resumed['adjustment'] is not None
