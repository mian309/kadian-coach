"""Regression tests for read-only, per-learner evidence and wrong-answer history."""
from datetime import timedelta
import json

import pytest
from fastapi.testclient import TestClient

from coach.app import create_app
from coach.course_catalog import TOPICS
from coach.course_exercises import SAMPLE_PREFIX
from coach.curriculum import EXERCISES
from coach.engine import diagnose
from coach.learning_insights import ADVICE, build_insights
from coach.storage import ExamPaper, LearningSession, Variant, now


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(tmp_path, testing=True)) as api:
        guest = api.post('/api/auth/guest', json={}).json()
        api.headers['Authorization'] = 'Bearer ' + guest['token']
        yield api


def view(client):
    response = client.get('/api/exam')
    response.raise_for_status()
    return response.json()['insights']


def work(client, *steps, exercise='det-01', mode='text'):
    created = client.post('/api/sessions', json={'exercise_id': exercise, 'steps': steps, 'input_mode': mode})
    created.raise_for_status()
    return created.json()['id']


def revise(client, session, version, *steps):
    client.post('/api/sessions/' + session + '/revise',
                json={'expected_revision': version, 'steps': steps}).raise_for_status()


def generate(client, session):
    response = client.post('/api/sessions/' + session + '/variant', json={})
    response.raise_for_status()
    return response.json()['id']


def answer(client, variant, right=True):
    with client.app.state.db() as db:
        value = str(db.get(Variant, variant).payload['answer']) if right else '9999'
    client.post('/api/variants/' + variant + '/answer', json={'answer': value}).raise_for_status()


def unlock(client, variant):
    with client.app.state.db() as db:
        db.get(Variant, variant).due_at = now() - timedelta(seconds=1)
        db.commit()


def test_every_topic_has_a_real_exercise_and_no_assumed_mastery():
    evidence = build_insights([], [], [])
    assert evidence['mistakes'] == [] and evidence['total'] == evidence['open'] == 0
    assert set(evidence['topics']) == set(TOPICS) == set(ADVICE) and len(TOPICS) == 17
    for key, data in evidence['topics'].items():
        assert data['status'] == 'unpracticed' and data['last_at'] is None
        assert data['action']['kind'] == 'exercise'
        assert any(e['id'] == data['action']['id'] and e['concept_id'] == key for e in EXERCISES)


def test_samples_unknown_input_and_partial_answers_are_not_mistakes(client):
    example = work(client, 'det(A)=99', mode='sample')
    revise(client, example, 0, 'det(A)=5')
    answer(client, generate(client, example), False)
    assert view(client) == build_insights([], [], [])
    unknown = work(client, '这一行 OCR 无法判断', '1+1=9', mode='photo')
    work(client, '1+1=2', exercise='product-01')
    data = view(client)
    assert data['total'] == 0
    det = data['topics']['determinant']
    assert det['status'] == data['topics']['matrix-product']['status'] == 'in_progress'
    assert det['uncertain'] == 1 and det['action']['id'] == unknown
    assert 'OCR 无法判断' not in json.dumps(data, ensure_ascii=False)


def test_all_exercises_map_the_first_confirmed_error_to_their_own_topic_without_collisions():
    rows = []
    at = now()
    for exercise in EXERCISES:
        lines = [step.removeprefix(SAMPLE_PREFIX) for step in exercise['sample_steps']]
        result = diagnose(exercise, lines)
        assert result['status'] == 'needs_revision', exercise['id']
        rows.append(LearningSession(id=exercise['id'], owner_id='qa', exercise_id=exercise['id'],
                                    diagnosis=result, steps=lines, input_mode='text', revisions=[],
                                    events=[], created_at=at, updated_at=at))
    data = build_insights(rows, [], [])
    assert len({item['id'] for item in data['mistakes']}) == len(EXERCISES)
    assert data['total'] == data['open'] == len(EXERCISES)
    assert all(entry['status'] == 'needs_repair' for entry in data['topics'].values())
    for item in data['mistakes']:
        row = next(row for row in rows if row.id == item['action']['id'])
        assert item['concept_id'] == row.diagnosis['concept_id']
        assert item['step'] == row.diagnosis['first_issue'] + 1
    assert build_insights(list(reversed(rows)), [], []) == data


