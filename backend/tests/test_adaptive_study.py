from collections import Counter
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from coach.app import create_app
from coach.exam import local_day
from coach.storage import StudyPlan, ExamPaper, LearningSession, Variant, now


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
    assert [r['kind'] for r in plan['repairs']] == ['variant', 'revision']
    assert plan['repairs'][0]['action'] == independent['action']
    assert not any('answer' in r or 'steps' in r for r in plan['repairs'])


def test_repair_links_to_exact_attempt_without_granting_another_task_credit(study):
    c, _ = study
    plan = create(c, ['determinant'])
    assigned = next(t for t in plan['tasks'] if t['kind'] == 'exercise')
    assert assigned['exercise_id'] == 'det-01'
    other = c.post('/api/sessions', json={'exercise_id':'det-02', 'steps':['1+1=2', 'det(A)=999']}).json()
    after = c.get('/api/exam').json()['plan']
    assert after['repairs'] == [{
        'concept_id':'determinant', 'exercise_id':'det-02', 'title':'遇到负数，先检查符号',
        'step':2, 'kind':'revision', 'action':{'kind':'session', 'id':other['id']},
    }]
    assert next(t for t in after['tasks'] if t['kind']=='exercise')['action'] == assigned['action']
    c.post('/api/sessions/'+other['id']+'/revise', json={'expected_revision':0, 'steps':['det(A)=11']}).raise_for_status()
    repaired = c.get('/api/exam').json()['plan']
    assert not repaired['repairs'] and repaired['version'] == plan['version']
    assert not next(t for t in repaired['tasks'] if t['kind']=='exercise')['done']


def test_unknown_work_is_not_an_error_and_repairs_are_scoped(study):
    c, owner = study
    create(c, ['determinant'])
    previous = c.post('/api/sessions', json={'exercise_id':'det-02','steps':['det(A)=999']}).json()
    unknown = c.post('/api/sessions', json={'exercise_id':'det-02','steps':['这一步需要人工核对']}).json()
    assert unknown['diagnosis']['status'] == 'uncertain'
    c.post('/api/sessions', json={'exercise_id':'product-01','steps':['1+1=4']}).raise_for_status()
    c.post('/api/sessions', json={'exercise_id':'det-01','steps':['det(A)=999'],'input_mode':'sample'}).raise_for_status()
    user = c.post('/api/auth/guest',json={}).json()
    c.post('/api/sessions', json={'exercise_id':'det-01','steps':['det(A)=123']},
           headers={'Authorization':'Bearer '+user['token']}).raise_for_status()
    plan = c.get('/api/exam').json()['plan']
    assert [r['action']['id'] for r in plan['repairs']] == [unknown['id']]
    assert plan['repairs'][0]['kind'] == 'uncertain'
    assert '错误' not in plan['tasks'][0]['reason']
    assert previous['id'] != unknown['id']
    with c.app.state.db() as db:
        db.get(StudyPlan,owner).exam_date = (local_day()-timedelta(days=1)).isoformat()
        db.commit()
    assert c.get('/api/exam').json()['plan']['repairs'] == []


def test_unfinished_steps_can_resume_without_confusing_them_with_errors(study):
    c, _ = study
    create(c, ['determinant'])
    partial = c.post('/api/sessions',json={'exercise_id':'det-02','steps':['2*2=4']}).json()
    plan = c.get('/api/exam').json()['plan']
    link, = plan['repairs']
    assert link['kind']=='continue' and link['step'] is None
    assert link['action']=={'kind':'session','id':partial['id']}
    assert not any(t['done'] for t in plan['tasks'])


def test_a_correct_variant_does_not_clear_another_exercise_in_same_topic(study):
    c, _ = study
    create(c, ['determinant'])

    def variant(key, result):
        record = c.post('/api/sessions',json={'exercise_id':key,'steps':['det(A)='+str(result)]}).json()
        item = c.post('/api/sessions/'+record['id']+'/variant',json={}).json()
        with c.app.state.db() as db:
            answer = db.get(Variant,item['id']).payload['answer']
        return item['id'], str(answer)

    one, answer = variant('det-01',5)
    c.post('/api/variants/'+one+'/answer',json={'answer':'999'}).raise_for_status()
    two, other = variant('det-02',11)
    c.post('/api/variants/'+two+'/answer',json={'answer':other}).raise_for_status()
    plan = c.get('/api/exam').json()['plan']
    assert [r['action']['id'] for r in plan['repairs']]==[one]
    assert '尚未改对' in next(t for t in plan['tasks'] if t['kind']=='independent')['reason']
    c.post('/api/variants/'+one+'/answer',json={'answer':answer}).raise_for_status()
    assert c.get('/api/exam').json()['plan']['repairs']==[]


