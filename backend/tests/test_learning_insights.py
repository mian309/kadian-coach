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
from coach.practice_selection import choose_practice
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


def test_recognition_report_does_not_erase_independent_evidence(client):
    original = work(client, 'det(A)=5')
    answer(client, generate(client, original))
    photo = work(client, 'det(A)=11')
    path = '/api/sessions/' + photo + '/coach'
    client.post(path, json={'version':0, 'revision':0, 'feedback':'recognition'}).raise_for_status()
    progress = view(client)['topics']['determinant']
    assert progress['status'] == 'independent' and progress['action']['id'] == photo
    assert '原稿' in progress['reason']
    client.post(path, json={'version':1, 'revision':0, 'feedback':'arithmetic'}).raise_for_status()
    assert view(client)['topics']['determinant']['status'] == 'needs_repair'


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


def test_corrected_line_closes_only_its_own_item_even_when_next_line_is_wrong(client):
    session = work(client, '1 + 1 = 8', 'det(A)=99')
    revise(client, session, 0, '1+1=2', 'det(A)=99')
    data = view(client)
    assert data['total'] == 2 and data['open'] == 1
    active, resolved = data['mistakes']
    assert resolved['step'] == 1 and resolved['corrected_at'] == active['at']
    assert 'focusIssue' not in resolved['action']
    assert active['step'] == 2 and active['action']['focusIssue']
    revise(client, session, 1, '1+1=7', 'det(A)=99')
    reopened = view(client)
    assert reopened['open'] == 2 and reopened['mistakes'][0]['count'] == 2
    assert reopened['mistakes'][0]['step'] == 1
    assert 'focusIssue' not in reopened['mistakes'][1]['action']
    revise(client, session, 2, '1+1=2', 'det(A)=5')
    assert view(client)['open'] == 0


@pytest.mark.parametrize('replacement', ['1+1=2', '此处看不清', 'det(A)=det(A)'])
def test_unrelated_or_unverified_replacement_does_not_close_or_focus_old_step(client, replacement):
    session = work(client, 'det(A)=9')
    revise(client, session, 0, replacement)
    item, = view(client)['mistakes']
    assert not item['corrected_at']
    assert item['action'] == {'kind': 'session', 'id': session}


def test_other_session_correction_opens_the_actual_passed_solution(client):
    old = work(client, 'det(A)=99')
    correct = work(client, 'det(A)=5')
    data = view(client)
    item, = data['mistakes']
    assert item['corrected_at']
    assert item['action'] == {'kind':'session', 'id':correct}
    revise(client, old, 0, 'det(A)=7')
    data = view(client)
    reopened, = data['mistakes']
    assert reopened['count'] == 2 and not reopened['corrected_at']
    assert reopened['action'] == {'kind':'session', 'id':old, 'focusIssue':True}
    assert data['topics']['determinant']['steps'] == 0


def test_guidance_cannot_offer_more_revisions_once_session_is_full(client):
    session = work(client, 'det(A)=3')
    with client.app.state.db() as db:
        row = db.get(LearningSession, session)
        row.revisions = [{'at':row.created_at.isoformat()+'Z', 'diagnosis':row.diagnosis}] * 100
        db.commit()
    data = view(client)
    action = {'kind':'exercise', 'id':'det-01'}
    assert data['topics']['determinant']['action'] == action
    assert data['mistakes'][0]['action'] == action


def test_first_correct_without_old_submission_detail_counts_but_does_not_override_recent_error(client):
    variant = generate(client, work(client, 'det(A)=5'))
    with client.app.state.db() as db:
        row = db.get(Variant, variant)
        row.first_correct = row.completed = True
        db.commit()
    assert view(client)['topics']['determinant']['independent'] == 1
    work(client, 'det(A)=99')
    assert view(client)['topics']['determinant']['status'] == 'needs_repair'


def test_practice_order_follows_submissions_even_with_newer_attempt_or_later_hint(client):
    original = work(client, 'det(A)=0')
    work(client, 'det(A)=5')
    revise(client, original, 0, 'det(A)=6')
    def selected():
        with client.app.state.db() as db:
            return choose_practice('determinant', db.query(LearningSession).all())['exercise_id']
    assert selected() == 'det-01'
    work(client, 'det(A)=0', exercise='det-02')
    assert selected() == 'det-02'
    client.post('/api/sessions/' + original + '/hints', json={'level':1}).raise_for_status()
    assert selected() == 'det-02'


