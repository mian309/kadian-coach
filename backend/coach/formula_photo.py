"""Estimate paper illumination only on uneven, light-background camera views."""
from PIL import Image


def correct_lighting(image):
    import cv2
    import numpy as np

    if min(image.size) < 45:
        return image
    gray = np.asarray(image.convert('L'))
    # Use bright paper pixels in each tile, so a printed fraction bar or minus
    # cannot trigger local thresholding on ordinary white screenshots.
    small = gray[::max(1, image.height // 320), ::max(1, image.width // 320)]
    h, w = (side // 6 for side in small.shape)
    tiles = small[:h * 6, :w * 6].reshape(6, h, 6, w)
    whites = np.percentile(tiles, 88, axis=(1, 3))
    dark, bright = np.percentile(whites, [10, 90])
    if dark < 80 or bright < 175 or bright - dark < 32 or np.median(small) < 115:
        return image
    radius = max(4, min(32, min(image.size) // 16))
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (radius*2 + 1, radius*2 + 1))
    paper = cv2.morphologyEx(gray, cv2.MORPH_CLOSE, kernel)
    paper = cv2.blur(paper, (radius*2 + 1, radius*2 + 1))
    # Smooth multiplicative correction retains grayscale antialiasing, tiny indices and rules.
    adjusted = cv2.divide(gray, np.maximum(paper, 64), scale=255)
    # JPEG ringing at the two ends of the range distorts low-resolution
    # glyphs. Keep intermediate tones instead of binarizing the strokes.
    corrected = Image.fromarray(adjusted).convert('RGB')
    from .formula_layout import detect_layout
    layout = detect_layout(corrected)
    if layout and layout['kind'] == 'matrix':
        levels = np.clip((np.arange(256)-5)*255/245, 0, 255).round().astype('uint8')
        corrected = Image.fromarray(levels[adjusted]).convert('RGB')
    return corrected
