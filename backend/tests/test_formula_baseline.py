import importlib.util
from pathlib import Path


def compare(results,baseline):
    path=Path(__file__).resolve().parents[2]/'scripts/evaluate_formula_ocr.py'
    spec=importlib.util.spec_from_file_location('ocr_baseline_metrics',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module.compare_baseline(results,{'results':baseline})


def row(identity='a',match=True,expected='x=1',digest='same'):
    return {'id':identity,'match':match,'expected':expected,'image_sha256':digest}


def test_frozen_baseline_catches_missing_or_regressed_prior_success():
    result=compare([row(match=False)],[row(),row('b')])
    assert result['baseline_regressions']==['a','b']


def test_frozen_baseline_cannot_hide_changed_image_or_reference():
    result=compare([row(digest='changed'),row('b',expected='x=2')],[row(),row('b')])
    assert result['baseline_fixture_changes']==['a','b']


def test_new_cases_and_prior_failures_do_not_count_as_regressions():
    result=compare([row(),row('new')],[row(),row('old-failure',match=False)])
    assert not result['baseline_regressions'] and not result['baseline_fixture_changes']
