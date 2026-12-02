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
eligible = [row for row in rows if row.get('annotation_confirmed') and (row.get('source') == 'human' or args.allow_synthetic)]
if not eligible:
    raise SystemExit('No confirmed eligible samples. Collect and annotate actual work; do not report synthetic data as a human benchmark.')
results = []
for row in eligible:
    result = diagnose(get_exercise(row['exercise_id']), row['steps'])
    results.append({'id': row['id'], 'expected_first_issue': row['first_issue'], 'predicted_first_issue': result['first_issue'], 'status': result['status'], 'exact': result['first_issue'] == row['first_issue'], 'source': row['source']})
report = {
    'scope': 'synthetic-or-mixed' if any(r['source'] != 'human' for r in eligible) else 'human-annotated',
    'samples': len(results),
    'first_issue_exact_fraction': sum(r['exact'] for r in results)/len(results),
    'uncertain_fraction': sum(r['status'] == 'uncertain' for r in results)/len(results),
    'unearned_passes': sum(r['expected_first_issue'] is not None and r['status'] == 'verified' for r in results),
    'note': 'Evaluates corrected text, not OCR quality or learning efficacy. Indices are zero-based.',
    'results': results,
}
target = Path(args.report)
target.parent.mkdir(parents=True, exist_ok=True)
target.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps({key: value for key, value in report.items() if key != 'results'}, ensure_ascii=False, indent=2))
