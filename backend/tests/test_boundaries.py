from datetime import timedelta
import io
import pytest
from PIL import Image
from coach.engine import diagnose, split_steps
from coach.curriculum import get_exercise
from coach.storage import Variant, LearningSession, Upload, now
from test_api import client, identity, diagnose_session


@pytest.mark.parametrize('exercise_id,step', [('det-01', 'det(A)=det(A)'), ('product-01', 'AB=AB'), ('rank-01', 'rank(A)=rank(A)')])
def test_repeating_question_does_not_finish_exercise(exercise_id, step):
    result = diagnose(get_exercise(exercise_id), [step])
    assert result['status'] != 'verified'
    assert result['goal_reached'] is False


def test_negated_assumption_claim_is_not_accepted_by_keyword():
    result = diagnose(get_exercise('inverse-01'), ['并非不能推出可逆'])
    assert result['status'] != 'verified'


def test_ocr_step_number_removal_preserves_decimal():
    assert split_steps('0.5 = 1/2\n1. det(A)=5') == ['0.5 = 1/2', 'det(A)=5']


def test_first_attempt_outcome_is_immutable_and_answer_is_private(client):
    h = identity(client)
    s = diagnose_session(client, h, ['det(A)=5'])
    variant = client.post(f'/api/sessions/{s["id"]}/variant', headers=h, json={}).json()
    with client.app.state.db() as db:
        expected = db.get(Variant, variant['id']).payload['answer']
    route = f'/api/variants/{variant["id"]}/answer'
    assert not client.post(route, headers=h, json={'answer': '999999'}).json()['correct']
    good = client.post(route, headers=h, json={'answer': expected}).json()
    assert good['correct'] and good['first_correct'] is False and good['attempts'] == 2
    assert client.post(route, headers=h, json={'answer': expected}).status_code == 409
    assert client.get('/api/progress', headers=h).json()['independent_correct'] == 0
    assert 'answer' not in client.get('/api/export', headers=h).json()['variants'][0]
    assert client.post(f'/api/variants/{variant["id"]}/retest', headers=h, json={}).status_code == 409


def test_retest_is_scheduled_and_counted_separately(client):
    h = identity(client)
    s = diagnose_session(client, h, ['det(A)=5'])
    v = client.post(f'/api/sessions/{s["id"]}/variant', headers=h, json={}).json()
    with client.app.state.db() as db:
        row = db.get(Variant, v['id'])
        answer = row.payload['answer']
    assert client.post(f'/api/variants/{v["id"]}/answer', headers=h, json={'answer': answer}).json()['correct']
    with client.app.state.db() as db:
        row = db.get(Variant, v['id'])
        row.due_at = now()-timedelta(seconds=1)
        db.commit()
    retry = client.post(f'/api/variants/{v["id"]}/retest', headers=h, json={}).json()
    assert retry['id'] != v['id'] and retry['is_retest']
    assert client.get('/api/progress', headers=h).json()['due_count'] == 1
    assert client.post(f'/api/variants/{v["id"]}/retest', headers=h, json={}).json()['id'] == retry['id']
    with client.app.state.db() as db:
        answer = db.get(Variant, retry['id']).payload['answer']
    client.post(f'/api/variants/{retry["id"]}/answer', headers=h, json={'answer': answer})
    progress = client.get('/api/progress', headers=h).json()
    assert progress['independent_correct'] == 1 and progress['retest_correct'] == 1
    assert progress['due_count'] == 0


def test_cleanup_removes_expired_files_and_related_sessions(client):
    h = identity(client)
    blob = io.BytesIO()
    Image.new('RGB', (200, 200), 'white').save(blob, 'PNG')
    upload = client.post('/api/uploads', headers=h, files={'file': ('x.png', blob.getvalue(), 'image/png')}).json()
    s = client.post('/api/sessions', headers=h, json={'exercise_id': 'det-01', 'steps': ['det(A)=5'], 'upload_id': upload['id'], 'ocr_confirmed': True}).json()
    with client.app.state.db() as db:
        image = db.get(Upload, upload['id'])
        path = image.path
        image.created_at = now()-timedelta(days=31)
        db.get(LearningSession, s['id']).created_at = now()-timedelta(days=31)
        db.commit()
    client.app.state.cleanup()
    from pathlib import Path
    assert not Path(path).exists()
    assert not client.get('/api/sessions', headers=h).json()
    assert client.get('/api/uploads/' + upload['id'] + '/image', headers=h).status_code == 404


def test_timer_cannot_be_completed_early(client):
    h = identity(client)
    s = diagnose_session(client, h)
    route = f'/api/sessions/{s["id"]}/events'
    assert client.post(route, headers=h, json={'kind': 'think_finished'}).status_code == 409
    assert client.post(route, headers=h, json={'kind': 'think_started'}).status_code == 200
    assert client.post(route, headers=h, json={'kind': 'think_finished'}).status_code == 409