def test_old_second_precision_revisions_do_not_reopen_on_hint(client):
    first = work(client, '1+1=2')
    revise(client, first, 0, 'det(A)=99')
    with client.app.state.db() as db:
        row = db.get(LearningSession, first)
        row.revisions = [{k:v for k,v in r.items() if k!='revised_at'} for r in row.revisions]
        db.commit()
    work(client, 'det(A)=5')
    assert view(client)['open'] == 0
    client.post('/api/sessions/' + first + '/hints', json={'level':1}).raise_for_status()
    assert view(client)['open'] == 0


def test_equivalent_spacing_and_latex_do_not_create_a_second_mistake(client):
    session = work(client, 'det(A)=9')
    revise(client, session, 0, r'\det(A) ＝ 9')
    revise(client, session, 1, '|A| = 9')
    row, = view(client)['mistakes']
    assert row['count'] == 1 and not row['corrected_at']
    revise(client, session, 2, 'det(A)=det(A)+0')
    assert view(client)['open'] == 1
    revise(client, session, 3, 'det(A)=5')
    assert view(client)['open'] == 0


def test_clearing_one_error_requires_a_verified_prefix(client):
    session = work(client, '1+1=2', '2+2=8')
    revise(client, session, 0, '前一行识别不清', '2+2=4')
    assert view(client)['open'] == 1
    revise(client, session, 1, '1+1=2', '2+2=4')
    data = view(client)
    assert data['open'] == 0
    assert data['topics']['determinant']['status'] == 'in_progress'


def test_newer_independent_success_can_start_due_retest_despite_older_variant_error(client):
    stale = generate(client, work(client, 'det(A)=5'))
    answer(client, stale, False)
    fresh = generate(client, work(client, 'det(A)=5'))
    answer(client, fresh)
    unlock(client, fresh)
    data = view(client)
    assert data['open'] == 1 and data['mistakes'][0]['action']['id'] == stale
    topic = data['topics']['determinant']
    assert topic['status'] == 'independent'
    assert topic['action'] == {'kind':'retest','id':fresh}


def test_correct_guesses_are_not_mistakes_or_proof_of_mastery(client):
    paper = client.post('/api/exam/attempts', json={'scope':['determinant']}).json()
    with client.app.state.db() as db:
        questions = db.get(ExamPaper, paper['id']).questions
    answers = {q['id']:{'choice':q['correct'], 'confidence':'guess'} for q in questions}
    client.put('/api/exam/attempts/' + paper['id'], json={
        'answers':answers, 'expected_version':1, 'submit':True}).raise_for_status()
    data = view(client)
    assert data['total'] == 0
    topic = data['topics']['determinant']
    assert topic['status'] == 'in_progress' and topic['exam_correct'] == 2
    assert '把握' in topic['reason'] and topic['independent'] == 0


def exhaust(client, variant):
    answer(client, variant, False)
    with client.app.state.db() as db:
        row = db.get(Variant, variant)
        row.attempts = 30
        row.submissions = row.submissions * 30
        db.commit()


def test_ended_variant_is_not_offered_for_another_attempt(client):
    variant = generate(client, work(client, 'det(A)=5'))
    exhaust(client, variant)
    data = view(client)
    error, = data['mistakes']
    assert error['count'] == 30 and '上限' in error['reason']
    assert data['topics']['determinant']['action'] == {'kind':'exercise', 'id':'det-01'}
    assert error['action'] == data['topics']['determinant']['action']


def make_retest(client, variant):
    answer(client, variant)
    unlock(client, variant)
    response = client.post('/api/variants/' + variant + '/retest', json={})
    response.raise_for_status()
    return response.json()['id']


