from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from coach.app import create_app
from coach.course_catalog import TOPICS
from coach.exam import local_day
from coach.storage import ExamPaper, StudyPlan, Variant, now


@pytest.fixture
def learner(tmp_path):
    with TestClient(create_app(tmp_path, testing=True)) as client:
        who = client.post('/api/auth/guest', json={}).json()
        client.headers['Authorization'] = 'Bearer ' + who['token']
        yield client, who['user']['id']


def command(days=7, budget=30, version=0, scope=None):
    return dict(scope=scope or list(TOPICS), daily_minutes=budget, expected_version=version,
                exam_date=(local_day() + timedelta(days=days - 1)).isoformat())


def post(client, route, **body):
    response = client.post('/api/exam/' + route, json=body)
    assert response.status_code == 200, response.text
    return response.json()


def compare(client, body):
    preview = post(client, 'sprint', **body)
    assert preview['today'] == local_day().isoformat()
    assert preview['version'] == body['expected_version']
    assert [item['id'] for item in preview['options']] == ['balanced', 'focus', 'full']
    for item in preview['options']:
        assert item['scope'] and set(item['scope']) <= set(body['scope'])
        assert set(item['remaining_topics']) == set(body['scope']) - set(item['scope'])
        assert [topic['id'] for topic in item['topics']] == item['scope']
        assert all(topic['reason'] for topic in item['topics'])
        assert item['days'][0]['date'] == preview['today']
        assert item['days'][-1]['date'] == body['exam_date']
        assert item['minutes'] == sum(day['minutes'] for day in item['days'])
        for day in item['days']:
            assert 0 <= day['reserved'] <= day['minutes'] <= max(0, body['daily_minutes'] - day['spent'])
    return preview['options']


