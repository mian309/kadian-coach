import importlib.util
import pytest
from pathlib import Path


def compare(results, baseline, **kwargs):
    path=Path(__file__).resolve().parents[2]/'scripts/evaluate_formula_ocr.py'
    spec=importlib.util.spec_from_file_location('ocr_baseline_metrics',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module.compare_baseline(results, {'results': baseline}, **kwargs)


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


def test_full_baseline_protects_guards_and_aliases_even_on_prior_failures():
    old = dict(row(match=False), must_abstain=True, accepted=[])
    for rows in ([], [dict(old, must_abstain=False)], [dict(old, accepted=['wrong'])]):
        assert compare(rows, [old])['baseline_fixture_changes'] == ['a']


def test_historical_report_allows_added_guards_but_never_relaxes_the_frozen_policy():
    older = dict(row(match=False), must_abstain=False, accepted=[])
    stricter = dict(older, must_abstain=True)
    assert not compare([stricter], [older], historical=True)['baseline_fixture_changes']
    assert compare([stricter], [older])['baseline_fixture_changes'] == ['a']
    assert compare([older], [stricter], historical=True)['baseline_fixture_changes'] == ['a']
    for change in [dict(expected='other'), dict(image_sha256='other'), dict(accepted=['other'])]:
        assert compare([{**stricter, **change}], [older], historical=True)['baseline_fixture_changes'] == ['a']


def test_new_notation_rule_also_rechecks_old_outputs_and_protects_them():
    old={**row(match=False,expected=r'\frac{x_1^2}{2}'),'actual':r'{\frac{x_{1}^{2}}{2}}'}
    result=compare([row(match=False,expected=r'\frac{x_1^2}{2}')],[old])
    assert result['baseline_matches']==1
    assert result['baseline_recorded_matches']==0
    assert result['baseline_regressions']==['a']


@pytest.mark.parametrize(('actual','expected'),[
    (r'{\frac{x+1^2}{2}}',r'{\frac{x+1}{2}}^2'),
    (r'{\frac{1}{2}}+3',r'\frac{1}{2+3}'),
    (r'\frac{\frac{1}{2}}{3}',r'\frac{1}{\frac{2}{3}}'),
    (r'x_{1}^2',r'x_{11}^2'),
    (r'x^1 2',r'x^{12}'),
    ('O','0'),('I','1'),
])
def test_notation_equivalence_cannot_hide_math_or_ocr_errors(actual,expected):
    old={**row(match=False,expected=expected),'actual':actual}
    assert compare([row(match=False,expected=expected)],[old])['baseline_matches']==0
