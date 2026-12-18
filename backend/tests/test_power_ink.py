"""Non-fixture shapes: no labels, case numbers or public photographs needed."""

from PIL import Image, ImageDraw
import pytest

pytest.importorskip('cv2')
from coach import power_ink, dark_script
from coach.ink_details import read_details
from coach.formula_review import review_result


def tower(levels, flat=False, dots=True):
    im = Image.new('RGB', (730, 370), 'white')
    pen = ImageDraw.Draw(im)
    pen.line([(25, 220), (82, 220), (25, 332), (84, 332)], 'black', width=6)
    pen.line([(100, 305), (119, 305), (119, 345), (101, 345)], 'black', width=5)
    for y in (254, 282):
        pen.line((157, y, 197, y), 'black', width=5)
    for n in range(levels):
        x, y = 225 + 109 * n, 201 - (0 if flat else 60 * n)
        pen.line((x, y, x + 94, y + 125), 'black', width=6)
        pen.line((x + 38, y + 50, x + 5, y + 116), 'black', width=6)
    if dots:
        for k in range(3):
            xx, yy = x + 74 + 21 * k, y + 24 - 9 * k
            pen.ellipse((xx, yy, xx + 5, yy + 5), fill='black')
    return im


@pytest.mark.parametrize('n', [3, 4])
def test_tower_groups_right_to_left_and_keeps_visible_ellipsis(n):
    def reader(im, detect):
        r = (im.width - 16) / (im.height - 16)
        if 0.51 < r < 0.6:
            return [('Z', 0.99)]
        if 0.38 < r <= 0.50:
            return [('3', 0.99)]
        if 0.66 < r < 0.84:
            return [('λ', 0.96)]
        return []

    row = read_details(tower(n), reader)
    assert row
    values = row.get('choices', [row.get('candidate')])
    assert 'Z_{3}=' + r'\lambda^{' * n + r'\cdot^{\cdot^{\cdot}}' + '}' * n in values
    ans = review_result(row)
    assert not ans['text'] and not ans['steps'] and ans['needs_confirmation']


@pytest.mark.parametrize('flat,dots', [(True, True), (False, False)])
def test_no_tower_without_increasing_baselines_and_dots(flat, dots):
    res = read_details(tower(3, flat, dots), lambda *_: [('λ', 0.99)])
    assert r'\cdot^' not in str(res)


def test_no_conversion_from_blank_glyph_votes():
    assert not read_details(tower(3), lambda *_: [])


def test_coordinates_do_not_rewrite_math_as_words():
    assert dark_script.choose('xYzK', 0.93, [('Xyzk', 0.96)] * 8, 4) is None
    assert dark_script.choose('n+12', 0.65, [('n12', 0.96)] * 8, 3) is None
    assert dark_script.choose('AM12', 0.81, [('AM17', 0.99)] * 7, 4) is None
    assert dark_script.choose('AR992', 0.72, [('AR92', 0.99)] * 7, 3)[0] == 'AR92'


def test_do_not_expand_operators_or_unreliable_numbers():
    assert power_ink.number(['5', '5', '6']) is None
    assert power_ink.number(['7', '7', '7']) == '7'
    assert power_ink.number(['0', '0', '0']) == '0'
    assert power_ink.number(['9-', '9-', '9-']) is None


def test_only_a_diagonal_stroke_can_be_a_slash():
    from coach.nearby_ink import slash
    import numpy as np

    m = np.zeros((86, 90), dtype=bool)
    for y in range(86):
        m[y, 85 - y : 90 - y] = True
    m[:12, :5] = True
    assert slash(m)
    assert not slash(m[:, ::-1])
    m[:] = False
    m[7:13, :] = True
    m[-14:-8, :] = True
    assert not slash(m)


def test_only_matching_digit_evidence_can_restore_a_power():
    from coach.nearby_ink import raised

    assert raised((18, 52, 29, 46), (40, 23, 17, 24))
    assert not raised((18, 52, 29, 46), (40, 68, 17, 24))
    assert not raised((18, 52, 29, 46), (150, 23, 17, 24))


def _stroke_letter(roof=False):
    im = Image.new('RGB', (380, 398), 'white')
    d = ImageDraw.Draw(im)
    d.ellipse((46, 94, 338, 370), outline='black', width=6)
    d.line((24, 341, 316, 112), 'black', width=6)
    if roof:
        d.line([(108, 63), (189, 12), (268, 63)], 'black', width=6)
    return im


@pytest.mark.parametrize('roof', [True, False])
def test_require_visible_hat_and_never_invent_second_side(roof):
    row = read_details(_stroke_letter(roof), lambda *_: [('θ', 0.98)])
    assert row and row['choices']
    assert all(('hat' in c) == roof and '=' not in c for c in row['choices'])


def test_no_minus_when_a_low_or_high_dash_is_outside_the_line():
    from coach.ink_details import _Ink

    for y in [2, 145]:
        frame = Image.new('L', (480, 168), 255)
        boxes = [(0, y, 56, 6), (88, 4, 6, 160)] + [(110 + 46 * i, 45, 16, 59) for i in range(7)]
        assert not _Ink(frame, boxes, lambda *_: []).scripts()


def test_only_remove_a_faint_repeated_page_mark_and_keep_an_undo():
    frame = Image.new('RGB', (420, 172), '#f7f7f7')
    draw = ImageDraw.Draw(frame)
    mark = {'text': '+', 'region': [0, 0.02, 0.07, 0.14], 'confidence': 0.6}
    word = {'text': 'Notes', 'confidence': 0.97}

    def reader(*_):
        return [('Notes', 0.98)]

    for x in (14, 96, 178, 260, 342):
        draw.line((x - 5, 14, x + 5, 14), fill='#999999', width=2)
        draw.line((x, 9, x, 19), fill='#999999', width=2)
        out = dark_script.reconcile(frame, [mark, word.copy()], reader)
        if x < 260:
            assert len(out) == 2
    assert len(out) == 1 and out[0]['raw_text'] == '+ Notes' and out[0]['uncertain']
    draw.line((14, 9, 14, 19), fill='black', width=3)
    assert len(dark_script.reconcile(frame, [mark, word.copy()], reader)) == 2


def test_repeated_votes_cannot_drop_a_high_confidence_digit():
    assert dark_script.choose('AB111', 0.997, [('AB11', 0.996)] * 10, 2) is None
