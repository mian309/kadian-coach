"""Size calibration for the pinned RapidLaTeXOCR encoder, without symbol rewriting."""
import io
import time
from PIL import Image, ImageOps


class OCRInputError(ValueError):
    """A message safe to show to the owner of the uploaded image."""


def validate_formula_image(image):
    low, high = image.convert('L').getextrema() or (0, 0)
    if min(image.size) < 2 or high - low < 8:
        raise OCRInputError('选区没有可辨认的笔画，请重新裁剪包含完整公式的区域。')


def normalize_formula_image(image):
    # Imported only for the optional OCR profile; basic/SkipOCR installs still work.
    import cv2
    import numpy as np
    gray = ImageOps.autocontrast(image.convert('L'))
    data = np.array(gray)
    if np.median(data) < 128:
        gray = ImageOps.invert(gray)
        data = np.array(gray)
    mask = (data < 160).astype('uint8')
    _, _, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
    heights = [h for _, _, w, h, area in stats[1:] if h >= 6 and .2 <= w/h <= 2 and area >= 10]
    if len(heights) < 2:
        return image, {'applied': False, 'matrix_like': False}
    glyph_height = float(np.median(heights))
    matrix_like = any(h > 2.5*glyph_height and h > 3*w for _, _, w, h, _ in stats[1:])
    # Keep all strokes: components estimate size only, never delete minus signs/dots.
    scale = min(4., max(.25, 12./glyph_height))
    size = (max(1, round(image.width*scale)), max(1, round(image.height*scale)))
    normalized = gray.resize(size, Image.Resampling.LANCZOS).convert('RGB')
    # Very small glyphs lose shape during enlargement (e.g. x becomes c).
    # Keep the original strategy below the calibrated resolution range.
    return normalized, {'applied': not matrix_like and glyph_height >= 10,
                        'matrix_like': matrix_like, 'glyph_height': glyph_height}


def single_formula(model, image):
    import numpy as np
    started = time.perf_counter()
    raw = io.BytesIO(); image.save(raw, format='PNG')
    original, _ = model(raw.getvalue())
    original = original.strip()
    normalized, metadata = normalize_formula_image(image)
    selected = original
    warnings = []
    if metadata.get('glyph_height', 10) < 10:
        warnings.append('原图字符较小，已保留原模型结果；建议上传更清晰的原图，不要仅放大模糊图片。')
    if metadata['applied']:
        try:
            # The learned resizer can overscale small mathematical glyphs. Run a
            # second, explicitly calibrated view using the SAME pinned encoder.
            pre = model.pre_pro
            padded = pre.pad(pre.minmax_size(pre.pad(normalized))).convert('RGB')
            tensor = pre.transpose_and_four_dim(pre.normalize(pre.to_gray(np.array(padded)))).astype(np.float32)
            tokens = model.encoder_decoder(tensor, temperature=model.temperature)
            candidate = model.post_process(model.tokenizer.token2str(tokens)[0]).strip()
            if candidate:
                selected = candidate
        except Exception:
            warnings.append('字符尺寸调整未完成，已保留原模型结果。')
    if metadata['matrix_like'] or any(token in selected for token in ('\\begin{', '\\binom', '\\atop')):
        warnings.append('检测到矩阵或多行结构：逐项核对括号、行列数、零元素和增广竖线，当前模型可能漏列。')
    alternatives = []
    if selected != original:
        alternatives.append({'label': '原模型识别（未调整字符尺寸）', 'text': original})
        warnings.append('两种尺寸下的识别结果不同，请对照原图选择；备选结果也可能有误。')
    note = '公式识别没有可靠的置信分数。请核对负号、小数点、上下标、转置 T、逆矩阵 −1、λ 与 I/1；矩阵和方程组请保留完整括号及全部行列，其他多行推导请逐行裁剪。'
    return {'text': selected, 'steps': [selected] if selected else [], 'lines': [],
            'raw_text': original, 'alternatives': alternatives, 'warnings': warnings,
            'preprocessing': metadata, 'engine': 'RapidLaTeXOCR / pix2tex ONNX',
            'elapsed': time.perf_counter()-started, 'needs_confirmation': True, 'note': note}


def _runs(projection):
    import re
    return [item.span() for item in re.finditer(b'\x01+', bytes(bool(p) for p in projection))]