def test_first_failed_line_and_duplicate_revisions_are_not_double_counted(client):
    session = work(client, '1+1=2', 'det(A)=99', '1+1=3')
    before = view(client)
    item, = before['mistakes']
    assert item['source'] == 'session' and item['step'] == 2
    assert item['action'] == {'kind':'session', 'id':session, 'focusIssue':True}
    assert item['reason'] and item['advice'] and not item['corrected_at']
    assert before['topics']['determinant']['status'] == 'needs_repair'
    revise(client, session, 0, '1+1=2', 'det(A)=99', '1+1=2')
    assert view(client)['mistakes'] == [item]
    revise(client, session, 1, '1+1=2', 'det(A)=-7')
    revise(client, session, 2, 'det(A)=5')
    after = view(client)
    corrected, = after['mistakes']
    assert after['open'] == 0 and after['total'] == 1
    assert corrected['id'] == item['id'] and corrected['count'] == 2
    assert item['at'] <= corrected['at'] <= corrected['corrected_at']
    topic = after['topics']['determinant']
    assert topic['status'] == 'verified' and topic['action'] == {'kind':'generate', 'id':session}
    assert topic['steps'] == 1 and topic['independent'] == 0
    client.post('/api/sessions/' + session + '/hints', json={'level':1}).raise_for_status()
    assert view(client) == after


def test_repeated_mistake_reopens_history_and_other_exercises_do_not_resolve_it(client):
    old = work(client, 'det(A)=77')
    work(client, 'det(A)=11', exercise='det-02')
    assert view(client)['open'] == 1
    work(client, 'det(A)=5')
    closed = view(client)
    assert closed['open'] == 0
    client.post('/api/sessions/' + old + '/hints', json={'level':1}).raise_for_status()
    assert view(client) == closed
    latest = work(client, 'det(A)=99')
    data = view(client)
    item, = data['mistakes']
    assert item['count'] == 2 and data['open'] == 1 and item['corrected_at'] is None
    assert item['action']['id'] == latest and data['topics']['determinant']['action'] == item['action']


def test_variant_retries_are_not_first_answer_mastery_and_do_not_disclose_inputs(client):
    session = work(client, 'det(A)=5')
    variant = generate(client, session)
    assert view(client)['topics']['determinant']['action'] == {'kind':'variant', 'id':variant}
    answer(client, variant, False)
    answer(client, variant, False)
    data = view(client)
    row, = data['mistakes']
    assert row['source'] == 'variant' and row['count'] == 2 and row['step'] is None
    assert row['action'] == {'kind':'variant', 'id':variant}
    assert data['topics']['determinant']['status'] == 'needs_repair'
    assert all(key not in json.dumps(data) for key in ('"response"', '"answer"', '"payload"', '"submissions"'))
    answer(client, variant)
    data = view(client)
    assert data['open'] == 0 and data['mistakes'][0]['corrected_at']
    assert data['topics']['determinant']['status'] == 'verified'
    assert data['topics']['determinant']['independent'] == 0


def test_retest_and_a_later_mistake_change_status_even_within_one_second(client):
    original = work(client, 'det(A)=5')
    variant = generate(client, original)
    answer(client, variant)
    assert view(client)['topics']['determinant']['status'] == 'independent'
    unlock(client, variant)
    assert view(client)['topics']['determinant']['action'] == {'kind':'retest', 'id':variant}
    retest = client.post('/api/variants/' + variant + '/retest', json={}).json()['id']
    assert view(client)['topics']['determinant']['action'] == {'kind':'variant', 'id':retest}
    answer(client, retest)
    topic = view(client)['topics']['determinant']
    assert topic['status'] == 'retained' and topic['retest'] == 1 and topic['independent'] == 1
    latest = work(client, 'det(A)=-123')
    error = view(client)['topics']['determinant']
    assert error['status'] == 'needs_repair' and error['retest'] == 1
    assert error['action']['id'] == latest
    revise(client, latest, 0, 'det(A)=5')
    assert view(client)['topics']['determinant']['status'] == 'verified'
    answer(client, generate(client, latest))
    assert view(client)['topics']['determinant']['status'] == 'independent'


def test_later_retest_failure_supersedes_a_success(client):
    variant = generate(client, work(client, 'det(A)=5'))
    answer(client, variant)
    unlock(client, variant)
    retest = client.post('/api/variants/' + variant + '/retest', json={}).json()['id']
    answer(client, retest, False)
    data = view(client)
    assert data['topics']['determinant']['status'] == 'needs_repair'
    assert data['mistakes'][0]['source'] == 'retest'
    answer(client, retest)
    after = view(client)
    assert after['open'] == 0 and after['topics']['determinant']['retest'] == 0
    assert after['topics']['determinant']['status'] == 'verified'


