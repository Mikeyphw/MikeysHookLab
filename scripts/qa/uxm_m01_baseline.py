"""Collect and independently check redesigned app-catalog/Settings candidate timings.

Hosted isolated API36 only, exact built APK pair, no legacy baseline, approval or admission decision.
The preparation step is the existing workspace worker's verified preparation.
"""
from __future__ import annotations

import argparse
import json
import re
import statistics
from pathlib import Path

import native_smoke as n
import uxm_calibration as c
import uxm_full_calibration as full
import uxm_workspace_calibration as workspace
from qualification import require

SCHEMA = 'hooklab.uxm.m01-candidate-performance.v1'
SCOPE = 'candidate-m01-tasks'
SEARCH_PHASES = ('initial_ready', 'click', 'ime_ready', 'replace_text', 'result_ready', 'frame_commit')


def search_diagnostics(raw, observations, ident):
    """Supplemental source-bound split of the unchanged search timing budget."""
    require(len(raw) <= 4096, 'M01 search diagnostic too large')
    row = c.strict_json(raw)
    require(type(row) is dict and set(row) == {'schema', 'source', 'unit', 'samples'} and
            row['schema'] == 'hooklab.uxm.m01-search-phases.v1' and
            row['source'] == ident['source_sha'] and row['unit'] == 'nanoseconds',
            'M01 search diagnostic identity drift')
    values = row['samples']
    require(type(values) is list and len(values) == 3, 'M01 search diagnostic sample roster drift')
    totals = observations['apps-search']['samples']
    for sample, total in zip(values, totals):
        require(type(sample) is list and len(sample) == len(SEARCH_PHASES) and
                all(type(x) is int and 0 <= x <= total for x in sample) and sum(sample) == total,
                'M01 search diagnostic timing mismatch')
    return [dict(zip(SEARCH_PHASES, sample)) for sample in values]


def records(out, ident):
    row = c.obj(out / 'performance.json')
    require(set(row) == {'source', 'unit', 'real_activity', 'scope', 'installed_state_unchanged',
                         'appearance_restored', 'before_state_sha256', 'after_state_sha256', 'samples'},
            'M01 performance fields drift')
    require(row['source'] == ident['source_sha'] and row['unit'] == 'nanoseconds' and
            row['real_activity'] is True and row['scope'] == SCOPE and
            row['installed_state_unchanged'] is True and row['appearance_restored'] is True and
            re.fullmatch('[0-9a-f]{64}', row['before_state_sha256']) and
            row['before_state_sha256'] == row['after_state_sha256'] and set(row['samples']) == set(c.M01_OPS),
            'M01 performance identity, state or roster drift')
    result = {}
    for op in c.M01_OPS:
        values = row['samples'][op]
        require(type(values) is list and len(values) == 3 and all(type(x) is int and 0 < x <= 120_000_000_000 for x in values),
                'Invalid M01 performance samples ' + op)
        result[op] = {'samples': values, 'median': statistics.median(values), 'max': max(values)}
    return result


def apk_pair():
    return (n.digest(n.one('app/build/outputs/apk/debug/*.apk')),
            n.digest(n.one('app/build/outputs/apk/androidTest/debug/*.apk')))


def binding(out, ident, env, app, test, before, after):
    n.validate_environment(env)
    require(before == after and set(before) == {'size', 'rotation_state', 'viewport'} and
            full.valid_rotation_state(before['rotation_state']), 'M01 display restoration drift')
    v = before['viewport']
    require(set(v) == {'source', 'hardware_accelerated', 'density', 'screen_px', 'insets_px', 'rotation'} and
            v['source'] == ident['source_sha'] and v['hardware_accelerated'] is True and
            v['density'] == 2 and v['rotation'] == 0 and v['screen_px'] == [env['width_px'], env['height_px']] and
            full.natural_size(v['screen_px'], v['rotation']) == (before['size'][1] or before['size'][0]),
            'M01 display witness drift')
    require(all(re.fullmatch('[0-9a-f]{64}', h) for h in (app, test)), 'Invalid APK digests')
    observations = records(out, ident)
    from uxm_m01_legacy import FROZEN_BINDING_SHA
    from uxm_m01_review import REVIEW_SHA, candidate_comparison
    comparison, _ = candidate_comparison(c.ROOT, observations)
    return {'schema': SCHEMA, 'identity': ident, 'environment': env, 'app_apk_sha256': app,
            'test_apk_sha256': test, 'display_before': before, 'display_after': after,
            'performance_sha256': c.sha(out / 'performance.json'), 'observations': observations,
            'scope': SCOPE, 'approval': 'PENDING_REVIEW', 'admission': False, 'budgets': None,
            'technical_review_sha256': REVIEW_SHA, 'settings_acquisition_binding_sha256': FROZEN_BINDING_SHA,
            'prospective_budget_comparison': comparison,
            'unmeasured_action_equivalence': ['app-scope-confirm', 'module-configure-target']}


