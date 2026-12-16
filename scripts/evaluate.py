"""Evaluate first-issue localization on explicitly annotated records."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'backend'))
from coach.engine import diagnose
from coach.curriculum import get_exercise

parser = argparse.ArgumentParser()
parser.add_argument('--dataset', required=True)
parser.add_argument('--report', default=str(ROOT/'output/evaluation.json'))
parser.add_argument('--allow-synthetic', action='store_true')
args = parser.parse_args()
rows = [json.loads(line) for line in Path(args.dataset).read_text(encoding='utf-8-sig').splitlines() if line.strip()]
eligible = [row for row in rows if row.get('annotation_confirmed') is True and (
    row.get('source') == 'human' or (args.allow_synthetic and row.get('source') == 'synthetic'))]
if not eligible:
    raise SystemExit('No confirmed eligible samples. Collect and annotate actual work; do not report synthetic data as a human benchmark.')
results = []
for row in eligible:
    expected = row['first_issue']
    # Legacy rows without a verdict support localization only, not error-class accuracy.
    verdict = row.get('expected_status')
    if (verdict not in (None, 'verified','needs_revision','uncertain','in_progress') or
            expected is not None and (type(expected) is not int or not 0 <= expected < len(row['steps'])) or
            verdict is not None and (verdict in ('needs_revision','uncertain')) != (expected is not None)):
        raise SystemExit('Inconsistent annotation for '+str(row['id']))
    result = diagnose(get_exercise(row['exercise_id']), row['steps'])
    actual = result['first_issue']
    results.append({'id': row['id'], 'expected_first_issue': expected, 'expected_status': verdict,
                    'predicted_first_issue': actual, 'status': result['status'],
                    'exact': actual == expected, 'source': row['source']})
known = [r for r in results if r['expected_status'] is not None]
errors = [r for r in known if r['expected_status'] == 'needs_revision']
offsets = [abs(r['predicted_first_issue']-r['expected_first_issue']) for r in errors if r['status']=='needs_revision']
report = {
    'scope': 'synthetic-or-mixed' if any(r['source'] != 'human' for r in results) else 'human-annotated',
    'samples': len(results),
    'first_issue_exact_fraction': sum(r['exact'] for r in results)/len(results),
    'known_verdicts': len(known),
    'status_and_line_exact': sum(r['exact'] and r['expected_status']==r['status'] for r in known),
    'known_errors': len(errors), 'error_exact': offsets.count(0),
    'error_within_one': sum(offset <= 1 for offset in offsets),
    'error_exact_fraction': offsets.count(0)/len(errors) if errors else None,
    'uncertain_fraction': sum(r['status'] == 'uncertain' for r in results)/len(results),
    'unearned_passes': sum(r['expected_first_issue'] is not None and r['status'] == 'verified' for r in results),
    'note': 'Corrected text only. Zero-based indices. Position agreement includes nulls and unknowns. Error metrics require a labeled needs_revision verdict and a predicted error. No OCR or learning claims.',
    'results': results,
}
target = Path(args.report)
target.parent.mkdir(parents=True, exist_ok=True)
target.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps({key: value for key, value in report.items() if key != 'results'}, ensure_ascii=False, indent=2))
