"""Actual candidate UI and process-restoration evidence; not visual/device admission."""
from __future__ import annotations

import argparse
import re
import subprocess
from contextlib import contextmanager
from pathlib import Path

import native_smoke as n
import uxm_calibration as c
import uxm_full_calibration as full
import uxm_m03_legacy as legacy
import uxm_timing_policy as policy
from qualification import git, require
from uxm_candidate_failure import terminal_details
from uxm_m01_baseline import apk_pair

ACQUISITION='248a9a4167dc3e5b634e0c2102ce2f566d66b27e'
TREE='4ea4ac70359cd50238076bc1ce024f17253fde63'
FROZEN=Path('design/hooklab/03_UXM/calibration/m03-legacy-editor')
BINDING_SHA='f5fed2fa31b027d37cf12d1d089e61b5e333a516a2d09c4fd5f58928342245f2'
ARCHIVE_SHA='45b3999f00c6f8613d941a51c2de0b9093f4f5af99226c8b425d490d2b24a92c'
MODULES=("chatgpt",)
OPS=tuple(op for op in legacy.OPS if op.startswith("chatgpt-"))
CONFLICT_OPS=tuple(op for op in legacy.CONFLICT_OPS if op.startswith("chatgpt-"))
FILES=tuple(f'{phase}-{m}-{i}.json' for m in MODULES for i in range(1,policy.TRIALS+1) for phase in ('stage','restore'))

def predecessor(root):
    folder=root/FROZEN
    require(c.sha(folder/'binding.json')==BINDING_SHA,'M03 frozen binding drift')
    require(git(root,'rev-parse',ACQUISITION+'^{tree}')==TREE,'M03 acquisition source drift')
    git(root,'merge-base','--is-ancestor',ACQUISITION,'HEAD')
    ident=c.obj(folder/'binding.json')['acquisition_identity']
    require(ident['source_sha']==ACQUISITION and ident['source_tree']==TREE and ident['run_id']=='46941893058' and ident['run_attempt']=='2','M03 acquisition identity drift')
    return legacy.verify(root,folder,ident)

def records(out,ident,original):
    row=c.obj(out/'performance.json')
    flags=('real_activity','synthetic_framework_only','independent_fixture_server_readback','cancel_no_write','installed_state_unchanged','appearance_unchanged')
    require(set(row)=={'source','unit','scope','before_state_sha256','after_state_sha256','samples',*flags},'M03 candidate fields drift')
    require(row['source']==ident['source_sha'] and row['unit']=='nanoseconds' and row['scope']=='candidate-m03-synthetic-service' and all(row[k] is True for k in flags) and row['before_state_sha256']==row['after_state_sha256'] and re.fullmatch('[0-9a-f]{64}',row['before_state_sha256']),'M03 candidate identity/state drift')
    require(set(row['samples'])==set(OPS)|set(CONFLICT_OPS),'M03 candidate operation roster drift')
    samples=dict(row['samples']);progress_records(c.read(out/'progress.json'),ident['source_sha'],samples);pids=[];revisions=[]
    for module in MODULES:
        timings=[]
        for i in range(1,policy.TRIALS+1):
            stage=c.obj(out/f'stage-{module}-{i}.json');restore=c.obj(out/f'restore-{module}-{i}.json')
            expected={'source':ident['source_sha'],'module':module,'nonce':legacy.nonce(ident,module,i),'document_sha256':legacy.reference_digest(module),'editing':'quiet','before_state_sha256':row['before_state_sha256'],'after_state_sha256':row['before_state_sha256']}
            for record,extra in ((stage,{'pid','revision'}),(restore,{'previous_pid','restored_pid','revision','nanoseconds'})):
                require(set(record)==set(expected)|extra and all(type(record[k]) is type(v) and record[k]==v for k,v in expected.items()),'M03 candidate restoration identity drift')
            a,b=stage['pid'],restore['restored_pid'];require(type(a) is int and type(b) is int and a>0 and b>0 and a!=b and type(restore['previous_pid']) is int and restore['previous_pid']==a,'M03 candidate process identity drift')
            require(re.fullmatch('[0-9a-f]{32}',stage['revision']) and restore['revision']==stage['revision'],'M03 draft revision drift')
            pids.extend((a,b));revisions.append(stage['revision']);timings.append(restore['nanoseconds'])
        samples[module+'-draft-process-death-restoration']=timings
    require(len(set(pids))==len(pids) and len(set(revisions))==len(revisions),'M03 restoration replay')
    baseline={**original['samples'],**original['neutral_reference']['samples']}
    caps={**original['synthetic_service_prospective_caps_ns'],**original['neutral_reference']['prospective_caps_ns']}
    require(set(samples)==set(OPS)|set(CONFLICT_OPS)|{m+"-draft-process-death-restoration" for m in MODULES} and set(samples)<=set(caps)==set(baseline),'M03 timing roster drift')
    result={}
    for op,values in samples.items():
        policy.validate_samples(values);cap=legacy.performance_proposal(baseline[op]);require(cap==caps[op],'M03 baseline cap drift')
        result[op]=policy.m03_journey(op,values,cap,'predecessor' if op in legacy.OPS else 'neutral-reference')
    return result

