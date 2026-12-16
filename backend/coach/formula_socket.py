"""Optional, one-shot local formula recognition on memory-constrained Linux hosts."""
import json
import os
import socket
import struct
from pathlib import Path

from PIL import Image

from .formula_images import OCRInputError

SIDE = 1440
MAX_REPLY = 256 * 1024
# 432 MiB for the whole worker cgroup plus 272 MiB for co-hosts and the OS.
MIN_AVAILABLE_KIB = 704 * 1024
BUSY = '公式识别暂时繁忙，请稍后重试，或切换文字识别、手动输入。'
FAILED = '公式识别未完成。请框选一个完整算式或矩阵重试，也可以使用文字识别或手动输入。'


def room(path=Path('/proc/meminfo')):
    try:
        for line in path.read_text().splitlines():
            if line.startswith('MemAvailable:'):
                _, amount, unit = line.split()
                return unit == 'kB' and int(amount) >= MIN_AVAILABLE_KIB
    except (OSError, ValueError):
        pass
    return False


def read_exact(stream, size):
    data = stream.read(size)
    if len(data) != size:
        raise ValueError('short frame')
    return data


def read_image(stream):
    width, height = struct.unpack('!II', read_exact(stream, 8))
    if not (2 <= width <= SIDE and 2 <= height <= SIDE):
        raise ValueError('invalid frame dimensions')
    return Image.frombytes('RGB', (width, height), read_exact(stream, width * height * 3))


def worker_image(image):
    if max(image.size) > SIDE:
        scale = SIDE / max(image.size)
        image = image.resize(tuple(max(1, round(v * scale)) for v in image.size), Image.Resampling.LANCZOS)
    return image


def exchange(connection, image):
    image = worker_image(image)
    connection.sendall(struct.pack('!II', *image.size))
    connection.sendall(image.tobytes())
    with connection.makefile('rb') as stream:
        length, = struct.unpack('!I', read_exact(stream, 4))
        if not 0 < length <= MAX_REPLY:
            raise ValueError('invalid response length')
        reply = json.loads(read_exact(stream, length))
    if reply == 'busy':
        raise OCRInputError(BUSY)
    if not isinstance(reply, dict) or not isinstance(reply.get('steps'), list):
        raise OCRInputError(FAILED)
    reply['needs_confirmation'] = True
    return reply


def request(address, image):
    if not room():
        raise OCRInputError(BUSY)
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
            connection.settimeout(4)
            connection.connect(address)
            connection.settimeout(72)
            return exchange(connection, image)
    except OCRInputError:
        raise
    except (OSError, ValueError, AttributeError) as exc:
        # Never retry in-process when the isolated service is down or hits a limit.
        raise OCRInputError(FAILED) from exc


def _worker_model():
    """Constrain the three ONNX sessions only in the one-shot worker.

    RapidLaTeXOCR 0.0.9 builds its sessions internally, with no options
    argument. Restore the factory even if a weight fails to load. Never call
    this adapter in the threaded API process.
    """
    from rapid_latex_ocr import LaTeXOCR, utils_load
    factory = utils_load.SessionOptions

    def low_memory_options():
        options = factory()
        options.intra_op_num_threads = 1
        options.inter_op_num_threads = 1
        options.enable_mem_pattern = False
        options.add_session_config_entry('session.intra_op.allow_spinning', '0')
        return options

    try:
        utils_load.SessionOptions = low_memory_options
        return LaTeXOCR()
    finally:
        utils_load.SessionOptions = factory


class _FormulaDecoder:
    """One per request. Do not import or load weights for simple text-only paths."""
    def __init__(self):
        self._model = None

    def _get(self):
        if self._model is None:
            self._model = _worker_model()
        return self._model

    def __getattr__(self, name):
        return getattr(self._get(), name)

    def __call__(self, data):
        return self._get()(data)


def infer(image):
    # The worker has no network. All weights must already be staged.
    import cv2
    import numpy as np
    from .formula_images import recognize_formula

    cv2.setNumThreads(1)
    reader = None

    def read_text(crop, detect):
        nonlocal reader
        if reader is None:
            from rapidocr import RapidOCR
            reader = RapidOCR(params={
                'Det.limit_type': 'max', 'Det.limit_side_len': 1152,
                'EngineConfig.onnxruntime.intra_op_num_threads': 1,
                'EngineConfig.onnxruntime.inter_op_num_threads': 1,
            })
        value = reader(np.asarray(crop), use_det=detect, use_cls=False, use_rec=True)
        return list(zip(value.txts or [], value.scores or []))

    return recognize_formula(_FormulaDecoder(), image, text_reader=read_text, isolated=True)


def serve_one(connection, recognize=infer):
    connection.settimeout(8)
    try:
        with connection.makefile('rb') as stream:
            image = read_image(stream)
        result = recognize(image) if room() else 'busy'
        payload = json.dumps(result, ensure_ascii=False, allow_nan=False).encode()
        if len(payload) > MAX_REPLY:
            raise ValueError('reply too large')
    except Exception as exc:
        print('Formula worker failed:', type(exc).__name__, flush=True)
        payload = b'null'
    connection.sendall(struct.pack('!I', len(payload)) + payload)


def main():
    if os.getenv('LISTEN_PID') != str(os.getpid()) or os.getenv('LISTEN_FDS') != '1':
        raise SystemExit('Start via kadian-formula.socket')
    with socket.socket(fileno=3) as listener:
        listener.settimeout(5)
        connection, _ = listener.accept()
        with connection:
            serve_one(connection)


if __name__ == '__main__':
    main()