def capture(out):
    n.guard(); ident = n.expected_identity(); env = n.environment()
    out.mkdir(parents=True, exist_ok=False)
    app, test = apk_pair()
    n.installed_digest(n.PKG, app); n.installed_digest(n.PKG + '.test', test)
    before = full.display_snapshot(out, ident, app, test)
    n.adb('shell', 'run-as', n.PKG, 'rm', '-f', full.BASE + 'm01-candidate-performance.json',
          full.BASE + 'm01-search-phases.json')
    c.instrument('m01CandidatePerformance', out, ident, app, test)
    (out / 'performance.json').write_bytes(full.pull('m01-candidate-performance.json'))
    after = full.display_snapshot(out, ident, app, test)
    n.installed_digest(n.PKG, app); n.installed_digest(n.PKG + '.test', test)
    # Print only the fixed numeric phases, even when the unchanged budget gate fails.
    split = search_diagnostics(full.pull('m01-search-phases.json'), records(out, ident), ident)
    print('UXM_M01_SEARCH_PHASES ' + json.dumps({'source': ident['source_sha'], 'unit': 'nanoseconds', 'samples': split}, sort_keys=True), flush=True)
    # Diagnostic only. Keep every end-to-end sample and every existing hard cap.
    # IME readiness includes platform/observer costs, not a measured app-only duration.
    print('UXM_M01_SEARCH_BUDGET_REVIEW ' + json.dumps({'source':ident['source_sha'],
          'acceptance_unchanged':True,'unit':'nanoseconds',
          'samples':[{'end_to_end':sum(row.values()),'ime_ready':row['ime_ready'],
                      'remainder_not_app_only':sum(row.values())-row['ime_ready']} for row in split]},sort_keys=True),flush=True)
    c.write(out / 'binding.json', binding(out, ident, env, app, test, before, after))


def verify(out, ident, app, test):
    c.roster(out, ('binding.json', 'performance.json'))
    b = c.obj(out / 'binding.json')
    require(b == binding(out, ident, b['environment'], app, test, b['display_before'], b['display_after']),
            'M01 acquisition binding drift')
    # Capture can retain a complete failed measurement so later independent
    # acquisitions run. Verification must still fail on every over-budget sample.
    from uxm_m01_review import check_candidate
    observations = records(out, ident)
    check_candidate(c.ROOT, observations)
    return b


def verify_with_baseline(out, baseline, ident):
    base = c.obj(baseline / 'receipt.json')
    require(all(base[k] == v for k, v in ident.items()) and
            base['status'] == 'BASELINE_PASS_NOT_VISUAL_APPROVAL' and
            c.sha(baseline / 'environment.json') == base['environment_sha256'],
            'M01 baseline identity or environment hash drift')
    result = verify(out, ident, base['app_apk_sha256'], base['android_test_apk_sha256'])
    require(result['environment'] == c.obj(baseline / 'environment.json'), 'M01 baseline renderer drift')
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('mode', choices=('prepare', 'capture', 'verify'))
    p.add_argument('--out', type=Path)
    p.add_argument('--baseline', type=Path)
    a = p.parse_args()
    if a.mode == 'prepare':
        workspace.prepare_parallel(); return
    require(a.out is not None, 'M01 evidence directory required')
    if a.mode == 'capture':
        capture(a.out); return
    ident = n.expected_identity()
    result = verify_with_baseline(a.out, a.baseline, ident) if a.baseline else verify(a.out, ident, *apk_pair())
    print('UXM_M01_CANDIDATE_PERFORMANCE_NOT_ADMISSION',
          result['prospective_budget_comparison'], flush=True)


if __name__ == '__main__':
    main()
