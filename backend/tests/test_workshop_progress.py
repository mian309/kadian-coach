from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from fastapi.testclient import TestClient
from sqlalchemy import select
from coach.app import create_app
from coach.storage import database, WorkshopProgress, now


def identity(client):
    return {'Authorization':'Bearer '+client.post('/api/auth/guest',json={}).json()['token']}


def command(client, headers, version=0, **changes):
    payload={'task_id':'unique','mode':'guided','expected_version':version,'action':'step','operation':{'kind':'add','target':1,'source':0,'factor':'-2'},'row_result':['0','1','2']}
    payload.update(changes)
    return client.post('/api/elimination/progress',headers=headers,json=payload)


def test_saved_progress_survives_reopening_and_is_private(tmp_path):
    with TestClient(create_app(tmp_path,testing=True)) as client:
        alice,bob=identity(client),identity(client)
        saved=command(client,alice).json()
        assert saved['accepted'] and saved['version']==1 and saved['saved_at']
        assert client.get('/api/elimination/progress/unique',headers=bob).json()['history']==[]
        assert client.get('/api/elimination/progress',headers=bob).json()==[]
        assert client.get('/api/elimination/progress/unique').status_code==401
    with TestClient(create_app(tmp_path,testing=True)) as client:
        loaded=client.get('/api/elimination/progress/unique',headers=alice).json()
        assert loaded['matrix']==[['1','1','3'],['0','1','2']]
        assert loaded['version']==1 and loaded['stats']['attempts']==1


def test_failed_arithmetic_is_counted_without_saving_wrong_matrix(tmp_path):
    with TestClient(create_app(tmp_path,testing=True)) as client:
        headers=identity(client)
        wrong=command(client,headers,row_result=['0','1','3']).json()
        assert not wrong['accepted'] and wrong['history']==[] and wrong['version']==1
        assert wrong['stats']['errors']['arithmetic']==1
        assert command(client,headers).status_code==409
        correct=command(client,headers,version=1).json()
        assert correct['accepted'] and correct['version']==2 and correct['stats']['attempts']==2


def test_concurrent_first_writes_have_exactly_one_winner(tmp_path):
    with TestClient(create_app(tmp_path,testing=True)) as client:
        headers=identity(client)
        with ThreadPoolExecutor(2) as pool:
            codes=list(pool.map(lambda _: command(client,headers).status_code,range(2)))
        assert sorted(codes)==[200,409]
        loaded=client.get('/api/elimination/progress/unique',headers=headers).json()
        assert len(loaded['history'])==1 and loaded['version']==1


def test_hint_undo_reset_and_mode_separation(tmp_path):
    with TestClient(create_app(tmp_path,testing=True)) as client:
        headers=identity(client)
        hinted=command(client,headers,action='hint',operation=None).json()
        assert hinted['stats']['hints_used']==1 and hinted['next_hint']
        saved=command(client,headers,version=1).json()
        undone=command(client,headers,version=2,action='undo',operation=None).json()
        assert undone['history']==[] and undone['stats']['attempts']==1
        reset=command(client,headers,version=3,action='reset',operation=None).json()
        assert reset['stats']['attempts']==reset['stats']['hints_used']==0 and reset['version']==4
        challenge=client.get('/api/elimination/progress/unique?mode=independent',headers=headers).json()
        assert challenge['matrix']!=reset['matrix'] and challenge['version']==0 and challenge['next_hint'] is None
        assert command(client,headers,mode='independent',action='hint',operation=None).status_code==400
        assert command(client,headers,mode='independent',demonstrate=True).status_code==400
        assert command(client,headers,history=[]).status_code==422


def test_progress_export_and_account_deletion(tmp_path):
    with TestClient(create_app(tmp_path,testing=True)) as client:
        headers=identity(client);command(client,headers)
        data=client.get('/api/export',headers=headers).json()
        assert len(data['workshop_progress'])==1 and data['workshop_progress'][0]['history']
        assert client.request('DELETE','/api/account',headers=headers,json={'account_id':data['user']['id']}).status_code==200
    engine,factory=database(tmp_path)
    with factory() as db: assert not list(db.scalars(select(WorkshopProgress)))
    engine.dispose()


def test_cleanup_uses_last_update_not_creation_time(tmp_path):
    with TestClient(create_app(tmp_path,testing=True)) as client:
        headers=identity(client);command(client,headers)
    engine,factory=database(tmp_path)
    with factory() as db:
        row=db.scalar(select(WorkshopProgress));row.created_at=now()-timedelta(days=40);db.commit()
    engine.dispose()
    with TestClient(create_app(tmp_path,testing=True)) as client:
        assert client.get('/api/elimination/progress/unique',headers=headers).json()['version']==1
    engine,factory=database(tmp_path)
    with factory() as db:
        row=db.scalar(select(WorkshopProgress));row.updated_at=now()-timedelta(days=31);db.commit()
    engine.dispose()
    with TestClient(create_app(tmp_path,testing=True)) as client:
        client.app.state.cleanup()
        assert client.get('/api/elimination/progress/unique',headers=headers).json()['version']==0


def test_concurrent_updates_and_challenge_completion(tmp_path):
    from coach.elimination import evaluate, apply_operation, display
    from fractions import Fraction
    with TestClient(create_app(tmp_path,testing=True)) as client:
        headers=identity(client);command(client,headers)
        with ThreadPoolExecutor(2) as pool:
            codes=list(pool.map(lambda _: command(client,headers,version=1,action='undo',operation=None).status_code,range(2)))
        assert sorted(codes)==[200,409]
        for task,classification in [('unique','unique'),('infinite','infinite'),('none','none'),('swap','unique')]:
            state=client.get(f'/api/elimination/progress/{task}?mode=independent',headers=headers).json()
            for _ in range(20):
                if state['summary']['is_reduced']: break
                op=evaluate('challenge-'+task,state['history'])['next_hint']['operation']
                matrix=[[Fraction(value) for value in row] for row in state['matrix']]
                proposed,_=apply_operation(matrix,op)
                state=command(client,headers,version=state['version'],task_id=task,mode='independent',operation=op,row_result=display(proposed)[op['target']]).json()
                assert state['accepted'] and state['next_hint'] is None and state['assisted_steps']==0
            assert state['summary']['classification']==classification
        assert state['summary']['solution']==['3','1','2']
