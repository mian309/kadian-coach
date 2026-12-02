from collections import Counter
from copy import deepcopy
from datetime import timedelta

import pytest
import sympy as sp
from fastapi.testclient import TestClient
from sqlalchemy import select

from coach.app import create_app
from coach.course_catalog import CHAPTERS, TOPICS, LEGACY_TOPICS
from coach.course_content import COURSE_QUESTIONS
from coach.curriculum import get_exercise
from coach.exam import local_day
from coach.exam_content import FORMS
from coach.storage import ExamAttempt, ExamPaper, Variant, now


def identity(client):
    result = client.post('/api/auth/guest', json={}).json()
    return {'Authorization': 'Bearer ' + result['token']}, result['user']['id']


def new_plan(client, headers, scope, **changes):
    body = dict(expected_version=0, exam_date=(local_day()+timedelta(days=29)).isoformat(), daily_minutes=30, scope=scope)
    return client.post('/api/exam/plan', headers=headers, json={**body, **changes})


def submit(client, headers, draft, app, *, wrong=False):
    with app.state.db() as db:
        paper = db.get(ExamPaper, draft['id'])
        questions = paper.questions if paper else FORMS[draft['form']]
        answers = {q['id']: {'choice': (q['correct'] + int(wrong)) % 4, 'confidence':'sure'} for q in questions}
    result = client.put('/api/exam/attempts/' + draft['id'], headers=headers,
        json={'expected_version': draft['version'], 'answers':answers, 'submit':True})
    assert result.status_code == 200, result.text
    return result.json()


def test_course_api_has_complete_safe_content(tmp_path):
    with TestClient(create_app(tmp_path, testing=True)) as client:
        metadata = client.get('/api/course').json()
        assert len(metadata['chapters']) == 6 and len(metadata['topics']) == 17
        assert metadata['exercise_count'] == 72 and metadata['diagnostic_question_count'] == 68
        exercises = client.get('/api/exercises').json()
        assert len(exercises) == 72
        for exercise in exercises:
            assert exercise['chapter_id'] in {c['id'] for c in CHAPTERS}
            assert not any(key in exercise for key in ('answer','_check','correct'))
        knowledge = client.get('/api/knowledge').json()
        assert len(knowledge) == 17
        assert sum('course' in card for card in knowledge) == 12
        assert all(card['prerequisites'] == TOPICS[card['id']]['prerequisites'] for card in knowledge)


@pytest.mark.parametrize('scope', [[], ['alien'], ['eigenvalues','eigenvalues'], list(TOPICS)+['rank']])
def test_reject_bad_check_scope(tmp_path, scope):
    with TestClient(create_app(tmp_path, testing=True)) as client:
        headers, _ = identity(client)
        assert client.post('/api/exam/attempts',headers=headers,json={'scope':scope}).status_code == 422


def test_full_paper_snapshot_keeps_questions_answers_and_scope_stable(tmp_path, monkeypatch):
    app = create_app(tmp_path, testing=True)
    with TestClient(app) as client:
        headers, _ = identity(client)
        draft = client.post('/api/exam/attempts', headers=headers, json={'scope':list(TOPICS)}).json()
        assert len(draft['questions']) == 34 and len(draft['scope']) == 17
        assert Counter(q['concept_id'] for q in draft['questions']) == {key:2 for key in TOPICS}
        assert all(set(q) == {'id','concept_id','prompt','options'} for q in draft['questions'])
        replacement = deepcopy(COURSE_QUESTIONS['A'])
        replacement[0]['prompt'] = 'A later content revision'
        replacement[0]['correct'] = (replacement[0]['correct']+1)%4
        monkeypatch.setitem(COURSE_QUESTIONS, 'A', replacement)
        resumed = client.get('/api/exam',headers=headers).json()['draft']
        assert resumed['questions'] == draft['questions']
        assert 'correct' not in str(client.get('/api/export',headers=headers).json()['exam_review']['attempts'][0]['questions'])
        result = submit(client, headers, draft, app)
        assert result['report']['correct'] == 34
        assert result['questions'] == draft['questions']
        second = client.post('/api/exam/attempts', headers=headers,json={'scope':['eigenvalues']}).json()
        assert second['form'] == 'B' and len(second['questions']) == 2