@pytest.mark.parametrize('retest', [False, True])
def test_genuine_retry_resolves_only_exhausted_variant_preserving_count_and_first_result(client, retest):
    original = generate(client, work(client, 'det(A)=5'))
    if retest:
        original = make_retest(client, original)
    exhaust(client, original)
    before, = view(client)['mistakes']
    replacement = generate(client, work(client, 'det(A)=5'))
    if retest:
        replacement = make_retest(client, replacement)
    answer(client, replacement, False)
    assert view(client)['open'] == 2
    answer(client, replacement)
    data = view(client)
    assert data['open'] == 0 and data['total'] == 2
    repaired, old = data['mistakes']
    assert old['id'] == before['id'] and old['at'] == before['at'] and old['count'] == 30
    assert old['corrected_at'] == repaired['corrected_at'] == data['topics']['determinant']['last_at']
    assert old['recovered_by_retry'] is True and '补练' in old['reason']
    assert old['action'] == {'kind':'variant', 'id':original}
    assert not repaired.get('recovered_by_retry')
    topic = data['topics']['determinant']
    assert topic['open'] == 0 and topic['action'] != before['action']
    assert topic['retest'] == 0 and topic['independent'] == (2 if retest else 0)
    later = generate(client, work(client, 'det(A)=5'))
    if retest:
        later = make_retest(client, later)
    answer(client, later)
    assert view(client)['mistakes'] == data['mistakes']


def test_old_success_other_exercise_sample_and_preexisting_parallel_variant_cannot_repair_exhaustion(client):
    prior = generate(client, work(client, 'det(A)=5'))
    answer(client, prior)
    parallel = generate(client, work(client, 'det(A)=5'))
    exhausted = generate(client, work(client, 'det(A)=5'))
    exhaust(client, exhausted)
    answer(client, parallel)
    unlock(client, prior)
    retest = client.post('/api/variants/' + prior + '/retest', json={}).json()['id']
    answer(client, retest)
    answer(client, generate(client, work(client, 'det(A)=11', exercise='det-02')))
    answer(client, generate(client, work(client, 'det(A)=5', mode='sample')))
    item, = view(client)['mistakes']
    assert item['corrected_at'] is None and not item.get('recovered_by_retry')
    assert item['action'] == {'kind':'exercise', 'id':'det-01'}


def test_exhausted_and_answerable_variants_on_same_exercise_have_distinct_recovery_paths(client):
    exhausted = generate(client, work(client, 'det(A)=5'))
    exhaust(client, exhausted)
    active = generate(client, work(client, 'det(A)=5'))
    answer(client, active, False)
    answer(client, generate(client, work(client, 'det(A)=5')))
    data = view(client)
    assert data['open'] == 1
    current, old = data['mistakes']
    assert current['action'] == {'kind':'variant', 'id':active} and not current['corrected_at']
    assert old['recovered_by_retry'] and data['topics']['determinant']['independent'] == 1


def test_old_second_precision_first_answer_cannot_predate_variant_creation(client):
    session = work(client, 'det(A)=99')
    revise(client, session, 0, 'det(A)=5')
    variant = generate(client, session)
    answer(client, variant)
    with client.app.state.db() as db:
        started = now().replace(microsecond=0) - timedelta(minutes=1)
        source = db.get(LearningSession, session)
        source.created_at = started + timedelta(microseconds=200)
        source.updated_at = started + timedelta(microseconds=400)
        source.revisions = [dict(source.revisions[0], revised_at=source.updated_at.isoformat() + 'Z')]
        row = db.get(Variant, variant)
        row.created_at = started + timedelta(microseconds=600)
        row.submissions = [dict(row.submissions[0], at=started.isoformat() + 'Z')]
        earliest = row.created_at.isoformat() + 'Z'
        db.commit()
    topic = view(client)['topics']['determinant']
    assert topic['status'] == 'independent' and topic['last_at'] >= earliest


def test_recent_uncertain_input_does_not_turn_a_historical_pass_into_an_action_on_another_question(client):
    first = work(client, '未能识别', mode='photo')
    done = work(client, 'det(A)=11', exercise='det-02')
    topic = view(client)['topics']['determinant']
    assert topic['steps'] == 1 and topic['uncertain'] == 1
    assert topic['action'] == {'kind':'generate', 'id':done}
    revise(client, first, 0, '手写难以核验')
    topic = view(client)['topics']['determinant']
    assert topic['action'] == {'kind':'session', 'id':first, 'focusIssue':True}
    assert '不能核验' in topic['reason'] and '原稿' in topic['reason']