def large_equation(image, reader, single):
    """Recover separated, oversized integer equations without ever evaluating them."""
    import math
    import re

    if image.height < 72 or image.width < 150:
        return None
    mask = image.convert('L').point(lambda v: 255 if v < 160 else 0)
    bounds = mask.getbbox()
    if not bounds:
        return None
    mask = mask.crop(bounds)
    if not (72 <= mask.height <= 420 and 2 <= mask.width / mask.height <= 14):
        return None
    columns = _runs(mask.getprojection()[0])
    if not 5 <= len(columns) <= 28:
        return None

    # Require an explicit, separate pair of horizontal strokes and one column
    # per symbol. A detached decimal point, second line, or script must not vanish.
    shapes = []
    for left, right in columns:
        column = mask.crop((left, 0, right, mask.height))
        rows = _runs(column.getprojection()[1])
        if len(rows) == 2:
            if any(end - start > .22 * mask.height for start, end in rows):
                return None
            if not (.1 * mask.height < rows[1][0] - rows[0][1] < .5 * mask.height):
                return None
            shapes.append('=')
        elif len(rows) == 1:
            top, bottom = rows[0]
            h = bottom - top
            if abs(top + bottom - mask.height) > .32 * mask.height:
                return None
            if h <= .2 * mask.height and column.width > 2 * h:
                shapes.append('-')
            elif h >= .48 * mask.height:
                shapes.append('tall')
            else:
                return None
        else:
            return None
    if shapes.count('=') != 1:
        return None

    padded = ImageOps.expand(image.crop(bounds), 20, fill='white')
    scaled = ImageOps.expand(padded.resize((round(padded.width * 64 / padded.height), 64)), 8, fill='white')
    values = []
    for view in (padded, scaled):
        readings = reader(view, False)
        if len(readings) != 1:
            return None
        text, score = readings[0]
        value = ''.join(text.split()).replace('−', '-')
        if not math.isfinite(score) or score < .95 or len(value) != len(columns):
            return None
        if not re.fullmatch(r'-?[0-9]+(?:[+-][0-9]+)+=-?[0-9]+', value):
            return None
        for char, shape in zip(value, shapes):
            if shape != (char if char in '=-' else 'tall'):
                return None
        values.append(value)
    if values[0] != values[1]:
        return None
    result = single(scaled)
    if ''.join(result['text'].split()) != values[0]:
        return None
    result['needs_confirmation'] = True
    result['structure'] = {'method': 'large-equation', 'text': result['text']}
    result['warnings'].append('已按单行算式核对两种尺寸的笔迹。请检查每个数字和运算符，识别不判断等式对错。')
    return result


def recognize_formula(model, image, text_reader=None):
    started = time.perf_counter()
    if text_reader is not None:
        try:
            recovered = large_equation(image, text_reader, lambda crop: single_formula(model, crop))
        except Exception:
            # This optional path must not disable the original recognizer.
            recovered = None
        if recovered:
            recovered['previous_text'] = recovered['text']
            recovered['elapsed'] = time.perf_counter() - started
            return recovered
    result = single_formula(model,image)
    result['previous_text'] = result['text']
    if text_reader is not None:
        from .formula_structure import recognize_structure
        try:
            structure = recognize_structure(image,lambda crop:single_formula(model,crop),text_reader)
            if structure is None:
                from .formula_complex import recognize_complex
                structure = recognize_complex(image,lambda crop:single_formula(model,crop),text_reader,result['text'])
            if structure is None:
                from .formula_advanced import recognize_advanced
                structure = recognize_advanced(image,lambda crop:single_formula(model,crop),text_reader)
            if structure is None:
                from .formula_tiny import recognize_tiny
                structure = recognize_tiny(image,lambda crop:single_formula(model,crop),text_reader,result['text'])
        except Exception as exc:
            import logging
            logging.getLogger('coach.ocr').warning('Supplemental formula OCR unavailable: %s',type(exc).__name__)
            result['warnings'].append('结构补充识别未完成，已保留原公式通道结果。')
            structure = None
        if structure and structure['text'] != result['text']:
            previous = result['text']
            if not any(a['text']==previous for a in result['alternatives']):
                result['alternatives'].append({'label':'整图公式识别（供对照）','text':previous})
            result['text'] = structure['text']
            result['steps'] = [structure['text']]
            result['structure'] = structure
            result['engine'] += ' + RapidOCR (structure)'
            result['warnings'].append('已结合原图布局与文字通道读取。请逐格核对行列、大小写、负号、小数点及分数的分子分母；识别结果仍需人工确认。' if 'matrix' in structure['method'] else '已结合分行或文字通道读取，请对照原图核对每一项；识别一致不代表数学正确。')
    from .formula_notation import normalize_fraction_groups
    formatted=normalize_fraction_groups(result['text'])
    if formatted!=result['text']:
        result['alternatives'].append({'label':'分组规范前（数学内容相同）','text':result['text']})
        result['text']=formatted
        result['steps']=[formatted]
        result['notation_normalized']=True
    result['elapsed'] = time.perf_counter()-started
    return result
