from coach.course_catalog import CHAPTERS, TOPICS, NEW_TOPICS, ordered_topics


def test_six_chapters_and_acyclic_seventeen_topic_catalog():
    assert len(CHAPTERS) == 6 and len(TOPICS) == 17 and len(NEW_TOPICS) == 12
    assert {t['chapter_id'] for t in TOPICS.values()} == {c['id'] for c in CHAPTERS}
    ordered = ordered_topics(list(TOPICS), {'diagonalization': 100})
    assert len(ordered) == 17
    for key, topic in TOPICS.items():
        assert all(ordered.index(pre) < ordered.index(key) for pre in topic['prerequisites'])


def test_unselected_prerequisites_do_not_silently_expand_scope():
    assert ordered_topics(['positive-definite','eigenvalues'], {'positive-definite':100}) == ['eigenvalues','positive-definite']
    assert ordered_topics(['positive-definite']) == ['positive-definite']