def test_revising_an_assigned_preplan_error_counts_on_the_day_of_verification(study):
    c, _ = study
    wrong = c.post('/api/sessions', json={'exercise_id':'det-02','steps':['det(A)=-5']}).json()
    plan = create(c, ['determinant'])
    assert plan['repairs'][0]['action']['id'] == wrong['id']
    assert not any(t['done'] for t in plan['tasks'])
    c.post('/api/sessions/'+wrong['id']+'/revise',
           json={'expected_revision':0,'steps':['det(A)=11']}).raise_for_status()
    state = c.get('/api/exam').json()
    tasks = {t['kind']:t for t in state['plan']['tasks']}
    assert not state['plan']['repairs']
    assert tasks['exercise']['done'] and tasks['exercise']['date']==state['today']
    assert tasks['exercise']['action']=={'kind':'session','id':wrong['id']}
    assert tasks['independent']['action']=={'kind':'generate','id':wrong['id']}
    assert state['spent_today']==10


def test_submitting_a_preplan_draft_counts_but_an_already_submitted_test_does_not(study):
    c, _ = study
    quiz(c,'determinant',False)
    a = c.post('/api/exam/attempts', json={'scope':['determinant']}).json()
    assert not any(t['done'] for t in create(c, ['determinant'])['tasks'])
    answers={q['id']:{'choice':0,'confidence':'sure'} for q in a['questions']}
    c.put('/api/exam/attempts/'+a['id'],json={'expected_version':1,'answers':answers,'submit':True}).raise_for_status()
    state = c.get('/api/exam').json()
    assert next(t for t in state['plan']['tasks'] if t['kind']=='check')['done']
    assert state['spent_today']==2


def test_preplan_variant_corrected_after_plan_counts_once_and_keeps_first_evidence(study):
    c, _ = study
    def generate():
        work = c.post('/api/sessions',json={'exercise_id':'det-01','steps':['det(A)=5']}).json()
        item = c.post('/api/sessions/'+work['id']+'/variant',json={}).json()
        with c.app.state.db() as db:
            answer = db.get(Variant,item['id']).payload['answer']
        return item['id'], str(answer)

    first, answer = generate()
    c.post('/api/variants/'+first+'/answer',json={'answer':'999'}).raise_for_status()
    c.post('/api/sessions',json={'exercise_id':'det-01','steps':['det(A)=-1']}).raise_for_status()
    plan = create(c,['determinant'])
    assert plan['repairs'][0]['action']['id']==first
    c.post('/api/variants/'+first+'/answer',json={'answer':answer}).raise_for_status()
    state = c.get('/api/exam').json()
    task = next(t for t in state['plan']['tasks'] if t['kind']=='independent')
    assert task['done'] and task['action']['id']==first and '首答未对' in task['evidence']
    assert state['spent_today']==8
    second, answer = generate()
    c.post('/api/variants/'+second+'/answer',json={'answer':answer}).raise_for_status()
    updated = c.get('/api/exam').json()
    assert next(t for t in updated['plan']['tasks'] if t['kind']=='independent') == task
    assert updated['spent_today']==18


def test_preplan_pass_and_variant_cannot_be_reused_as_new_credit(study):
    c, _ = study
    previous = c.post('/api/sessions',json={'exercise_id':'det-01','steps':['det(A)=5']}).json()
    work = '/api/sessions/'+previous['id']
    old = c.post(work+'/variant',json={}).json()
    with c.app.state.db() as db:
        answer = db.get(Variant,old['id']).payload['answer']
    c.post('/api/variants/'+old['id']+'/answer',json={'answer':str(answer)}).raise_for_status()
    # This new error makes the plan choose the same exercise as the old pass.
    c.post('/api/sessions',json={'exercise_id':'det-01','steps':['det(A)=-1']}).raise_for_status()
    plan = create(c,['determinant'])
    assert next(t for t in plan['tasks'] if t['kind']=='exercise')['exercise_id']=='det-01'
    c.post(work+'/hints',json={'level':1}).raise_for_status()
    state = c.get('/api/exam').json()
    assert state['spent_today']==0 and not any(t['done'] for t in state['plan']['tasks'])

    # A re-verification can earn this plan's written task. Its old completed
    # variant is immutable, so generating it again would be a dead end.
    c.post(work+'/revise',json={'expected_revision':0,'steps':['det(A)=8-3']}).raise_for_status()
    state = c.get('/api/exam').json()
    task = next(t for t in state['plan']['tasks'] if t['kind']=='independent')
    assert state['spent_today']==10 and not task['done']
    assert task['action']=={'kind':'exercise','id':'det-01'}
    fresh = c.post('/api/sessions',json={'exercise_id':'det-01','steps':['det(A)=5']}).json()
    state = c.get('/api/exam').json()
    task = next(t for t in state['plan']['tasks'] if t['kind']=='independent')
    assert task['action']=={'kind':'generate','id':fresh['id']}


