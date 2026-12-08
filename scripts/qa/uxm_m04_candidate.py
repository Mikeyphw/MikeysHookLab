"""Exact APK-bound M04 repository timings; predecessor evidence remains immutable.

Hosted capture only. The disposable signed fixture is never a release or physical acceptance.
"""
from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

import native_smoke as n
import uxm_calibration as c
import uxm_full_calibration as full
import uxm_m04_legacy as legacy
import uxm_timing_policy as policy
from qualification import git, require
from uxm_candidate_failure import terminal_details
from uxm_m01_baseline import apk_pair

ACQUISITION='84ef9257d9af36374eda57a837eba4dfd2b46e6a'
TREE='dd987d71ea65e159a8d98f4b2f47e45f9e2b35fd'
FROZEN=Path('design/hooklab/03_UXM/calibration/m04-legacy-repository')
BINDING_SHA='f0eb4c226f4319dc9e8c460eb76a7eaa89aa0f903c10464f2d73852d3ccb307b'
ARCHIVE_SHA='a46d544051496c9516aee73caae50f101aae0bda025cacf0ea058cde63ebf152'
METHOD='com.mikeyphw.hooklab.qa.UxmM04RepositoryCandidateTest#candidateRepositoryPerformance'
OUTPUT='m04-candidate-repository-performance.json'
PATHS=('files/hookpacks','files/repository-cache','files/uxm-catalog-fixture')
FLAGS=('real_activity','appearance_unchanged','distribution_choices_unchanged','credential_cleared_on_stop','framework_disconnected')


def predecessor(root):
    folder=root/FROZEN
    require(c.sha(folder/'binding.json')==BINDING_SHA,'M04 frozen evidence digest drift')
    require(git(root,'rev-parse',ACQUISITION+'^{tree}')==TREE,'M04 acquisition source drift')
    git(root,'merge-base','--is-ancestor',ACQUISITION,'HEAD')
    identity=c.obj(folder/'binding.json')['acquisition_identity']
    require(identity['source_sha']==ACQUISITION and identity['source_tree']==TREE and str(identity['run_id'])=='47227713059' and str(identity['run_attempt'])=='1','M04 acquisition identity drift')
    return legacy.verify(root,folder,identity,frozen=True)


def compare(row, ident, original):
    require(set(row)=={'source','unit','scope','before_state_sha256','after_state_sha256','fixture_sha256','samples','session_remove_phases','session_remove_internal',*FLAGS},'M04 candidate measurement fields drift')
    require(row['source']==ident['source_sha'] and row['unit']=='nanoseconds' and row['scope']=='candidate-m04-offline-disposable' and all(row[k] is True for k in FLAGS) and row['before_state_sha256']==row['after_state_sha256'] and legacy.re.fullmatch('[0-9a-f]{64}',row['before_state_sha256']) and row['fixture_sha256']==original['fixture_sha256'] and set(row['samples'])==set(legacy.OPS),'M04 candidate identity/state drift')
    phases=row['session_remove_phases']
    require(type(phases) is list and len(phases)==policy.TRIALS,'Session removal phase roster drift')
    policy.validate_samples(row['samples']['session-remove'])
    for elapsed, parts in zip(row['samples']['session-remove'], phases):
        require(type(parts) is list and len(parts)==4 and all(type(x) is int and x>0 for x in parts) and sum(parts)==elapsed,'Session removal phase conservation drift')
    internal=row['session_remove_internal']
    require(type(internal) is list and len(internal)==policy.TRIALS,'Session removal internal roster drift')
    for elapsed, marks in zip(row['samples']['session-remove'], internal):
        require(type(marks) is list and len(marks)==7 and all(x is None or type(x) is int and 0<=x<=elapsed for x in marks),'Session removal internal observation drift')
        # Core synchronous callbacks must exist; frame/dismiss callbacks may be
        # delayed outside the observed interval and are diagnostic-only nulls.
        core=[marks[i] for i in (0,1,2,4,5)]
        require(all(type(x) is int for x in core) and core==sorted(core),'Session removal internal ordering drift')
        require(marks[3] is None or marks[3]>=marks[1],'Session dialog frame before show')
        require(marks[6] is None or marks[6]>=marks[5],'Session dismissal before clearing')
    results={}
    for op in legacy.OPS:
        values=row['samples'][op]
        policy.validate_samples(values)
        cap=legacy.performance_proposal(original['samples'][op])
        require(cap==original['prospective_caps_ns'][op],'M04 predecessor cap drift')
        if op=='session-remove':
            results[op]=policy.session_remove(values,cap)
        elif op=='publisher-revoke-review':
            results[op]=policy.publisher_revoke_review(values,cap)
        else:
            results[op]=policy.evaluate(values,cap)
    results['session-remove']['phase_names']=['open-dispatch','empty-field-observation','remove-dispatch','destination-frame']
    results['session-remove']['phase_samples_ns']=phases
    results['session-remove']['internal_mark_names']=['construction-start','show-start','show-return','first-frame-callback','remove-handler-start','zeroization-complete','dismiss-cleanup-complete']
    results['session-remove']['internal_marks_from_start_ns']=internal
    return results


