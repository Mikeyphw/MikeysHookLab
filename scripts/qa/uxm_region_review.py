"""Prospective neutral calibration discrimination review, not route admission.

The existing exact-pixel and SSIM observations are immutable. Supplementary
channel-distance metrics are additional review predicates, never replacements.
Negative controls are evaluated against the original measured envelope; their
results can block a proposal but can never enlarge it. No production screenshot
or production error is an input to this review.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import uxm_calibration as calibration
import uxm_contract as contract
import uxm_route_calibration as route
import uxm_workspace_calibration as workspace
from PIL import Image
from qualification import canonical, git, require
from uxm_visual import image
from visual import metrics

SCHEMA = 'hooklab.uxm.region-discrimination-review.v1'
PARTS = ('first', 'second')


def observations(reference, native):
    """All pixels are included; raw metrics retain their historical meanings."""
    require(reference.size == native.size, 'Discrimination viewport mismatch')
    a = np.asarray(reference.convert('RGB'), dtype=np.int16)
    b = np.asarray(native.convert('RGB'), dtype=np.int16)
    diff = np.max(np.abs(a - b), axis=2)
    result = metrics(reference, native)
    result['changed_above_one_ratio'] = round(float(np.count_nonzero(diff > 1) / diff.size), 8)
    return result


def envelope(rows):
    require(set(rows) == set(PARTS), 'Both independent native observations required')
    return {'ssim_min': min(r['ssim'] for r in rows.values()),
            'changed_pixel_max': max(r['changed_pixel_ratio'] for r in rows.values()),
            'changed_above_one_max': max(r['changed_above_one_ratio'] for r in rows.values()),
            'mean_abs_rgb_max': max(r['mean_abs_rgb'] for r in rows.values())}


def accepts_raw(row, limits):
    return row['ssim'] >= limits['ssim_min'] and row['changed_pixel_ratio'] <= limits['changed_pixel_max']


def accepts_review(row, limits):
    return (accepts_raw(row, limits) and
            row['changed_above_one_ratio'] <= limits['changed_above_one_max'] and
            row['mean_abs_rgb'] <= limits['mean_abs_rgb_max'])


def dominant_color(im):
    rgb = np.asarray(im.convert('RGB'), dtype=np.uint32)
    colors = (rgb[:, :, 0] << 16) | (rgb[:, :, 1] << 8) | rgb[:, :, 2]
    values, counts = np.unique(colors, return_counts=True)
    c = int(values[int(counts.argmax())])
    return (c >> 16, (c >> 8) & 255, c & 255)


def controls(native):
    """Synthetic *negative controls*, not replacements for native fixtures.

    Use the native renderer as the starting image. Erasure, displacement and
    a substantial color change simulate regressions despite raster quantization.
    A uniform/too-small region that cannot support a mutation is recorded as
    not discriminating that control, not silently treated as passing it.
    """
    im = native.convert('RGB')
    bg = dominant_color(im)
    yield 'blank-content', Image.new('RGB', im.size, bg)
    for name, dx, dy in [('shift-right-4dp', 4, 0), ('shift-down-4dp', 0, 4)]:
        shifted = Image.new('RGB', im.size, bg)
        shifted.paste(im, (dx, dy))
        yield name, shifted
    v = np.asarray(im, dtype=np.int16)
    # Move each channel away from its original value even at black/white.
    shifted = np.where(v <= 223, v + 32, v - 32).astype(np.uint8)
    yield 'rgb-delta-32', Image.fromarray(shifted, 'RGB')


def review_region(reference, native, prior):
    require(set(native) == set(prior) == set(PARTS), 'Regional sample roster mismatch')
    samples = {p: observations(reference, native[p]) for p in PARTS}
    for p in PARTS:
        raw = {k: v for k, v in samples[p].items() if k != 'changed_above_one_ratio'}
        require(raw == prior[p], 'Original raster observations changed')
    limits = envelope(samples)
    require(all(accepts_review(row, limits) for row in samples.values()), 'Measured positive rejected')
    tested = {}
    for part in PARTS:
        for name, mutant in controls(native[part]):
            row = observations(reference, mutant)
            # Also verify whether the actual mutation changed the native image.
            changed = mutant.tobytes() != native[part].convert('RGB').tobytes()
            tested[part + ':' + name] = {'observation': row, 'mutation_effective': changed,
                                         'raw_accepts': accepts_raw(row, limits),
                                         'supplemented_accepts': accepts_review(row, limits)}
    misses = sorted(k for k, row in tested.items()
                    if not row['mutation_effective'] or row['supplemented_accepts'])
    raw_misses = sorted(k for k, row in tested.items()
                        if not row['mutation_effective'] or row['raw_accepts'])
    return {'samples': samples, 'prospective_limits': limits, 'controls': tested,
            'raw_misses': raw_misses, 'supplemented_misses': misses,
            'status': 'CONTROL_REVIEW_REQUIRED' if misses else 'DISCRIMINATING_CANDIDATE',
            'approved': False}


def verify_bound_image(path, expected, size=None):
    require(calibration.sha(path) == expected, 'Neutral image digest drift ' + path.name)
    return image(path, size)


def review(data, previous_path, previous_sha, merged_commit, partition=(0, 1)):
    """Recompute every case/region from both exact original pixel sets.

    `previous_sha` is the independently checked pre-migration review digest;
    its four original reports must still match, and no reference/production
    result can be substituted for the original neutral capture.
    """
    require(calibration.sha(previous_path) == previous_sha, 'Prior review digest drift')
    prev = calibration.obj(previous_path)
    ident = prev['identity']
    require(prev['schema'] == 'hooklab.uxm.admission-review.v1' and
            prev['admission'] is False and prev['raster_limits_approved'] is False and
            prev['performance_approved'] is False and prev['visual_approved'] is False and
            prev['frozen_reference_sha256'] == contract.HTML_SHA,
            'Expected independent pre-migration review')
    # Verify both exact hosted source and exact merged source, not merely an
    # arbitrary same-named checkout. Equal tree permits these neutral pixels.
    require(git(contract.ROOT, 'rev-parse', ident['source_sha'] + '^{tree}') == ident['source_tree'] and
            git(contract.ROOT, 'rev-parse', merged_commit + '^{tree}') == ident['source_tree'],
            'Hosted/merged source tree mismatch')
    require(not contract.validate()['activation']['admitted'], 'Pre-migration review only')
    require(set(prev['reports']) == {'report', 'full-report', 'route-report', 'workspace-report'},
            'Original report roster mismatch')
    for name, h in prev['reports'].items():
        require(calibration.sha(data / (name + '.json')) == h, 'Original report drift ' + name)
    index, total = partition
    require(type(index) is int and type(total) is int and 1 <= total <= 16 and 0 <= index < total,
            'Invalid review partition')
    roster = sorted(prev['specimens'])
    selected = set(roster[index::total])
    require(selected, 'Empty review partition')
    result = {}
    for name, specs, prefix, suffix in (
        ('route-report', route.native_cases(), 'route', '.png'),
        ('workspace-report', workspace.cases(), 'workspace', '.neutral.png'),
    ):
        report = calibration.obj(data / (name + '.json'))
        require(report['identity'] == ident and report['admission'] is False and
                report['raster_limits'] is None and report['performance_budgets'] is None and
                report['goldens'] is None, 'Report admission/identity drift')
        require(set(specs) == set(report['cases']) == set(report['native']) and
                set(report['browser']['records']) == (set(route.cases()) if prefix == 'route' else set(specs)),
                'Neutral case roster mismatch')
        for key, spec in specs.items():
            if key not in selected:
                continue
            require(key not in result, 'Neutral case collision')
            case = report['cases'][key]
            before = prev['specimens'][key]
            require(before['viewport'] == spec['viewport'] and before['theme'] == spec['theme'] and
                    set(case['region_bounds']) == set(before['regions']), 'Prior region roster drift ' + key)
            ref_hash = report['browser']['records'][key][suffix if prefix == 'workspace' else 'png_sha256']
            refs = {p: verify_bound_image(data / (prefix + '-browser') / p / (key + suffix),
                                          ref_hash, spec['viewport']) for p in PARTS}
            require(refs['first'].tobytes() == refs['second'].tobytes(), 'Browser repeat drift')
            natives = {}
            for p in PARTS:
                row = report['native'][key][p]
                raw = verify_bound_image(data / (prefix + '-native') / p / (key + '.png'), row['png'])
                require(calibration.sha(data / (prefix + '-native') / p / (key + '.json')) == row['json'],
                        'Native geometry digest drift ' + key)
                box = row['bounds_px']
                require(len(box) == 4 and 0 <= box[0] < box[2] <= raw.width and
                        0 <= box[1] < box[3] <= raw.height and
                        [box[2] - box[0], box[3] - box[1]] == [2 * x for x in spec['viewport']],
                        'Exact density/viewport drift ' + key)
                natives[p] = raw.crop(tuple(box)).resize(tuple(spec['viewport']), Image.Resampling.BOX)
            require(metrics(natives['first'], natives['second']) == case['native_repeat_observation'],
                    'Native repeat observation drift')
            regions = {}
            for region, box in case['region_bounds'].items():
                require(before['regions'][region]['bounds'] == box and
                        before['regions'][region]['observed'] == case['candidate_envelope'][region],
                        'Prior region identity drift')
                row = review_region(refs['first'].crop(tuple(box)),
                                    {p: natives[p].crop(tuple(box)) for p in PARTS},
                                    {p: case['observations'][p][region] for p in PARTS})
                require(row['prospective_limits']['ssim_min'] == case['candidate_envelope'][region]['observed_min_ssim'] and
                        row['prospective_limits']['changed_pixel_max'] == case['candidate_envelope'][region]['observed_max_changed_pixel_ratio'],
                        'Raw envelope was altered')
                regions[region] = {'bounds': box, **row}
            result[key] = {'reference_id': spec.get('reference_id', key), 'viewport': spec['viewport'],
                           'theme': spec['theme'], 'regions': regions}
            print('UXM_REGION_REVIEW', key, len(regions), flush=True)
    require(set(result) == selected and set(roster) == set(route.native_cases()) | set(workspace.cases()), 'Discrimination partition incomplete')
    return {'schema': SCHEMA, 'identity': ident, 'merged_commit': merged_commit,
            'previous_review_sha256': previous_sha, 'frozen_reference_sha256': contract.HTML_SHA,
            'review_code_sha256': calibration.sha(Path(__file__)), 'partition': [index, total],
            'specimens': result, 'summary': summary(result),
            'status': 'PROSPECTIVE_REVIEW_NOT_ADMISSION', 'admission': False,
            'raster_limits_approved': False, 'performance_approved': False, 'visual_approved': False}


def summary(cases):
    flat = [r for c in cases.values() for r in c['regions'].values()]
    return {'cases': len(cases), 'regions': len(flat),
            'raw_control_misses': sum(bool(r['raw_misses']) for r in flat),
            'supplemented_control_misses': sum(bool(r['supplemented_misses']) for r in flat),
            'negative_controls': sum(len(r['controls']) for r in flat)}


def merge_partitions(previous_path, previous_sha, files):
    require(calibration.sha(previous_path) == previous_sha, 'Prior review digest drift')
    prev = calibration.obj(previous_path)
    roster = sorted(prev['specimens'])
    require(set(roster) == set(route.native_cases()) | set(workspace.cases()) and 1 <= len(files) <= 16, 'Review partition roster mismatch')
    cases = {}
    part_ids = set()
    common = None
    hashes = {}
    for path, expected in files:
        require(calibration.sha(path) == expected, 'Partition digest drift ' + path.name)
        r = calibration.obj(path)
        require(r['schema'] == SCHEMA and r['previous_review_sha256'] == previous_sha and
                r['review_code_sha256'] == calibration.sha(Path(__file__)) and
                r['identity'] == prev['identity'] and r['status'] == 'PROSPECTIVE_REVIEW_NOT_ADMISSION' and
                r['admission'] is False and r['raster_limits_approved'] is False and
                r['performance_approved'] is False and r['visual_approved'] is False,
                'Partition binding or approval drift')
        index, total = r['partition']
        require(type(index) is int and total == len(files) and 0 <= index < total and
                index not in part_ids, 'Partition index mismatch')
        part_ids.add(index)
        require(set(r['specimens']) == set(roster[index::total]) and not set(cases) & set(r['specimens']),
                'Partition case roster drift')
        require(summary(r['specimens']) == r['summary'], 'Partition summary drift')
        metadata = {k: v for k, v in r.items() if k not in ('partition', 'specimens', 'summary')}
        if common is None:
            common = metadata
        require(common == metadata, 'Partition metadata drift')
        cases.update(r['specimens'])
        hashes[str(index)] = expected
    require(set(cases) == set(roster) and part_ids == set(range(len(files))), 'Missing review partition')
    return {**common, 'partition_sha256': hashes, 'specimens': cases, 'summary': summary(cases)}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--calibration', type=Path, required=True)
    p.add_argument('--prior-review', type=Path, required=True)
    p.add_argument('--prior-review-sha256', required=True)
    p.add_argument('--merged-commit', required=True)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--partition', type=int, nargs=2, default=(0, 1), metavar=('INDEX', 'TOTAL'))
    a = p.parse_args()
    r = review(a.calibration, a.prior_review, a.prior_review_sha256, a.merged_commit, a.partition)
    with a.out.open('xb') as out:
        out.write(canonical(r) + b'\n')
    print('UXM_REGION_REVIEW_NOT_APPROVAL', r['summary'], flush=True)


if __name__ == '__main__':
    main()