def test_legacy_unsnapshotted_draft_resumes_with_original_ten_questions(tmp_path):
    app = create_app(tmp_path, testing=True)
    with TestClient(app) as client:
        headers, owner = identity(client)
        with app.state.db() as db:
            row = ExamAttempt(owner_id=owner, active_key=owner, form='B', answers={'b1':{'choice':0,'confidence':'guess'}})
            db.add(row); db.commit(); draft_id = row.id
        conflict = client.post('/api/exam/attempts', headers=headers,json={'scope':['eigenvalues']})
        assert conflict.status_code == 409
        draft = client.post('/api/exam/attempts',headers=headers).json()
        assert draft['id'] == draft_id and len(draft['questions']) == 10 and draft['answers']['b1']['confidence'] == 'guess'
        assert set(draft['scope']) == set(LEGACY_TOPICS)
        assert submit(client, headers, draft, app)['report']['correct'] == 10


def test_scoped_partial_save_cancel_cas_owner_and_cascade(tmp_path):
    app = create_app(tmp_path, testing=True)
    with TestClient(app) as client:
        headers, owner = identity(client); other, _ = identity(client)
        draft = client.post('/api/exam/attempts',headers=headers,json={'scope':['eigenvalues','eigenvectors']}).json()
        path = '/api/exam/attempts/' + draft['id']
        assert client.post('/api/exam/attempts',headers=headers,json={'scope':['rank']}).status_code == 409
        assert client.request('DELETE',path,headers=other,json={'expected_version':1}).status_code == 404
        first = {draft['questions'][0]['id']:{'choice':1,'confidence':'unsure'}}
        assert client.put(path,headers=headers,json={'expected_version':1,'answers':first,'submit':True}).status_code == 422
        saved = client.put(path,headers=headers,json={'expected_version':1,'answers':first}).json()
        assert saved['version'] == 2 and saved['answers'] == first
        assert client.request('DELETE',path,headers=headers,json={'expected_version':1}).status_code == 409
        assert client.request('DELETE',path,headers=headers,json={'expected_version':2}).status_code == 200
        with app.state.db() as db: assert db.get(ExamPaper, draft['id']) is None
        fresh = client.post('/api/exam/attempts',headers=headers,json={'scope':['rank']}).json()
        result = submit(client,headers,fresh,app)
        assert client.request('DELETE','/api/exam/attempts/'+fresh['id'],headers=headers,json={'expected_version':result['version']}).status_code == 409
        assert client.request('DELETE','/api/account',headers=headers,json={'account_id':owner}).status_code == 200
        with app.state.db() as db: assert db.get(ExamPaper,fresh['id']) is None


def test_six_chapter_plan_obeys_prerequisites_budget_and_check_scope(tmp_path):
    app = create_app(tmp_path, testing=True)
    with TestClient(app) as client:
        headers, _ = identity(client)
        response = new_plan(client,headers,list(reversed(TOPICS)))
        assert response.status_code == 200, response.text
        plan = response.json()['plan']; tasks = plan['tasks']
        assert len(tasks) == 74 and plan['prerequisite_gaps'] == []
        order = [t['concept_id'] for t in tasks if t['kind'] == 'read']
        for key, topic in TOPICS.items():
            assert all(order.index(p) < order.index(key) for p in topic['prerequisites'])
        totals = Counter()
        for task in tasks:
            assert task['date'] is not None
            totals[task['date']] += task['minutes']
        assert sum(totals.values()) == 493 and max(totals.values()) <= 30
        checks = [t for t in tasks if t['kind'] == 'check']
        assert len(checks) == 6
        scope = checks[0]['action']['scope']
        draft = client.post('/api/exam/attempts',headers=headers,json={'scope':scope}).json()
        submit(client,headers,draft,app)
        updated = client.get('/api/exam',headers=headers).json()['plan']
        assert [t['id'] for t in updated['tasks'] if t['done']] == [checks[0]['id']]
        changed = new_plan(client,headers,list(TOPICS),expected_version=1).json()['plan']
        assert [t['id'] for t in changed['tasks'] if t['done']] == [checks[0]['id']]


