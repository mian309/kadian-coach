from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select

from coach.app import create_app
from coach.exam import local_day
from coach.exam_content import FORMS, CARDS
from coach.storage import StudyPlan, ExamAttempt, LearningSession, Variant, now


def identity(client):
    auth = client.post('/api/auth/guest', json={}).json()
    return {'Authorization': 'Bearer ' + auth['token']}, auth['user']['id']


def plan_body(**changes):
    return dict(expected_version=0, exam_date=(local_day()+timedelta(days=6)).isoformat(), daily_minutes=30, scope=list(CARDS), **changes)


def test_draft_resumes_and_submission_is_private_immutable_and_complete(tmp_path):
    app = create_app(tmp_path, testing=True)
    with TestClient(app) as client:
        alice, _ = identity(client)
        bob, _ = identity(client)
        assert client.get('/api/exam').status_code == 401
        draft = client.post('/api/exam/attempts', headers=alice).json()
        assert draft['form'] == 'A' and draft['report'] is None
        assert all('correct' not in q and 'explanation' not in q for q in draft['questions'])
        assert client.post('/api/exam/attempts', headers=alice).json()['id'] == draft['id']
        path = '/api/exam/attempts/' + draft['id']
        first = {'a1': {'choice': 0, 'confidence': 'sure'}}
        assert client.put(path, headers=bob, json={'expected_version': 1, 'answers': first}).status_code == 404
        assert client.put(path, headers=alice, json={'expected_version': 1, 'answers': first, 'submit': True}).status_code == 422
        saved = client.put(path, headers=alice, json={'expected_version': 1, 'answers': first}).json()
        assert saved['version'] == 2
        assert client.get('/api/exam', headers=alice).json()['draft']['answers'] == first
        answers = {q['id']: {'choice': q['correct'], 'confidence': 'unsure'} for q in FORMS['A']}
        result = client.put(path, headers=alice, json={'expected_version': 2, 'answers': answers, 'submit': True}).json()
        assert result['report']['correct'] == 10 and result['version'] == 3
        assert client.put(path, headers=alice, json={'expected_version': 3, 'answers': answers, 'submit': True}).status_code == 409
        assert client.get('/api/exam', headers=bob).json()['latest'] is None
        assert client.post('/api/exam/attempts', headers=alice).json()['form'] == 'B'


def test_plan_requires_valid_dates_scope_and_restricts_manual_completion(tmp_path):
    with TestClient(create_app(tmp_path, testing=True)) as client:
        headers, _ = identity(client)
        for change in [{'exam_date': (local_day()-timedelta(days=1)).isoformat()}, {'exam_date': (local_day()+timedelta(days=31)).isoformat()}, {'scope': ['rank','rank']}, {'scope': ['not-a-concept']}, {'scope': []}, {'daily_minutes': 5}]:
            assert client.post('/api/exam/plan', headers=headers, json={**plan_body(), **change}).status_code == 422
        plan = client.post('/api/exam/plan', headers=headers, json=plan_body()).json()['plan']
        assert plan['version'] == 1 and len(plan['tasks']) == 21
        assert client.post('/api/exam/plan', headers=headers, json=plan_body()).status_code == 409
        assert client.post('/api/exam/acknowledge', headers=headers, json={'expected_version':1,'task_id':'exercise:rank','done':True}).status_code == 422
        marked = client.post('/api/exam/acknowledge', headers=headers, json={'expected_version':1,'task_id':'read:rank','done':True}).json()
        assert sum(t['done'] for t in marked['plan']['tasks']) == 1
        assert marked['evidence']['rank'] == {'steps': 0, 'independent': 0, 'retest': 0}
        moved = client.post('/api/exam/plan', headers=headers, json={**plan_body(), 'expected_version':2,'daily_minutes':20}).json()['plan']
        assert next(t for t in moved['tasks'] if t['id'] == 'read:rank')['done']


