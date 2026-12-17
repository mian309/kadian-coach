"""Local geometry checks. The OCR engine is optional for this test suite."""

import pytest
from PIL import Image, ImageDraw

pytest.importorskip('cv2')
from coach.ink_details import read_details
from coach.formula_review import review_result


def radical(index=True, roof=True):
    image = Image.new('RGB', (375, 240), 'white')
    pen = ImageDraw.Draw(image)
    hook = [(55, 137), (94, 202), (124, 37)]
    if roof:
        hook.append((315, 42))
    pen.line(hook, fill='black', width=6)
    pen.line([(180, 95), (240, 95), (195, 174)], fill='black', width=5)
    if index:
        pen.line([(42, 55), (69, 72), (52, 85), (73, 101), (47, 115)], fill='black', width=4)
    return image


def digits(view, detect):
    # Substitute the optional model only for isolated glyphs.
    ratio = (view.width - 16) / (view.height - 16)
    if ratio < 0.60:
        return [('3', 0.99)]
    if ratio < 0.90:
        return [('7', 0.99)]
    return []


@pytest.mark.parametrize('indexed,target', [(True, r'\sqrt[3]{7}'), (False, r'\sqrt{7}')])
def test_separate_degree_from_radicand(indexed, target):
    hit = read_details(radical(index=indexed), digits)
    assert hit and hit.get('candidate') == target
    result = review_result(hit)
    assert not result['steps'] and not result['text'] and result['needs_confirmation']


def test_missing_roof_or_unreadable_index_is_not_a_square_root():
    assert not read_details(radical(roof=False), digits)

    def no_degree(view, detect):
        return [v for v in digits(view, detect) if v[0] != '3']

    assert not read_details(radical(), no_degree)


def test_touching_digit_and_closing_absolute_bar():
    image = Image.new('RGB', (375, 235), 'white')
    pen = ImageDraw.Draw(image)
    pen.line([(55, 27), (57, 209)], fill='black', width=6)
    pen.line([(94, 124), (132, 124)], fill='black', width=5)
    pen.line([(169, 73), (218, 55), (244, 104), (169, 170), (264, 170)], fill='black', width=5)
    pen.line([(263, 30), (266, 203)], fill='black', width=6)

    def digit(view, detect):
        ratio = (view.width - 16) / (view.height - 16)
        if 0.52 < ratio < 0.86:
            return [('2', 0.99)]
        return []

    hit = read_details(image, digit)
    assert hit and hit.get('candidate') == '|-2|'
    pen.rectangle((252, 0, 295, 235), fill='white')
    assert not read_details(image, digit)


def test_accent_above_a_curved_letter_is_ambiguous():
    image = Image.new('RGB', (240, 220), 'white')
    pen = ImageDraw.Draw(image)
    pen.line([(30, 100), (77, 81), (108, 180), (139, 171), (205, 76)], fill='black', width=4)
    pen.line([(77, 35), (101, 45), (141, 26), (176, 36)], fill='black', width=4)
    hit = read_details(image, lambda *args: [('U', 0.96)])
    assert hit and {r'\tilde{v}', r'\tilde{u}'} <= set(hit['choices'])
    pen.rectangle((0, 0, 239, 57), fill='white')
    assert not read_details(image, lambda *args: [('U', 0.96)])


def test_small_dark_superscript_needs_both_levels_and_an_open_gap():
    im = Image.new('RGB', (95, 128), '#41413a')
    p = ImageDraw.Draw(im)
    p.line([(7, 72), (38, 110)], fill='#fafad4', width=4)
    p.line([(35, 68), (9, 112)], fill='#fafad4', width=4)
    p.line([(44, 31), (58, 14), (69, 21), (54, 39), (79, 41)], fill='#fafad4', width=4)

    def glyph(crop, detect):
        return [('X' if crop.width < crop.height else '2', 0.98)]

    result = read_details(im, glyph)
    assert result and 'x^{2}' in result['choices'] and 'X^{2}' in result['choices']
    p.line([(30, 80), (47, 22)], fill='#fafad4', width=6)
    assert not read_details(im, glyph)


def test_single_slash_on_an_oval_does_not_imply_an_equation():
    image = Image.new('RGB', (350, 340), 'white')
    p = ImageDraw.Draw(image)
    p.ellipse((67, 23, 321, 301), outline='black', width=6)
    p.line([(24, 249), (263, 90)], fill='black', width=5)
    hit = read_details(image, lambda *args: [('O', 0.95)])
    assert hit and r'\varnothing' in hit['choices'] and not hit.get('candidate')
    assert all('=' not in v for v in hit['choices'])
    p.rectangle((0, 0, 349, 339), fill='white')
    p.ellipse((67, 23, 321, 301), outline='black', width=6)
    assert not read_details(image, lambda *args: [('O', 0.95)])
