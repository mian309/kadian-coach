"""The app's bundled study material must match the current public review cards."""
import json
from pathlib import Path
import pytest
from coach.exam import CARDS


def test_offline_review_preserves_every_formula_condition_and_answer():
    root = Path(__file__).resolve().parents[2] / 'frontend'
    if not (root/'package.json').exists():
        pytest.skip('runtime-only image')
    path = root / 'src/offlineCards.json'
    assert path.is_file()
    cards = json.loads(path.read_text(encoding='utf-8'))
    assert set(cards) == set(CARDS)
    for key, card in CARDS.items():
        assert cards[key] == card and card['recall']