def test_quiz_history_uses_submitted_question_identity_and_ignores_active_draft(client):
    def start():
        paper = client.post('/api/exam/attempts', json={'scope':['determinant']}).json()
        with client.app.state.db() as db:
            questions = db.get(ExamPaper, paper['id']).questions
        return paper['id'], questions

    def submit(paper_id, questions, wrong):
        answers = {q['id']:{'choice':(q['correct'] + int(wrong and i == 0)) % 4,
                            'confidence':'sure' if i == 0 else 'guess'} for i, q in enumerate(questions)}
        client.put('/api/exam/attempts/' + paper_id,
                   json={'answers': answers, 'expected_version':1, 'submit':True}).raise_for_status()

    first, items = start()
    assert view(client) == build_insights([], [], [])
    submit(first, items, True)
    data = view(client)
    item, = data['mistakes']
    assert item['source'] == 'exam' and item['category'] == '有把握却答错'
    assert data['topics']['determinant']['status'] == 'needs_repair'
    assert item['action']['kind'] == 'exercise'
    assert all(key not in json.dumps(data) for key in ('"choice"', '"correct"', '"explanation"', '"options"'))
    assert data['topics']['determinant']['exam_correct'] == 1
    assert data['topics']['determinant']['exam_total'] == 2
    other, other_items = start()
    assert view(client) == data
    submit(other, other_items, False)
    # Alternating A/B forms have different questions. Mastery of B cannot erase an A error.
    assert view(client)['open'] == 1
    same, same_items = start()
    submit(same, same_items, False)
    corrected = view(client)
    assert corrected['total'] == 1 and corrected['open'] == 0
    assert corrected['mistakes'][0]['corrected_at']
    assert corrected['topics']['determinant']['status'] == 'in_progress'


def test_another_learner_cannot_see_the_archive_or_its_evidence(client):
    work(client, 'det(A)=111')
    assert view(client)['open'] == 1
    other = client.post('/api/auth/guest', json={}).json()
    data = client.get('/api/exam', headers={'Authorization':'Bearer ' + other['token']}).json()
    assert data['insights'] == build_insights([], [], [])


def test_diagnostic_categories_follow_the_actual_first_issue(client):
    work(client, 'R2 <- R2 + 3*R1', exercise='row-01')
    work(client, 'A是对称矩阵', '所以A可逆', exercise='inverse-01')
    work(client, 'v＝[[0],[0]]', exercise='eigenvectors-01')
    data = view(client)
    categories = {item['concept_id']: item['category'] for item in data['mistakes']}
    assert categories == {'row-operation':'行变换不符', 'invertibility':'前提未满足',
                          'eigenvectors':'特征向量条件'}
    assert len({item['id'] for item in data['mistakes']}) == data['open'] == 3


def test_revised_error_does_not_reopen_after_a_late_hint(client):
    first = work(client, '1+1=2')
    revise(client, first, 0, 'det(A)=26')
    with client.app.state.db() as db:
        row = db.get(LearningSession, first)
        submitted = row.revisions[0]['revised_at']
    assert view(client)['mistakes'][0]['at'] == submitted
    work(client, 'det(A)=5')
    corrected = view(client)
    client.post('/api/sessions/' + first + '/hints', json={'level':1}).raise_for_status()
    assert view(client) == corrected and corrected['open'] == 0


def test_legacy_revisions_with_only_second_precision_keep_revision_order(client):
    session = work(client, 'det(A)=3')
    revise(client, session, 0, 'det(A)=7')
    revise(client, session, 1, 'det(A)=5')
    with client.app.state.db() as db:
        row = db.get(LearningSession, session)
        legacy_stamp = row.created_at.isoformat(timespec='seconds') + 'Z'
        row.revisions = [dict(steps=r['steps'], diagnosis=r['diagnosis'], at=legacy_stamp)
                         for r in row.revisions]
        row.events = [{'kind':'verified', 'at':legacy_stamp}]
        db.commit()
    data = view(client)
    item, = data['mistakes']
    assert data['open'] == 0 and item['count'] == 2 and item['corrected_at'] >= item['at']
    assert data['topics']['determinant']['status'] == 'verified'
    assert view(client) == data
