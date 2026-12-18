"""Use different digits and proportions from the public examples."""

import pytest
from PIL import Image, ImageDraw

pytest.importorskip('cv2')

from coach.ink_details import read_details
from coach.formula_review import review_result


def fraction(roof=True, rule=True, bottom_index=False):
    page = Image.new('RGB', (368, 350), 'white')
    d = ImageDraw.Draw(page)
    d.line((178, 11, 179, 89), 'black', 6)
    if rule:
        d.line((45, 123, 317, 126), 'black', 6)
    hook = [(48, 245), (108, 288), (118, 167)]
    if roof:
        hook.append((309, 169))
    d.line(hook, 'black', 5)
    d.ellipse((141, 207, 200, 286), outline='black', width=4)
    if bottom_index:
        d.line([(230, 271), (248, 304), (263, 272)], 'black', 5)
    return page


def glyph(view, detect):
    ratio = (view.width - 16) / (view.height - 16)
    if ratio < 0.26:
        return [('1', 0.99)]
    if 0.59 < ratio < 0.84:
        return [('8', 0.99)]
    if 0.9 < ratio < 1.22:
        return [('v', 0.99)]
    return []


@pytest.mark.parametrize('index', [False, True])
def test_fraction_rule_and_root_have_separate_roles(index):
    r = read_details(fraction(bottom_index=index), glyph)
    assert r
    target = r'\frac{1}{\sqrt{8}_{v}}' if index else r'\frac{1}{\sqrt{8}}'
    assert target in r.get('choices', [r.get('candidate')])
    result = review_result(r)
    assert not result['text'] and not result['steps'] and result['needs_confirmation']


@pytest.mark.parametrize('params', [{'roof': False}, {'rule': False}])
def test_no_root_or_missing_rule_is_not_a_fraction(params):
    result = read_details(fraction(**params), glyph)
    assert not result or 'frac' not in str(result)


def test_unknown_radicand_cannot_be_guessed():
    assert not read_details(fraction(), lambda *_: [])


def test_repeating_decoder_noise_is_not_pasted_over_a_short_line(monkeypatch):
    from coach import formula_images as f

    raw = r'\begin{array}{l}' + r'\displaystyle\mathcal{A}_{x}' * 36 + r'\end{array}'
    monkeypatch.setattr(
        f,
        '_recognize',
        lambda *args: dict(text=raw, steps=[raw], raw_text=raw, warnings=[], preprocessing={}),
    )
    result = f.recognize_formula(None, fraction(), None)
    assert not result['text'] and not result['steps'] and result['needs_confirmation']
    assert '重新' in result['review']['prompt']


def test_protect_structured_results_from_repetition_filter(monkeypatch):
    from coach import formula_images as f

    raw = r'\begin{pmatrix}' + r'\displaystyle\mathcal{A}_{x}&' * 36 + r'\end{pmatrix}'
    monkeypatch.setattr(
        f,
        '_recognize',
        lambda *args: dict(
            text=raw, steps=[raw], raw_text=raw, structure={'method': 'matrix'}, warnings=[], preprocessing={}
        ),
    )
    assert f.recognize_formula(None, fraction(), None)['text'] == raw


def test_accent_above_and_index_below_retain_independent_positions():
    page = Image.new('RGB', (370, 300), 'white')
    d = ImageDraw.Draw(page)
    d.line((62, 24, 203, 27), 'black', 5)
    d.line([(82, 212), (82, 70), (198, 214), (198, 72)], 'black', 6)
    d.line((253, 193, 255, 251), 'black', 6)

    def read(view, detect):
        aspect = (view.width - 16) / (view.height - 16)
        if aspect < 0.24:
            return [('3', 0.97)]
        if 0.64 < aspect < 0.9:
            return [('N', 0.98)]
        return [('N3', 0.98)]

    r = read_details(page, read)
    assert r and r.get('candidate') == r'\overline{N}_{3}'
    d.rectangle((53, 0, 235, 40), fill='white')
    assert 'overline' not in str(read_details(page, read))


def test_labelled_coordinates_need_both_separators_and_matching_glyphs():
    page = Image.new('RGB', (400, 230), 'white')
    d = ImageDraw.Draw(page)
    d.line([(24, 39), (24, 179), (84, 179)], 'black', 7)
    d.arc((98, 18, 159, 207), 90, 270, fill='black', width=6)
    d.line((170, 53, 173, 147), 'black', 6)
    d.line((213, 146, 206, 188), 'black', 5)
    d.ellipse((251, 54, 302, 149), outline='black', width=5)
    d.arc((317, 21, 386, 211), 270, 450, fill='black', width=6)

    def read(view, detect):
        aspect = (view.width - 16) / (view.height - 16)
        return [('L(1,0)' if aspect > 1 else '1' if aspect < 0.21 else '0' if aspect > 0.49 else 'L', 0.98)]

    r = read_details(page, read)
    assert r and r.get('candidate') == 'L(1,0)'
    d.rectangle((201, 136, 229, 199), fill='white')
    assert not read_details(page, read)
