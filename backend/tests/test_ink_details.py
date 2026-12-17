"""Geometric and consent boundaries without OCR model downloads."""

import pytest
from PIL import Image, ImageDraw

pytest.importorskip('cv2')

from coach.ink_details import _Ink, _options, _stack, read_details
from coach.formula_review import review_result


@pytest.mark.parametrize('u,v', [('k', 'D'), ('a', 'Z'), ('b', 'W')])
def test_two_independent_subtractions_do_not_share_a_variable(u, v):
    im = Image.new('L', (380, 320), 255)
    pen = ImageDraw.Draw(im)
    pen.line([(56, 0), (6, 115), (6, 202), (56, 319)], fill=0, width=6)
    pen.line([(324, 0), (374, 115), (374, 202), (324, 319)], fill=0, width=6)
    boxes = [
        (0, 0, 60, 320),
        (84, 18, 45, 85),
        (84, 185, 45, 85),
        (160, 61, 55, 8),
        (160, 230, 55, 8),
        (248, 16, 23, 90),
        (248, 186, 23, 90),
        (320, 0, 60, 320),
    ]
    ink = _Ink(im, boxes, None)
    values = {(1,): u, (2,): v, (1, 3, 5): u + '-5', (2, 4, 6): v + '-7'}
    ink.words = lambda *idx: [values.get(idx, '')] * 3
    ink.lean = lambda *idx: [values.get(idx, '')] * 4
    assert ink.column()['candidate'] == _stack(u + '-5', v + '-7')
    boxes[3] = (160, 61, 10, 40)
    assert ink.column() is None


def test_uncertain_digit_never_fills_a_step_or_selects_a_default():
    values = ['m=7', 'm=2']
    r = review_result(_options(values + values, '选一个'))
    assert r['review']['choices'] == values and 'candidate' not in r['review']
    assert r['needs_confirmation'] and not r['steps'] and not r['text']


def test_powers_need_an_independent_read_and_a_raised_position():
    boxes = [
        (0, 0, 40, 160),
        (55, 120, 12, 61),
        (84, 120, 33, 60),
        (150, 70, 34, 8),
        (152, 99, 34, 8),
        (213, 20, 25, 156),
        (241, 64, 65, 90),
        (322, 3, 38, 172),
        (380, 34, 59, 128),
        (456, 20, 35, 151),
        (498, 4, 46, 76),
    ]
    ink = _Ink(Image.new('L', (600, 200), 255), boxes, None)
    values = {(): 'A23=(B/D)T', (1, 2): '23', (6, 7, 8): 'B/D', (10,): 'T'}
    ink.words = lambda *ids: [values.get(ids, '')] * 3
    assert ink.inline()['choices'] == ['A_{23}=(B/D)^{T}', 'A_{23}=(B/D)^{t}']
    values[(1, 2)] = '22'
    assert ink.inline() is None
    values[(1, 2)] = '23'
    boxes[10] = (498, 94, 46, 76)
    assert ink.inline() is None


@pytest.mark.parametrize('shape', [(64, 25), (1350, 250), (450, 680), (800, 400)])
def test_size_and_blank_guards_skip_the_reader(shape):
    assert not read_details(Image.new('L', shape, 255), lambda *_: pytest.fail('unexpected OCR'))
