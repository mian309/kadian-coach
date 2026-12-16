/** Apply limits in display orientation, the same coordinates the server uses after EXIF rotation. */
const maxBytes = 10 * 1024 * 1024;
const cropHint = '图片过大或尺寸不合适，请先裁剪出完整解题区域。';
export function photoSize(width: number, height: number, bytes: number): [number, number] | null {
  const pixels = width * height;
  if (Math.min(width, height) < 30 || pixels > 64_000_000) throw new Error(cropHint);
  if (pixels <= 16_000_000 && bytes <= maxBytes && Math.max(width, height) <= 8192) return null;
  const scale = Math.min(1, 3072 / Math.max(width, height));
  const size: [number, number] = [Math.round(width * scale), Math.round(height * scale)];
  if (Math.min(...size) < 30) throw new Error(cropHint);
  return size;
}

export async function preparePhoto(file: File): Promise<File> {
  if (file.size > 40 * 1024 * 1024) throw new Error(cropHint);
  const source = new Image();
  const url = URL.createObjectURL(file);
  try {
    await new Promise<void>((resolve, reject) => {
      source.onload = () => resolve();
      source.onerror = () => reject(new Error('无法打开图片，请用相机重拍或选择 JPEG、PNG、WebP 图片。'));
      source.src = url;
    });
    const size = photoSize(source.naturalWidth, source.naturalHeight, file.size);
    if (!size) return file;
    const canvas = document.createElement('canvas');
    [canvas.width, canvas.height] = size;
    try {
      const ctx = canvas.getContext('2d');
      if (!ctx) throw new Error(cropHint);
      ctx.fillStyle = 'white';
      ctx.fillRect(0, 0, ...size);
      ctx.imageSmoothingQuality = 'high';
      ctx.drawImage(source, 0, 0, ...size);
      for (const quality of [0.93, 0.8]) {
        const output = await new Promise<Blob | null>((done) => canvas.toBlob(done, 'image/jpeg', quality));
        if (output && output.size <= maxBytes) return new File([output], 'photo.jpg', { type: output.type });
      }
      throw new Error(cropHint);
    } finally {
      canvas.width = canvas.height = 0;
    }
  } finally {
    URL.revokeObjectURL(url);
  }
}

type Point = { x: number; y: number };

export function cropBounds(from: Point, to: Point) {
  if (Math.abs(to.x - from.x) < 0.02 || Math.abs(to.y - from.y) < 0.02) return null;
  return [Math.min(from.x, to.x), Math.min(from.y, to.y), Math.max(from.x, to.x), Math.max(from.y, to.y)];
}

export function editedPreview(text: string, original: string) {
  return !!text.trim() && text !== original;
}
