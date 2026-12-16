import json
from concurrent.futures import ThreadPoolExecutor

import httpx
import pytest
from coach.app import create_app
from fastapi.testclient import TestClient

PATH = '/api/ai-review'
FAKE = 'unit-test-placeholder-for-a-mocked-transport'
FEEDBACK = {
    'strength': '有具体例子。',
    'issue': '只验证了一个方向。',
    'next_step': '反向假设存在零空间非零向量。',
    'explanation': '从正定定义推出矛盾。',
}


@pytest.fixture
def setup(tmp_path, monkeypatch):
    monkeypatch.setenv('KADIAN_CLOUD_REVIEW', '1')
    monkeypatch.setenv('UNIPORT_API_KEY', FAKE)
    monkeypatch.setenv('KADIAN_REVIEW_MODEL', 'deepseek-v4-flash')
    monkeypatch.setenv('KADIAN_REVIEW_DAILY_LIMIT', '20')
    captured = []

    def mock_call(request):
        captured.append(request)
        return httpx.Response(
            200, json={'choices': [{'message': {'content': json.dumps(dict(FEEDBACK, score=10))}}]}
        )

    original = httpx.Client.send

    def send(self, request, *args, **kwargs):
        if request.url.host == 'testserver':
            return original(self, request, *args, **kwargs)
        return mock_call(request)

    monkeypatch.setattr(httpx.Client, 'send', send)
    with TestClient(create_app(tmp_path, testing=True)) as c:

        def guest():
            return {
                'Authorization': 'Bearer '
                + c.post('/api/auth/guest', json={'name': '不要发送的用户名'}).json()['token']
            }

        c.headers.update(guest())
        a = c.post('/api/assessments', json={'pack_id': 'mock-a'}).json()
        url = '/api/assessments/' + a['id']
        graded = c.put(
            url,
            json={
                'version': 1,
                'answers': {'17': {'work': '学生证明片段'}, '12': {'work': '其他题目草稿'}},
                'submit': True,
            },
        ).json()
        body = {
            'source': 'assessment',
            'id': a['id'],
            'version': graded['version'],
            'question': 17,
            'consent': True,
        }
        yield c, body, url, captured, guest


@pytest.mark.parametrize(
    'name,value', [('KADIAN_CLOUD_REVIEW', '0'), ('UNIPORT_API_KEY', ''), ('KADIAN_REVIEW_MODEL', 'bogus')]
)
def test_unconfigured_or_disabled_never_sends(setup, monkeypatch, name, value):
    c, body, _, calls, _ = setup
    monkeypatch.setenv(name, value)
    assert not c.get(PATH).json()['available']
    assert c.post(PATH, json=body).status_code == 503
    assert not calls


def test_only_authorized_explicit_confirmed_single_question_and_no_keys_in_responses(setup):
    c, body, url, calls, guest = setup
    for payload in [
        {**body, 'consent': False},
        {**body, 'question': 18},
        {**body, 'messages': []},
        {k: v for k, v in body.items() if k != 'consent'},
    ]:
        assert c.post(PATH, json=payload).status_code == 422
    assert c.post(PATH, json=body, headers=guest()).status_code == 404
    assert c.post(PATH, json={**body, 'version': 1}).status_code == 409
    a = c.post('/api/assessments', json={'pack_id': 'mock-b'}).json()
    assert c.post(PATH, json={**body, 'id': a['id'], 'version': 1}).status_code == 409
    assert c.post(PATH, json={**body, 'question': 13}).status_code == 422
    before = c.get(url).json()['report']
    assert not calls
    assert c.get(PATH).json()['remaining'] == 1
    r = c.post(PATH, json=body)
    assert r.status_code == 200, r.text
    assert r.json()['feedback'] == FEEDBACK and FAKE not in r.text and 'score' not in r.text
    assert len(calls) == 1 and str(calls[0].url) == 'https://api.uniportai.com/v1/chat/completions'
    raw = calls[0].content.decode()
    assert '学生证明片段' in raw and '其他题目草稿' not in raw and '不要发送的用户名' not in raw
    assert body['id'] not in raw and FAKE not in raw and calls[0].headers['Authorization'] == 'Bearer ' + FAKE
    assert c.get(url).json()['report'] == before
    assert '学生证明片段' in c.get('/api/export').text and '有具体例子' not in c.get('/api/export').text
    assert c.get(PATH).json()['remaining'] == 0
    assert c.post(PATH, json=body).status_code == 429 and len(calls) == 1


