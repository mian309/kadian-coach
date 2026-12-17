import pytest

from coach.proof_layout import proof_lines


def box(x, y, w, h=40):
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]


def test_proof_layout_keeps_line_order_and_weakest_score():
    texts = ['若 A 可逆', '且 AB=AC', '则 B=C', '与假设矛盾']
    boxes = [box(10, 20, 120), box(146, 21, 164), box(14, 81, 130), box(12, 140, 180)]
    lines = proof_lines(texts, [0.97, 0.9, 0.94, 0.99], boxes)
    assert [r['text'] for r in lines] == ['若 A 可逆 且 AB=AC', '则 B=C', '与假设矛盾']
    assert lines[0]['joined'] and lines[0]['uncertain'] and lines[0]['confidence'] == 0.9


@pytest.mark.parametrize(
    'other',
    [
        box(345, 20, 80),
        box(128, 50, 80),
        box(129, 16, 80, 13),
        box(8, 21, 90),
        [(1, 2)],
        None,
    ],
)
def test_columns_powers_overlaps_and_broken_layout_stay_separate(other):
    texts = ['原行', '下一行']
    assert [x['text'] for x in proof_lines(texts, [1, 1], [box(10, 20, 100), other])] == texts


def test_suggest_variable_only_in_corroborated_vector_definition():
    texts = ['设×为非零向量', '则 Ax=0', '2×3=6']
    lines = proof_lines(texts, [1] * 3)
    assert lines[0]['raw_text'] == texts[0] and lines[0]['uncertain'] and lines[0]['text'] == '设x为非零向量'
    assert lines[2]['text'] == texts[2]
    assert proof_lines(texts[:1], [1])[0]['text'] == texts[0]
    assert len(proof_lines(texts, [])) == 3


def test_preserve_independent_steps():
    assert len(proof_lines(['证明', '2) 假设'], [1, 1], [box(10, 20, 120), box(143, 22, 140)])) == 2