def test_pdf_citation_uses_actual_page_and_respects_owner(client):
    from pypdf import PdfWriter
    from pypdf.generic import DictionaryObject, NameObject, DecodedStreamObject
    writer = PdfWriter()
    writer.add_blank_page(width=400, height=300)
    page = writer.add_blank_page(width=400, height=300)
    font = DictionaryObject({NameObject('/Type'): NameObject('/Font'), NameObject('/Subtype'): NameObject('/Type1'), NameObject('/BaseFont'): NameObject('/Helvetica')})
    page[NameObject('/Resources')] = DictionaryObject({NameObject('/Font'): DictionaryObject({NameObject('/F1'): writer._add_object(font)})})
    content = DecodedStreamObject()
    content.set_data(b'BT /F1 12 Tf 20 250 Td (The determinant of a 2 by 2 matrix is ad-bc.) Tj ET')
    page[NameObject('/Contents')] = writer._add_object(content)
    raw = io.BytesIO()
    writer.write(raw)
    h, other = identity(client), identity(client)
    doc = client.post('/api/documents', headers=h, files={'file': ('lesson.pdf', raw.getvalue(), 'application/pdf')}).json()
    assert doc['pages'] == 2
    s = diagnose_session(client, h)
    hint = client.post(f'/api/sessions/{s["id"]}/hints', headers=h, json={'level': 1}).json()
    assert hint['citation']['document']['page'] == 2
    assert 'determinant' in hint['citation']['document']['excerpt']
    assert client.get(f'/api/documents/{doc["id"]}/file', headers=other).status_code == 404
    assert client.delete(f'/api/documents/{doc["id"]}', headers=other).status_code == 404
    assert client.delete(f'/api/documents/{doc["id"]}', headers=h).status_code == 200


def test_concurrent_submissions_cannot_undo_completion(client, monkeypatch):
    import threading
    import time
    from concurrent.futures import ThreadPoolExecutor
    import coach.app as module
    h = identity(client)
    s = diagnose_session(client, h, ['det(A)=5'])
    variant = client.post(f'/api/sessions/{s["id"]}/variant', headers=h, json={}).json()
    with client.app.state.db() as db:
        expected = db.get(Variant, variant['id']).payload['answer']
    original = module.check_answer
    barrier = threading.Barrier(2)
    def simultaneous_check(answer, submitted):
        barrier.wait(timeout=5)
        if submitted == '999999': time.sleep(.25)
        return original(answer, submitted)
    monkeypatch.setattr(module, 'check_answer', simultaneous_check)
    route = f'/api/variants/{variant["id"]}/answer'
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(client.post, route, headers=h, json={'answer': value}) for value in (expected, '999999')]
        responses = [future.result() for future in futures]
    assert all(r.status_code in (200, 409) for r in responses)
    final = client.get('/api/variants', headers=h).json()[0]
    assert final['completed'] is True
    assert final['first_correct'] is True
    assert final['attempts'] == sum(r.status_code == 200 for r in responses)

def test_sample_work_is_visible_in_history_but_excluded_from_learning_progress(client):
    headers = identity(client)
    result = client.post('/api/sessions', headers=headers, json={
        'exercise_id': 'det-01', 'input_mode': 'sample', 'steps': ['det(A)=5']}).json()
    assert result['diagnosis']['status'] == 'verified'
    example = client.post(f'/api/sessions/{result["id"]}/variant', headers=headers, json={}).json()
    assert example['teaching_example']
    assert client.get('/api/variants', headers=headers).json()[0]['teaching_example']
    with client.app.state.db() as db:
        v = db.get(Variant, example['id'])
        v.completed, v.first_correct, v.due_at = True, True, now() - timedelta(days=1)
        db.commit()
    stats = client.get('/api/progress', headers=headers).json()
    assert stats['excludes_samples']
    assert stats['sessions'] == stats['independent_correct'] == stats['due_count'] == 0
    assert len(client.get('/api/sessions', headers=headers).json()) == 1


def test_last_submission_moved_by_revision_but_not_hint(client):
    headers = identity(client)
    first = diagnose_session(client, headers)
    second = diagnose_session(client, headers)
    url = '/api/sessions/' + first['id']
    assert client.post(url + '/hints', headers=headers, json={'level': 1}).status_code == 200
    seen = client.get(url, headers=headers).json()
    assert seen['last_submitted_at'] == first['last_submitted_at'] < second['last_submitted_at']
    fixed = client.post(url + '/revise', headers=headers, json={
        'steps': ['det(A)=5'], 'expected_revision': 0}).json()
    assert fixed['last_submitted_at'] > second['last_submitted_at']
    assert fixed['last_submitted_at'] == fixed['revisions'][-1]['revised_at']


@pytest.mark.parametrize('attempts, expected', [(1, 1), (29, 1), (30, 0)])
def test_due_marker_matches_dashboard_on_retest_retry(client, attempts, expected):
    h = identity(client)
    s = diagnose_session(client, h, ['det(A)=5'])
    original = client.post(f'/api/sessions/{s["id"]}/variant', headers=h, json={}).json()
    with client.app.state.db() as db:
        v = db.get(Variant, original['id'])
        v.completed, v.due_at = True, now() - timedelta(minutes=1)
        db.commit()
    retry = client.post(f'/api/variants/{original["id"]}/retest', headers=h, json={}).json()
    with client.app.state.db() as db:
        v = db.get(Variant, retry['id'])
        v.first_correct, v.attempts = False, attempts
        db.commit()
    assert client.get('/api/progress', headers=h).json()['due_count'] == expected
    assert len(client.get('/api/exam', headers=h).json()['due']) == expected