def test_old_second_precision_events_count_once_without_using_hint_time(study):
    c, _ = study
    create(c,['determinant'])
    written = c.post('/api/sessions',json={'exercise_id':'det-01','steps':['det(A)=5']}).json()
    with c.app.state.db() as db:
        row = db.get(LearningSession,written['id'])
        row.events = [{'kind':'verified','at':row.created_at.isoformat(timespec='seconds')+'Z'}]
        row.updated_at += timedelta(days=1)
        db.commit()
    state = c.get('/api/exam').json()
    assert state['spent_today']==10
    assert next(t for t in state['plan']['tasks'] if t['kind']=='exercise')['date']==state['today']


def test_reading_old_hint_never_replaces_newer_attempt_in_evidence(study):
    c, _ = study
    old = c.post('/api/sessions',json={'exercise_id':'det-02','steps':['det(A)=-5']}).json()
    c.post('/api/sessions',json={'exercise_id':'det-02','steps':['det(A)=11']}).raise_for_status()
    c.post('/api/sessions/'+old['id']+'/hints',json={'level':1}).raise_for_status()
    assert c.get('/api/exam').json()['evidence']['determinant']['steps']==1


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


def test_revised_older_session_aligns_the_schedule_with_its_map(study):
    client, _ = study
    create(client)
    older, newer = [client.post('/api/sessions', json={'exercise_id': 'det-01',
                     'steps': ['det(A)=99']}).json() for _ in range(2)]
    assert client.get('/api/exam').json()['plan']['repairs'][0]['action']['id'] == newer['id']
    client.post('/api/sessions/'+older['id']+'/revise',
                json={'expected_revision': 0, 'steps': ['det(A)=5']}).raise_for_status()
    state = client.get('/api/exam').json()
    assert state['insights']['topics']['determinant']['steps'] == 1
    assert state['plan']['repairs'] == []
    assert state['evidence']['determinant']['steps'] == 1
    client.post('/api/sessions/'+newer['id']+'/hints', json={'level': 1}).raise_for_status()
    assert client.get('/api/exam').json()['plan']['repairs'] == []


def test_independent_variants_of_same_exercise_are_distinct_repairs(study):
    client, _ = study
    create(client)
    def generate():
        session = client.post('/api/sessions', json={'exercise_id':'det-01','steps':['det(A)=5']}).json()
        return client.post('/api/sessions/'+session['id']+'/variant',json={}).json()['id']
    missed = generate()
    client.post('/api/variants/'+missed+'/answer', json={'answer':'999'}).raise_for_status()
    fresh = generate()
    with client.app.state.db() as db:
        answer = db.get(Variant, fresh).payload['answer']
    client.post('/api/variants/'+fresh+'/answer', json={'answer':str(answer)}).raise_for_status()
    state = client.get('/api/exam').json()
    assert state['insights']['open'] == 1
    assert [r['action']['id'] for r in state['plan']['repairs']] == [missed]
    task = next(t for t in state['plan']['tasks'] if t['kind'] == 'independent' and t['concept_id']=='determinant')
    assert task['done'] and task['action']['id'] == fresh