def binding(out,ident,env,app,test,before,after):
    original=predecessor(c.ROOT)
    n.validate_environment(env)
    require(env==original['environment'],'M04 predecessor renderer drift')
    require(before==after and set(before)=={'size','rotation_state','viewport'} and full.valid_rotation_state(before['rotation_state']),'M04 candidate display restoration drift')
    v=before['viewport']
    require(set(v)=={'source','hardware_accelerated','density','screen_px','insets_px','rotation'} and v['source']==ident['source_sha'] and v['hardware_accelerated'] is True and v['density']==2 and v['rotation']==0 and v['screen_px']==[env['width_px'],env['height_px']] and full.natural_size(v['screen_px'],v['rotation'])==(before['size'][1] or before['size'][0]),'M04 viewport drift')
    require(all(legacy.re.fullmatch('[0-9a-f]{64}',h) for h in (app,test)),'Invalid APK digests')
    row=c.obj(out/'performance.json');comparison=compare(row,ident,original)
    return {'schema':'hooklab.uxm.m04-candidate-performance.v3','identity':ident,'environment':env,'app_apk_sha256':app,'test_apk_sha256':test,'display_before':before,'display_after':after,'performance_sha256':c.sha(out/'performance.json'),'predecessor_binding_sha256':BINDING_SHA,'predecessor_archive_sha256':ARCHIVE_SHA,'unmeasured':list(legacy.UNMEASURED),'comparison':comparison,'timing_policy':'hooklab.uxm.timing.m04.hf25.v1','admission':False,'physical_framework_qualified':False}


def exists(path):
    p=subprocess.run(['adb','-s',n.SERIAL,'shell','run-as',n.PKG,'test','-e',path],capture_output=True,check=False,timeout=20)
    require(p.returncode in (0,1) and not p.stdout and not p.stderr,'M04 fixture path unobservable')
    return p.returncode==0


