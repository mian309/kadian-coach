"""Download/warm local OCR weights and verify against a generated printed fixture.

This is a connectivity smoke test, NOT a handwritten accuracy benchmark.
"""
import json
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'backend'))
from coach.providers import recognize

output = ROOT / 'output'
output.mkdir(exist_ok=True)
image = Image.new('RGB', (1100, 220), 'white')
draw = ImageDraw.Draw(image)
font_path = Path('C:/Windows/Fonts/arial.ttf')
font = ImageFont.truetype(str(font_path), 48) if font_path.exists() else ImageFont.load_default(size=48)
draw.text((60, 65), 'det(A) = 2 * 4 - 3 * 1', font=font, fill='black')
fixture = output / 'ocr-printed-fixture.png'
image.save(fixture)
report = {'fixture': '程序生成的印刷公式，仅用于连通性实测', 'results': {}}
for mode in ('text', 'formula'):
    print(f'Preparing {mode} model...', flush=True)
    try:
        result = recognize(str(fixture), mode)
        report['results'][mode] = {'ok': True, **result}
        print(json.dumps(result, ensure_ascii=False), flush=True)
    except Exception as exc:
        report['results'][mode] = {'ok': False, 'error': str(exc)}
        print(f'{mode}: {type(exc).__name__}: {exc}', flush=True)
(output / 'ocr-smoke.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
sys.exit(0 if all(r['ok'] for r in report['results'].values()) else 1)