@pytest.mark.parametrize('retest', [True, False])
def test_exhausted_variants_stop_blocking_the_daily_time_budget(study, retest):
    client, _ = study
    create(client)
    work = client.post('/api/sessions', json={'exercise_id':'det-01','steps':['det(A)=5']}).json()
    variant = client.post('/api/sessions/'+work['id']+'/variant',json={}).json()['id']
    if retest:
        with client.app.state.db() as db:
            row = db.get(Variant, variant)
            row.completed = True
            row.first_correct = True
            row.due_at = now() - timedelta(minutes=1)
            db.commit()
        variant = client.post('/api/variants/'+variant+'/retest',json={}).json()['id']
    with client.app.state.db() as db:
        row = db.get(Variant, variant)
        row.attempts = 30
        row.first_correct = False
        row.submissions = [{'correct':False,'response':'999','at':now().isoformat()+'Z'}]*30
        db.commit()
    state = client.get('/api/exam').json()
    assert state['due'] == []
    assert state['plan']['adjustment']['reserved'] == 0
    assert all(r['action']['id'] != variant for r in state['plan']['repairs'])
    if not retest:
        task = next(t for t in state['plan']['tasks'] if t['id']=='independent:determinant')
        assert not task['done'] and task['action']=={'kind':'exercise','id':'det-01'}
    assert state['insights']['open'] == 1


@pytest.mark.parametrize('new_session', [False, True])
def test_in_place_regression_retains_original_credit_and_needs_active_repair(study, new_session):
    client, _ = study
    create(client, ['determinant'], minutes=20)
    work = client.post('/api/sessions', json={'exercise_id':'det-01','steps':['det(A)=5']}).json()
    previous = client.get('/api/exam').json()
    first = next(task for task in previous['plan']['tasks'] if task['kind'] == 'exercise')
    assert first['done'] and previous['spent_today'] == 10
    path = '/api/sessions/' + work['id'] + '/revise'
    client.post(path, json={'expected_revision':0,'steps':['det(A)=99']}).raise_for_status()
    broken = client.get('/api/exam').json()
    tasks = {task['kind']:task for task in broken['plan']['tasks']}
    assert broken['spent_today'] == 10 and tasks['exercise']['done']
    assert tasks['exercise']['completed_at'] == first['completed_at']
    assert '待订正' in tasks['exercise']['evidence']
    assert not tasks['independent']['done']
    assert tasks['independent']['action'] == {'kind':'session','id':work['id']}
    assert broken['plan']['repairs'][0]['action'] == tasks['independent']['action']
    assert broken['insights']['topics']['determinant']['status'] == 'needs_repair'
    assert broken['evidence']['determinant']['steps'] == 0
    if new_session:
        work = client.post('/api/sessions', json={'exercise_id':'det-01','steps':['det(A)=5']}).json()
    else:
        client.post(path, json={'expected_revision':1,'steps':['det(A)=5']}).raise_for_status()
    restored = client.get('/api/exam').json()
    tasks = {task['kind']:task for task in restored['plan']['tasks']}
    assert restored['spent_today'] == 10
    assert tasks['exercise']['completed_at'] == first['completed_at']
    assert '待订正' not in tasks['exercise']['evidence']
    assert tasks['exercise']['action'] == {'kind':'session','id':work['id']}
    assert tasks['independent']['action'] == {'kind':'generate','id':work['id']}
    assert not restored['plan']['repairs']


def test_last_failed_variant_has_priority_over_an_unopened_draft(study):
    client, _ = study
    create(client, ['determinant'])
    def generate():
        s = client.post('/api/sessions', json={'exercise_id':'det-01','steps':['det(A)=5']}).json()
        return client.post('/api/sessions/'+s['id']+'/variant',json={}).json()['id']
    first = generate()
    client.post('/api/variants/'+first+'/answer', json={'answer':'999'}).raise_for_status()
    assert generate() != first
    state = client.get('/api/exam').json()
    task = next(t for t in state['plan']['tasks'] if t['kind']=='independent')
    assert task['action'] == {'kind':'variant', 'id':first}
    assert task['action'] == state['plan']['repairs'][0]['action']


def test_revisions_at_limit_allow_a_fresh_start(study):
    client, _ = study
    create(client, ['determinant'])
    work = client.post('/api/sessions', json={'exercise_id':'det-01', 'steps':['det(A)=123']}).json()
    with client.app.state.db() as db:
        s = db.get(LearningSession, work['id'])
        s.revisions = [{'diagnosis': s.diagnosis, 'steps': s.steps, 'at':s.created_at.isoformat()+'Z'}]*100
        db.commit()
    state = client.get('/api/exam').json()
    task = next(t for t in state['plan']['tasks'] if t['kind']=='exercise')
    assert not task['done'] and task['action']=={'kind':'exercise', 'id':'det-01'}
    assert state['plan']['repairs'][0]['action']==task['action']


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
