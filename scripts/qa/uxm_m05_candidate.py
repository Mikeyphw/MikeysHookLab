"""Exact APK-bound M05 remaining-surface timings; predecessor evidence remains immutable.

Hosted capture only. The disposable offline fixture is never a release or physical acceptance.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

import native_smoke as n
import uxm_calibration as c
import uxm_full_calibration as full
import uxm_m05_legacy as legacy
import uxm_timing_policy as policy
from module_sources import definitions
from qualification import git, require
from uxm_candidate_failure import terminal_details
from uxm_m01_baseline import apk_pair

ACQUISITION='77e8cc7e81b24f466ce080a7fa9d490c13b3b03c'
TREE='57889e2fbea3684f6358d08c731f36c6d62bf2b3'
FROZEN=Path('design/hooklab/03_UXM/calibration/m05-legacy-remaining')
BINDING_SHA='2f699f481bf17a348b0789ab23de41ad617dae00c0bec3cb37465c7297804f3a'
ARCHIVE_SHA='e83e663ec6afcc275891570891c7f1d29af69c7522b81b03435724dc33e11a42'
METHOD='com.mikeyphw.hooklab.qa.UxmM05RemainingCandidateTest#candidateRemainingPerformance'
OUTPUT='m05-candidate-remaining-performance.json'
PATHS=('files/hookpacks','files/repository-cache','shared_prefs')
FLAGS=('real_activity','framework_disconnected','privileged_actions_cancelled')


def predecessor(root):
    folder=root/FROZEN
    require(c.sha(folder/'binding.json')==BINDING_SHA,'M05 frozen evidence digest drift')
    require(git(root,'rev-parse',ACQUISITION+'^{tree}')==TREE,'M05 acquisition source drift')
    git(root,'merge-base','--is-ancestor',ACQUISITION,'HEAD')
    identity=c.obj(folder/'binding.json')['acquisition_identity']
    require(identity['source_sha']==ACQUISITION and identity['source_tree']==TREE and str(identity['run_id'])=='47472328761' and str(identity['run_attempt'])=='2','M05 acquisition identity drift')
    result=legacy.verify(root,folder,identity)
    return {**result,'initial_state_sha256':c.obj(folder/'performance.json')['before_state_sha256']}


# Bind the current disposable fixture explicitly, without editing the predecessor archive.
# The frozen predecessor has four pack-eligible hooks; MCC is independently controlled.
# Derive additional reviewed hooks and their disabled defaults from the current catalog.
PACK_HOOKS=('chatgpt.codeblock.copy.probe','chatgpt.codeblock.termux.handoff',
            'droidify.obtainx.manual','neostore.obtainx.manual')


def reviewed_pack_modes(root):
    registry=c.obj(root/'runtime/src/main/resources/META-INF/hooklab/builtin-registry.json')
    packs=definitions(root)
    require(tuple(sorted(x['id'] for x in registry['hooks'] if x['module'] in ('chatgpt','obtainx')))==PACK_HOOKS,
            'M05 legacy candidate pack roster drift')
    return {h['id']: ('builtin' if packs[h['module']]['builtin_fallback'] else 'disabled') for h in registry['hooks'] if h['module'] in packs}


def candidate_state_digests(original, root=None):
    require(original['initial_state_sha256']=='0970140f0194cf5228ddb4da0d947612e9b23965bd225f9dafde886f6a98df3a',
            'M05 frozen predecessor state drift')
    modes=reviewed_pack_modes(root if root is not None else c.ROOT)
    def sha(text):
        return hashlib.sha256(text.encode('utf-8')).hexdigest()
    fixture=original['fixture_sha256']
    require(fixture==legacy.FIXTURE_SHA,'M05 fixture drift')
    pack=sha('HOOKLAB-PACK-STORE-V1\n-\n-\n'+''.join(f'hook {hook} {mode}\n' for hook,mode in sorted(modes.items())))
    state={name:{} for name in ('appearance','distribution_choices','termux_bridge','termux_replay','hooklab.dx02.capture')}
    state.update(events=[f'{fixture}:{i}:{i}' for i in (3,2,1)],dropped=0,pack=pack,mcc='IDLE',mcc_generation=0)
    def state_hash():
        return sha(json.dumps(state,separators=(',',':'),ensure_ascii=False))
    preinit=state_hash()
    state['appearance']={'uxm.catalog.modules.query':'','uxm.catalog.modules.scroll':0,'uxm.catalog.v1':True}
    return preinit,state_hash()


def compare(row, ident, original):
    require(set(row)=={'source','unit','scope','before_state_sha256','after_state_sha256','fixture_sha256','samples','preinit_state_sha256','trial_state_sha256',*FLAGS},'M05 candidate measurement fields drift')
    require(row['source']==ident['source_sha'] and row['unit']=='nanoseconds' and row['scope']=='candidate-m05-offline-disposable' and all(row[k] is True for k in FLAGS) and row['before_state_sha256']==row['after_state_sha256'] and legacy.re.fullmatch('[0-9a-f]{64}',row['before_state_sha256']) and row['fixture_sha256']==original['fixture_sha256'] and set(row['samples'])==set(legacy.OPS),'M05 candidate identity/state drift')
    preinit,initialized=candidate_state_digests(original)
    require(row['preinit_state_sha256']==preinit and row['before_state_sha256']==initialized and row['trial_state_sha256']==[initialized]*policy.TRIALS,'M05 initialized state or trial preservation drift')
    results={}
    for op in legacy.OPS:
        values=row['samples'][op]
        policy.validate_samples(values)
        cap=legacy.performance_proposal(original['samples'][op])
        require(cap==original['prospective_caps_ns'][op],'M05 predecessor cap drift')
        results[op]=policy.evaluate(values,cap)
    return results


def binding(out,ident,env,app,test,before,after):
    original=predecessor(c.ROOT)
    n.validate_environment(env)
    require(env==original['environment'],'M05 predecessor renderer drift')
    require(before==after and set(before)=={'size','rotation_state','viewport'} and full.valid_rotation_state(before['rotation_state']),'M05 candidate display restoration drift')
    v=before['viewport']
    require(set(v)=={'source','hardware_accelerated','density','screen_px','insets_px','rotation'} and v['source']==ident['source_sha'] and v['hardware_accelerated'] is True and v['density']==2 and v['rotation']==0 and v['screen_px']==[env['width_px'],env['height_px']] and full.natural_size(v['screen_px'],v['rotation'])==(before['size'][1] or before['size'][0]),'M05 viewport drift')
    expected_display=original['display_before']
    require(before=={**expected_display,'viewport':{**expected_display['viewport'],'source':ident['source_sha']}},'M05 predecessor viewport mismatch')
    require(all(legacy.re.fullmatch('[0-9a-f]{64}',h) for h in (app,test)),'Invalid APK digests')
    row=c.obj(out/'performance.json');comparison=compare(row,ident,original)
    return {'schema':'hooklab.uxm.m05-candidate-performance.v2','identity':ident,'environment':env,'app_apk_sha256':app,'test_apk_sha256':test,'display_before':before,'display_after':after,'performance_sha256':c.sha(out/'performance.json'),'predecessor_binding_sha256':BINDING_SHA,'predecessor_archive_sha256':ARCHIVE_SHA,'unmeasured':list(legacy.UNMEASURED),'comparison':comparison,'timing_policy':policy.POLICY,'admission':False,'physical_framework_qualified':False}


def exists(path):
    p=subprocess.run(['adb','-s',n.SERIAL,'shell','run-as',n.PKG,'test','-e',path],capture_output=True,check=False,timeout=20)
    require(p.returncode in (0,1) and not p.stdout and not p.stderr,'M05 fixture path unobservable')
    return p.returncode==0


def capture(out):
    n.guard();ident=n.expected_identity();env=n.environment();original=predecessor(c.ROOT)
    require(env==original['environment'],'M05 predecessor renderer drift')
    out.mkdir(parents=True,exist_ok=False)
    app,test=apk_pair();n.installed_digest(n.PKG,app);n.installed_digest(n.PKG+'.test',test)
    before=full.display_snapshot(out,ident,app,test)
    # Only the disposable hosted application's three isolated data namespaces are
    # temporarily displaced; prior probes' data is preserved by same-filesystem rename.
    n.adb('shell','am','force-stop',n.PKG)
    backup='files/uxm-m05-candidate-saved-'+str(ident['run_id'])+'-'+str(ident['run_attempt'])
    require(not exists(backup),'Existing M05 fixture transaction refused')
    n.adb('shell','run-as',n.PKG,'mkdir',backup)
    saved=[];isolated=[]
    try:
        for path in PATHS:
            if exists(path):
                dst=backup+'/'+path.rsplit('/',1)[-1]
                n.adb('shell','run-as',n.PKG,'mv',path,dst)
                saved.append((path,dst))
            isolated.append(path)
        n.adb('shell','run-as',n.PKG,'rm','-f',full.BASE+OUTPUT);n.clear_failure_checkpoint()
        allowed={'SETUP','STATE_STARTUP','STATE_AFTER_DIAGNOSTICS','STATE_AFTER_SETTINGS','STATE_AFTER_CLOSE','STATE_FINAL'}|{'MEASURE_'+op.upper().replace('-','_') for op in legacy.OPS}
        rc=None;stdout='';reason='TRANSPORT_FAILED'
        try:
            p=subprocess.run(['adb','-s',n.SERIAL,'shell','-T','am','instrument','-w','-r','-e','class',METHOD,n.PKG+'.test/androidx.test.runner.AndroidJUnitRunner'],capture_output=True,text=True,check=False,timeout=900)
            rc=p.returncode;stdout=p.stdout
            require(rc==0,'M05 candidate instrumentation transport failed');reason='TEST_FAILED';n.parse_instrumentation(stdout,METHOD)
        except (ValueError,OSError,subprocess.SubprocessError) as failure:
            if isinstance(failure,subprocess.TimeoutExpired):reason='TIMEOUT';stdout=failure.stdout or ''
            elif isinstance(failure,OSError):reason='IO_FAILED'
            report={'identity':ident,'method':METHOD,'app_apk_sha256':app,'test_apk_sha256':test,'returncode':rc,'reason':reason,'cause_checkpoint':n.failure_checkpoint(ident['source_sha'],METHOD,allowed),'terminal_diagnostics':terminal_details(stdout,METHOD,allowed,('com.mikeyphw.hooklab.qa.UxmM05RemainingCandidateTest',)),'status':'FAILED_NOT_ADMISSION'}
            c.write(out/'failure.json',report)
            print('UXM_M05_INSTRUMENTATION_FAILURE '+c.canonical(report).decode(),flush=True)
            raise ValueError('M05 candidate instrumentation '+reason) from None
        (out/'performance.json').write_bytes(full.pull(OUTPUT))
    finally:
        n.adb('shell','am','force-stop',n.PKG)
        for path in reversed(isolated):
            n.adb('shell','run-as',n.PKG,'rm','-rf',path)
        for path,dst in reversed(saved):
            require(not exists(path) and exists(dst),'M05 fixture restoration refused')
            n.adb('shell','run-as',n.PKG,'mv',dst,path)
            require(exists(path) and not exists(dst),'M05 fixture restoration drift')
        n.adb('shell','run-as',n.PKG,'rmdir',backup)
    after=full.display_snapshot(out,ident,app,test)
    n.installed_digest(n.PKG,app);n.installed_digest(n.PKG+'.test',test)
    c.write(out/'binding.json',binding(out,ident,env,app,test,before,after))


def verify(out,ident,app,test):
    c.roster(out,('binding.json','performance.json'))
    b=c.obj(out/'binding.json')
    require(b==binding(out,ident,b['environment'],app,test,b['display_before'],b['display_after']),'M05 candidate binding drift')
    require(all(v['pass'] for v in b['comparison'].values()),'M05 candidate exceeds measured cap: '+str(b['comparison']))
    return b


def verify_with_baseline(out,baseline,ident,baseline_ident=None):
    from rerun_artifacts import same_acquisition_scope
    baseline_ident=same_acquisition_scope(ident,ident if baseline_ident is None else baseline_ident)
    b=c.obj(baseline/'receipt.json')
    require(all(b[k]==v for k,v in baseline_ident.items()) and b['status']=='BASELINE_PASS_NOT_VISUAL_APPROVAL' and c.sha(baseline/'environment.json')==b['environment_sha256'],'M05 baseline binding drift')
    result=verify(out,ident,b['app_apk_sha256'],b['android_test_apk_sha256'])
    require(result['environment']==c.obj(baseline/'environment.json'),'M05 baseline renderer drift')
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('mode',choices=('capture','verify'));p.add_argument('--out',type=Path,required=True);p.add_argument('--baseline',type=Path);a=p.parse_args()
    if a.mode=='capture': capture(a.out);return
    ident=n.expected_identity()
    from rerun_artifacts import identity_for
    result=verify_with_baseline(a.out,a.baseline,identity_for(a.out,ident),identity_for(a.baseline,ident)) if a.baseline else verify(a.out,ident,*apk_pair())
    print('UXM_M05_TIMINGS_PASS_NOT_ADMISSION',result['comparison'],flush=True)

if __name__=='__main__':main()