def test_missing_prerequisites_are_explained_without_expanding_scope(tmp_path):
    with TestClient(create_app(tmp_path, testing=True)) as client:
        headers, _ = identity(client)
        plan = new_plan(client,headers,['diagonalization']).json()['plan']
        assert plan['scope'] == ['diagonalization'] and len(plan['tasks']) == 5
        assert plan['prerequisite_gaps'] == [{'id':'diagonalization','needs':TOPICS['diagonalization']['prerequisites']}]
        check = plan['tasks'][-1]
        assert check['minutes'] == 2 and check['action']['scope'] == ['diagonalization']


def test_latest_per_topic_results_survive_other_chapter_checks(tmp_path):
    app = create_app(tmp_path, testing=True)
    with TestClient(app) as client:
        headers, _ = identity(client)
        for key, wrong in [('positive-definite',True), ('rank',False)]:
            draft = client.post('/api/exam/attempts',headers=headers,json={'scope':[key]}).json()
            submit(client,headers,draft,app,wrong=wrong)
        plan = new_plan(client,headers,['rank','positive-definite']).json()['plan']
        assert plan['tasks'][0]['concept_id'] == 'positive-definite'
        assert '有把握' in plan['tasks'][0]['reason']


def test_new_exercise_variant_and_retest_flow_private_and_counted(tmp_path):
    app = create_app(tmp_path, testing=True)
    with TestClient(app) as client:
        headers, _ = identity(client); other, _ = identity(client)
        new_plan(client,headers,['eigenvectors'])
        exercise = get_exercise('eigenvectors-01')
        check = exercise['_check']; a = sp.Matrix(check['matrices']['A']); lam = check['parameters']['eigenvalue']
        vector = (a-lam*sp.eye(a.rows)).nullspace()[0] * 3
        session = client.post('/api/sessions',headers=headers,json={'exercise_id':exercise['id'],'steps':[f"{check['target']}={vector.tolist()}"]}).json()
        assert session['diagnosis']['status'] == 'verified'
        variant = client.post('/api/sessions/'+session['id']+'/variant',headers=headers).json()
        assert 'answer' not in variant and '_check' not in str(variant)
        with app.state.db() as db:
            expected = db.get(Variant,variant['id']).payload['answer']
            a = sp.Matrix(expected['matrices']['A']); lam = expected['parameters']['eigenvalue']
            vector = -2*(a-lam*sp.eye(a.rows)).nullspace()[0]
        path = '/api/variants/'+variant['id']+'/answer'
        assert client.post(path,headers=other,json={'answer':str(vector.tolist())}).status_code == 404
        assert client.post(path,headers=headers,json={'answer':str(vector.tolist())}).json()['correct']
        state = client.get('/api/exam',headers=headers).json()
        assert state['evidence']['eigenvectors']['independent'] == 1
        assert next(t for t in state['plan']['tasks'] if t['kind']=='independent')['done']
        with app.state.db() as db:
            db.get(Variant,variant['id']).due_at=now()-timedelta(seconds=1); db.commit()
        assert client.get('/api/exam',headers=headers).json()['due'][0]['concept_id'] == 'eigenvectors'
        retest = client.post('/api/variants/'+variant['id']+'/retest',headers=headers).json()
        assert retest['is_retest'] and 'answer' not in retest


def test_expired_attempt_also_removes_private_snapshot(tmp_path):
    app = create_app(tmp_path, testing=True)
    with TestClient(app) as client:
        headers, _ = identity(client)
        draft = client.post('/api/exam/attempts',headers=headers,json={'scope':['orthogonality']}).json()
        with app.state.db() as db:
            db.get(ExamAttempt,draft['id']).updated_at=now()-timedelta(days=31); db.commit()
        app.state.cleanup()
        with app.state.db() as db:
            assert db.get(ExamAttempt,draft['id']) is None
            assert db.get(ExamPaper,draft['id']) is None
