from datetime import datetime, timedelta
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from coach.app import create_app
from coach.exam import local_day
from coach.storage import StudyPlan, ExamPaper, ExamAttempt

def identity(client):
    auth=client.post('/api/auth/guest',json={}).json()
    return {'Authorization':'Bearer '+auth['token']},auth['user']['id']

def plan(client,headers,version=0):
    response=client.post('/api/exam/plan',headers=headers,json={'expected_version':version,'exam_date':(local_day()+timedelta(days=7)).isoformat(),'daily_minutes':30,'scope':['determinant']})
    assert response.status_code==200,response.text
    return response.json()

def test_new_plan_targets_recent_error_and_keeps_assignment_on_replan(tmp_path):
    app=create_app(tmp_path,testing=True)
    with TestClient(app) as client:
        headers,owner=identity(client)
        client.post('/api/sessions',headers=headers,json={'exercise_id':'det-02','steps':['det(A)=999']})
        first=plan(client,headers)
        practice=next(t for t in first['plan']['tasks'] if t['kind']=='exercise')
        assert practice['exercise_id']=='det-02' and practice['action']=={'kind':'exercise','id':'det-02'}
        # Another exercise can be correct without completing the planned exercise.
        client.post('/api/sessions',headers=headers,json={'exercise_id':'det-01','steps':['det(A)=5']})
        assert not next(t for t in client.get('/api/exam',headers=headers).json()['plan']['tasks'] if t['kind']=='exercise')['done']
        client.post('/api/sessions',headers=headers,json={'exercise_id':'det-03','steps':['det(A)=999']})
        moved=plan(client,headers,1)
        assert {t['exercise_id'] for t in moved['plan']['tasks'] if t['kind'] in ('exercise','independent')}=={'det-02'}
        # Removing new metadata simulates an old v1.9 task and preserves its old first exercise.
        with app.state.db() as db:
            row=db.get(StudyPlan,owner);row.tasks=[{k:v for k,v in t.items() if k not in ('exercise_id','selection_reason')} for t in row.tasks];db.commit()
        legacy=plan(client,headers,2)
        assert {t['exercise_id'] for t in legacy['plan']['tasks'] if t['kind'] in ('exercise','independent')}=={'det-01'}

def test_selected_practice_and_independent_are_bound_to_same_exercise(tmp_path):
    from coach.curriculum import get_exercise
    import sympy as sp
    with TestClient(create_app(tmp_path,testing=True)) as client:
        headers,_=identity(client)
        client.post('/api/sessions',headers=headers,json={'exercise_id':'det-02','steps':['det(A)=999']})
        plan(client,headers)
        result=sp.Matrix(get_exercise('det-02')['matrices']['A']).det()
        session=client.post('/api/sessions',headers=headers,json={'exercise_id':'det-02','steps':[f'det(A)={result}']}).json()
        dashboard=client.get('/api/exam',headers=headers).json()
        assert next(t for t in dashboard['plan']['tasks'] if t['kind']=='exercise')['done']
        assert next(t for t in dashboard['plan']['tasks'] if t['kind']=='independent')['action']=={'kind':'generate','id':session['id']}

def test_remediation_private_and_ignores_unsubmitted_answers(tmp_path):
    app=create_app(tmp_path,testing=True)
    with TestClient(app) as client:
        alice,_=identity(client);bob,_=identity(client)
        draft=client.post('/api/exam/attempts',headers=alice,json={'scope':['eigenvalues']}).json()
        assert client.get('/api/exam',headers=alice).json()['remediation']['attempt_count']==0
        with app.state.db() as db: qs=db.get(ExamPaper,draft['id']).questions
        answers={q['id']:{'choice':(q['correct']+1)%4,'confidence':'sure'} for q in qs}
        client.put('/api/exam/attempts/'+draft['id'],headers=alice,json={'expected_version':1,'answers':answers,'submit':True})
        state=client.get('/api/exam',headers=alice).json()['remediation']
        assert state['counts']['confident_error']==2 and len(state['items'])==2
        assert state['topics'][0]['id']=='eigenvalues'
        assert client.get('/api/exam',headers=bob).json()['remediation']['items']==[]
        assert client.get('/api/exam').status_code==401

def test_public_deeper_knowledge_is_complete_and_separate_from_private_results(tmp_path):
    with TestClient(create_app(tmp_path,testing=True)) as client:
        catalog=client.get('/api/course').json()
        assert len(catalog['misconceptions'])==17 and len(catalog['synthesis_cases'])==6
        ids={case['id'] for case in catalog['synthesis_cases']}
        for card in client.get('/api/knowledge').json():
            assert card['misconception']==catalog['misconceptions'][card['id']]
            assert set(card['synthesis_ids'])<=ids
        assert 'remediation' not in catalog

@pytest.mark.parametrize(('microsecond','expected_count'), [(200000,0),(400000,0),(800000,1)])
def test_first_answer_order_within_same_second_is_preserved(tmp_path,monkeypatch,microsecond,expected_count):
    from coach.storage import Variant
    app=create_app(tmp_path,testing=True)
    with TestClient(app) as client:
        headers,_=identity(client)
        session=client.post('/api/sessions',headers=headers,json={'exercise_id':'det-01','steps':['det(A)=5']}).json()
        variant=client.post('/api/sessions/'+session['id']+'/variant',headers=headers).json()
        draft=client.post('/api/exam/attempts',headers=headers,json={'scope':['determinant']}).json()
        with app.state.db() as db:
            questions=db.get(ExamPaper,draft['id']).questions
            answer=db.get(Variant,variant['id']).payload['answer']
        answers={q['id']:{'choice':(q['correct']+1)%len(q['options']),'confidence':'sure'} for q in questions}
        assert client.put('/api/exam/attempts/'+draft['id'],headers=headers,json={'expected_version':1,'answers':answers,'submit':True}).status_code==200
        with app.state.db() as db:
            db.get(ExamAttempt,draft['id']).updated_at=datetime(2026,12,3,0,0,0,400000)
            db.commit()
        submitted_at=datetime(2026,12,3,0,0,0,microsecond)
        monkeypatch.setattr('coach.app.now',lambda:submitted_at)
        response=client.post('/api/variants/'+variant['id']+'/answer',headers=headers,json={'answer':str(answer)})
        assert response.status_code==200 and response.json()['first_correct'] is True
        topic=client.get('/api/exam',headers=headers).json()['remediation']['topics'][0]
        assert topic['independent_after']==expected_count
