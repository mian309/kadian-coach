"""Regenerate the public offline pack when the exam card library changes."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'backend'))
from coach.exam import CARDS

if __name__ == '__main__':
    text = json.dumps(CARDS, ensure_ascii=False, indent=2) + '\n'
    (ROOT / 'frontend/src/offlineCards.json').write_text(text, encoding='utf-8', newline='\n')
