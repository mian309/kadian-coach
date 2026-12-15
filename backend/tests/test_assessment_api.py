from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from coach.app import create_app
from coach.assessment_bank import PACKS
from coach.storage import AssessmentAttempt, now
from fastapi.testclient import TestClient

ROOT = '/api/assessments'


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(data_dir=tmp_path, testing=True)) as c:
        c.headers.update(guest(c))
        yield c


def guest(c):
    return {'Authorization': 'Bearer ' + c.post('/api/auth/guest', json={}).json()['token']}


def start(c, pack='mock-a', **kwargs):
    r = c.post(ROOT, json={'pack_id': pack, **kwargs})
    assert r.status_code == 200, r.text
    return r.json()


def key_answers(pack):
    return {
        str(i): {
            'cells': [p['expected'] for p in q['parts']],
            'work': '给出分步推导' if q['kind'] in ('proof', 'work') else '',
        }
        for i, q in enumerate(PACKS[pack]['questions'])
    }


def test_quiz_is_private_before_submission_and_resumes_after_restart(client):
    c = client
    catalog = c.get(ROOT).json()
    assert len(catalog['packs']) == 39 and not catalog['active']
    assert 'expected' not in str(catalog) and 'solution' not in str(catalog)
    first = start(c)
    url = ROOT + '/' + first['id']
    assert first['version'] == 1 and len(first['questions']) == 18
    assert all('guide' not in q for q in first['questions'])
    assert not first['report'] and 'expected' not in str(first)
    stranger = guest(c)
    assert c.get(url, headers=stranger).status_code == 404
    assert c.delete(url + '?version=1', headers=stranger).status_code == 404
    assert c.get(ROOT, headers=stranger).json()['active'] == []
    change = {
        'version': 1,
        'answers': {'0': {'cells': [['B']]}, '17': {'work': '试证一下'}},
        'flags': [7, 0],
        'position': 10,
    }
    assert c.put(url, json=change, headers=stranger).status_code == 404
    saved = c.put(url, json=change).json()
    assert saved['version'] == 2 and saved['position'] == 10 and set(saved['flags']) == {7, 0}
    assert saved['answers']['17']['work'] == '试证一下'
    assert c.put(url, json=change).status_code == 409
    assert c.delete(url + '?version=1').status_code == 409
    assert start(c)['id'] == first['id'] and c.get(url).json()['answers'] == saved['answers']
    assert c.get(ROOT).json()['active'][0]['answered'] == 2
    exported = c.get('/api/export').json()['assessments']
    assert first['id'] in str(exported) and 'expected' not in str(exported)
    assert c.delete(url + '?version=2').status_code == 200
    assert c.get(url).status_code == 404


@pytest.mark.parametrize('pack', ['mock-a', 'mock-b', 'mock-c'])
def test_papers_grade_88_and_keep_12_points_separate(client, pack):
    attempt = start(client, pack)
    url = ROOT + '/' + attempt['id']
    with client.app.state.db() as db:
        db.get(AssessmentAttempt, attempt['id']).created_at = now() - timedelta(seconds=7250)
        db.commit()
    assert client.get(url).json()['elapsed_seconds'] >= 7250
    submitted = {'version': 1, 'answers': key_answers(pack), 'submit': True}
    result = client.put(url, json=submitted).json()
    report = result['report']
    assert report['earned'] == 88 and report['manual'] == 12 and report['total'] == 100
    assert report['items'][-1]['criteria'] and report['elapsed_seconds'] >= 7250
    assert result['self_checks'] is None and result['redo'] == []
    assert client.put(url, json=submitted).status_code == 409
    assert client.put(url, json={**submitted, 'version': 2, 'submit': False}).status_code == 409
    check = url + '/self-check'
    assert client.put(check, json={'version': 2, 'checks': [100]}).status_code == 422
    res = client.put(check, json={'version': 2, 'checks': [0, 1]})
    assert res.status_code == 200 and res.json()['report'] == report and res.json()['self_checks'] == [0, 1]
    assert client.put(check, json={'version': 2, 'checks': []}).status_code == 409
    catalog = client.get(ROOT).json()
    assert catalog['history'][0]['earned'] == 88 and not catalog['active']
    assert start(client, pack)['id'] != attempt['id']


def test_training_proof_criteria_and_unanswered_work(client):
    c = client
    draft = start(c, 'drill-vectors-6')
    assert draft['questions'][0]['guide']
    url = ROOT + '/' + draft['id']
    assert c.put(url + '/self-check', json={'version': 1, 'checks': [0]}).status_code == 409
    empty = c.put(url, json={'version': 1, 'submit': True, 'answers': {}}).json()
    assert empty['report']['manual'] == 15 and empty['report']['earned'] == 0
    assert c.put(url + '/self-check', json={'version': 2, 'checks': [0]}).status_code == 409