def binding(out,ident,env,app,test,before,after):
    original=predecessor(c.ROOT);n.validate_environment(env)
    require(env==original['environment'],'M03 renderer drift')
    require(before==after and set(before)=={'size','rotation_state','viewport'} and full.valid_rotation_state(before['rotation_state']),'M03 display restoration drift')
    v=before['viewport'];require(set(v)=={'source','hardware_accelerated','density','screen_px','insets_px','rotation'} and v['source']==ident['source_sha'] and v['hardware_accelerated'] is True and v['density']==2 and v['rotation']==0 and v['screen_px']==[env['width_px'],env['height_px']] and full.natural_size(v['screen_px'],v['rotation'])==(before['size'][1] or before['size'][0]),'M03 display witness drift')
    require(all(re.fullmatch('[0-9a-f]{64}',x) for x in (app,test)),'M03 APK digest drift')
    return {'schema':'hooklab.uxm.m03-candidate-performance.v2','identity':ident,'environment':env,'app_apk_sha256':app,'test_apk_sha256':test,'display_before':before,'display_after':after,'predecessor_binding_sha256':BINDING_SHA,'predecessor_archive_sha256':ARCHIVE_SHA,'file_sha256':{f:c.sha(out/f) for f in ('performance.json','progress.json',*FILES)},'comparison':records(out,ident,original),'timing_policy':policy.M03_POLICY,'admission':False,'physical_framework_qualified':False}

M03_PHASES = frozenset({'M03_SETUP','M03_FAILED_READBACK','M03_USE_LATEST','M03_LIFECYCLE','M03_WRITE','M03_STAGE','M03_RESTORE'} | {f'M03_{kind}_{i}' for kind in ('MEASURE','CONFLICT') for i in range(1,policy.TRIALS+1)})


# Ordered, bounded diagnostic-only ledger. Never relax the complete acquisition roster.
PROGRESS_OPS=tuple('chatgpt-'+op for op in (
    'profile-create','profile-activate','override-set','override-inherit','profile-remove',
    'profile-management','review-dispatch','configuration-review-and-save',
    'configuration-conflict-resolution-keep','configuration-conflict-resolution-reload'))
PROGRESS_PHASES=tuple(op.removeprefix('chatgpt-').replace('-','_').upper() for op in PROGRESS_OPS)+('REVIEW_SETUP',)
M03_PHASES |= frozenset(f'M03_{i}_{phase}' for i in range(1,policy.TRIALS+1) for phase in PROGRESS_PHASES)


def progress_records(raw,source,complete=None):
    require(0<len(raw)<=65536,'M03 progressive evidence size')
    row=c.strict_json(raw)
    require(type(row) is dict and set(row)=={'schema','source','status','rows'} and row['schema']=='hooklab.m03.progress.v1' and row['source']==source and row['status']=='DIAGNOSTIC_NOT_ADMISSION','M03 progressive identity drift')
    if complete is not None:
        require(type(complete) is dict and set(complete)==set(PROGRESS_OPS),'M03 progressive/full operation roster drift')
        for values in complete.values():policy.validate_samples(values)
    rows=row['rows'];expected=[(i,op) for i in range(1,policy.TRIALS+1) for op in PROGRESS_OPS]
    require(type(rows) is list and 0<len(rows)<=len(expected),'M03 progressive roster drift')
    for item,(trial,operation) in zip(rows,expected):
        require(type(item) is dict and set(item)=={'trial','operation','elapsed_ns','components_ns'} and type(item['trial']) is int and item['trial']==trial and item['operation']==operation,'M03 progressive order drift')
        elapsed=item['elapsed_ns'];parts=item['components_ns']
        require(type(elapsed) is int and 0<elapsed<=120_000_000_000 and type(parts) is list and len(parts)==4 and all(type(x) is int and x>=0 for x in parts) and sum(parts)==elapsed,'M03 progressive timing drift')
        if complete is not None:require(elapsed==complete[operation][trial-1],'M03 progressive/full sample drift')
    if complete is not None:require(len(rows)==len(expected),'M03 incomplete progressive evidence')
    return row


