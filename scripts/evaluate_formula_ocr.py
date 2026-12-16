"""Real, local model evaluation on labelled synthetic images; never a handwriting benchmark."""
import argparse
import io
import json
import re
import sys
import tempfile
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'backend'))


def canonical_latex(text):
    """Only harmless notation differences; never infer numbers, signs or matrix cells."""
    from coach.formula_notation import normalize_fraction_groups
    text=normalize_fraction_groups(text)
    for operator in ('det', 'rank', 'adj'):
        text = re.sub(r'\\(?:operatorname\*?|mathrm)\s*\{'+operator+r'\}', lambda _: '\\'+operator, text)
    text = re.sub(r'\{\\bf\s+([A-Za-z])\}', r'\\mathbf{\1}', text)
    text = re.sub(r'\\(?:left|right)(?![A-Za-z])', '', text)
    text = re.sub(r'(?<!\\)\\(?:quad|qquad|,|;|!| )', '', text)
    text = text.replace('\\neq', '\\ne')
    text = re.sub(r'\{([A-Za-z0-9])\}', r'\1', text)
    return re.sub(r'\s+', '', text)


def matches(actual, row):
    return canonical_latex(actual) in {canonical_latex(x) for x in [row['latex'], *row.get('accepted', [])]}


def compare_baseline(results, baseline, *, historical=False):
    current={row['id']:row for row in results}
    regressions=[];changes=[];baseline_matches=0
    for old in baseline['results']:
        new=current.get(old['id'])
        # Apply notation equivalence to BOTH releases. Historical successes,
        # including accepted aliases, remain protected even without alias data.
        old_match=old['match'] or ('actual' in old and matches(old['actual'],{'latex':old['expected'],'accepted':old.get('accepted',[])}))
        baseline_matches+=bool(old_match)
        if old_match and (new is None or not new['match']):
            regressions.append(old['id'])
        if new is None:
            # Older comparison reports allowed optional failures to disappear.
            # Fully recorded fixtures include the abstention policy.
            if 'must_abstain' in old:
                changes.append(old['id'])
            continue
        # Optional older reports can predate a newly added abstention guard.
        # The built-in release snapshot below still compares both directions.
        added_guard = (historical and old.get('must_abstain') is False
                       and new.get('must_abstain') is True)
        if (old['expected'] != new['expected']
                or (old.get('image_sha256') and old['image_sha256'] != new.get('image_sha256'))
                or ('must_abstain' in old and old['must_abstain'] != new.get('must_abstain') and not added_guard)
                or ('accepted' in old and old['accepted'] != new.get('accepted', []))):
            changes.append(old['id'])
    return {'baseline_matches':baseline_matches,'baseline_recorded_matches':sum(row['match'] for row in baseline['results']),
            'baseline_samples':len(baseline['results']),'baseline_regressions':regressions,'baseline_fixture_changes':changes}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', default='output/formula-ocr-report.json')
    parser.add_argument('--compare-legacy', action='store_true')
    parser.add_argument('--isolated', action='store_true',
                        help='Exercise the isolated-worker algorithm with shared local weights (no IPC).')
    parser.add_argument('--baseline-report',help='Frozen prior-version report on the same images, including new cases.')
    parser.add_argument('--check', action='store_true', help='Fail if any explicitly required regression changes.')
    args = parser.parse_args()
    baseline=json.loads((ROOT/args.baseline_report).read_text(encoding='utf-8')) if args.baseline_report else None
    from PIL import Image, ImageOps
    from coach import providers
    rows = json.loads((ROOT/'evaluation/formula-ocr/manifest.json').read_text(encoding='utf-8'))
    def recognize(path):
        if not args.isolated:
            return providers.recognize(str(path), 'formula')
        from coach.formula_images import recognize_formula
        from coach.formula_socket import _FormulaDecoder, worker_image
        if providers._formula_model is None:
            providers._formula_model = _FormulaDecoder()
        image = worker_image(providers._ocr_image(str(path), None))
        return recognize_formula(providers._formula_model, image, providers._read_formula_text,
                                 isolated=True)

    results = []
    for row in rows:
        path = ROOT/'evaluation/formula-ocr'/row['image']
        record = {'id': row['id'], 'source': 'synthetic', 'topic': row['topic'], 'split': row.get('split', 'development'), 'expected': row['latex']}
        record['image_sha256']=hashlib.sha256(path.read_bytes()).hexdigest()
        if args.compare_legacy:
            from rapid_latex_ocr import LaTeXOCR
            if providers._formula_model is None:
                providers._formula_model = LaTeXOCR()
            try:
                with Image.open(path) as original:
                    image = ImageOps.exif_transpose(original).convert('RGB')
                    image.thumbnail((2400, 2400))
                    data = io.BytesIO(); image.save(data, 'PNG')
                legacy, _ = providers._formula_model(data.getvalue())
                record.update(legacy=legacy, legacy_match=matches(legacy,row))
            except Exception as exc:
                record.update(legacy_error=type(exc).__name__, legacy_match=False)
        try:
            result = recognize(path)
            record.update(actual=result['text'], match=matches(result['text'],row), elapsed=result['elapsed'],
                          raw_text=result['raw_text'], preprocessing=result['preprocessing'], warnings=result['warnings'])
            record.update(previous=result.get('previous_text',result['text']),
                          previous_match=matches(result.get('previous_text',result['text']),row),
                          structure=result.get('structure'))
            review = result.get('review', {})
            if review:
                record['review'] = review
                record['review_match'] = matches(review.get('candidate', ''), row)
            if row.get('must_abstain'):
                record['withheld'] = (result['needs_confirmation'] and not result['text']
                                      and not result['steps'] and not result['raw_text']
                                      and not result['alternatives'] and not result.get('structure'))
            record['notation_normalized']=result.get('notation_normalized',False)
        except Exception as exc:
            record.update(error=type(exc).__name__, match=False)
        record['accepted'] = row.get('accepted', [])
        record['required'] = row.get('required', False)
        record['must_abstain'] = row.get('must_abstain', False)
        results.append(record)
        print(json.dumps({'id': row['id'], 'match': record['match'], 'legacy_match': record.get('legacy_match')},ensure_ascii=True),flush=True)
    report = {'scope': 'synthetic printed formulas; not handwriting or classroom accuracy', 'samples': len(results),
              'matches': sum(r['match'] for r in results), 'results': results,
              'previous_matches': sum(r.get('previous_match',False) for r in results),
              'previous_regressions': [r['id'] for r in results if r.get('previous_match') and not r['match']]}
    guarded = [r for r in results if r['must_abstain']]
    report['unexpected_promotions'] = [r['id'] for r in guarded if not r.get('withheld')]
    report['review_matches'] = sum(r.get('review_match', False) for r in guarded)
    report['review_failures'] = []
    for r in guarded:
        review = r.get('review', {})
        complete = '{}' not in r['expected']
        valid = (r.get('review_match') and review.get('kind') in ('lookalikes', 'double-index')
                 if complete else review.get('kind') == 'missing-denominator' and not review.get('candidate'))
        if not valid or not review.get('prompt'):
            report['review_failures'].append(r['id'])
    if baseline:
        report.update(compare_baseline(results, baseline, historical=True))
    frozen = json.loads((ROOT/'evaluation/formula-ocr/baseline-v1.16.1.json').read_bytes())
    report['v1.16.1'] = compare_baseline(results, frozen)
    targets = {r['id'] for r in frozen['results'] if not r['must_abstain']}
    report['missed_targets'] = sorted(targets - {r['id'] for r in results if r['match']})
    # Synthetic browser strokes are separate from the printed benchmark. Include
    # deliberately false equations and a cross that could mean x, X, or times.
    ink = []
    for i, expected in enumerate(('1+2=3', '2+3=4', '2+3=5', '7-1=6', None, '3+2=6', '1+2=4')):
        fixture = ROOT / f'evaluation/formula-ocr/ink/ink-{i}.png'
        answer = recognize(fixture)
        used = (answer.get('structure') or {}).get('method') == 'large-equation'
        passed = not used if expected is None else used and answer['text'] == expected
        ink.append({'id': fixture.stem, 'expected': expected, 'actual': answer['text'],
                    'passed': passed and answer['needs_confirmation']})
    report['synthetic_pen_checks'] = ink
    from mobile_ocr_views import mobile_views, freehand_views
    camera, freehand = [], []
    with tempfile.TemporaryDirectory(prefix='kadian-mobile-') as directory:
        path = Path(directory)/'camera.png'
        for name, im, label in mobile_views(ROOT):
            im.save(path)
            answer = recognize(path)
            passed = matches(answer['text'], label) and answer['needs_confirmation']
            camera.append({'id': name, 'actual': answer['text'], 'elapsed': answer['elapsed'],
                           'passed': passed})
        for name, im, label in freehand_views():
            im.save(path)
            answer = recognize(path)
            exact = matches(answer['text'], label)
            # These crosses have inherently ambiguous case. Test the presence
            # of a choice separately and never count it as an exact match.
            choice = answer.get('case_alternative', '')
            alternate = bool(choice and matches(choice, label))
            allowed = 'index' in name and alternate and answer['text'] == choice.swapcase()
            freehand.append({'id': name, 'expected': label['latex'], 'actual': answer['text'],
                             'match': exact, 'alternative_match': alternate,
                             'passed': answer['needs_confirmation'] and (exact or allowed)})
    report['freehand'] = freehand
    report['mobile_views'] = camera
    report['mobile_passed'] = sum(v['passed'] for v in camera)
    # RapidOCR flags persist between calls. A formula cell uses rec-only, while
    # an ordinary multi-line upload must still detect both separate lines.
    with Image.open(ROOT/'evaluation/formula-ocr/images/plain-det-clean.png') as line:
        multi = Image.new('RGB',(line.width,line.height*2),'white')
        multi.paste(line,(0,0)); multi.paste(line,(0,line.height))
    with tempfile.TemporaryDirectory(prefix='kadian-text-after-formula-') as directory:
        image_path=Path(directory)/'two-lines.png'; multi.save(image_path)
        text_result=providers.recognize(str(image_path),'text')
    recognized_lines=[re.sub(r'\s+','',v['text']) for v in text_result['lines']]
    report['text_after_formula']={'lines':recognized_lines,'passed':len(recognized_lines)==2 and all('det(A)' in v for v in recognized_lines)}
    if args.compare_legacy:
        report['legacy_matches'] = sum(r['legacy_match'] for r in results)
        report['regressions'] = [r['id'] for r in results if r['legacy_match'] and not r['match']]
    target = ROOT/args.report; target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k not in ('results', 'mobile_views')},ensure_ascii=False))
    if args.check and (
            not all(row['passed'] for row in ink + camera + freehand) or len(camera) != 30 or len(freehand) != 8
            or any('error' in r or (r['required'] and not r['match']) for r in results)
            or report['review_failures'] or report['missed_targets'] or report['unexpected_promotions'] or report.get('regressions') or report['previous_regressions']
            or any(data.get(k) for data in [report, report['v1.16.1']]
                   for k in ('baseline_regressions', 'baseline_fixture_changes'))
            or not report['text_after_formula']['passed']):
        raise SystemExit('A required formula OCR regression failed; inspect the report.')


if __name__ == '__main__':
    main()
