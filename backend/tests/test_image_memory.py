"""No weights or network needed. Exercise the pinned detector's real preprocessing."""
from io import BytesIO

import pytest
from PIL import Image, ImageDraw

from coach import providers
from coach.image_utils import opaque_image
from test_api import client, identity


def test_rgb_pixels_are_reused_after_correcting_orientation():
    source = Image.new('RGB', (70, 40), 'white')
    source.putpixel((0, 0), (1, 2, 3))
    source.getexif()[274] = 6
    result = opaque_image(source)
    assert result.size == (40, 70)
    assert result.getpixel((39, 0)) == (1, 2, 3)
    assert result is source


@pytest.mark.parametrize('mode', ['RGBA', 'LA', 'RGB', 'P'])
def test_transparency_matches_white_composite_pixel_for_pixel(mode):
    pixels = Image.new('RGBA', (256, 32))
    for a in range(256):
        ImageDraw.Draw(pixels).line((a, 0, a, 31), fill=(a, 86, 209, a))
    source = pixels.convert(mode)
    if mode == 'RGB':
        source.info['transparency'] = (134, 86, 209)
    if mode == 'P':
        source.info['transparency'] = 0
    expected = Image.alpha_composite(Image.new('RGBA', source.size, 'white'), source.convert('RGBA')).convert('RGB')
    assert opaque_image(source).tobytes() == expected.tobytes()


def test_upload_uses_spooled_data_and_keeps_original_resolution(client, monkeypatch):
    from starlette.datastructures import UploadFile

    async def duplicate_body(*args, **kwargs):
        pytest.fail('upload should decode the spooled file without a second in-memory byte string')

    monkeypatch.setattr(UploadFile, 'read', duplicate_body)
    headers = identity(client)
    raw = BytesIO()
    original = Image.new('RGB', (2501, 90), 'white')
    original.putpixel((2500, 89), (32, 54, 76))
    original.save(raw, 'PNG')
    response = client.post('/api/uploads', headers=headers, files={'file': ('x.png', raw.getvalue(), 'image/png')})
    assert response.status_code == 200
    data = client.get('/api/uploads/' + response.json()['id'] + '/image', headers=headers).content
    with Image.open(BytesIO(data)) as stored:
        assert stored.size == original.size
        assert stored.tobytes() == original.tobytes()


def test_oversize_upload_rejected_before_decode(client):
    response = client.post('/api/uploads', headers=identity(client),
                           files={'file': ('x.png', b'0' * (10 * 1024 * 1024 + 1), 'image/png')})
    assert response.status_code == 413


def test_thin_text_crop_gets_margins_without_stretching_or_losing_pixels():
    source = Image.new('RGB', (2, 2400), 'black')
    view = providers._text_image(source)
    assert view.size == (75, 2400)
    assert view.getpixel((0, 0)) == (255, 255, 255)
    assert view.crop((36, 0, 38, 2400)).tobytes() == source.tobytes()


def test_empty_text_crop_reports_actionable_feedback(tmp_path, monkeypatch):
    import sys
    monkeypatch.setitem(sys.modules, 'numpy', None)
    monkeypatch.setitem(sys.modules, 'rapidocr', None)
    path = tmp_path / 'tiny.png'
    Image.new('RGB', (30, 100), 'white').save(path)
    with pytest.raises(ValueError, match='选区太小'):
        providers.recognize(str(path), 'text', [0, 0, .02, 1])


def test_actual_detector_tensor_is_bounded_even_after_formula_mode(tmp_path, monkeypatch):
    pytest.importorskip('rapidocr')
    import rapidocr.ch_ppocr_det.main as detector
    from coach import formula_images
    import sys
    from types import SimpleNamespace

    class Captured(Exception):
        pass

    shapes = []

    def capture(batch):
        shapes.append(batch.shape[-2:])
        raise Captured

    # Stop just before ONNX. Even enormous aspect ratios must never reach inference.
    monkeypatch.setattr(detector, 'get_engine', lambda engine: lambda cfg: capture)
    monkeypatch.setattr(providers, '_text_model', None)
    monkeypatch.setattr(providers, '_formula_model', object())
    monkeypatch.setitem(sys.modules, 'rapid_latex_ocr', SimpleNamespace(LaTeXOCR=object))
    monkeypatch.setattr(formula_images, 'recognize_formula',
                        lambda model, image, text_reader: text_reader(image, True))
    path = tmp_path / 'sample.png'
    for mode, size in [('formula', (1100, 220)), ('text', (1100, 220)), ('text', (2400, 2400)),
                       ('text', (60, 2100)), ('text', (2400, 30)), ('text', (30, 2400))]:
        image = Image.new('RGB', size, 'white')
        ImageDraw.Draw(image).rectangle((4, 4, 25, 25), fill='black')
        image.save(path)
        with pytest.raises(Captured):
            providers.recognize(str(path), mode)
        h, w = shapes[-1]
        assert 32 <= min(h, w) and max(h, w) <= 1152, (size, h, w)
    assert shapes[1] == (224, 1088)
    # Very thin crops used to be enlarged again by RapidOCR's short-side preprocessing.
    for crop in ([0, 0, .04, 1], [0, 0, 1, .02]):
        with pytest.raises(Captured):
            providers.recognize(str(path), 'text', crop)
        assert 32 <= min(shapes[-1]) <= max(shapes[-1]) <= 1152
