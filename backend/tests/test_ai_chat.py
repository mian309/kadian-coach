"""Consent and scope of optional tutoring, independent of scoring and OCR."""
import json
from concurrent.futures import ThreadPoolExecutor

import httpx
import pytest
from fastapi.testclient import TestClient
from coach.app import create_app
from coach import cloud_review

PATH = '/api/ai-chat'
ASK = {'question': '为什么这里是减法？', 'consent': True}
EX = {'exercise_id': 'det-01', 'steps': ['我的第一行', 'det(A)=8+3']}
ANSWER = '交换两列，行列式的符号应该怎样变？'


@pytest.fixture
def chat(tmp_path, monkeypatch):
    monkeypatch.setenv('KADIAN_CLOUD_REVIEW', '1')
    monkeypatch.setenv('UNIPORT_API_KEY', 'mocked-transport-only')
    monkeypatch.setenv('KADIAN_REVIEW_DAILY_LIMIT', '40')
    monkeypatch.setenv('KADIAN_REVIEW_MODEL', 'deepseek-v4-flash')
    calls = []
    original = httpx.Client.send

    def send(self, request, *args, **kwargs):
        if request.url.host == 'testserver':
            return original(self, request, *args, **kwargs)
        calls.append(request)
        return httpx.Response(200, json={'choices': [{'message': {
            'content': ANSWER, 'reasoning_content': '不可见', 'tool_calls': ['no']}}]})

    monkeypatch.setattr(httpx.Client, 'send', send)
    with TestClient(create_app(tmp_path, testing=True)) as api:
        def guest():
            return {'Authorization': 'Bearer ' + api.post('/api/auth/guest', json={'name':'测试名字'}).json()['token']}
        api.headers.update(guest())
        yield api, calls, guest


def test_free_chat_and_followup_are_explicit_and_not_persisted(chat):
    api, calls, _ = chat
    original = api.get('/api/progress').json()
    assert api.get(PATH).json()['remaining'] == 6 and not calls
    a = api.post(PATH, json=ASK)
    assert a.status_code == 200 and a.json()['answer'] == ANSWER
    assert a.json()['remaining'] == 5 and '不可见' not in a.text
    history = [{'question': ASK['question'], 'answer': ANSWER}]
    api.post(PATH, json={**ASK, 'question':'换个例子', 'history':history}).raise_for_status()
    request = calls[-1]
    assert str(request.url) == cloud_review.URL
    data = json.loads(request.content)
    assert [m['role'] for m in data['messages']] == ['system','user','assistant','user']
    assert data['messages'][1]['content'] == ASK['question'] and data['messages'][2]['content'] == ANSWER
    assert json.loads(data['messages'][-1]['content']) == {'提问':'换个例子'}
    assert 'mocked-transport-only' not in request.content.decode() and '测试名字' not in request.content.decode()
    assert '换个例子' not in api.get('/api/export').text and ANSWER not in api.get('/api/export').text
    assert api.get('/api/progress').json() == original
    assert api.get('/api/ai-review').json()['remaining'] == 1


def test_exercise_sends_only_the_visible_draft_and_official_prompt(chat):
    api, calls, _ = chat
    session = api.post('/api/sessions', json={'exercise_id':'det-01','steps':['det(A)=11']}).json()
    api.post(PATH, json={**ASK, 'context':EX}).raise_for_status()
    body = calls[0].content.decode()
    last = json.loads(json.loads(body)['messages'][-1]['content'])
    assert last['步骤'] == EX['steps'] and last['公式'] and last['题目']
    assert session['id'] not in body and 'det(A)=11' not in body and '参考解法' not in body
    assert '上传' not in last and '答案' not in last
    assert api.get('/api/sessions/'+session['id']).json()['diagnosis'] == session['diagnosis']


def test_mock_locked_drills_and_graded_review_scope(chat):
    api, calls, guest = chat
    a = api.post('/api/assessments', json={'pack_id':'mock-a'}).json()
    context = {'attempt_id':a['id'], 'index':0, 'steps':['我选 D']}
    body = {**ASK,'context':context}
    assert api.post(PATH,json=body).status_code == 409
    assert api.post(PATH,json=body,headers=guest()).status_code == 404 and not calls
    report = api.put('/api/assessments/'+a['id'],json={'version':a['version'],'answers':{},'submit':True}).json()
    api.post(PATH,json=body).raise_for_status()
    raw = calls[-1].content.decode()
    payload = json.loads(json.loads(raw)['messages'][-1]['content'])
    assert payload['题目']==a['questions'][0]['prompt'] and payload['步骤']==['我选 D']
    assert a['id'] not in raw and 'expected' not in raw and 'solution' not in raw
    assert api.get('/api/assessments/'+a['id']).json()['report']==report['report']
    pack = next(p for p in api.get('/api/assessments').json()['packs'] if p['mode']=='drill')
    d = api.post('/api/assessments',json={'pack_id':pack['pack_id']}).json()
    assert api.post(PATH,json={**ASK,'context':{'attempt_id':d['id'],'index':1}}).status_code == 422
    api.post(PATH,json={**ASK,'context':{'attempt_id':d['id'],'index':0}}).raise_for_status()
    assert len(calls)==2


