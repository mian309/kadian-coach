"""Ensure the user saves exactly the sprint they previewed, even across tabs."""
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from coach import exam
from coach.app import create_app
from coach.course_catalog import TOPICS


@pytest.fixture
def api(tmp_path):
    with TestClient(create_app(tmp_path, testing=True)) as client:
        client.headers['Authorization'] = 'Bearer ' + client.post('/api/auth/guest', json={}).json()['token']
        yield client


def request_plan():
    return dict(scope=list(TOPICS), expected_version=0, daily_minutes=30,
                exam_date=(exam.local_day()+timedelta(days=2)).isoformat())


def compare(api, body, strategy='focus'):
    response = api.post('/api/exam/sprint', json=body)
    response.raise_for_status()
    result = response.json()
    choice = next(x for x in result['options'] if x['id']==strategy)
    confirmation = {'key': result['preview_key'], 'scope': body['scope'], 'strategy': strategy}
    return {**body, 'scope': choice['scope'], 'preview': confirmation}


def test_new_error_between_preview_and_save_keeps_existing_plan(api):
    config = request_plan()
    original = api.post('/api/exam/plan', json=config).json()['plan']
    config['expected_version'] = original['version']
    old = compare(api, config)
    assert 'rank' not in old['scope']
    api.post('/api/sessions', json={'exercise_id': 'rank-01', 'steps': ['rank(A)=2']}).raise_for_status()
    response = api.post('/api/exam/plan', json=old)
    assert response.status_code == 409
    assert '重新对比' in response.json()['detail']
    current = api.get('/api/exam').json()['plan']
    assert current['scope']==original['scope'] and current['version']==original['version']
    fresh = compare(api, config)
    assert 'rank' in fresh['scope']
    saved = api.post('/api/exam/plan', json=fresh)
    assert saved.status_code == 200 and saved.json()['plan']['scope'] == fresh['scope']


def test_compare_across_midnight_must_be_refreshed(api, monkeypatch):
    today = exam.local_day()
    old = compare(api, request_plan(), 'balanced')
    monkeypatch.setattr(exam, 'local_day', lambda value=None: today + timedelta(days=1))
    assert api.post('/api/exam/plan', json=old).status_code == 409
    assert api.get('/api/exam').json()['plan'] is None


@pytest.mark.parametrize('strategy',['balanced','focus','full'])
def test_confirmation_rejects_changed_scope_or_budget_and_allows_same_preview(api, strategy):
    chosen = compare(api, request_plan(), strategy)
    for change in [{'scope':['rank']}, {'daily_minutes':45}]:
        assert api.post('/api/exam/plan', json={**chosen, **change}).status_code == 409
    assert api.get('/api/exam').json()['plan'] is None
    assert api.post('/api/exam/plan', json=chosen).status_code == 200

def test_preview_tracks_assigned_problem_even_if_topic_time_and_scope_do_not_change(api):
    config = {**request_plan(), 'scope': ['determinant']}
    before = compare(api, config, 'full')
    # This is before the plan exists. A new successful practice changes the
    # next assigned exercise without changing the minutes in the proposed plan.
    api.post('/api/sessions', json={'exercise_id':'det-01', 'steps':['det(A)=5']}).raise_for_status()
    after = compare(api, config, 'full')
    assert before['scope'] == after['scope']
    assert before['preview']['key'] != after['preview']['key']
    assert api.post('/api/exam/plan', json=before).status_code == 409
    assert api.post('/api/exam/plan', json=after).status_code == 200


def test_out_of_scope_example_or_hint_does_not_force_a_new_preview(api):
    config = {**request_plan(), 'scope':['determinant']}
    session = api.post('/api/sessions', json={'exercise_id':'det-01', 'steps':['det(A)=99']}).json()
    before = compare(api, config)
    api.post('/api/sessions', json={'exercise_id':'det-01','input_mode':'sample','steps':['det(A)=5']}).raise_for_status()
    api.post('/api/sessions', json={'exercise_id':'rank-01','steps':['rank(A)=2']}).raise_for_status()
    api.post(f"/api/sessions/{session['id']}/hints", json={'level':1}).raise_for_status()
    assert api.post('/api/exam/plan', json=before).status_code == 200
