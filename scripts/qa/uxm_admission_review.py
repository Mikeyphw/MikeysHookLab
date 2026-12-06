"""Review exact, pre-migration UX-M01–03 calibration without granting admission.

This consumes the archived hosted specimens, not production candidate pixels.
The existing raw SSIM and exact changed-pixel metrics stay unchanged. Additional
RGB-delta counts are diagnostics only; no pixel is masked, adjusted or excluded.
The output is a review input, never a platform delta, approved limit or golden.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import uxm_calibration as calibration
import uxm_contract as contract
import uxm_full_calibration as full
import uxm_route_calibration as route
import uxm_visual as visual_gate
import uxm_workspace_calibration as workspace
from qualification import canonical, git, require

SCHEMA = 'hooklab.uxm.admission-review.v1'


def performance_proposal(samples):
    """Same prospective formula as the existing F07 proposal; not enforcement."""
    require(type(samples) is list and len(samples) == 3 and all(
        type(x) is int and 0 < x <= 120_000_000_000 for x in samples),
        'Invalid performance sample roster')
    quantum = 50_000_000
    return (max(samples) * 5 + 4 * quantum - 1) // (4 * quantum) * quantum


def region_diagnostics(reference, native, observed):
    import numpy as np
    from PIL import Image
    from visual import metrics
    require(reference.size == native.size, 'Review image viewport drift')
    a = np.asarray(reference.convert('RGB'), dtype=np.int16)
    b = np.asarray(native.convert('RGB'), dtype=np.int16)
    d = np.max(np.abs(a - b), axis=2)
    pixels = int(d.size)
    counts = {str(v): int(np.count_nonzero(d > v)) for v in (0, 1, 2, 4, 8)}
    require(abs(counts['0'] / pixels - observed['changed_pixel_ratio']) <= 1e-8,
            'Review diagnostics disagree with original exact pixel metric')
    rgb = a.astype(np.int32)
    packed = (rgb[:,:,0] << 16) | (rgb[:,:,1] << 8) | rgb[:,:,2]
    colors, n = np.unique(packed, return_counts=True)
    color = int(colors[int(n.argmax())]); bg = (color >> 16, (color >> 8) & 255, color & 255)
    blank = Image.new('RGB', reference.size, bg)
    blank_metric = metrics(reference, blank)
    return {'pixels': pixels, 'above_rgb_channel_delta': counts,
            'dominant_reference_rgb': list(bg), 'dominant_reference_pixels': int(n.max()),
            'native_at_dominant_reference': [int(x) for x in np.median(b[np.all(a == bg, axis=2)], axis=0)],
            'blank_content_control': blank_metric}


def review_cases(cases, report, browser_path, native_path, workspace_mode):
    from PIL import Image
    result = {}
    require(set(cases) == set(report['cases']), 'Review case roster drift')
    for key, spec in cases.items():
        c = report['cases'][key]
        suffix = '.neutral.png' if workspace_mode else '.png'
        ref = visual_gate.image(browser_path/'first'/(key+suffix), spec['viewport'])
        # Every original report was recomputed above. Read pixels again only for
        # the flagged observations, avoiding repeated whole-viewport decoding.
        repeats = {}
        regions = {}
        require(set(c['region_bounds']) == set(c['candidate_envelope']), 'Review region roster drift')
        for name, bounds in c['region_bounds'].items():
            envelope = c['candidate_envelope'][name]
            min_ssim = envelope['observed_min_ssim']
            max_changed = envelope['observed_max_changed_pixel_ratio']
            diagnostics = None
            issues = []
            # This label is not an admission threshold or an exemption.
            if max_changed >= .90:
                issues.append('NEAR_SATURATED_EXACT_PIXEL_OBSERVATION')
                if not repeats:
                    for part in ('first', 'second'):
                        box = report['native'][key][part]['bounds_px']
                        repeats[part] = visual_gate.image(native_path/part/(key+'.png')).crop(tuple(box)).resize(tuple(spec['viewport']), Image.Resampling.BOX)
                a = ref.crop(tuple(bounds))
                diagnostics = {p: region_diagnostics(a, repeats[p].crop(tuple(bounds)), c['observations'][p][name]) for p in repeats}
                control = diagnostics['first']['blank_content_control']
                if control['ssim'] >= min_ssim and control['changed_pixel_ratio'] <= max_changed and control['changed_pixel_ratio'] > 0:
                    issues.append('BLANK_CONTENT_PASSES_RAW_ENVELOPE')
            regions[name] = {'bounds': bounds, 'observed': envelope,
                             'diagnostics': diagnostics,
                             'review_flags': issues, 'approved': False}
        result[key] = {'viewport': spec['viewport'], 'theme': spec['theme'],
                       'reference_id': spec.get('reference_id', key),
                       'native_repeat': c['native_repeat_observation'], 'regions': regions}
    return result


def review(root, data, baseline, design, identity):
    """Recompute all original receipts before analyzing their raw specimens."""
    require(root.resolve() == contract.ROOT.resolve(), 'Reviewer source checkout mismatch')
    require(git(root,'rev-parse','HEAD^{tree}') == identity['source_tree'] and
            git(root,'rev-parse',identity['source_sha']+'^{tree}') == identity['source_tree'],
            'Review checkout or hosted source tree differs')
    frozen = contract.validate(root)
    require(not frozen['activation']['admitted'], 'This review is for pre-migration evidence only')
    inputs = {
        'report': calibration.compute(root, data/'browser', data/'native', baseline, identity),
        'full-report': full.compute(data/'full-browser', data/'full-native', baseline, identity),
        'route-report': route.compare(data/'route-layouts', data/'f07-browser', data/'route-browser', data/'route-native', baseline, identity),
        'workspace-report': workspace.compare(data/'workspace-browser', data/'workspace-native', baseline, data/'workspace-performance', identity),
    }
    for key, actual in inputs.items():
        require(actual == calibration.obj(data/(key+'.json')), 'Original report recomputation differs '+key)
    browser = visual_gate.verify_repeat(design/'first', design/'second', frozen)
    require(calibration.obj(design/'binding.json') == {**identity, 'engine':'PINNED_PLAYWRIGHT', 'reference_sha256':contract.HTML_SHA,'records':browser}, 'Frozen browser identity drift')
    rows = review_cases(route.native_cases(), inputs['route-report'], data/'route-browser', data/'route-native', False)
    more = review_cases(workspace.cases(), inputs['workspace-report'], data/'workspace-browser', data/'workspace-native', True)
    require(not set(rows)&set(more), 'Review roster collision')
    rows.update(more)
    require(set(rows)==set(route.native_cases())|set(workspace.cases()), 'Review specimen roster incomplete')
    proposals = {}
    for section in (inputs['report']['performance'], inputs['workspace-report']['legacy_performance']['observations']):
        for op, row in section.items():
            require(op not in proposals, 'Duplicate performance operation')
            values = row['samples']
            proposals[op] = {'samples_ns': values, 'median_ns': row['median'], 'max_ns': max(values),
                             'prospective_cap_ns': performance_proposal(values),
                             'scope':'EXACT_EXISTING_ACTION_AND_DESTINATION_ONLY', 'approved':False}
    require(len(proposals)==22, 'Legacy performance roster incomplete')
    flags = [{'case':k, 'region':name, 'flags':r['review_flags']} for k, case in rows.items() for name,r in case['regions'].items() if r['review_flags']]
    return {'schema':SCHEMA, 'identity':identity, 'frozen_reference_sha256':contract.HTML_SHA,
            'reports':{k:calibration.sha(data/(k+'.json')) for k in inputs}, 'browser_case_count':len(browser),
            'specimens':rows, 'review_flags':flags, 'legacy_performance_proposals':proposals,
            'performance_mapping':{'scope':'Existing actions only; destination and fixture equivalence not assumed',
              'unmeasured_migrated_actions':['catalog-row-to-tweaks','hook-detail','app-scope-confirm','profile-management','configuration-review-and-save','configuration-conflict-resolution','draft-process-death-restoration']},
            'admission':False, 'visual_approved':False, 'performance_approved':False, 'raster_limits_approved':False,
            'status':'REVIEW_REQUIRED_NOT_ADMISSION'}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ('calibration','baseline','design','out'):
        p.add_argument('--'+arg,type=Path,required=True)
    for arg in ('source','tree','run-id','attempt'):
        p.add_argument('--'+arg,required=True)
    a=p.parse_args()
    ident={'schema':'hooklab.native.smoke.v1','source_sha':a.source,'source_tree':a.tree,
           'run_id':a.run_id,'run_attempt':a.attempt,'repository':'Mikeyphw/MikeysHookLab',
           'hosted_emulator_only':True,'physical_device_qualified':False,'release_qualified':False,'visual_approved':False}
    result=review(contract.ROOT,a.calibration,a.baseline,a.design,ident)
    with a.out.open('xb') as f:f.write(canonical(result)+b'\n')
    print('UXM_ADMISSION_REVIEW_NOT_APPROVAL',len(result['specimens']),len(result['review_flags']),flush=True)

if __name__=='__main__':main()
