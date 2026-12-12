import io
import json
from datetime import timedelta
from pathlib import Path
import pytest
from PIL import Image
from fastapi.testclient import TestClient
from coach.app import create_app


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(data_dir=tmp_path, testing=True)) as c:
        yield c


def identity(client, name='同学'):
    r = client.post('/api/auth/guest', json={'name': name})
    assert r.status_code == 200
    return {'Authorization': 'Bearer ' + r.json()['token']}


def test_release_version_matches_health_openapi_and_web(client):
    version = client.get('/api/health').json()['version']
    assert client.get('/openapi.json').json()['info']['version'] == version
    package = Path(__file__).resolve().parents[2] / 'frontend' / 'package.json'
    if package.exists():  # The runtime-only Docker image contains dist without the npm project.
        assert version == json.loads(package.read_text(encoding='utf-8'))['version']


def diagnose_session(client, headers, steps=None):
    r = client.post('/api/sessions', headers=headers, json={'exercise_id': 'det-01', 'steps': steps or ['det(A) = 2*4 - 3*1', 'det(A) = 11'], 'input_mode': 'text'})
    assert r.status_code == 200, r.text
    return r.json()


def test_owner_isolation_for_session_and_hint(client):
    alice, bob = identity(client, '甲'), identity(client, '乙')
    session = diagnose_session(client, alice)
    assert client.get('/api/sessions/' + session['id'], headers=bob).status_code == 404
    assert client.post('/api/sessions/' + session['id'] + '/hints', headers=bob, json={'level': 1}).status_code == 404
    assert client.get('/api/sessions', headers=bob).json() == []


def test_correction_hint_and_variant_loop(client):
    h = identity(client)
    s = diagnose_session(client, h)
    base = '/api/sessions/' + s['id']
    assert s['diagnosis']['first_issue'] == 1
    assert client.post(base + '/hints', headers=h, json={'level': 3}).status_code == 409
    hint = client.post(base + '/hints', headers=h, json={'level': 1}).json()
    assert hint['level'] == 1 and hint['citation']['id'] == 'determinant'
    fixed = client.post(base + '/revise', headers=h, json={'steps': ['det(A) = 8-3', 'det(A) = 5'], 'expected_revision': 0}).json()
    assert fixed['diagnosis']['status'] == 'verified'
    variant = client.post(base + '/variant', headers=h, json={}).json()
    assert 'answer' not in variant
    assert 'answer' not in str(client.get('/api/variants', headers=h).json())
    wrong = client.post('/api/variants/' + variant['id'] + '/answer', headers=h, json={'answer': '999999'}).json()
    assert wrong['correct'] is False
    assert wrong['attempts'] == 1
    assert client.get('/api/progress', headers=h).json()['independent_correct'] == 0


def test_registration_login_and_private_upload(client):
    h = identity(client)
    r = client.post('/api/auth/register', headers=h, json={'username': 'learner01', 'password': 'study-with-care', 'name': '林同学'})
    assert r.status_code == 200
    assert client.post('/api/auth/login', json={'username': 'learner01', 'password': 'wrongpass'}).status_code == 401
    login = client.post('/api/auth/login', json={'username': 'learner01', 'password': 'study-with-care'})
    assert login.status_code == 200
    data = io.BytesIO()
    Image.new('RGB', (400, 200), 'white').save(data, format='PNG')
    upload = client.post('/api/uploads', headers=h, files={'file': ('paper.png', data.getvalue(), 'image/png')})
    assert upload.status_code == 200, upload.text
    uid = upload.json()['id']
    other = identity(client)
    assert client.get('/api/uploads/' + uid + '/image', headers=other).status_code == 404
    assert client.get('/api/uploads/' + uid + '/image', headers=h).status_code == 200
    assert client.post('/api/uploads', headers=h, files={'file': ('fake.png', b'not an image', 'image/png')}).status_code == 422


def test_unconfirmed_ocr_cannot_be_diagnosed(client):
    h = identity(client)
    blob = io.BytesIO()
    Image.new('RGB', (200, 100), 'white').save(blob, format='PNG')
    uid = client.post('/api/uploads', headers=h, files={'file': ('x.png', blob.getvalue(), 'image/png')}).json()['id']
    r = client.post('/api/sessions', headers=h, json={'exercise_id': 'det-01', 'steps': ['det(A)=5'], 'upload_id': uid})
    assert r.status_code == 409


def test_data_deletion_removes_sessions_and_invalidates_access(client):
    h = identity(client)
    session = diagnose_session(client, h)
    assert client.delete('/api/sessions/' + session['id'], headers=h).status_code == 200
    assert client.get('/api/sessions', headers=h).json() == []
    account_id = client.get('/api/me', headers=h).json()['id']
    assert client.request('DELETE', '/api/account', headers=h, json={'account_id': account_id}).status_code == 200
    assert client.get('/api/me', headers=h).status_code == 401


def test_repeat_variant_request_does_not_create_duplicate_practice(client):
    h = identity(client)
    s = diagnose_session(client, h, ['det(A)=5'])
    route = '/api/sessions/' + s['id'] + '/variant'
    first = client.post(route, headers=h, json={}).json()
    second = client.post(route, headers=h, json={}).json()
    assert first['id'] == second['id']


def test_empty_and_oversized_input_are_rejected(client):
    h = identity(client)
    for steps in [[], [' '], ['x' * 801]]:
        r = client.post('/api/sessions', headers=h, json={'exercise_id': 'det-01', 'steps': steps})
        assert r.status_code == 422


def test_export_contains_only_own_data(client):
    h, other = identity(client), identity(client)
    own = diagnose_session(client, h)
    foreign = diagnose_session(client, other)
    exported = client.get('/api/export', headers=h).json()
    assert own['id'] in str(exported)
    assert foreign['id'] not in str(exported)
