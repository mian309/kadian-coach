"""Only synthetic pixels cross the process boundary, never a path or account information."""

from io import BytesIO
import socket
import struct
from threading import Thread

import pytest
from PIL import Image

from coach import formula_socket as channel, providers
from coach.formula_images import OCRInputError


def test_memory_guard_fails_closed(tmp_path):
    probe = tmp_path / 'meminfo'
    assert not channel.room(probe)
    probe.write_text('MemTotal: 1782748 kB\nMemAvailable: ?\n')
    assert not channel.room(probe)
    probe.write_text('MemAvailable: 650000 kB\n')
    assert not channel.room(probe)
    probe.write_text('MemAvailable: 802000 kB\n')
    assert channel.room(probe)


def test_optional_socket_missing_no_local_fallback(tmp_path, monkeypatch):
    regular = tmp_path / 'not-a-socket'
    regular.write_text('offline')
    monkeypatch.setenv('KADIAN_FORMULA_SOCKET', str(regular))
    assert providers.provider_status()['formula_ocr_installed'] is False
    image = Image.new('RGB', (100, 200), 'white')
    image.putpixel((0, 0), (0, 0, 0))
    path = tmp_path / 'sheet.png'
    image.save(path)
    with pytest.raises(OCRInputError, match='文字'):
        providers.recognize(path, 'formula')


def test_low_memory_returns_actionable_error_without_model_or_connection(monkeypatch):
    monkeypatch.setattr(channel, 'room', lambda: False)
    with pytest.raises(OCRInputError, match='繁忙'):
        channel.request('/not-opened', Image.new('RGB', (60, 70)))


@pytest.mark.parametrize(
    'raw',
    [
        b'',
        b'abc',
        struct.pack('!II', 10, 0),
        struct.pack('!II', 30000, 20),
        struct.pack('!II', 48, 48) + b'short',
    ],
)
def test_invalid_image_frame_never_invokes_model(raw):
    with pytest.raises(ValueError):
        channel.read_image(BytesIO(raw))


def test_worker_receives_only_bounded_pixels_and_returns_formula(monkeypatch):
    monkeypatch.setattr(channel, 'room', lambda: True)
    image = Image.new('RGB', (2400, 600), 'white')
    image.paste('black', (1, 1, 180, 180))
    observed = []

    def recognize(view):
        observed.append((view.size, view.getpixel((40, 40))))
        return {'steps': ['A=1'], 'text': 'A=1', 'lines': [], 'needs_confirmation': True}

    a, b = socket.socketpair()
    with a, b:
        task = Thread(target=channel.serve_one, args=(b, recognize))
        task.start()
        result = channel.exchange(a, image)
        task.join(3)
        assert not task.is_alive()
    assert result['steps'] == ['A=1'] and result['needs_confirmation']
    assert observed == [((1440, 360), (0, 0, 0))]
    assert image.size == (2400, 600)


def test_worker_failure_is_recoverable_and_does_not_disclose_details(monkeypatch):
    monkeypatch.setattr(channel, 'room', lambda: True)

    def fail(_):
        raise RuntimeError('unrelated detail')

    a, b = socket.socketpair()
    with a, b:
        task = Thread(target=channel.serve_one, args=(b, fail))
        task.start()
        with pytest.raises(OCRInputError, match='框选') as exc:
            channel.exchange(a, Image.new('RGB', (100, 100)))
        task.join(3)
    assert 'unrelated' not in str(exc.value)


def test_remote_route_respects_crop_without_importing_a_model(tmp_path, monkeypatch):
    monkeypatch.setenv('KADIAN_FORMULA_SOCKET', '/run/example.sock')
    path = tmp_path / 'full.png'
    image = Image.new('RGB', (400, 300), 'white')
    image.paste('black', (120, 100, 150, 140))
    image.save(path)
    seen = []
    monkeypatch.setattr(channel, 'request', lambda address, view: seen.append((address, view.size)))
    providers.recognize(path, 'formula', [0.25, 0.25, 0.75, 0.75])
    assert seen == [('/run/example.sock', (200, 150))]
    with pytest.raises(OCRInputError, match='笔画'):
        providers.recognize(path, 'formula', [0.75, 0.75, 1, 1])
    assert len(seen) == 1


def test_text_formula_text_transition_releases_only_the_idle_reader(tmp_path, monkeypatch):
    import gc
    import weakref
    from types import SimpleNamespace

    class Reader:
        def __call__(self, *_args, **_kwargs):
            return SimpleNamespace(txts=['Ax=0'], scores=[0.98])

    monkeypatch.setenv('KADIAN_FORMULA_SOCKET', '/run/example.sock')
    monkeypatch.setattr(providers, '_text_model', Reader())
    first = weakref.ref(providers._text_model)
    path = tmp_path / 'transition.png'
    image = Image.new('RGB', (300, 180), 'white')
    image.paste('black', (40, 20, 120, 80))
    image.save(path)
    assert providers.recognize(path)['steps'] == ['Ax=0']
    assert first() is providers._text_model and first() is not None
    with pytest.raises(OCRInputError):
        providers.recognize(path, 'formula', [0.65, 0.5, 1, 1])
    assert first() is not None

    def isolated(address, view):
        assert first() is None and providers._text_model is None
        assert not providers.image_work_lock.locked()
        return {'steps': ['x=2']}

    monkeypatch.setattr(channel, 'request', isolated)
    assert providers.recognize(path, 'formula')['steps'] == ['x=2']
    with monkeypatch.context() as m:
        m.setattr(gc, 'collect', lambda: pytest.fail('no cached reader to collect'))
        assert providers.recognize(path, 'formula')['steps'] == ['x=2']
    import sys

    monkeypatch.setitem(sys.modules, 'rapidocr', SimpleNamespace(RapidOCR=lambda **_kwargs: Reader()))
    assert providers.recognize(path)['steps'] == ['Ax=0']
    assert isinstance(providers._text_model, Reader)


def test_transition_never_bypasses_busy_guard(tmp_path, monkeypatch):
    import ctypes

    monkeypatch.setenv('KADIAN_FORMULA_SOCKET', '/run/example.sock')
    monkeypatch.setattr(providers, '_text_model', object())
    monkeypatch.setattr(ctypes, 'CDLL', lambda _name: object())
    monkeypatch.setattr(channel, 'room', lambda: False)
    path = tmp_path / 'sample.png'
    image = Image.new('RGB', (300, 180), 'white')
    image.paste('black', (40, 20, 120, 80))
    image.save(path)
    with pytest.raises(OCRInputError, match='繁忙'):
        providers.recognize(path, 'formula')
    assert providers._text_model is None
