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
    record = c.post('/api/sessions', json={'exercise_id': 'det-04', 'steps': ['det(A)=4*3+2*0=12']}).json()
    c.post(
        '/api/sessions/' + record['id'] + '/coach', json={'version': 0, 'revision': 0, 'reply': '14'}
    ).raise_for_status()
    assert not calls
    c.post(
        PATH, json={'source': 'session', 'id': record['id'], 'question': 0, 'version': 0, 'consent': True}
    ).raise_for_status()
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


def _analysis_mock(monkeypatch, **overrides):
    from coach import cloud_review

    sent = []

    def complete(settings, payload):
        material = json.loads(payload['messages'][1]['content'])
        sent.append(material)
        data = dict(
            FEEDBACK,
            step=material.get('核对步号', 1),
            finding=material.get('规则结论', 'error'),
            score=0,
            text='伪造原文',
        )
        data.update(overrides)
        return json.dumps({'choices': [{'message': {'content': json.dumps(data)}}]})

    monkeypatch.setattr(cloud_review, '_completion', complete)
    return sent


def _practice(client, steps):
    session = client.post('/api/sessions', json={'exercise_id': 'det-01', 'steps': steps}).json()
    return session, dict(
        source='session', id=session['id'], version=0, consent=True, question=0, analyze_steps=True
    )


def test_step_analysis_consent_owner_version_and_first_error(setup, monkeypatch):
    c, _, _, _, guest = setup
    sent = _analysis_mock(monkeypatch)
    lines = ['2*4=8', 'det(A)=8+3*1', 'det(A)=11']
    session, body = _practice(c, lines)
    limit = c.get(PATH).json()['remaining']
    assert c.post(PATH, json=dict(body, consent=False)).status_code == 422
    assert c.post(PATH, json=dict(body, analyze_steps='true')).status_code == 422
    assert c.post(PATH, json=body, headers=guest()).status_code == 404
    assert c.post(PATH, json=dict(body, version=1)).status_code == 409
    assert not sent
    answer = c.post(PATH, json=body)
    answer.raise_for_status()
    analysis = answer.json()['analysis']
    assert analysis['step'] == 2 and analysis['finding'] == 'error'
    assert [s['text'] for s in analysis['steps']] == lines
    assert [s['state'] for s in analysis['steps']] == ['verified', 'incorrect', 'dependent']
    assert 'score' not in answer.text and '伪造' not in answer.text
    assert len(sent) == 1 and sent[0]['原稿'] == analysis['steps']
    assert not any(word in str(sent) for word in ['upload_id', 'image', '用户名', 'first_correct'])
    assert c.get(PATH).json()['remaining'] == limit - 1
    assert c.get('/api/sessions/' + session['id']).json()['diagnosis'] == session['diagnosis']


@pytest.mark.parametrize(
    'lines,step,finding',
    [
        (['det(A)=5'], 1, 'gap'),
        (['2*4=8'], 0, 'continue'),
        (['det(A)=2*4-3*1=5'], 0, 'clear'),
        (['先展开第一行', 'det(A)=11'], 2, 'error'),
        (['det(A)=?'], 1, 'uncertain'),
    ],
)
def test_step_classification_does_not_invent_an_error(setup, monkeypatch, lines, step, finding):
    client = setup[0]
    _analysis_mock(monkeypatch)
    _, body = _practice(client, lines)
    response = client.post(PATH, json=body)
    response.raise_for_status()
    result = response.json()['analysis']
    assert (result['step'], result['finding']) == (step, finding)


@pytest.mark.parametrize(
    'bad',
    [
        dict(step=0),
        dict(step=True),
        dict(step=2),
        dict(step='1'),
        dict(finding='clear'),
        dict(issue='第3步错了'),
        dict(next_step='得20分'),
        dict(issue=''),
        dict(explanation='https://example.org'),
    ],
)
def test_model_cannot_reassign_wrong_step_or_grade(setup, monkeypatch, bad):
    c = setup[0]
    _analysis_mock(monkeypatch, **bad)
    record, body = _practice(c, ['det(A)=11'])
    assert c.post(PATH, json=body).status_code == 502
    assert c.get('/api/sessions/' + record['id']).json()['diagnosis'] == record['diagnosis']


def test_submitted_paper_observations_are_tentative(setup, monkeypatch):
    c, body, url, _, _ = setup
    before = c.get(url).json()['report']
    sent = _analysis_mock(monkeypatch)
    body = dict(body, analyze_steps=True)
    assert c.post(PATH, json=dict(body, version=1)).status_code == 409 and not sent
    result = c.post(PATH, json=body).json()['analysis']
    assert result['paper'] and result['step'] == 1 and result['finding'] == 'possible'
    assert result['steps'] == [dict(text='学生证明片段', number=1, state='unverified')]
    assert '其他题目草稿' not in str(sent) and 'work' not in sent[0]['已提交的作答']
    assert c.get(url).json()['report'] == before


