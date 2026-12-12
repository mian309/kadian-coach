from collections import Counter
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from coach.app import create_app
from coach.exam import local_day
from coach.storage import StudyPlan, ExamPaper, Variant, now


@pytest.fixture
def study(tmp_path):
    app = create_app(tmp_path, testing=True)
    with TestClient(app) as client:
        new = client.post('/api/auth/guest', json={}).json()
        client.headers['Authorization'] = 'Bearer ' + new['token']
        yield client, new['user']['id']


def create(client, scope=('determinant', 'matrix-product'), minutes=30, days=6):
    result = client.post('/api/exam/plan', json={
        'scope': list(scope), 'expected_version': 0, 'daily_minutes': minutes,
        'exam_date': (local_day() + timedelta(days=days)).isoformat()})
    assert result.status_code == 200, result.text
    return result.json()['plan']


def test_incomplete_autosave_does_not_grade_or_overwrite_another_client(study):
    c, _ = study
    a = c.post('/api/exam/attempts', json={'scope':['determinant']}).json()
    path = '/api/exam/attempts/' + a['id']
    one, two = [q['id'] for q in a['questions']]
    partial = {one:{'choice':0}, two:{'confidence':'guess'}}
    saved = c.put(path, json={'answers':partial,'expected_version':1})
    assert saved.status_code == 200 and saved.json()['answers'] == partial
    assert c.put(path, json={'answers':{},'expected_version':1}).status_code == 409
    for bad in [{one:{}}, {one:{'choice':None}}, {one:{'confidence':'maybe'}}, {one:{'choice':False}}]:
        assert c.put(path, json={'answers':bad,'expected_version':2}).status_code == 422
    assert c.put(path, json={'answers':partial,'expected_version':2,'submit':True}).status_code == 422
    state = c.get('/api/exam').json()
    assert state['draft']['answers'] == partial and state['latest'] is None
    assert not state['history'] and not state['remediation']['items']
    assert all('correct' not in q for q in state['draft']['questions'])
    full = {key:{'choice':1,'confidence':'sure'} for key in (one,two)}
    assert c.put(path, json={'answers':full,'expected_version':2,'submit':True}).json()['report']['total'] == 2
    assert c.put(path, json={'answers':partial,'expected_version':3}).status_code == 409


def quiz(c, topic, wrong):
    a = c.post('/api/exam/attempts', json={'scope':[topic]}).json()
    with c.app.state.db() as db:
        questions = db.get(ExamPaper, a['id']).questions
    answers = {q['id']:{'choice':(q['correct']+int(wrong))%4,'confidence':'sure'} for q in questions}
    assert c.put('/api/exam/attempts/'+a['id'], json={'expected_version':1,'answers':answers,'submit':True}).is_success


def test_report_immediately_reorders_and_new_evidence_retires_old_priority(study):
    c, _ = study
    original = create(c)
    quiz(c, 'matrix-product', True)
    updated = c.get('/api/exam').json()['plan']
    assert updated['version'] == original['version'] == 1
    assert updated['adjustment']['advanced'] > 0
    assert updated['tasks'][0]['id'] == 'read:matrix-product'
    assert '有把握' in updated['tasks'][0]['reason']
    assert updated == c.get('/api/exam').json()['plan']
    exported = c.get('/api/export').json()['exam_review']['plan']
    assert [t['id'] for t in exported['tasks']] == [t['id'] for t in updated['tasks']]
    quiz(c, 'matrix-product', False)
    revised = c.get('/api/exam').json()['plan']
    assert revised['tasks'][0]['id'] == 'read:determinant'
    assert {t['id']: t.get('exercise_id') for t in revised['tasks']} == {t['id']: t.get('exercise_id') for t in original['tasks']}


def test_wrong_work_prioritizes_prerequisites_without_adding_topics(study):
    c, _ = study
    original = create(c, ['determinant','row-operation','rank'])
    rank = next(t for t in original['tasks'] if t['id']=='exercise:rank')
    c.post('/api/sessions',json={'exercise_id':rank['exercise_id'],'steps':['rank(A)=999']}).raise_for_status()
    plan = c.get('/api/exam').json()['plan']
    assert [t['concept_id'] for t in plan['tasks'] if t['kind']=='read'] == ['row-operation','rank','determinant']
    assert '矩阵的秩' in plan['tasks'][0]['reason']
    assert plan['scope']==original['scope']
    assert next(t for t in plan['tasks'] if t['id']==rank['id'])['action']['kind']=='session'


