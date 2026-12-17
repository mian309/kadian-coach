"""Page inspection must not rewrite an answer or promote an ambiguous formula."""

import pytest
from PIL import Image, ImageDraw

pytest.importorskip('cv2')
from coach.proof_regions import mark_page
from coach.ink_details import _Ink, read_details
from coach.detached_ink import short_board, _power_prime
from coach.chalk_reading import _loop_at_bottom
from coach.formula_review import review_result


def page():
    im = Image.new('RGB', (900, 1200), 'white')
    pen = ImageDraw.Draw(im)
    rows = []
    for i in range(12):
        y = 45 + 83 * i
        for x in range(40, 300, 16):
            pen.rectangle((x, y, x + 5, y + 17), fill='#144389')
        for x in range(536, 682, 13):
            pen.rectangle((x, y, x + 6, y + 17), fill='#ef4236')
        rows.append(dict(text='A=0' if i % 2 else '由假设', region=[0.02, y / 1200, 0.38, (y + 20) / 1200]))
    return im, rows


def test_red_notes_are_bounded_in_source_order_and_never_in_the_submission():
    image, rows = page()
    calls = []

    def reader(im, det):
        assert not det and im.width <= 988 and im.mode == 'RGB'
        calls.append(im.size)
        return [('补充条件', 0.89)]

    raw = [s['text'] for s in rows]
    mark_page(image, rows, reader)
    assert [r['text'] for r in rows] == raw
    assert [r.get('kind') for r in rows] == [None, 'formula'] * 6
    notes = [n for row in rows for n in row.get('notes', [])]
    assert len(calls) == len(notes) == 6
    assert all(n['text'] == '补充条件' and n['region'][0] > 0.55 for n in notes)


@pytest.mark.parametrize('score', [float('nan'), 0.1, 0.61])
def test_faint_margin_keeps_crop_without_guessing(score):
    im, rows = page()
    mark_page(im, rows, lambda *_: [('伪造文字', score)])
    assert rows[0]['notes'][0]['text'] == ''
    assert rows[0]['notes'][0]['kind'] == 'margin'


def test_existing_margin_and_coordinates_respect_original_crop():
    im, rows = page()
    crop = (0.2, 0.15, 0.6, 0.65)
    for r in rows:
        r['region'] = [0.43, 0.15 + r['region'][1] * 0.5, 0.52, 0.15 + r['region'][3] * 0.5]
    mark_page(im, rows, lambda *_: [], crop)
    assert all(r['kind'] == 'margin' and r['uncertain'] for r in rows)
    assert not any(n['kind'] == 'margin' for r in rows for n in r.get('notes', []))


@pytest.mark.parametrize('op', ['>', '<'])
def test_board_symbol_and_digits_need_local_agreement(op):
    ink = _Ink(Image.new('L', (233, 86), 255), [(10 + 52 * i, 13, 32, 60) for i in range(4)], None)
    value = 't' + op + '85'
    ink.words = lambda *ids: [value[ids[0]] if ids else value] * 3
    result = review_result(short_board(ink))
    assert result['review']['candidate'] == value
    assert result['needs_confirmation'] and not result['steps'] and not result['text']
    ink.words = lambda *ids: [value[ids[0]] if ids and ids[0] != 2 else '6' if ids else value] * 3
    assert short_board(ink) is None


def test_unreadable_crop_and_partial_do_not_become_answers():
    assert (
        read_details(Image.new('RGB', (200, 60), '#223322'), lambda *_: pytest.fail('unwanted read')) is None
    )
    partial = review_result(dict(kind='handwriting', fragment='|T|', prompt='核对缺失部分'))
    assert not partial['text'] and not partial['steps'] and partial['needs_confirmation']
    assert not partial['review'].get('candidate')


def test_open_curves_do_not_produce_gamma():
    import numpy as np

    mask = np.zeros((120, 80), dtype='uint8')
    mask[:30, 0:72] = 1
    mask[25:90, 36:40] = 1
    assert not _loop_at_bottom(mask, (0, 0, 80, 120))


def test_digit_exponent_and_prime_must_be_above_the_baseline():
    boxes = [(i * 40, 25, 24, 65) for i in range(12)]
    boxes[5:7] = [(202, 36, 32, 6), (201, 58, 30, 6)]
    boxes[8] = (320, 1, 28, 21)
    boxes[11] = (442, 6, 5, 24)
    ink = _Ink(Image.new('L', (480, 98), 255), boxes, None)
    ink.words = (
        lambda *ids: [{(): '9x+3=8x′', (0,): '9', (3,): '+', (4,): '3', (7,): '8', (8,): 'b'}.get(ids, '')]
        * 3
    )
    assert _power_prime(ink)['candidate'] == r'9x+3=8^{b}x^{\prime}'
    boxes[8] = (320, 56, 28, 21)
    assert _power_prime(ink) is None