def test_concurrent_plan_creation_has_one_winner_and_export_deletion(tmp_path):
    app = create_app(tmp_path, testing=True)
    with TestClient(app) as client:
        headers, owner = identity(client)
        other, _ = identity(client)
        with ThreadPoolExecutor(2) as pool:
            codes = list(pool.map(lambda _: client.post('/api/exam/plan', headers=headers, json=plan_body()).status_code, range(2)))
        assert sorted(codes) == [200, 409]
        client.post('/api/exam/attempts', headers=headers)
        assert client.get('/api/exam', headers=other).json()['plan'] is None
        exported = client.get('/api/export', headers=headers).json()['exam_review']
        assert exported['plan']['version'] == 1 and len(exported['attempts']) == 1
        assert client.request('DELETE','/api/account', headers=headers, json={'account_id':owner}).status_code == 200
        with app.state.db() as db:
            assert db.get(StudyPlan, owner) is None
            assert list(db.scalars(select(ExamAttempt).where(ExamAttempt.owner_id == owner))) == []


def test_near_exam_defers_work_and_sample_evidence_is_excluded(tmp_path):
    app = create_app(tmp_path, testing=True)
    with TestClient(app) as client:
        headers, owner = identity(client)
        plan = client.post('/api/exam/plan', headers=headers, json={**plan_body(), 'exam_date':local_day().isoformat(), 'daily_minutes':20}).json()['plan']
        assert plan['deferred'] > 0
        assert sum(t['minutes'] for t in plan['tasks'] if t['date']) <= 20
        sample = client.post('/api/sessions', headers=headers, json={'exercise_id':'det-01','input_mode':'sample','steps':['det(A) = 5']}).json()
        state = client.get('/api/exam', headers=headers).json()
        assert state['evidence']['determinant']['steps'] == 0
        assert not next(t for t in state['plan']['tasks'] if t['id'] == 'exercise:determinant')['done']


def test_new_records_expire_by_last_update(tmp_path):
    app = create_app(tmp_path, testing=True)
    with TestClient(app) as client:
        headers, owner = identity(client)
        client.post('/api/exam/plan', headers=headers, json=plan_body())
        client.post('/api/exam/attempts', headers=headers)
        with app.state.db() as db:
            db.get(StudyPlan, owner).updated_at = now()-timedelta(days=31)
            row = db.scalar(select(ExamAttempt).where(ExamAttempt.owner_id == owner))
            row.created_at = now()-timedelta(days=31)
            db.commit()
        app.state.cleanup()
        state = client.get('/api/exam', headers=headers).json()
        assert state['plan'] is None and state['draft'] is not None


def test_concurrent_draft_creation_and_saves_do_not_lose_answers(tmp_path):
    with TestClient(create_app(tmp_path, testing=True)) as client:
        headers, _ = identity(client)
        with ThreadPoolExecutor(2) as pool:
            drafts = list(pool.map(lambda _: client.post('/api/exam/attempts', headers=headers).json(), range(2)))
        assert drafts[0]['id'] == drafts[1]['id']
        path = '/api/exam/attempts/' + drafts[0]['id']
        def save(choice):
            return client.put(path, headers=headers, json={'expected_version':1, 'answers':{'a1':{'choice':choice,'confidence':'sure'}}}).status_code
        with ThreadPoolExecutor(2) as pool:
            codes = list(pool.map(save, [0,1]))
        assert sorted(codes) == [200,409]
        draft = client.get('/api/exam', headers=headers).json()['draft']
        assert draft['version'] == 2 and len(draft['answers']) == 1
        assert client.put(path, headers=headers, json={'expected_version':2,'answers':{'alien':{'choice':0,'confidence':'sure'}}}).status_code == 422
        assert client.put(path, headers=headers, json={'expected_version':2,'answers':{'a1':{'choice':4,'confidence':'sure'}}}).status_code == 422


def test_android_preflight_allows_authenticated_exam_save(tmp_path):
    with TestClient(create_app(tmp_path, testing=True)) as client:
        result = client.options('/api/exam/attempts/draft', headers={
            'Origin':'https://appassets.androidplatform.net',
            'Access-Control-Request-Method':'PUT',
            'Access-Control-Request-Headers':'authorization,content-type',
        })
        assert result.status_code == 200
        assert result.headers['access-control-allow-origin'] == 'https://appassets.androidplatform.net'
        assert 'PUT' in result.headers['access-control-allow-methods']


