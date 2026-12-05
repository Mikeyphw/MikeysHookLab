"""Acquire original UX-M03 legacy configuration journey timings on the pinned, test-only predecessor.
No production migration, native golden approval, or physical LSPosed authorization.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

import native_smoke as n
import uxm_calibration as c
import uxm_full_calibration as full
from qualification import git, require
from uxm_m01_legacy import BASE, TREE, performance_proposal

METHOD = c.TEST + 'm03LegacyEditorPerformance'
OPS = tuple(module + '-' + operation for module in ('chatgpt', 'wordmaster') for operation in ('profile-create', 'profile-activate', 'override-set', 'override-inherit', 'review-dispatch', 'profile-remove', 'profile-management', 'configuration-review-and-save'))
# The original app lacks conflict-resolution and durable process-death restoration.
# A synthetic framework can measure existing save transport only; never admit new routes.
UNMEASURED = ('configuration-conflict-resolution', 'draft-process-death-restoration')
SCHEMA = 'hooklab.uxm.m03-legacy-editor.v3'
MODULES = ('chatgpt','wordmaster')
CONFLICT_OPS = tuple(m+'-configuration-conflict-resolution-'+a for m in MODULES for a in ('keep','reload'))
REFERENCE_FILES = ('reference-conflict.json',)+tuple(f'reference-{phase}-{m}-{i}.json' for m in MODULES for i in range(1,4) for phase in ('stage','restore'))

def nonce(identity,module,i):
    return f"{identity['run_id']}-{identity['run_attempt']}-{module}-{i}"

def reference_digest(module):
    if module=='chatgpt':
        hook='chatgpt.codeblock.termux.handoff';default={'show_run':True,'layout_diagnostics':True,'tap_interval_ms':500};quiet={'show_run':False,'layout_diagnostics':False,'tap_interval_ms':1200}
    else:
        require(module=='wordmaster','Unknown reference module');hook='wordmaster.night.filter';default={'custom':False,'opacity':100,'tone':'navy'};quiet={'custom':True,'opacity':80,'tone':'warm'}
    doc={'schema':'hooklab.module.configuration.v1','module':module,'hook':hook,'active':'quiet','overrides':{},'profiles':{'default':default,'quiet':quiet}}
    return hashlib.sha256(json.dumps(doc,separators=(',',':')).encode()).hexdigest()

def reference_binding(out,identity,source,state):
    common={'source':source['probe_sha'],'reference_only':True,'before_state_sha256':state,'after_state_sha256':state}
    def exact(row,expected,extra):
        require(set(row)==set(expected)|set(extra) and all(type(row[k]) is type(v) and row[k]==v for k,v in expected.items()),'M03 reference state/identity drift')
    conflict=c.obj(out/'reference-conflict.json');exact(conflict,{**common,'unit':'nanoseconds'},('samples',))
    require(set(conflict['samples'])==set(CONFLICT_OPS),'M03 reference conflict roster drift')
    samples=dict(conflict['samples']);pids=[]
    for module in MODULES:
        timings=[]
        for i in range(1,4):
            stage=c.obj(out/f'reference-stage-{module}-{i}.json');restore=c.obj(out/f'reference-restore-{module}-{i}.json')
            expected={**common,'module':module,'nonce':nonce(identity,module,i),'document_sha256':reference_digest(module),'editing':'quiet'}
            exact(stage,expected,('pid',));exact(restore,expected,('previous_pid','restored_pid','nanoseconds'))
            a,b=stage['pid'],restore['restored_pid'];require(type(a) is int and type(b) is int and a>0 and b>0 and a!=b and type(restore['previous_pid']) is int and restore['previous_pid']==a,'M03 reference process identity drift')
            pids.extend((a,b));timings.append(restore['nanoseconds'])
        samples[module+'-draft-process-death-restoration']=timings
    require(len(set(pids))==len(pids),'M03 reference process replay')
    return {'method':'NEUTRAL_PREIMPLEMENTATION_PENDING_REVIEW','files':{name:c.sha(out/name) for name in REFERENCE_FILES},'samples':samples,'prospective_caps_ns':{op:performance_proposal(values) for op,values in samples.items()},'reviewed':False,'production_admission':False}

FIXTURES = (
    ('app/src/androidTest/java/com/mikeyphw/hooklab/qa/UxmPlatformCalibrationTest.java',
     '0cd1964d4224cd4129fe9fded94760d3b87fd191149555518b3a87e980854e5a',
     'm03-legacy-platform.java.inc', b'    @Test public void realActivityPerformance()throws Exception{'),
    ('app/src/androidTest/java/com/mikeyphw/hooklab/packs/ChatGptProfileFixture.java',
     '1a666cdd5f0e0a2b3e8abc8140d273915e8943434fcecd11c8a5cbba6c543961',
     'm03-legacy-editor.java.inc', b'    public static void exercise(ActivityScenario<PackManagerActivity> scenario){'))


def derive(root):
    require(git(root,'rev-parse',BASE+'^{tree}')==TREE,'M03 predecessor tree drift')
    git(root,'merge-base','--is-ancestor',BASE,'HEAD')
    replacements={}
    for path,sha,fixture,anchor in FIXTURES:
        old=git(root,'show',BASE+':'+path,raw=True)
        require(hashlib.sha256(old).hexdigest()==sha and old.count(anchor)==1,'M03 original fixture drift '+path)
        snippet=(root/'scripts/qa/fixtures'/fixture).read_bytes()
        require(bool(snippet) and snippet.endswith(b'\n') and snippet not in old,'M03 fixture insertion drift')
        replacements[path]=old.replace(anchor,snippet+anchor,1)
    with tempfile.TemporaryDirectory() as temp:
        env={**os.environ,'GIT_INDEX_FILE':str(Path(temp)/'index'),'GIT_NO_REPLACE_OBJECTS':'1','GIT_CONFIG_NOSYSTEM':'1',
             'GIT_AUTHOR_NAME':'HookLab QA','GIT_AUTHOR_EMAIL':'qa@hooklab.invalid','GIT_COMMITTER_NAME':'HookLab QA','GIT_COMMITTER_EMAIL':'qa@hooklab.invalid',
             'GIT_AUTHOR_DATE':'2026-12-01T00:00:00Z','GIT_COMMITTER_DATE':'2026-12-01T00:00:00Z'}
        def run(*args,data=None):
            p=subprocess.run(['git','-C',str(root),*args],input=data,capture_output=True,timeout=60,env=env)
            require(p.returncode==0,'M03 predecessor derivation failed: '+args[0]);return p.stdout.decode().strip()
        run('read-tree',BASE)
        for path,content in replacements.items():
            blob=run('hash-object','-w','--stdin',data=content);run('update-index','--cacheinfo','100644',blob,path)
        tree=run('write-tree');commit=run('-c','commit.gpgsign=false','commit-tree',tree,'-p',BASE,data=b'M03 test-only predecessor editor component timing probe\n')
    require(set(git(root,'diff','--name-only',BASE,commit).splitlines())==set(replacements) and git(root,'rev-parse',commit+'^')==BASE,'M03 production predecessor drift')
    require(all(git(root,'show',commit+':'+p,raw=True)==v for p,v in replacements.items()),'M03 derived test bytes drift')
    return {'base_sha':BASE,'base_tree':TREE,'probe_sha':commit,'probe_tree':tree,'probe_files':{p:hashlib.sha256(v).hexdigest() for p,v in replacements.items()}}


def hosted_source(root):
    require(git(root,'status','--porcelain')=='','M03 acquisition source not clean')
    for _,_,fixture,_ in FIXTURES:
        path='scripts/qa/fixtures/'+fixture
        require((root/path).read_bytes()==git(root,'show','HEAD:'+path,raw=True),'M03 acquisition fixture drift')


def prepare(root,checkout):
    require(os.getenv('GITHUB_ACTIONS')=='true' and os.getenv('RUNNER_OS')=='Linux','HOSTED_ONLY')
    n.expected_identity();require(not checkout.exists(),'Existing predecessor checkout refused')
    hosted_source(root);source=derive(root);git(root,'worktree','add','--detach',str(checkout),source['probe_sha'])
    require(git(checkout,'status','--porcelain')=='' and git(checkout,'rev-parse','HEAD^{tree}')==source['probe_tree'],'M03 predecessor checkout drift')


def binding(out, identity, source, env, app, test, before, after):
    n.validate_environment(env)
    require(before==after and set(before)=={'size','rotation_state','viewport'} and full.valid_rotation_state(before['rotation_state']),'M03 display restoration drift')
    v=before['viewport']
    require(set(v)=={'source','hardware_accelerated','density','screen_px','insets_px','rotation'} and v['source']==source['probe_sha'] and v['hardware_accelerated'] is True and v['density']==2 and v['rotation']==0 and v['screen_px']==[env['width_px'],env['height_px']] and full.natural_size(v['screen_px'],v['rotation'])==(before['size'][1] or before['size'][0]),'M03 viewport drift')
    require(all(re.fullmatch('[0-9a-f]{64}',h) for h in (app,test)),'M03 APK hash drift')
    row=c.obj(out/'performance.json')
    require(set(row)=={'source','unit','real_activity','scope','synthetic_framework_only','independent_fixture_server_readback','cancel_no_write','installed_state_unchanged','appearance_unchanged','before_state_sha256','after_state_sha256','samples'} and row['source']==source['probe_sha'] and row['unit']=='nanoseconds' and row['real_activity'] is True and row['scope']=='legacy-m03-synthetic-service' and row['synthetic_framework_only'] is True and row['independent_fixture_server_readback'] is True and row['cancel_no_write'] is True and row['installed_state_unchanged'] is True and row['appearance_unchanged'] is True and re.fullmatch('[0-9a-f]{64}',row['before_state_sha256']) and row['before_state_sha256']==row['after_state_sha256'] and set(row['samples'])==set(OPS),'M03 measurement/state drift')
    caps={op:performance_proposal(row['samples'][op]) for op in OPS}
    return {'schema':SCHEMA,'acquisition_identity':identity,'predecessor':source,'environment':env,'app_apk_sha256':app,'test_apk_sha256':test,'display_before':before,'display_after':after,'performance_sha256':c.sha(out/'performance.json'),'samples':row['samples'],'synthetic_service_prospective_caps_ns':caps,'new_actions_without_predecessor':list(UNMEASURED),'neutral_reference':reference_binding(out,identity,source,row['before_state_sha256']),'admission':False,'physical_framework_qualified':False}


def capture(root,checkout,out):
    n.guard();ident=n.expected_identity();hosted_source(root);source=derive(root);out.mkdir(parents=True,exist_ok=False)
    try:capture_impl(root,checkout,out,ident,source)
    except (ValueError,OSError,subprocess.SubprocessError) as failure:
        c.write(out/'failure.json',{'schema':'hooklab.uxm.m03-legacy-failure.v1','identity':ident,'predecessor':source,'status':'FAILED_NOT_ADMISSION','error_type':type(failure).__name__});raise


def capture_impl(root,checkout,out,ident,source):
    require(git(checkout,'rev-parse','HEAD')==source['probe_sha'] and git(checkout,'status','--porcelain')=='','M03 predecessor build source drift')
    require(not any(os.environ.get(k) for k in ('HOOKLAB_SIGNING_KEYSTORE_PATH','HOOKLAB_SIGNING_STORE_PASSWORD','HOOKLAB_SIGNING_KEY_ALIAS','HOOKLAB_SIGNING_KEY_PASSWORD')),'Release credentials refused')
    renderer=n.configure_renderer()
    for pkg in n.OWNED_PACKAGES:
        p=subprocess.run(['adb','-s',n.SERIAL,'shell','pm','path',pkg],capture_output=True,text=True,timeout=20)
        require(p.returncode in (0,1) and not p.stdout.strip() and not p.stderr.strip(),'Preexisting emulator package refused')
    hashes=[]
    for pkg,pattern in ((n.PKG,'app/build/outputs/apk/debug/*.apk'),(n.PKG+'.test','app/build/outputs/apk/androidTest/debug/*.apk')):
        paths=list(checkout.glob(pattern));require(len(paths)==1,'M03 predecessor APK roster drift');apk=paths[0]
        h=n.digest(apk);n.install_apk(apk);n.installed_digest(pkg,h);hashes.append(h)
    app,test=hashes
    n.adb('shell','wm','size','780x1688');n.adb('shell','wm','density','320');n.adb('shell','settings','put','system','font_scale','1.0');n.adb('shell','cmd','uimode','night','yes')
    for name in ('window_animation_scale','transition_animation_scale','animator_duration_scale'):n.adb('shell','settings','put','global',name,'0')
    env=n.environment();require(all(env[k]==v for k,v in renderer.items()),'M03 predecessor renderer drift')
    probe={**ident,'source_sha':source['probe_sha'],'source_tree':source['probe_tree']}
    before=full.display_snapshot(out,probe,app,test)
    def acquire(method,output,filename,args=()):
        n.adb('shell','run-as',n.PKG,'rm','-f',full.BASE+output)
        n.clear_failure_checkpoint()
        test_id=c.TEST+method
        p=subprocess.run(['adb','-s',n.SERIAL,'shell','am','instrument','-w','-r','-e','class',test_id,*args,n.PKG+'.test/androidx.test.runner.AndroidJUnitRunner'],capture_output=True,text=True,timeout=600)
        try:
            require(p.returncode==0,'M03 instrumentation transport failed');n.parse_instrumentation(p.stdout,test_id)
        except ValueError:
            c.write(out/'instrumentation-failure.json',{'identity':ident,'predecessor':source,'method':test_id,'returncode':p.returncode,'status':'FAILED_NOT_ADMISSION'});raise
        (out/filename).write_bytes(full.pull(output))
    acquire('m03LegacyEditorPerformance','m03-legacy-editor-performance.json','performance.json')
    acquire('m03ReferenceConflictPerformance','m03-reference-conflict.json','reference-conflict.json')
    for module in MODULES:
        for i in range(1,4):
            args=('-e','m03_module',module,'-e','m03_nonce',nonce(ident,module,i))
            acquire('m03ReferenceDraftStage','m03-reference-stage.json',f'reference-stage-{module}-{i}.json',args)
            n.adb('shell','am','force-stop',n.PKG)
            p=subprocess.run(['adb','-s',n.SERIAL,'shell','pidof',n.PKG],capture_output=True,text=True,timeout=20)
            require(p.returncode==1 and not p.stdout.strip() and not p.stderr.strip(),'M03 process death unproven')
            acquire('m03ReferenceDraftRestore','m03-reference-restoration.json',f'reference-restore-{module}-{i}.json',args)
    after=full.display_snapshot(out,probe,app,test)
    n.installed_digest(n.PKG,app);n.installed_digest(n.PKG+'.test',test)
    c.write(out/'binding.json',binding(out,ident,source,env,app,test,before,after))



def verify(root,out,identity):
    c.roster(out,('performance.json','binding.json',*REFERENCE_FILES));b=c.obj(out/'binding.json')
    require(b==binding(out,identity,derive(root),b['environment'],b['app_apk_sha256'],b['test_apk_sha256'],b['display_before'],b['display_after']),'M03 binding drift')
    return b


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('mode',choices=('prepare','capture','verify'));p.add_argument('--checkout',type=Path);p.add_argument('--out',type=Path);a=p.parse_args()
    if a.mode=='prepare':require(a.checkout is not None,'Checkout required');prepare(c.ROOT,a.checkout)
    elif a.mode=='capture':require(a.checkout is not None and a.out is not None,'Checkout and output required');capture(c.ROOT,a.checkout,a.out)
    else:require(a.out is not None,'Evidence directory required');hosted_source(c.ROOT);verify(c.ROOT,a.out,n.expected_identity());print('M03_PREDECESSOR_AND_NEUTRAL_REFERENCE_REHASHED_NOT_ADMISSION',flush=True)

if __name__=='__main__':main()