def apply(client, body, option):
    state = post(client, 'plan', **{**body, 'scope': option['scope']})
    plan = state['plan']
    assert plan['scope'] == option['scope']
    assert option['gaps'] == plan['prerequisite_gaps']
    assert option['deferred'] == plan['deferred']
    assert option['days'][0]['spent'] == state['spent_today']
    assert option['days'][0]['reserved'] == plan['adjustment']['reserved']
    for day in option['days']:
        scheduled = [task for task in plan['tasks'] if not task['done'] and task['date'] == day['date']]
        assert day['minutes'] == day['reserved'] + sum(t['minutes'] for t in scheduled)
        assert day['tasks'][day['reserved'] // 8:] == [task['title'] for task in scheduled]
    return state


@pytest.mark.parametrize('index', [0, 1, 2])
def test_week_preview_is_read_only_and_reproduces_actual_schedule(learner, index):
    client, owner = learner
    body = command()
    options = compare(client, body)
    with client.app.state.db() as db:
        assert db.get(StudyPlan, owner) is None
    balanced, focus, full = options
    assert (balanced['chapters'], balanced['checks'], balanced['minutes'], balanced['deferred']) == (6, 6, 174, 0)
    assert len(balanced['scope']) == 6 and len(balanced['days']) == 7
    assert focus['scope'] != balanced['scope'] and focus['deferred'] == 0
    assert full['scope'] == list(TOPICS) and full['remaining_topics'] == []
    assert (full['chapters'], full['checks'], full['minutes'], full['deferred']) == (3, 0, 189, 46)
    apply(client, body, options[index])


def test_preserve_scope_honest_deferrals_and_prerequisite_gaps(learner):
    client, _ = learner
    body = command(days=1, budget=20, scope=['eigenvectors', 'rank'])
    options = compare(client, body)
    for option in options:
        assert option['deferred'] > 0 and option['minutes'] == 15
        assert option['gaps'] and all(gap['needs'] for gap in option['gaps'])
    apply(client, body, options[0])


def test_one_day_focus_keeps_due_retest_even_if_only_part_of_topic_fits(learner):
    client, _ = learner
    good = client.post('/api/sessions', json={'exercise_id': 'det-01', 'steps': ['det(A)=5']}).json()
    item = client.post('/api/sessions/' + good['id'] + '/variant', json={}).json()
    with client.app.state.db() as db:
        variant = db.get(Variant, item['id'])
        variant.completed = True
        variant.first_correct = True
        variant.due_at = now() - timedelta(minutes=1)
        db.commit()
    body = command(days=1, scope=['determinant', 'matrix-product'])
    balanced, focus, full = compare(client, body)
    assert focus['scope'] == ['determinant']
    assert focus['days'][0]['reserved'] == 8
    assert focus['deferred'] > 0
    assert balanced['deferred'] == 0
    assert full['days'][0]['reserved'] == 8
    apply(client, body, focus)


def test_stale_confirmation_returns_conflict_after_scope_has_changed(learner):
    client, _ = learner
    post(client, 'plan', **command(scope=['determinant']))
    post(client, 'plan', **command(version=1, scope=['matrix-product']))
    response = client.post('/api/exam/acknowledge', json={
        'expected_version': 1, 'task_id': 'read:determinant', 'done': True})
    assert response.status_code == 409
    assert client.get('/api/exam').json()['spent_today'] == 0


def test_preview_validates_owner_version_and_dates(learner):
    client, _ = learner
    body = command()
    for changes in ({'scope': []}, {'scope': ['rank', 'rank']}, {'daily_minutes': 3},
                    command(days=0), command(days=32), {'scope': ['bad']}):
        assert client.post('/api/exam/sprint', json={**body, **changes}).status_code == 422
    post(client, 'plan', **body)
    assert client.post('/api/exam/sprint', json=body).status_code == 409
    assert client.post('/api/exam/sprint', headers={'Authorization': ''}, json=body).status_code == 401
    another = client.post('/api/auth/guest', json={}).json()
    other = client.post('/api/exam/sprint', headers={'Authorization': 'Bearer ' + another['token']}, json=body)
    assert other.json()['version'] == 0


def test_focus_pulls_wrong_topic_and_selected_prerequisite_forward(learner):
    client, _ = learner
    draft = post(client, 'attempts', scope=['rank'])
    with client.app.state.db() as db:
        questions = db.get(ExamPaper, draft['id']).questions
    answers = {q['id']: {'choice': (q['correct'] + 1) % 4, 'confidence': 'sure'} for q in questions}
    client.put('/api/exam/attempts/' + draft['id'], json={
        'answers': answers, 'expected_version': 1, 'submit': True}).raise_for_status()
    body = command(days=3)
    balanced, focus, _ = compare(client, body)
    assert 'rank' in balanced['scope']
    assert focus['scope'] == ['row-operation', 'rank']
    assert '矩阵的秩' in focus['topics'][0]['reason']
    assert '有把握' in focus['topics'][1]['reason']
    state = apply(client, body, focus)
    assert [t['concept_id'] for t in state['plan']['tasks'] if t['kind'] == 'read'] == focus['scope']


def test_narrowing_and_restoring_keeps_daily_spend_and_assignment(learner):
    client, _ = learner
    post(client, 'plan', **command())
    post(client, 'acknowledge', expected_version=1, task_id='read:determinant', done=True)
    work = client.post('/api/sessions', json={'exercise_id': 'det-01', 'steps': ['det(A)=5']}).json()
    snapshot = client.get('/api/exam').json()['plan']
    assert snapshot['spent_today'] == 15
    narrow = command(days=2, budget=20, version=2, scope=['matrix-product'])
    options = compare(client, narrow)
    assert client.get('/api/exam').json()['plan'] == snapshot
    state = apply(client, narrow, options[0])
    assert state['spent_today'] == 15 and options[0]['days'][0]['minutes'] == 5
    restore = command(version=3)
    restored = apply(client, restore, compare(client, restore)[2])
    assert restored['spent_today'] == 15
    tasks = {t['id']: t for t in restored['plan']['tasks']}
    assert tasks['read:determinant']['done']
    assert tasks['exercise:determinant']['action']['id'] == work['id']
    assert post(client, 'acknowledge', expected_version=4, task_id='read:determinant', done=False)['spent_today'] == 10
    data = client.get('/api/export').json()['exam_review']['plan']
    assert '_sprint' not in data['acknowledgements']


def test_sample_is_ignored_but_due_retest_reserves_real_time(learner):
    client, _ = learner
    before = compare(client, command())
    client.post('/api/sessions', json={'exercise_id': 'det-02', 'input_mode': 'sample',
                                      'steps': ['det(A)=999']}).raise_for_status()
    assert before == compare(client, command())
    work = client.post('/api/sessions', json={'exercise_id': 'det-01', 'steps': ['det(A)=5']}).json()
    variant = client.post('/api/sessions/' + work['id'] + '/variant', json={}).json()
    with client.app.state.db() as db:
        answer = db.get(Variant, variant['id']).payload['answer']
    client.post('/api/variants/' + variant['id'] + '/answer', json={'answer': str(answer)}).raise_for_status()
    with client.app.state.db() as db:
        db.get(Variant, variant['id']).due_at = now() - timedelta(seconds=1)
        db.commit()
    body = command(budget=20)
    focus = compare(client, body)[1]
    assert focus['days'][0]['reserved'] == 8
    assert '复测' in focus['days'][0]['tasks'][0]
    apply(client, body, focus)


def test_check_spend_is_not_refunded_or_double_charged_on_scope_changes(learner):
    client, _ = learner
    post(client, 'plan', **command(scope=['determinant', 'determinant-properties']))
    draft = post(client, 'attempts', scope=['determinant', 'determinant-properties'])
    responses = {q['id']: {'choice': 0, 'confidence': 'guess'} for q in draft['questions']}
    client.put('/api/exam/attempts/' + draft['id'], json={
        'answers': responses, 'expected_version': 1, 'submit': True}).raise_for_status()
    assert client.get('/api/exam').json()['spent_today'] == 4
    for version, topics in enumerate([['determinant'], ['rank'], ['determinant', 'determinant-properties']], 1):
        body = command(scope=topics, version=version)
        state = apply(client, body, compare(client, body)[2])
        assert state['spent_today'] == 4


def test_removed_topics_stay_completed_but_never_charge_the_next_day(learner, monkeypatch):
    client, _ = learner
    base = now()
    post(client, 'plan', **command(scope=['determinant']))
    post(client, 'acknowledge', expected_version=1, task_id='read:determinant', done=True)
    submitted = client.post('/api/sessions', json={'exercise_id':'det-01','steps':['det(A)=5']}).json()
    hidden = post(client, 'plan', **command(version=2, scope=['matrix-product']))
    assert hidden['spent_today']==15
    monkeypatch.setattr('coach.exam.now', lambda: base + timedelta(days=1))
    assert client.get('/api/exam').json()['spent_today']==0
    restore = command(days=2, budget=20, version=3, scope=['determinant'])
    restored = apply(client, restore, compare(client, restore)[2])
    assert restored['spent_today']==0
    assert {t['id'] for t in restored['plan']['tasks'] if t['done']} == {'read:determinant','exercise:determinant'}
    exercise = next(t for t in restored['plan']['tasks'] if t['kind']=='exercise')
    assert exercise['action']['id']==submitted['id']
    assert exercise['date']==hidden['today']
    # A repeated request should not move that reading credit across midnight.
    confirmed = post(client, 'acknowledge', expected_version=4, task_id='read:determinant', done=True)
    assert confirmed['spent_today']==0


def test_today_over_budget_does_not_reduce_tomorrows_capacity(learner):
    client, _ = learner
    post(client, 'plan', **command())
    for version, key in enumerate(list(TOPICS)[:5], 1):
        post(client, 'acknowledge', expected_version=version, task_id='read:' + key, done=True)
    body = command(days=2, scope=['quadratic-form'], budget=20, version=6)
    options = compare(client, body)
    for option in options:
        today, tomorrow = option['days']
        assert today['spent'] == 25 and today['minutes'] == 0 and not today['tasks']
        assert tomorrow['spent'] == 0 and tomorrow['minutes'] == 15
    apply(client, body, options[0])
