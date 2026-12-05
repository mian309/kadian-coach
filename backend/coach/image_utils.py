"""Preserve visible strokes when accepting screenshots with an alpha channel."""
from PIL import Image, ImageOps


def opaque_image(source):
    image = ImageOps.exif_transpose(source)
    if image.mode in ('RGBA', 'LA') or 'transparency' in image.info:
        rgba = image.convert('RGBA')
        return Image.alpha_composite(Image.new('RGBA', rgba.size, 'white'), rgba).convert('RGB')
    return image.convert('RGB')