def test_partial_credit_and_targeted_retry_with_frozen_keys(client):
    c = client
    a = start(c)
    url = ROOT + '/' + a['id']
    answers = key_answers('mock-a')
    answers['1']['cells'] = [['C']]
    answers['6']['cells'] = [['1/0']]
    answers['12']['cells'][0] = ['']
    report = c.put(url, json={'version': 1, 'submit': True, 'answers': answers}).json()
    assert report['report']['earned'] == 79 and report['redo'] == [1, 6, 12]
    assert report['report']['items'][6]['parts'][0]['state'] == 'format'
    assert report['report']['items'][12]['earned'] == 7
    assert 'expected' in str(report['report']) and c.get(ROOT).json()['history'][0]['redo_count'] == 3
    assert c.post(ROOT, json={'pack_id': 'mock-b', 'retry_of': a['id']}).status_code == 409
    retry = start(c, retry_of=a['id'])
    assert retry['mode'] == 'retry' and retry['numbers'] == [2, 7, 13] and len(retry['questions']) == 3
    assert retry['answers'] == {} and 'expected' not in str(retry)
    assert c.get(url).json()['report']['earned'] == 79


@pytest.mark.parametrize(
    'invalid',
    [
        {'answers': {'18': {}}},
        {'answers': {'0': {'cells': [['E']]}}},
        {'answers': {'0': {'cells': [['A', 'B']]}}},
        {'answers': {'13': {'cells': [['3'], ['0'] * 7]}}},
        {'flags': [10, 10]},
        {'position': 18},
        {'score': 100},
        {'answers': {'1': {'earned': 5}}},
        {'answers': {'17': {'work': 'x' * 3001}}},
    ],
)
def test_malformed_updates_cannot_overwrite_a_valid_draft(client, invalid):
    url = ROOT + '/' + start(client)['id']
    assert client.put(url, json={'version': 1, 'answers': {}, **invalid}).status_code == 422
    assert client.get(url).json()['version'] == 1


def test_cleanup_and_delete(client):
    a = start(client)
    b = start(client, 'mock-b')
    with client.app.state.db() as db:
        db.get(AssessmentAttempt, a['id']).updated_at = now() - timedelta(days=31)
        db.commit()
    client.app.state.cleanup()
    assert client.get(ROOT + '/' + a['id']).status_code == 404
    assert client.get(ROOT + '/' + b['id']).status_code == 200
    user = client.get('/api/me').json()
    assert client.request('DELETE', '/api/account', json={'account_id': user['id']}).is_success
    with client.app.state.db() as db:
        assert not db.get(AssessmentAttempt, b['id'])


def test_two_tabs_save_and_submit_cannot_clobber_each_other(client):
    with ThreadPoolExecutor(max_workers=2) as pool:
        a, b = list(pool.map(lambda _: start(client), range(2)))
        assert a['id'] == b['id']
        url = ROOT + '/' + a['id']

        def write(i):
            return client.put(
                url, json={'version': 1, 'submit': bool(i), 'answers': {'6': {'cells': [[str(i)]]}}}
            )

        results = list(pool.map(write, range(2)))
        assert sorted(r.status_code for r in results) == [200, 409]
        saved = client.get(url).json()
        assert saved['answers'] == next(r.json()['answers'] for r in results if r.status_code == 200)


def test_home_prioritizes_open_mock_and_filters_demonstrated_mistakes(client):
    c = client
    assert c.get('/api/exam').json()['mock'] is None
    start(c, 'drill-eigen-1')
    assert c.get('/api/exam').json()['mock'] is None
    paper = start(c)
    summary = c.get('/api/exam').json()['mock']
    assert summary['id'] == paper['id'] and summary['earned'] is None
    c.put(
        ROOT + '/' + paper['id'],
        json={
            'version': 1,
            'answers': {
                '0': {'cells': [['A']]},
                '7': {'cells': [['bad']]},
                '8': {'cells': [['4']]},
                '17': {'work': '自评内容'},
            },
            'submit': True,
        },
    )
    submitted = c.get('/api/exam').json()['mock']
    assert submitted['earned'] == 3 and submitted['mistake_topics'] == ['determinant-properties']
    assert '自评内容' not in str(submitted)
    assert start(c, 'mock-b')['id'] == c.get('/api/exam').json()['mock']['id']
