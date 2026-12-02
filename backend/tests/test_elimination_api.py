from fastapi.testclient import TestClient
from coach.app import create_app


def test_elimination_api_requires_identity_and_replays_only_known_tasks(tmp_path):
    with TestClient(create_app(data_dir=tmp_path, testing=True)) as client:
        assert client.post('/api/elimination', json={'task_id':'unique'}).status_code == 401
        token = client.post('/api/auth/guest', json={}).json()['token']
        headers = {'Authorization':'Bearer '+token}
        tasks = client.get('/api/elimination/tasks', headers=headers).json()
        assert len(tasks) == 4 and all('matrix' in task for task in tasks)
        result = client.post('/api/elimination', headers=headers, json={'task_id':'unique','operation':{'kind':'add','target':1,'source':0,'factor':'-2'},'row_result':['0','1','2']})
        assert result.status_code == 200 and result.json()['accepted']
        assert client.post('/api/elimination', headers=headers, json={'task_id':'unknown'}).status_code == 400
        assert client.post('/api/elimination', headers=headers, json={'task_id':'unique','history':[{'kind':'scale','target':0,'factor':'0'}]}).status_code == 400
        assert client.post('/api/elimination', headers=headers, json={'task_id':'unique','history':[{'kind':'swap','target':0,'source':1}]*41}).status_code == 422
        assert client.get('/api/sessions', headers=headers).json() == []