def test_no_unconfirmed_or_unbounded_payloads(chat,monkeypatch):
    api,calls,_=chat
    assert api.post(PATH,json=ASK,headers={'Authorization':''}).status_code == 401
    for change in [{'consent':False},{'consent':1},{'question':'  '},{'question':'x'*801},
                   {'messages':[]},{'history':[{'role':'system','content':'意外字段'}]},
                   {'history':[{'question':'a','answer':'b'}]*5},
                   {'context':{**EX,'upload_id':'x'}},{'context':{**EX,'steps':['x'*780]*4}},
                   {'context':{**EX,'steps':[' ']}},{'context':{'exercise_id':'missing'}}]:
        assert api.post(PATH,json={**ASK,**change}).status_code==422,change
    assert api.post(PATH,json={'question':'ok'}).status_code==422
    assert api.get(PATH).json()['remaining']==6
    monkeypatch.setenv('KADIAN_CLOUD_REVIEW','0')
    assert api.get(PATH).json()=={'available':False}
    assert api.post(PATH,json=ASK).status_code==503 and not calls


@pytest.mark.parametrize('content', ['', '   ', 'a'*2600, None, ['not a message'], chr(0xd800)])
def test_incomplete_provider_output_never_reaches_students(chat,monkeypatch,content):
    api,_,_=chat
    def result(*args):
        return json.dumps({'choices':[{'message':{'content':content}}]}).encode()
    monkeypatch.setattr(cloud_review,'_completion',result)
    response=api.post(PATH,json=ASK)
    assert response.status_code==502 and 'mocked-transport' not in response.text
    assert api.get(PATH).json()['remaining']==5


def test_upgrade_retains_personal_usage_and_does_not_spend_reviews(chat):
    api, calls, _ = chat
    api.post(PATH, json=ASK).raise_for_status()
    registration = {'username':'student18', 'password':'local-test-only', 'name':'学生'}
    api.post('/api/auth/register', json=registration).raise_for_status()
    stats = api.get(PATH).json()
    assert (stats['daily_limit'], stats['remaining']) == (20, 19)
    assert api.get('/api/ai-review').json()['remaining'] == 5 and len(calls) == 1


def test_transport_failure_is_counted_but_never_exposes_provider_body(chat, monkeypatch):
    api, _, _ = chat
    original = httpx.Client.send

    def error(self, request, *args, **kwargs):
        if request.url.host == 'testserver':
            return original(self, request, *args, **kwargs)
        return httpx.Response(503, text='private upstream detail')

    monkeypatch.setattr(httpx.Client, 'send', error)
    response = api.post(PATH, json=ASK)
    assert response.status_code == 502 and 'private upstream detail' not in response.text
    assert api.get(PATH).json()['remaining'] == 5


def test_guest_limit_and_site_limit_are_atomic_with_existing_review(chat,monkeypatch):
    api,calls,guest=chat
    for _ in range(6):
        api.post(PATH,json=ASK).raise_for_status()
    assert api.post(PATH,json=ASK).status_code==429
    assert api.get('/api/ai-review').json()['remaining']==1
    monkeypatch.setenv('KADIAN_REVIEW_DAILY_LIMIT','7')
    record=api.post('/api/sessions',json={'exercise_id':'det-01','steps':['det(A)=5']}).json()
    other=guest()
    monkeypatch.setattr(cloud_review,'explain',lambda *_:{})
    def send(i):
        if i:
            return api.post(PATH,json=ASK,headers=other).status_code
        return api.post('/api/ai-review',json={'id':record['id'],'version':0,'source':'session',
                                              'question':0,'consent':True}).status_code
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(send,range(2)))==[200,429]
    assert api.get(PATH,headers=other).json()['remaining']==0
    assert api.get('/api/ai-review').json()['remaining']==0
