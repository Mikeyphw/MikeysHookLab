"""Exact APK-bound candidate timing; predecessor evidence remains immutable.

Hosted capture only. Never treat a synthetic scope callback as physical acceptance.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import native_smoke as n
import uxm_calibration as c
import uxm_full_calibration as full
import uxm_m02_legacy as legacy
import uxm_timing_policy as policy
from qualification import git, require
from uxm_m01_baseline import apk_pair

ACQUISITION='4f70f7208201756b235916b99dac05efa8f536f8'
TREE='954164562e64396bf5062c313596481b7a318ff5'
FROZEN=Path('design/hooklab/03_UXM/calibration/m02-legacy-actions')
BINDING_SHA='a6247d4d604acb134b1b9caa6c169dcc10e4099f3cd1390a2812eed8e6502935'
PERFORMANCE_SHA='79ab238069f30e0c4dc92ecbb8cc970e90e4ffd50aef999c68197ca990f687bb'


def predecessor(root):
    folder=root/FROZEN
    require(c.sha(folder/'binding.json')==BINDING_SHA and c.sha(folder/'performance.json')==PERFORMANCE_SHA,'M02 frozen evidence digest drift')
    require(git(root,'rev-parse',ACQUISITION+'^{tree}')==TREE,'M02 acquisition source drift')
    git(root,'merge-base','--is-ancestor',ACQUISITION,'HEAD')
    identity=c.obj(folder/'binding.json')['acquisition_identity']
    require(identity['source_sha']==ACQUISITION and identity['source_tree']==TREE and str(identity['run_id'])=='46900310416','M02 acquisition identity drift')
    return legacy.verify(root,folder,identity,frozen=True)


def compare(row, ident, original):
    require(set(row)=={'source','unit','real_activity','scope','synthetic_framework_only','installed_state_unchanged','appearance_unchanged','before_state_sha256','after_state_sha256','samples'},'M02 candidate measurement fields drift')
    require(row['source']==ident['source_sha'] and row['unit']=='nanoseconds' and row['scope']=='candidate-m02-actions' and all(row[k] is True for k in ('real_activity','synthetic_framework_only','installed_state_unchanged','appearance_unchanged')) and row['before_state_sha256']==row['after_state_sha256'] and legacy.re.fullmatch('[0-9a-f]{64}',row['before_state_sha256']) and set(row['samples'])==set(legacy.OPS),'M02 candidate identity/state drift')
    results={}
    for op in legacy.OPS:
        values=row['samples'][op]
        policy.validate_samples(values)
        cap=legacy.performance_proposal(original['samples'][op])
        require(cap==original['prospective_caps_ns'][op],'M02 predecessor cap drift')
        results[op]=policy.hook_detail(values,cap) if op=='hook-detail' else policy.evaluate(values,cap)
    return results


def binding(out,ident,env,app,test,before,after):
    original=predecessor(c.ROOT)
    n.validate_environment(env)
    require(env==original['environment'],'M02 predecessor renderer drift')
    require(before==after and set(before)=={'size','rotation_state','viewport'} and full.valid_rotation_state(before['rotation_state']),'M02 candidate display restoration drift')
    v=before['viewport']
    require(set(v)=={'source','hardware_accelerated','density','screen_px','insets_px','rotation'} and v['source']==ident['source_sha'] and v['hardware_accelerated'] is True and v['density']==2 and v['rotation']==0 and v['screen_px']==[env['width_px'],env['height_px']] and full.natural_size(v['screen_px'],v['rotation'])==(before['size'][1] or before['size'][0]),'M02 viewport drift')
    require(all(legacy.re.fullmatch('[0-9a-f]{64}',h) for h in (app,test)),'Invalid APK digests')
    row=c.obj(out/'performance.json');comparison=compare(row,ident,original)
    return {'schema':'hooklab.uxm.m02-candidate-performance.v2','identity':ident,'environment':env,'app_apk_sha256':app,'test_apk_sha256':test,'display_before':before,'display_after':after,'performance_sha256':c.sha(out/'performance.json'),'predecessor_binding_sha256':BINDING_SHA,'comparison':comparison,'timing_policy':policy.POLICY,'admission':False,'physical_framework_qualified':False}


def capture(out):
    n.guard();ident=n.expected_identity();env=n.environment();predecessor(c.ROOT)
    out.mkdir(parents=True,exist_ok=False)
    app,test=apk_pair();n.installed_digest(n.PKG,app);n.installed_digest(n.PKG+'.test',test)
    before=full.display_snapshot(out,ident,app,test)
    n.adb('shell','run-as',n.PKG,'rm','-f',full.BASE+'m02-candidate-performance.json')
    c.instrument('m02CandidatePerformance',out,ident,app,test)
    (out/'performance.json').write_bytes(full.pull('m02-candidate-performance.json'))
    after=full.display_snapshot(out,ident,app,test)
    n.installed_digest(n.PKG,app);n.installed_digest(n.PKG+'.test',test)
    c.write(out/'binding.json',binding(out,ident,env,app,test,before,after))


def verify(out,ident,app,test):
    c.roster(out,('binding.json','performance.json'))
    b=c.obj(out/'binding.json')
    require(b==binding(out,ident,b['environment'],app,test,b['display_before'],b['display_after']),'M02 candidate binding drift')
    require(all(v['pass'] for v in b['comparison'].values()),'M02 candidate exceeds measured cap: '+str(b['comparison']))
    return b


def verify_with_baseline(out,baseline,ident,baseline_ident=None):
    from rerun_artifacts import same_acquisition_scope
    baseline_ident=same_acquisition_scope(ident,ident if baseline_ident is None else baseline_ident)
    b=c.obj(baseline/'receipt.json')
    require(all(b[k]==v for k,v in baseline_ident.items()) and b['status']=='BASELINE_PASS_NOT_VISUAL_APPROVAL' and c.sha(baseline/'environment.json')==b['environment_sha256'],'M02 baseline binding drift')
    result=verify(out,ident,b['app_apk_sha256'],b['android_test_apk_sha256'])
    require(result['environment']==c.obj(baseline/'environment.json'),'M02 baseline renderer drift')
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('mode',choices=('capture','verify'));p.add_argument('--out',type=Path,required=True);p.add_argument('--baseline',type=Path);a=p.parse_args()
    if a.mode=='capture': capture(a.out);return
    ident=n.expected_identity()
    from rerun_artifacts import identity_for
    result=verify_with_baseline(a.out,a.baseline,identity_for(a.out,ident),identity_for(a.baseline,ident)) if a.baseline else verify(a.out,ident,*apk_pair())
    print('UXM_M02_TIMINGS_PASS_NOT_ADMISSION',result['comparison'],flush=True)

if __name__=='__main__':main()
