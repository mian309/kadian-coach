import io
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from pathlib import Path
import pytest
from PIL import Image
from fastapi.testclient import TestClient
from coach.app import create_app
from coach.curriculum import get_exercise
from coach.engine import diagnose, generate_variant, check_answer, parse_value
from coach.storage import Job, LearningSession, now
from test_api import client, identity, diagnose_session


def test_account_deletion_requires_the_account_that_was_confirmed(client):
    a, b = identity(client), identity(client)
    user_a = client.get('/api/me', headers=a).json()['id']
    assert client.request('DELETE', '/api/account', headers=b, json={'account_id': user_a}).status_code == 409
    assert client.get('/api/me', headers=b).status_code == 200
    assert client.delete('/api/account', headers=b).status_code == 422
    assert client.request('DELETE', '/api/account', headers=a, json={'account_id': user_a}).status_code == 200


def test_row_operation_must_match_problem_and_final_state():
    exercise = get_exercise('row-01')
    result = diagnose(exercise, ['R2 <- R2 - 2*R1', 'A = [[1,2],[0,1]]', 'R2 <- R2 + R1'])
    assert result['status'] != 'verified' and not result['goal_reached']
    assert result['first_issue'] == 2
    wrong_start = diagnose(exercise, ['R2 <- R2 + 2*R1', 'A=[[1,2],[4,9]]'])
    assert wrong_start['first_issue'] == 0


def test_concrete_invertibility_requires_a_definite_answer():
    assert not check_answer('不能', '不一定')
    assert not check_answer('不能', '不能保证可逆')
    assert check_answer('不能', '不可逆')


def test_invertibility_variants_cover_both_truth_values():
    variants = [generate_variant('inverse-01', seed=seed) for seed in range(30)]
    assert {v['answer'] for v in variants} == {'能', '不能'}


def test_first_hint_source_does_not_state_the_entire_conclusion(client):
    h = identity(client)
    s = client.post('/api/sessions', headers=h, json={'exercise_id': 'inverse-01', 'steps': ['所以 A 可逆']}).json()
    hint = client.post('/api/sessions/' + s['id'] + '/hints', headers=h, json={'level': 1}).json()
    assert not any(answer in hint['citation']['text'] for answer in ['不能保证可逆', '不一定可逆', '不能推出可逆'])


def upload_fixture(client, headers):
    raw = io.BytesIO()
    Image.new('RGB', (150, 100), 'white').save(raw, 'PNG')
    return client.post('/api/uploads', headers=headers, files={'file': ('x.png', raw.getvalue(), 'image/png')}).json()['id']


def test_stale_ocr_is_reclaimed_without_knowing_old_job_id(client):
    h = identity(client)
    upload_id = upload_fixture(client, h)
    old = client.post('/api/uploads/' + upload_id + '/recognize', headers=h, json={}).json()
    with client.app.state.db() as db:
        row = db.get(Job, old['id'])
        row.created_at = now()-timedelta(minutes=11)
        db.commit()
    assert client.post('/api/uploads/' + upload_id + '/recognize', headers=h, json={}).status_code == 200
    assert client.get('/api/jobs/' + old['id'], headers=h).json()['status'] == 'failed'


def test_restart_recovers_pending_local_ocr(tmp_path):
    with TestClient(create_app(tmp_path, testing=True)) as first:
        h = identity(first)
        upload_id = upload_fixture(first, h)
        job = first.post('/api/uploads/' + upload_id + '/recognize', headers=h, json={}).json()
    with TestClient(create_app(tmp_path, testing=True)) as second:
        assert second.get('/api/jobs/' + job['id'], headers=h).json()['status'] == 'failed'
        assert second.post('/api/uploads/' + upload_id + '/recognize', headers=h, json={}).status_code == 200


def test_late_worker_cannot_resurrect_failed_job(client, monkeypatch):
    from coach.providers import run_ocr_job
    import coach.providers as providers
    h = identity(client)
    upload_id = upload_fixture(client, h)
    job = client.post('/api/uploads/' + upload_id + '/recognize', headers=h, json={}).json()
    def late_result(*args):
        with client.app.state.db() as db:
            row = db.get(Job, job['id'])
            row.status = 'failed'
            row.error = 'expired'
            db.commit()
        return {'text': 'late'}
    monkeypatch.setattr(providers, 'recognize', late_result)
    with client.app.state.db() as db:
        data_dir = Path(db.get_bind().url.database).parent
    run_ocr_job(job['id'], str(data_dir))
    assert client.get('/api/jobs/' + job['id'], headers=h).json()['status'] == 'failed'


def test_concurrent_revisions_cannot_silently_overwrite_history(client, monkeypatch):
    import coach.app as module
    h = identity(client)
    s = diagnose_session(client, h)
    original = module.assess
    barrier = threading.Barrier(2)
    def simultaneous(exercise, steps, testing=False):
        barrier.wait(timeout=5)
        if '6' in steps[0]: time.sleep(.25)
        return original(exercise, steps, testing)
    monkeypatch.setattr(module, 'assess', simultaneous)
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(client.post, '/api/sessions/' + s['id'] + '/revise', headers=h, json={'steps': [step], 'expected_revision': 0}) for step in ['det(A)=5', 'det(A)=6']]
        codes = [f.result().status_code for f in futures]
    assert sorted(codes) == [200, 409]
    final = client.get('/api/sessions/' + s['id'], headers=h).json()
    assert final['revision_count'] == 1 and final['steps'] == ['det(A)=5']


def test_stale_revision_from_other_device_is_rejected(client):
    h = identity(client)
    s = diagnose_session(client, h)
    route = '/api/sessions/' + s['id'] + '/revise'
    assert client.post(route, headers=h, json={'steps': ['det(A)=5'], 'expected_revision': 0}).status_code == 200
    assert client.post(route, headers=h, json={'steps': ['det(A)=6'], 'expected_revision': 0}).status_code == 409


def test_decimal_literals_keep_their_exact_value():
    assert not check_answer('5', '5.0000000000000001')
    assert check_answer('1/10', '0.1')
    with pytest.raises(ValueError):
        parse_value('1e-1000000')