def capture(out):
    n.guard();ident=n.expected_identity();env=n.environment();original=predecessor(c.ROOT)
    require(env==original['environment'],'M04 predecessor renderer drift')
    out.mkdir(parents=True,exist_ok=False)
    app,test=apk_pair();n.installed_digest(n.PKG,app);n.installed_digest(n.PKG+'.test',test)
    before=full.display_snapshot(out,ident,app,test)
    # Only the disposable hosted application's three fixture namespaces are
    # temporarily displaced; prior probes' data is preserved by same-filesystem rename.
    n.adb('shell','am','force-stop',n.PKG)
    backup='files/uxm-m04-candidate-saved-'+str(ident['run_id'])+'-'+str(ident['run_attempt'])
    require(not exists(backup),'Existing M04 fixture transaction refused')
    n.adb('shell','run-as',n.PKG,'mkdir',backup)
    saved=[];isolated=[]
    try:
        for path in PATHS:
            if exists(path):
                dst=backup+'/'+path.rsplit('/',1)[-1]
                n.adb('shell','run-as',n.PKG,'mv',path,dst)
                saved.append((path,dst))
            isolated.append(path)
        fixture=PATHS[-1];n.adb('shell','run-as',n.PKG,'mkdir',fixture)
        for name in legacy.FIXTURE_FILES:
            data=(c.ROOT/FROZEN/'fixture'/name).read_bytes()
            subprocess.run(['adb','-s',n.SERIAL,'shell','-T','run-as',n.PKG,'sh','-c',"'cat > "+fixture+'/'+name+"'"],input=data,check=True,timeout=30)
            require(n.raw('exec-out','run-as',n.PKG,'cat',fixture+'/'+name)==data,'M04 exact fixture staging drift')
        n.adb('shell','run-as',n.PKG,'rm','-f',full.BASE+OUTPUT);n.clear_failure_checkpoint()
        allowed={'SETUP'}|{'MEASURE_'+op.upper().replace('-','_') for op in legacy.OPS}|{'VERSION_HISTORY_REVIEW','VERSION_HISTORY_CANCEL'}
        rc=None;stdout='';reason='TRANSPORT_FAILED'
        try:
            p=subprocess.run(['adb','-s',n.SERIAL,'shell','-T','am','instrument','-w','-r','-e','class',METHOD,n.PKG+'.test/androidx.test.runner.AndroidJUnitRunner'],capture_output=True,text=True,check=False,timeout=900)
            rc=p.returncode;stdout=p.stdout
            require(rc==0,'M04 candidate instrumentation transport failed');reason='TEST_FAILED';n.parse_instrumentation(stdout,METHOD)
        except (ValueError,OSError,subprocess.SubprocessError) as failure:
            if isinstance(failure,subprocess.TimeoutExpired):reason='TIMEOUT';stdout=failure.stdout or ''
            elif isinstance(failure,OSError):reason='IO_FAILED'
            report={'identity':ident,'method':METHOD,'app_apk_sha256':app,'test_apk_sha256':test,'returncode':rc,'reason':reason,'cause_checkpoint':n.failure_checkpoint(ident['source_sha'],METHOD,allowed),'terminal_diagnostics':terminal_details(stdout,METHOD,allowed,('com.mikeyphw.hooklab.qa.UxmM04RepositoryCandidateTest',)),'status':'FAILED_NOT_ADMISSION'}
            c.write(out/'failure.json',report)
            print('UXM_M04_INSTRUMENTATION_FAILURE '+c.canonical(report).decode(),flush=True)
            raise ValueError('M04 candidate instrumentation '+reason) from None
        (out/'performance.json').write_bytes(full.pull(OUTPUT))
    finally:
        n.adb('shell','am','force-stop',n.PKG)
        for path in reversed(isolated):
            n.adb('shell','run-as',n.PKG,'rm','-rf',path)
        for path,dst in reversed(saved):
            require(not exists(path) and exists(dst),'M04 fixture restoration refused')
            n.adb('shell','run-as',n.PKG,'mv',dst,path)
            require(exists(path) and not exists(dst),'M04 fixture restoration drift')
        n.adb('shell','run-as',n.PKG,'rmdir',backup)
    after=full.display_snapshot(out,ident,app,test)
    n.installed_digest(n.PKG,app);n.installed_digest(n.PKG+'.test',test)
    c.write(out/'binding.json',binding(out,ident,env,app,test,before,after))


def verify(out,ident,app,test):
    c.roster(out,('binding.json','performance.json'))
    b=c.obj(out/'binding.json')
    require(b==binding(out,ident,b['environment'],app,test,b['display_before'],b['display_after']),'M04 candidate binding drift')
    require(all(v['pass'] for v in b['comparison'].values()),'M04 candidate exceeds measured cap: '+str(b['comparison']))
    return b


def verify_with_baseline(out,baseline,ident,baseline_ident=None):
    from rerun_artifacts import same_acquisition_scope
    baseline_ident=same_acquisition_scope(ident,ident if baseline_ident is None else baseline_ident)
    b=c.obj(baseline/'receipt.json')
    require(all(b[k]==v for k,v in baseline_ident.items()) and b['status']=='BASELINE_PASS_NOT_VISUAL_APPROVAL' and c.sha(baseline/'environment.json')==b['environment_sha256'],'M04 baseline binding drift')
    result=verify(out,ident,b['app_apk_sha256'],b['android_test_apk_sha256'])
    require(result['environment']==c.obj(baseline/'environment.json'),'M04 baseline renderer drift')
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('mode',choices=('capture','verify'));p.add_argument('--out',type=Path,required=True);p.add_argument('--baseline',type=Path);a=p.parse_args()
    if a.mode=='capture': capture(a.out);return
    ident=n.expected_identity()
    from rerun_artifacts import identity_for
    result=verify_with_baseline(a.out,a.baseline,identity_for(a.out,ident),identity_for(a.baseline,ident)) if a.baseline else verify(a.out,ident,*apk_pair())
    print('UXM_M04_TIMINGS_PASS_NOT_ADMISSION',result['comparison'],flush=True)

if __name__=='__main__':main()
