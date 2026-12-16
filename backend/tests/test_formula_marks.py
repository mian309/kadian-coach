"""Independent synthetic layouts, no classroom material or network needed."""
from PIL import Image, ImageDraw

from coach.formula_marks import _equal, _indices, _powers, _ruled_zero, _slash_fraction


def reader(mapping):
    def views(image, heights=(48, 68, 86), minimum=.75):
        value = mapping.get(image.size, mapping.get('default'))
        return [(value, .98)] * len(heights) if value else []
    return views


def test_subscripts_need_a_lower_mark_after_every_variable():
    page = Image.new('L', (400, 120), 255)
    boxes = [(0, 18, 50, 73), (61, 74, 12, 36), (110, 57, 34, 5), (167, 18, 50, 73),
             (225, 76, 26, 42), (270, 48, 42, 7), (273, 72, 39, 7), (342, 26, 45, 66)]
    read = reader({page.size: 'z,-z4=6', (50,73): 'Z', (12,36): '1', (26,42): '4', (45,66): '6'})
    result = _indices(page, boxes, read)
    assert result['candidate'] == 'z_{1}-z_{4}=6' and 'text' not in result
    boxes[1] = (61, 29, 12, 36)
    assert _indices(page, boxes, read) is None


def test_exponents_are_not_baseline_digits():
    page = Image.new('L', (400, 180), 255)
    boxes = [(0, 55, 80, 105), (81, 9, 38, 55), (156, 78, 48, 6), (155, 112, 52, 7),
             (230, 62, 55, 97), (291, 21, 36, 51), (340, 66, 50, 90)]
    read = reader({page.size:'a=b5c', (80,105):'a', (38,55):'3', (36,51):'5'})
    assert _powers(page, boxes, read)['candidate'] == 'a^{3}=b^{5}c'
    boxes[5] = (291, 105, 36, 51)
    assert not _powers(page, boxes, read)


def test_ruled_page_keeps_an_unexplained_minus_or_dot():
    page = Image.new('L', (400, 180), 255)
    boxes = [(0, 35, 75, 118), (110, 70, 49, 7), (113, 99, 48, 6),
             (230, 20, 120, 145), (360, 0, 30, 9), (371, 168, 22, 11)]
    line = [('z=0', .99)] * 3
    read = reader({(75,118):'Z', (120,145):'0'})
    assert not _ruled_zero(page, boxes, line, read)
    ImageDraw.Draw(page).ellipse((230,20,349,164),outline=0,width=12)
    assert _ruled_zero(page, boxes, line, read)['text'] == 'z=0'
    for mark in ((180,84,34,5), (200,112,8,9)):
        assert not _ruled_zero(page, sorted(boxes+[mark]), line, read)
    assert not _equal([(54,30,45,6),(100,63,32,5)])


def test_slanted_fraction_requires_independent_digit_readings():
    page = Image.new('L', (440, 260), 255)
    boxes = [(10, 83, 52, 6), (11, 106, 52, 7), (85, 50, 62, 92),
             (165, 10, 110, 230), (290, 118, 69, 99)]
    ImageDraw.Draw(page).line((274,10,165,239),fill=0,width=6)
    read = reader({(62,92):'7', (69,99):'8', 'default':'=7/8'})
    assert _slash_fraction(page, boxes, read)['candidate']=='=7/8'
    bad = reader({(62,92):'7', (69,99):'9', 'default':'=7/8'})
    assert not _slash_fraction(page, boxes, bad)
