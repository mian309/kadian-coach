"""Bound the pixel buffers used by uploads and local OCR."""
import threading
from PIL import Image, ImageOps

# A 16 MP decode alone can need 64 MB. Don't overlap the decode/encode
# with inference in the same process. No database work under this lock.
image_work_lock = threading.Lock()


def opaque_image(source):
    """Consume a freshly opened image, reusing its pixels for opaque RGB."""
    ImageOps.exif_transpose(source, in_place=True)
    if source.mode in ('RGBA', 'LA') or 'transparency' in source.info:
        rgba = source if source.mode == 'RGBA' else source.convert('RGBA')
        rgb = Image.new('RGB', rgba.size, 'white')
        rgb.paste(rgba, mask=rgba)
        return rgb
    return source if source.mode == 'RGB' else source.convert('RGB')