def test_optional_cloud_receives_only_current_method_observation_and_never_probe_or_feedback(setup):
    c, _, _, calls, _ = setup
    record = c.post('/api/sessions', json={'exercise_id':'det-04', 'steps':['det(A)=4*3+2*0=12']}).json()
    c.post('/api/sessions/'+record['id']+'/coach',json={'version':0,'revision':0,'reply':'14'}).raise_for_status()
    assert not calls
    c.post(PATH, json={'source':'session','id':record['id'],'question':0,'version':0,'consent':True}).raise_for_status()
    raw = calls[0].content.decode()
    assert record['diagnosis']['coach']['detail'] in raw
    assert 'first_correct' not in raw and '左下角改成' not in raw and 'reply' not in raw


def test_legacy_submission_has_no_automatic_cloud_request(setup):
    c, _, _, calls, _ = setup
    record = c.post(
        '/api/sessions', json={'exercise_id': 'det-01', 'steps': ['先展开第一行', 'det(A)=11']}
    ).json()
    payload = {
        'source': 'session',
        'id': record['id'],
        'version': record['revision_count'],
        'question': 0,
        'consent': True,
    }
    assert record['diagnosis']['first_issue'] == 1 and not calls
    assert c.post(PATH, json={**payload, 'version': 100}).status_code == 409
    assert c.post(PATH, json=payload).status_code == 200
    raw = calls[0].content.decode()
    assert 'det(A)=11' in raw and 'upload_id' not in raw and 'image' not in raw
    assert c.get('/api/sessions/' + record['id']).json()['diagnosis'] == record['diagnosis']


@pytest.mark.parametrize('error', ['timeout', 'malformed', 'oversize', 'payment', 'empty', 'unicode'])
def test_gateway_unavailable_keeps_score_and_never_echoes_provider_errors(setup, monkeypatch, error):
    c, body, url, _, _ = setup

    def bad(self, request, **kwargs):
        if request.url.host == 'testserver':
            return original(self, request, **kwargs)
        if error == 'timeout':
            raise httpx.ReadTimeout(FAKE)
        if error == 'payment':
            return httpx.Response(402, text=FAKE)
        if error == 'oversize':
            return httpx.Response(200, text=FAKE * 2000)
        if error == 'unicode':
            text = json.dumps(dict(FEEDBACK, issue=chr(0xD800)))
            return httpx.Response(200, json={'choices': [{'message': {'content': text}}]})
        if error == 'empty':
            return httpx.Response(200, json={'choices': [{'message': {'content': '{}'}}]})
        return httpx.Response(200, text=FAKE)

    original = httpx.Client.send
    monkeypatch.setattr(httpx.Client, 'send', bad)
    response = c.post(PATH, json=body)
    assert response.status_code == 502
    assert FAKE not in response.text and c.get(url).json()['report']['manual'] == 12


def test_atomic_global_quota(setup, monkeypatch):
    c, body, _, calls, guest = setup
    other = guest()
    record = c.post(
        '/api/sessions', headers=other, json={'exercise_id': 'det-01', 'steps': ['det(A)=5']}
    ).json()
    payload = {'source': 'session', 'id': record['id'], 'version': 0, 'question': 0, 'consent': True}
    monkeypatch.setenv('KADIAN_REVIEW_DAILY_LIMIT', '1')

    def ask(i):
        return c.post(PATH, json=payload if i else body, headers=other if i else {}).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(ask, range(2))) == [200, 429]
    assert len(calls) == 1 and c.get(PATH, headers=other).json()['remaining'] == 0
