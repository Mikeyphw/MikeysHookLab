"""Bind prospective M01 technical limits to independent pre-redesign evidence.

No production rendering, new route timing, visual approval, or admission is
inferred. Legacy timings provide explicit task-family engineering caps; they
never certify that a redesigned action ran or met its cap.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import uxm_calibration as c
import uxm_contract as contract
import uxm_workspace_calibration as workspace
from qualification import canonical, git, require
from uxm_admission_review import performance_proposal
from uxm_region_review import PARTS, accepts_raw, accepts_review, envelope

TASKS = {
    'launch': ('launch',),
    'primary-catalog-open': ('catalog-open','catalog-reopen','home-return'),
    'catalog-search': ('search-edit','search-clear'),
    'catalog-restoration': ('catalog-recreate',),
    'module-open': ('chatgpt-open','wordmaster-open'),
    'module-back': ('group-back','home-return'),
    'diagnostics-open': ('diagnostics-open',),
}
CONTROL_NAMES = {p+':'+n for p in PARTS for n in ('blank-content','shift-right-4dp','shift-down-4dp','rgb-delta-32')}


def verify_regions(review, contract_data):
    require(review['admission'] is False and review['visual_approved'] is False and
            review['frozen_reference_sha256'] == contract.HTML_SHA,
            'Expected pre-redesign technical evidence')
    specs = {x['id']: x for x in contract_data['cases'] if x['owner']=='UX-M01'}
    require(len(specs)==11 and set(specs)<=review['specimens'].keys(), 'M01 calibration case roster')
    result={}
    for key, spec in specs.items():
        item=review['specimens'][key]
        require(item['reference_id']==key and item['viewport']==spec['viewport'] and
                item['theme']==spec['theme'], 'M01 neutral fixture drift '+key)
        rows={}
        require('full' in item['regions'] and item['regions']['full']['bounds']==[0,0,*spec['viewport']],
                'M01 full viewport required')
        for name,row in item['regions'].items():
            limits=envelope(row['samples'])
            require(limits==row['prospective_limits'] and all(accepts_review(v,limits) for v in row['samples'].values()),
                    'M01 observed limit drift '+key+' '+name)
            require(set(row['controls'])==CONTROL_NAMES and not row['raw_misses'] and not row['supplemented_misses'],
                    'M01 negative controls incomplete or accepted')
            for control in row['controls'].values():
                require(control['mutation_effective'] is True and control['raw_accepts'] is False and
                        control['supplemented_accepts'] is False and not accepts_raw(control['observation'], limits) and
                        not accepts_review(control['observation'], limits), 'M01 destructive mutation not refused')
            rows[name]={'bounds':row['bounds'],'limits':limits,'samples':row['samples'],
                        'negative_controls':len(row['controls'])}
        result[key]={'viewport':spec['viewport'],'theme':spec['theme'],'regions':rows}
    return result


def performance_caps(observations):
    result={}
    for task,ops in TASKS.items():
        require(set(ops)<=observations.keys(), 'Missing measured family '+task)
        inputs={op:observations[op]['samples'] for op in ops}
        result[task]={'source_operations':inputs,'cap_ns':max(performance_proposal(v) for v in inputs.values()),
                      'basis':'largest observed legacy family sample + 25%, rounded up to 50ms',
                      'redesigned_route_acceptance':'PENDING_HOSTED_MEASUREMENT'}
    return result


# A new route is not a new timing allowance. Only measured, comparable task
# families receive a cap. Settings and scope confirmation remain observations
# until independently justified; absence of a mapping is not a PASS.
M01_TASKS = {
    'apps-open':'primary-catalog-open', 'apps-search':'catalog-search',
    'apps-empty':'catalog-search', 'apps-clear':'catalog-search',
    'apps-recreate':'catalog-restoration',
}
from uxm_m01_cases import REVIEW_SHA


def candidate_caps(root):
    path=root/contract.REL/'calibration/m01-technical-review.json'
    require(c.sha(path)==REVIEW_SHA,'M01 pre-redesign performance review drift')
    r=c.obj(path)
    require(r['identity']['source_sha']=='f508ea8b020e4536930559aab38d588d024577bb' and
            r['identity']['source_tree']=='55e3297b2b5f304e6626531283d2c945ddcefd9b' and
            r['performance_caps']==performance_caps(r['legacy_measurements']), 'M01 measured budget binding drift')
    from uxm_m01_legacy import frozen_caps
    settings_caps=frozen_caps(root)
    return r, settings_caps


def candidate_comparison(root, observations):
    r, settings_caps = candidate_caps(root)
    require(set(observations)==set(c.M01_OPS),'M01 candidate timing roster drift')
    results={}
    violations=[]
    for op, row in observations.items():
        samples=row['samples']
        require(type(samples) is list and len(samples)==3 and all(type(v) is int and v>0 for v in samples),'M01 sample drift '+op)
        if op in settings_caps:
            cap=settings_caps[op]
            if max(samples)>cap:
                violations.append(f'M01 {op} exceeds frozen predecessor cap: {max(samples)} > {cap}')
            results[op]={'status':'WITHIN_MEASURED_PREDECESSOR_CAP' if max(samples)<=cap else 'EXCEEDS_MEASURED_PREDECESSOR_CAP','max_ns':max(samples),'cap_ns':cap}
            continue
        family=M01_TASKS.get(op)
        if family is None:
            results[op]={'status':'PENDING_TASK_EQUIVALENCE','max_ns':max(samples)}
            continue
        cap=r['performance_caps'][family]['cap_ns']
        if max(samples)>cap:
            violations.append(f'M01 {op} exceeds measured {family} cap: {max(samples)} > {cap}')
        results[op]={'status':'WITHIN_MEASURED_FAMILY_CAP' if max(samples)<=cap else 'EXCEEDS_MEASURED_FAMILY_CAP','family':family,'max_ns':max(samples),'cap_ns':cap}
    return results, violations


def check_candidate(root, observations):
    results, violations = candidate_comparison(root, observations)
    # A single overrun must not hide failures of later measured operations.
    require(not violations, '; '.join(violations))
    return results


def stabilization_comparison(root, observations):
    import uxm_timing_policy as policy
    r, settings_caps = candidate_caps(root)
    require(set(observations) == set(c.M01_OPS), 'M01 candidate timing roster drift')
    result = {}
    violations = []
    for op, row in observations.items():
        samples = row['samples']
        policy.validate_samples(samples, policy.SEARCH_TRIALS)
        family = M01_TASKS.get(op)
        if op in settings_caps:
            cap = settings_caps[op]
        elif family is not None:
            cap = r['performance_caps'][family]['cap_ns']
        else:
            raise ValueError('M01 task equivalence unavailable '+op)
        if op == 'apps-search':
            require(cap == 1_000_000_000, 'M01 frozen search cap drift')
            outcome = policy.search(samples)
        else:
            outcome = policy.evaluate(samples, cap, count=policy.SEARCH_TRIALS)
        result[op] = {**outcome, 'status': 'WITHIN_STABILIZATION_BUDGET' if outcome['pass'] else 'EXCEEDS_STABILIZATION_BUDGET'}
        if not outcome['pass']:
            violations.append('M01 '+op+' exceeds stabilization budget: '+str(outcome))
    return result, violations


def check_stabilization_candidate(root, observations):
    result, violations = stabilization_comparison(root, observations)
    require(not violations, '; '.join(violations))
    return result


def review(root, region_path, region_sha, calibration, baseline, qualification):
    require(c.sha(region_path)==region_sha, 'Independent region review digest drift')
    neutral=c.obj(region_path)
    require(neutral['schema']=='hooklab.uxm.region-discrimination-review.v1' and
            neutral['review_code_sha256']==c.sha(Path(__file__).with_name('uxm_region_review.py')),
            'Independent review implementation drift')
    receipt=c.obj(qualification/'receipt.json')
    ident=c.obj(calibration/'native'/'binding.json')['identity']
    require(receipt['overall']=='PASS_TARGETED_HOSTED' and all(receipt[k]==ident[k] for k in
            ('repository','source_sha','source_tree','run_id','run_attempt')) and
            all(receipt['gates'][k]['verdict']=='PASS' for k in ('source','android','ci24','design','visual','adaptive','go','terminal')),
            'Merged hosted qualification binding drift')
    require(neutral['identity']['source_tree']==ident['source_tree'] and
            neutral['merged_commit']==ident['source_sha'] and
            git(root,'rev-parse',ident['source_sha']+'^{tree}')==ident['source_tree'] and
            git(root,'rev-parse',neutral['identity']['source_sha']+'^{tree}')==ident['source_tree'],
            'Calibration must predate production migration and share the exact merged tree')
    measured=c.binding(root,calibration/'browser',calibration/'native',baseline,ident)
    wp=workspace.verify_performance(calibration/'workspace-performance',baseline,ident)
    obs={**measured['performance'],**wp['observations']}
    require(len(obs)==22,'Measured legacy operation roster drift')
    cases=verify_regions(neutral,contract.validate(root))
    return {'schema':'hooklab.uxm.m01.technical-review.v1','identity':ident,
            'neutral_review_sha256':region_sha,'neutral_source':neutral['identity'],
            'qualification_receipt_sha256':c.sha(qualification/'receipt.json'),
            'native_binding_sha256':c.sha(calibration/'native'/'binding.json'),
            'workspace_binding_sha256':c.sha(calibration/'workspace-performance'/'binding.json'),
            'reference_sha256':contract.HTML_SHA,'cases':cases,'performance_caps':performance_caps(obs),
            'legacy_measurements':obs,'measured_operation_count':len(obs),
            'pending_action_equivalence':['app-scope-confirm','settings-open','settings-return','module-configure-target'],
            'status':'TECHNICAL_REVIEW_COMPLETE_FOR_MEASURED_NEUTRAL_REGIONS_AND_LEGACY_FAMILIES',
            'native_admission':False,'visual_approved':False,'new_route_performance_accepted':False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ('region-review','calibration','baseline','qualification','out'):
        p.add_argument('--'+arg,type=Path,required=True)
    p.add_argument('--region-sha',required=True)
    a=p.parse_args()
    r=review(contract.ROOT,a.region_review,a.region_sha,a.calibration,a.baseline,a.qualification)
    with a.out.open('xb') as f:f.write(canonical(r)+b'\n')
    print('UXM_M01_TECHNICAL_REVIEW',len(r['cases']),sum(len(x['regions']) for x in r['cases'].values()),len(r['legacy_measurements']),len(r['performance_caps']),flush=True)

if __name__=='__main__':main()