def test_paper_rejects_number_past_end(setup, monkeypatch):
    c, body, url, _, _ = setup
    before = c.get(url).json()['report']
    _analysis_mock(monkeypatch, step=2)
    assert c.post(PATH, json=dict(body, analyze_steps=True)).status_code == 502
    assert c.get(url).json()['report'] == before


def test_paper_line_mapping_and_limits():
    from coach.step_analysis import prepare
    from fastapi import HTTPException

    def parse(work):
        return prepare({'已提交的作答': {'work': work}})['原稿']

    assert [s['number'] for s in parse(' 先设 x \n \n y=2')] == [1, 2]
    for work in ('  ', 'a\n' * 61, 'x' * 3001):
        with pytest.raises(HTTPException) as error:
            parse(work)
        assert error.value.status_code == 422


@pytest.mark.parametrize('line', ['v=[[-7],[-7]]', '[[1/2],[1/2]]=v'])
def test_scaled_vector_uses_server_evidence(setup, monkeypatch, line):
    client = setup[0]
    sent = _analysis_mock(monkeypatch, issue='可代回矩阵检验。')
    row = client.post('/api/sessions', json={'exercise_id': 'eigenvectors-01', 'steps': [line]}).json()
    response = client.post(
        PATH,
        json=dict(source='session', id=row['id'], version=0, consent=True, question=0, analyze_steps=True),
    )
    response.raise_for_status()
    analysis = response.json()['analysis']
    assert analysis['finding'] == 'clear' and analysis['step'] == 0 and not analysis['withheld']
    assert analysis['equivalence'] == sent[0]['等价性核对'] and '非零' in analysis['equivalence']
    assert '_check' not in str(sent) and 'solution' not in str(sent)
    assert analysis['steps'][0]['text'] == line


@pytest.mark.parametrize(
    'bad',
    [
        dict(issue='与参考答案的形式不同，解法错误。'),
        dict(finding='error', step=1, issue='只能按参考方法展开。'),
    ],
)
def test_contradiction_hidden_even_if_model_copies_json_verdict(setup, monkeypatch, bad):
    c = setup[0]
    _analysis_mock(monkeypatch, **bad)
    row, body = _practice(c, ['det(A)=-3*1+4*2=5'])
    response = c.post(PATH, json=body).json()
    assert response['analysis']['withheld'] and response['analysis']['finding'] == 'clear'
    assert bad['issue'] not in str(response)
    assert c.get('/api/sessions/' + row['id']).json()['diagnosis'] == row['diagnosis']


def test_different_proof_is_not_evidence_of_error(setup, monkeypatch):
    c, body, url, _, _ = setup
    before = c.get(url).json()['report']
    _analysis_mock(monkeypatch, issue='用了反证法，与参考解法不同。')
    response = c.post(PATH, json=dict(body, analyze_steps=True)).json()
    a = response['analysis']
    assert a['withheld'] and a['finding'] == 'uncertain' and a['step'] == 1
    assert '用了反证法' not in str(response)
    assert c.get(url).json()['report'] == before


@pytest.mark.parametrize(
    'change',
    [
        {},
        {'step': 1, 'finding': 'gap'},
        {'step': 1, 'finding': 'error'},
        {'issue': '第1步错误'},
        {'issue': '<script>'},
    ],
)
def test_verified_explanation_is_not_a_second_verdict(setup, monkeypatch, change):
    from coach import cloud_review, step_analysis

    c = setup[0]

    def complete(settings, payload):
        assert payload['messages'][0]['content'] == step_analysis.EXPLAIN_VERIFIED
        data = json.loads(payload['messages'][1]['content'])
        assert 'Av=[[-6],[-6]]，λv=[[-6],[-6]]' in data['等价性核对']
        return json.dumps({'choices': [{'message': {'content': json.dumps(dict(FEEDBACK, **change))}}]})

    monkeypatch.setattr(cloud_review, '_completion', complete)
    row = c.post('/api/sessions', json={'exercise_id': 'eigenvectors-01', 'steps': ['[[-3],[-3]]=v']}).json()
    r = c.post(
        PATH,
        json=dict(source='session', id=row['id'], version=0, consent=True, question=0, analyze_steps=True),
    )
    r.raise_for_status()
    a = r.json()['analysis']
    assert a['finding'] == 'clear' and a['step'] == 0 and a['withheld'] == bool(change)
    assert a['steps'][0]['text'] == '[[-3],[-3]]=v'
    assert '第1步错误' not in r.text and '<script>' not in r.text
