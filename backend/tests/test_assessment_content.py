"""The public bank has no shared question between training and the three timed papers."""

from collections import Counter

from coach.assessment_bank import PACKS
from coach.assessment_items import grade, public_question
from coach.course_catalog import CHAPTERS, TOPICS


def test_levels_coverage_and_blueprint():
    drills = [pack for pack in PACKS.values() if pack['mode'] == 'drill']
    papers = [pack for pack in PACKS.values() if pack['mode'] == 'mock']
    assert len(drills) == 36 and len(papers) == 3
    for chapter in CHAPTERS:
        assert Counter(
            pack['level'] for pack in drills if pack['questions'][0]['chapter'] == chapter['id']
        ) == {'期末综合': 2, '考研提升': 2, '压轴挑战': 2}
    for pack in drills:
        assert len(pack['questions']) == 1 and pack['questions'][0]['guide']
    for paper in papers:
        questions = paper['questions']
        assert Counter(q['kind'] for q in questions) == {'choice': 6, 'fill': 6, 'work': 5, 'proof': 1}
        assert [q['points'] for q in questions] == [3] * 12 + [10] * 4 + [12, 12]
        assert paper['minutes'] == 120
        for start in (0, 6, 12):
            assert len(set(q['chapter'] for q in questions[start : start + 6])) == 6


def test_all_keys_points_explanations_guide_and_basis_vectors():
    seen = set()
    topics = set()
    for pack_id, pack in PACKS.items():
        assert pack['id'] == pack_id and pack['minutes'] > 0
        for q in pack['questions']:
            topics.add(q['topic'])
            signature = (q['latex'], q['prompt'])
            assert signature not in seen and q['topic'] in TOPICS and q['prompt']
            seen.add(signature)
            assert q['trap'] and len(q['solution']) >= (2 if q['kind'] in ('proof', 'work') else 1)
            assert 'guide' not in public_question(q)
            assert all(p['points'] > 0 for p in q['parts'])
            for part in q['parts']:
                if part['kind'] == 'choice':
                    assert len(set(part['options'])) == len(part['options'])
                    assert part['expected'][0] in 'ABCD'[: len(part['options'])]
                if part['kind'] in ('matrix', 'basis'):
                    r, c = part['shape']
                    assert len(part['expected']) == r * c and max(r, c) <= 4
            checked = grade(q, {'cells': [p['expected'] for p in q['parts']]})
            assert checked['earned'] + checked['manual'] == q['points'], (pack_id, q)
            assert grade(q, {})['earned'] == 0
            if q['kind'] == 'proof':
                assert len(q['criteria']) >= 3 and not q['parts']
    assert len(seen) == 90
    assert topics == set(TOPICS)
