"""Conservative eligibility checks for large, separately written arithmetic."""
from PIL import Image, ImageDraw
import pytest

from coach.formula_images import large_equation


def sheet():
    view = Image.new('RGB', (800, 500), 'white')
    draw = ImageDraw.Draw(view)
    for x in [110, 300, 500]:
        draw.line([(x, 180), (x, 280)], 'black', 6)
    draw.line([(170, 230), (240, 230)], 'black', 6)
    draw.line([(205, 195), (205, 265)], 'black', 6)
    for y in [210, 250]:
        draw.line([(360, y), (438, y)], 'black', 6)
    return view


def test_transcribe_even_when_equation_is_false():
    calls = []
    def read(image, detect):
        assert not detect
        calls.append(image.size)
        return [('1 + 1 = 1', .97)]
    result = large_equation(sheet(), read, lambda view: {'text': '1+1=1', 'warnings': []})
    assert result['text'] == '1+1=1'
    assert result['needs_confirmation'] and len(set(calls)) == 2


@pytest.mark.parametrize('other, score', [('1-1=1', .99), ('1+1=1', .85), ('1+1=1', float('nan')),
                                         ('11+1=1', 1), ('1+1=2', .99)])
def test_abstain_on_disagreement_or_uncertain_read(other, score):
    assert large_equation(sheet(), lambda *_: [(other, score)], lambda _: {'text': '1+1=1'}) is None


def test_no_flattening_scripts_dots_fractions_or_second_line():
    for pos in [(310, 129, 333, 165), (167, 278, 175, 285), (200, 350, 380, 360), (110, 360, 110, 450)]:
        image = sheet()
        ImageDraw.Draw(image).rectangle(pos, 'black')
        assert large_equation(image, lambda *_: [('1+1=1', .99)], lambda _: {'text': '1+1=1'}) is None


def test_refuse_a_missing_minus_or_a_fused_symbol():
    for value in ('1-1=1', '11=1', '1+1=11', '1+1+1'):
        assert large_equation(sheet(), lambda *_: [(value, .99)], lambda _: {'text': value}) is None