def test_success_survives_another_attempt_and_independent_error_is_prioritized(study):
    c, _ = study
    create(c, ['determinant','matrix-product'])
    good = c.post('/api/sessions',json={'exercise_id':'det-01','steps':['det(A)=5']}).json()
    variant = c.post('/api/sessions/'+good['id']+'/variant',json={}).json()
    c.post('/api/variants/'+variant['id']+'/answer',json={'answer':'999'}).raise_for_status()
    c.post('/api/sessions',json={'exercise_id':'det-01','steps':['det(A)=999']}).raise_for_status()
    plan = c.get('/api/exam').json()['plan']
    written = next(t for t in plan['tasks'] if t['id']=='exercise:determinant')
    independent = next(t for t in plan['tasks'] if t['id']=='independent:determinant')
    assert written['done'] and written['action']['id']==good['id']
    assert not independent['done'] and '独立' in independent['reason']
    assert independent['action']['id']==variant['id']


def test_rolling_schedule_accounts_for_today_and_defers_overflow(study):
    c, owner = study
    create(c, minutes=20, days=1)
    c.post('/api/exam/acknowledge',json={'expected_version':1,'task_id':'read:determinant','done':True}).raise_for_status()
    yesterday = (local_day()-timedelta(days=1)).isoformat()
    with c.app.state.db() as db:
        row = db.get(StudyPlan,owner)
        row.tasks = [{**t,'date':yesterday} for t in row.tasks]
        db.commit()
    state = c.get('/api/exam').json()
    totals = Counter()
    for task in state['plan']['tasks']:
        if task['date']:
            assert state['today']<=task['date']<=state['plan']['exam_date']
            totals[task['date']] += task['minutes']
    assert state['plan']['adjustment']['carried'] > 0 and state['plan']['deferred'] > 0
    assert state['spent_today']==5 and max(totals.values())<=20
    assert state['plan']['version']==2


def test_due_retest_uses_the_same_budget_as_the_visible_schedule(study):
    c, _ = study
    work = c.post('/api/sessions',json={'exercise_id':'det-01','steps':['det(A)=5']}).json()
    exercise = c.post('/api/sessions/'+work['id']+'/variant',json={}).json()
    with c.app.state.db() as db:
        answer = db.get(Variant,exercise['id']).payload['answer']
    c.post('/api/variants/'+exercise['id']+'/answer',json={'answer':str(answer)}).raise_for_status()
    with c.app.state.db() as db:
        db.get(Variant,exercise['id']).due_at = now()-timedelta(seconds=1)
        db.commit()
    plan = create(c, minutes=20)
    assert plan['adjustment']['reserved']==8
    assert sum(t['minutes'] for t in plan['tasks'] if t['date']==local_day().isoformat())+8<=20
    moved = c.post('/api/exam/plan',json={
        'scope':['matrix-product'], 'expected_version': 1, 'daily_minutes': 20,
        'exam_date': (local_day()+timedelta(days=5)).isoformat()}).json()['plan']
    assert moved['adjustment']['reserved']==0


def test_expired_plan_and_plans_of_other_learners_are_untouched(study):
    c, owner = study
    create(c)
    with c.app.state.db() as db:
        plan = db.get(StudyPlan, owner)
        plan.exam_date = (local_day()-timedelta(days=1)).isoformat()
        dates = [t['date'] for t in plan.tasks]
        db.commit()
    quiz(c,'matrix-product',True)
    expired = c.get('/api/exam').json()['plan']
    assert expired['expired'] and expired['adjustment'] is None
    assert [t['date'] for t in expired['tasks']]==dates
    guest = c.post('/api/auth/guest',json={}).json()
    other = c.get('/api/exam',headers={'Authorization':'Bearer '+guest['token']}).json()
    assert not other['plan'] and not other['draft'] and not other['latest']