def pull_progress(source,complete=None):
    return progress_records(full.pull('m03-progress.json'),source,complete)


def acquire_instrumentation(out,ident,app,test,method,output,filename,args=()):
    test_id=c.TEST+method;rc=None;stdout='';reason='CHECKPOINT_CLEAR_FAILED';cleared=False
    try:
        n.adb('shell','run-as',n.PKG,'rm','-f',full.BASE+output);n.clear_failure_checkpoint()
        if method=='m03CandidatePerformance':n.adb('shell','run-as',n.PKG,'rm','-f',full.BASE+'m03-progress.json',full.BASE+'m03-progress.tmp')
        cleared=True;reason='TRANSPORT_FAILED'
        p=subprocess.run(['adb','-s',n.SERIAL,'shell','-T','am','instrument','-w','-r','-e','class',test_id,*args,n.PKG+'.test/androidx.test.runner.AndroidJUnitRunner'],check=False,capture_output=True,text=True,timeout=900)
        rc=p.returncode;stdout=p.stdout
        require(rc==0,'M03 candidate instrumentation transport failed');reason='TEST_FAILED';n.parse_instrumentation(stdout,test_id)
        reason='OUTPUT_FAILED';(out/filename).write_bytes(full.pull(output))
        if method=='m03CandidatePerformance':
            progress=pull_progress(ident['source_sha'],c.obj(out/filename)['samples'])
            c.write(out/'progress.json',progress)
    except (ValueError,OSError,subprocess.SubprocessError) as failure:
        if cleared and isinstance(failure,subprocess.TimeoutExpired):reason='TIMEOUT';stdout=failure.stdout or ''
        elif cleared and isinstance(failure,OSError):reason='IO_FAILED'
        if isinstance(stdout,bytes):stdout=stdout.decode('utf-8','replace')
        codes=[]
        for line in stdout.splitlines():
            match=re.fullmatch(r'INSTRUMENTATION_(STATUS_CODE|CODE): (-?\d{1,3})',line.strip())
            if match and len(codes)<32:codes.append([match[1],int(match[2])])
        checkpoint=None if not cleared else n.failure_checkpoint(ident['source_sha'],test_id,M03_PHASES)
        report={'identity':ident,'method':test_id,'app_apk_sha256':app,'test_apk_sha256':test,'returncode':rc,'status':'FAILED_NOT_ADMISSION','reason':reason,'status_codes':codes,'cause_checkpoint':checkpoint, 'terminal_diagnostics':terminal_details(stdout,test_id,M03_PHASES,('com.mikeyphw.hooklab.qa.UxmPlatformCalibrationTest','com.mikeyphw.hooklab.packs.UxmM03ConfigurationFixture'))}
        if method=='m03CandidatePerformance' and cleared:
            try:report['progress']=pull_progress(ident['source_sha'])
            except (ValueError,OSError,TypeError,KeyError,subprocess.SubprocessError):report['progress']=None
        c.write(out/'failure.json',report)
        print('UXM_M03_INSTRUMENTATION_FAILURE '+c.canonical(report).decode(),flush=True)
        raise ValueError('M03 candidate instrumentation '+reason+' '+method) from None


def exists(path):
    p=subprocess.run(['adb','-s',n.SERIAL,'shell','-T','run-as',n.PKG,'test','-e',path],capture_output=True,check=False,timeout=20)
    require(p.returncode in (0,1) and not p.stdout and not p.stderr,'M03 draft path unobservable')
    return p.returncode==0