def test_learning_evidence_retest_timing_and_old_hint_cannot_complete_plan(tmp_path):
    app = create_app(tmp_path, testing=True)
    with TestClient(app) as client:
        headers, owner = identity(client)
        old = client.post('/api/sessions', headers=headers, json={'exercise_id':'det-01','steps':['det(A) = 5']}).json()
        assert old['diagnosis']['status'] == 'verified'
        client.post('/api/exam/plan', headers=headers, json=plan_body())
        with app.state.db() as db:
            db.get(LearningSession, old['id']).updated_at = now()+timedelta(seconds=1)
            db.commit()
        state = client.get('/api/exam', headers=headers).json()
        assert not next(t for t in state['plan']['tasks'] if t['id']=='exercise:determinant')['done']
        from coach.curriculum import get_exercise
        from sympy import Matrix
        planned = next(t for t in state['plan']['tasks'] if t['id']=='exercise:determinant')['exercise_id']
        expected_det = Matrix(get_exercise(planned)['matrices']['A']).det()
        session = client.post('/api/sessions', headers=headers, json={'exercise_id':planned,'steps':[f'det(A) = {expected_det}']}).json()
        generated = client.post('/api/sessions/'+session['id']+'/variant', headers=headers).json()
        with app.state.db() as db:
            value = db.get(Variant, generated['id'])
            expected = value.payload['answer']
        assert client.post('/api/variants/'+generated['id']+'/answer', headers=headers, json={'answer':str(expected)}).json()['correct']
        state = client.get('/api/exam', headers=headers).json()
        assert state['evidence']['determinant']['independent'] == 1
        assert state['due'] == []
        assert next(t for t in state['plan']['tasks'] if t['id']=='independent:determinant')['done']
        with app.state.db() as db:
            db.get(Variant, generated['id']).due_at = now()-timedelta(seconds=1)
            db.commit()
        state = client.get('/api/exam', headers=headers).json()
        assert state['due'][0]['action'] == {'kind':'retest','id':generated['id']}
        retest = client.post('/api/variants/'+generated['id']+'/retest', headers=headers).json()
        state = client.get('/api/exam', headers=headers).json()
        assert state['due'][0]['action'] == {'kind':'variant','id':retest['id']}
        with app.state.db() as db:
            db.get(Variant, retest['id']).completed = True
            db.get(Variant, retest['id']).first_correct = True
            db.commit()
        state = client.get('/api/exam', headers=headers).json()
        assert state['due'] == [] and state['evidence']['determinant']['retest'] == 1


def test_budget_reserves_completed_retests_and_replan_uses_completion_day(tmp_path):
    app = create_app(tmp_path, testing=True)
    with TestClient(app) as client:
        headers, owner = identity(client)
        client.post('/api/exam/plan', headers=headers, json={**plan_body(),'daily_minutes':20})
        client.post('/api/exam/acknowledge', headers=headers, json={'expected_version':1,'task_id':'read:determinant','done':True})
        session = client.post('/api/sessions', headers=headers, json={'exercise_id':'det-01','steps':['det(A) = 5']}).json()
        from coach.engine import generate_variant
        with app.state.db() as db:
            row = db.get(StudyPlan, owner)
            # Simulate an overdue reading item completed today; don't debit yesterday.
            row.tasks = [{**t,'date':(local_day()-timedelta(days=1)).isoformat()} if t['id']=='read:determinant' else t for t in row.tasks]
            db.add(Variant(owner_id=owner,session_id=session['id'],key='retest:'+session['id'],payload=generate_variant('det-01'),
                           is_retest=True,completed=True,first_correct=True,submissions=[{'correct':True,'at':now().isoformat()+'Z','response':'5'}]))
            db.commit()
        state = client.get('/api/exam', headers=headers).json()
        assert state['spent_today'] == 23  # reading 5 + written work 10 + retest 8
        moved = client.post('/api/exam/plan', headers=headers, json={**plan_body(),'daily_minutes':20,'expected_version':2}).json()
        assert moved['spent_today'] == 23
        assert next(t for t in moved['plan']['tasks'] if t['id']=='read:determinant')['date'] == local_day().isoformat()
        assert not any(t['date'] == local_day().isoformat() and not t['done'] for t in moved['plan']['tasks'])
        before = moved['spent_today']
        # Reading an already-verified session must not move its completion timestamp.
        with app.state.db() as db:
            db.get(LearningSession, session['id']).updated_at = now()+timedelta(days=1)
            db.commit()
        assert client.get('/api/exam', headers=headers).json()['spent_today'] == before
