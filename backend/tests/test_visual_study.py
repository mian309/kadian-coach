"""Check all choices, geometry, progress and the boundary with exam evidence."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select

from coach.app import create_app
from coach.course_catalog import CHAPTERS, TOPICS
from coach.curriculum import list_exercises
from coach.storage import database, now

PATH = '/api/visual-study'
# Independent answer key, in mathematical terms rather than option indices.
EXPECTED = {
    'swap': '面积不变，行列式变号', 'shear': '5', 'flatten': '0',
    'compose': '(0, 2)', 'collapse': '秩为 1', 'undo': '纵坐标先减去横坐标，再横向缩半',
    'unique': '(1, 1)', 'parallel': '无解', 'free': '1 个',
    'basis': '(1, 2)', 'project': '(2, 2)', 'distance': '√2',
    'reverse': '−1', 'off-axis': '不是特征向量', 'jordan': '只有 1 个',
    'cross': '1', 'touch': '半正定但不正定', 'saddle': '不定',
}


def login(client):
    return {'Authorization': 'Bearer '+client.post('/api/auth/guest', json={}).json()['token']}


def answer(client, headers, key='swap', choice=0, version=0, **extra):
    return client.post(f'{PATH}/{key}', headers=headers,
                       json={'choice': choice, 'expected_attempts': version, **extra})


def test_all_options_and_transfer_links(tmp_path):
    with TestClient(create_app(tmp_path, testing=True)) as client:
        headers = login(client)
        questions = client.get(PATH, headers=headers).json()
        assert Counter(q['chapter_id'] for q in questions) == {ch['id']: 3 for ch in CHAPTERS}
        assert {q['id'] for q in questions} == EXPECTED.keys()
        exercises = {e['id']: e for e in list_exercises()}
        for q in questions:
            key = q['id']
            assert q['result'] is None and not {'correct', 'formula', 'feedback'} & q.keys()
            assert len(set(q['options'])) == 3 and len(q['frames']) == 2
            assert q['frames'][0]['data'] != q['frames'][1]['data']
            assert TOPICS[q['concept_id']]['chapter_id'] == q['chapter_id']
            assert exercises[q['exercise_id']]['concept_id'] == q['concept_id']
            feedback = set()
            for i, option in enumerate(q['options']):
                result = answer(client, headers, key, i, i).json()
                assert result['is_correct'] == (option == EXPECTED[key])
                assert q['options'][result['correct']] == EXPECTED[key]
                assert result['first_choice'] == 0 and result['latest_choice'] == i
                assert result['attempts'] == i+1 and result['formula'] and result['reasoning']
                feedback.add(result['feedback'])
            assert len(feedback) == 3
        assert client.get('/api/sessions', headers=headers).json() == []
        assert client.get('/api/progress', headers=headers).json()['independent_attempted'] == 0
        exam = client.get('/api/exam', headers=headers).json()
        assert not exam['history'] and all(not any(v.values()) for v in exam['evidence'].values())


def test_math_of_paired_frames():
    from coach.visual_study import catalog
    pairs = {q['id']: tuple(frame['data'] for frame in q['frames']) for q in catalog({})}
    def det(pair):
        (a, b), (c, d) = pair
        return a*d - b*c
    for key, values in [('swap', (5, -5)), ('shear', (5, 5)), ('flatten', (3, 0))]:
        assert tuple(map(det, pairs[key])) == values
    assert pairs['compose'] == ([[1, 0], [2, 0]], [[1, 0], [0, 2]])
    assert det(pairs['collapse'][0]) and not det(pairs['collapse'][1]) and any(pairs['collapse'][1][0])
    assert pairs['undo'][1] == [[2, 2], [0, 1]]
    for key, distinct, parallel in [('unique', True, False), ('parallel', True, True), ('free', False, True)]:
        (m, b), (n, c) = pairs[key][1]
        assert ((m, b) != (n, c)) == distinct and (m == n) == parallel
        if key == 'unique':
            assert m+b == n+c == 1
        if key == 'free':
            assert b == c == 0
    assert pairs['basis'][1] == [[1, 1], [2, 0]]
    for key in ['project', 'distance']:
        (x, y), (u, v) = pairs[key][1]
        assert x == 3 and y == 1 and u == v == 2
        assert (x-u)*u + (y-v)*v == 0 and (x-u)**2+(y-v)**2 == 2
    assert not det(pairs['reverse'][1]) and det(pairs['off-axis'][1])
    assert pairs['jordan'][1] == [[2, 0], [1, 2]]
    # q(1,t) = a*t² + b*t + c, including both halves of the mixed term.
    for key, coeffs in [('cross', [2, 2, 3]), ('touch', [1, 2, 1]), ('saddle', [-1, 0, 1])]:
        assert pairs[key][1] == coeffs


def test_private_and_resumable(tmp_path):
    with TestClient(create_app(tmp_path, testing=True)) as client:
        a, b = login(client), login(client)
        assert client.get(PATH).status_code == 401
        assert answer(client, {}).status_code == 401
        assert answer(client, a, 'missing').status_code == 404
        for bad in [-1, 3, True, '1', 1.5]:
            assert answer(client, a, choice=bad).status_code == 422
        assert answer(client, a, version=-1).status_code == 422
        assert answer(client, a, correct=1).status_code == 422
        for version in [0, 1]:
            with ThreadPoolExecutor(2) as pool:
                codes = list(pool.map(lambda _: answer(client, a, choice=version, version=version).status_code, range(2)))
            assert sorted(codes) == [200, 409]
        assert client.get(PATH, headers=b).json()[0]['result'] is None
        assert not client.get('/api/export', headers=b).json()['visual_study']
    with TestClient(create_app(tmp_path, testing=True)) as client:
        result = client.get(PATH, headers=a).json()[0]['result']
        assert result['first_choice'] == 0 and result['latest_choice'] == 1 and result['attempts'] == 2
        exported = client.get('/api/export', headers=a).json()
        assert exported['visual_study'][0]['question_id'] == 'swap'
        assert exported['visual_study'][0]['first_choice'] == 0
        assert client.request('DELETE', '/api/account', headers=a, json={'account_id': exported['user']['id']}).is_success
    from coach.storage import VisualProgress
    engine, factory = database(tmp_path)
    with factory() as db:
        assert db.scalar(select(VisualProgress)) is None
    engine.dispose()


def test_cleanup_follows_last_attempt(tmp_path):
    from coach.storage import VisualProgress
    with TestClient(create_app(tmp_path, testing=True)) as client:
        h = login(client)
        answer(client, h)
        answer(client, h, 'shear')
        engine, factory = database(tmp_path)
        with factory() as db:
            row = db.scalar(select(VisualProgress).where(VisualProgress.question_id == 'swap'))
            row.updated_at = now() - timedelta(days=31)
            db.commit()
        engine.dispose()
        client.app.state.cleanup()
        questions = client.get(PATH, headers=h).json()
        assert questions[0]['result'] is None and questions[1]['result']['attempts'] == 1


def test_html_revalidates_before_loading_split_chunks(tmp_path, monkeypatch):
    from coach import app
    dist = tmp_path / 'frontend' / 'dist'
    dist.mkdir(parents=True)
    (dist / 'index.html').write_text('<html>app</html>')
    monkeypatch.setattr(app, 'ROOT', tmp_path)
    with TestClient(create_app(tmp_path, testing=True)) as client:
        for path in ('/', '/index.html'):
            response = client.get(path)
            assert response.status_code == 200
            assert response.headers.get('cache-control') == 'no-cache'
        assert client.get('/api/health').headers['cache-control'] == 'no-store'


def test_week_uses_the_same_beijing_midnight_as_exam(tmp_path, monkeypatch):
    from datetime import datetime
    from coach import exam
    from coach.storage import LearningSession
    with TestClient(create_app(tmp_path, testing=True)) as client:
        headers = login(client)
        for _ in range(2):
            assert client.post('/api/sessions', headers=headers,
                               json={'exercise_id': 'det-01', 'steps': ['det(A)=5']}).is_success
        engine, factory = database(tmp_path)
        utc = datetime(2026, 12, 11, 16, 0)
        with factory() as db:
            previous, today = db.scalars(select(LearningSession))
            previous.created_at = utc - timedelta(seconds=1)
            today.created_at = utc
            db.commit()
        engine.dispose()
        monkeypatch.setattr(exam, 'now', lambda: utc)
        week = client.get('/api/progress', headers=headers).json()['week']
        assert len(week) == 7 and week[-2:] == [
            {'date': '2026-12-11', 'count': 1}, {'date': '2026-12-12', 'count': 1}]