@contextmanager
def isolated_drafts(ident):
    # This is exclusively the guarded disposable emulator's draft namespace.
    # Never consume an existing recovery transaction or a real user's draft.
    path='files/configuration-drafts'
    backup='files/uxm-m03-candidate-saved-'+str(ident['run_id'])+'-'+str(ident['run_attempt'])
    n.adb('shell','am','force-stop',n.PKG)
    require(not exists(backup),'Existing M03 draft transaction refused')
    saved=exists(path)
    if saved:n.adb('shell','run-as',n.PKG,'mv',path,backup)
    try:
        require(not exists(path) and exists(backup)==saved,'M03 draft isolation drift')
        yield
    finally:
        n.adb('shell','am','force-stop',n.PKG)
        # Confirm rollback material before removing only the fixture's draft.
        require(exists(backup)==saved,'M03 rollback material drift')
        if exists(path):n.adb('shell','run-as',n.PKG,'rm','-rf',path)
        if saved:n.adb('shell','run-as',n.PKG,'mv',backup,path)
        require(exists(path)==saved and not exists(backup),'M03 draft restoration refused')


def capture(out):
    n.guard();ident=n.expected_identity();env=n.environment();predecessor(c.ROOT);out.mkdir(parents=True,exist_ok=False)
    app,test=apk_pair();n.installed_digest(n.PKG,app);n.installed_digest(n.PKG+'.test',test)
    before=full.display_snapshot(out,ident,app,test)
    with isolated_drafts(ident):
        def acquire(method,output,filename,args=()):
            acquire_instrumentation(out,ident,app,test,method,output,filename,args)
        acquire('m03CandidatePerformance','m03-candidate-performance.json','performance.json')
        for module in MODULES:
            for i in range(1,policy.TRIALS+1):
                args=('-e','m03_module',module,'-e','m03_nonce',legacy.nonce(ident,module,i));name=f'stage-{module}-{i}.json'
                acquire('m03CandidateDraftStage','m03-candidate-stage.json',name,args);stage=c.obj(out/name)
                n.adb('shell','am','force-stop',n.PKG)
                p=subprocess.run(['adb','-s',n.SERIAL,'shell','pidof',n.PKG],check=False,capture_output=True,text=True,timeout=20)
                require(p.returncode==1 and not p.stdout.strip() and not p.stderr.strip(),'M03 candidate process death unproven')
                acquire('m03CandidateDraftRestore','m03-candidate-restore.json',f'restore-{module}-{i}.json',(*args,'-e','m03_previous_pid',str(stage['pid']),'-e','m03_revision',stage['revision']))
    after=full.display_snapshot(out,ident,app,test);n.installed_digest(n.PKG,app);n.installed_digest(n.PKG+'.test',test)
    c.write(out/'binding.json',binding(out,ident,env,app,test,before,after))

def verify(out,ident,app,test):
    c.roster(out,('binding.json','performance.json','progress.json',*FILES));b=c.obj(out/'binding.json')
    require(b==binding(out,ident,b['environment'],app,test,b['display_before'],b['display_after']),'M03 candidate binding drift')
    require(all(v['pass'] for v in b['comparison'].values()),'M03 candidate exceeds measured cap: '+str(b['comparison']))
    return b

def verify_with_baseline(out,baseline,ident,baseline_ident=None):
    from rerun_artifacts import same_acquisition_scope
    baseline_ident=same_acquisition_scope(ident,ident if baseline_ident is None else baseline_ident)
    b=c.obj(baseline/'receipt.json');require(all(b[k]==v for k,v in baseline_ident.items()) and b['status']=='BASELINE_PASS_NOT_VISUAL_APPROVAL' and c.sha(baseline/'environment.json')==b['environment_sha256'],'M03 baseline binding drift')
    result=verify(out,ident,b['app_apk_sha256'],b['android_test_apk_sha256']);require(result['environment']==c.obj(baseline/'environment.json'),'M03 baseline renderer drift');return result

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('mode',choices=('capture','verify'));p.add_argument('--out',type=Path,required=True);p.add_argument('--baseline',type=Path);a=p.parse_args()
    if a.mode=='capture':capture(a.out);return
    from rerun_artifacts import identity_for
    ident=n.expected_identity();result=verify_with_baseline(a.out,a.baseline,identity_for(a.out,ident),identity_for(a.baseline,ident)) if a.baseline else verify(a.out,ident,*apk_pair());print('UXM_M03_TIMINGS_PASS_NOT_ADMISSION',result['comparison'],flush=True)
if __name__=='__main__':main()
