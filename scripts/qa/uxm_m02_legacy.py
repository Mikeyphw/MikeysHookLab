"""Acquire original UX-M02 action timings on the pinned, test-only predecessor.
No production migration, native golden approval, or physical LSPosed authorization.
"""
from __future__ import annotations

import argparse
import hashlib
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

METHOD = c.TEST + 'm02LegacyActionsPerformance'
OPS = ('catalog-row-to-tweaks', 'hook-detail', 'app-scope-grant-confirm', 'app-scope-remove-confirm')
SCHEMA = 'hooklab.uxm.m02-legacy-actions.v1'
FROZEN_ACQUISITION = '4f70f7208201756b235916b99dac05efa8f536f8'
FROZEN_TREE = '954164562e64396bf5062c313596481b7a318ff5'
FIXTURES = (
    ('app/src/androidTest/java/com/mikeyphw/hooklab/qa/UxmPlatformCalibrationTest.java',
     '0cd1964d4224cd4129fe9fded94760d3b87fd191149555518b3a87e980854e5a',
     'm02-legacy-platform.java.inc', b'    @Test public void realActivityPerformance()throws Exception{'),
    ('app/src/androidTest/java/com/mikeyphw/hooklab/ui/FrameworkFixtureTest.java',
     'ff74ba3e98f042374bca134b74485dd0e4d5fe621d5695528461c9815cd6dee3',
     'm02-legacy-scope.java.inc', b'    private static void press(int id)'))


def derive(root, *, frozen=False):
    require(git(root,'rev-parse',BASE+'^{tree}')==TREE,'M02 predecessor tree drift')
    git(root,'merge-base','--is-ancestor',BASE,'HEAD')
    if frozen:
        require(git(root,'rev-parse',FROZEN_ACQUISITION+'^{tree}')==FROZEN_TREE,'M02 frozen acquisition tree drift')
        git(root,'merge-base','--is-ancestor',FROZEN_ACQUISITION,'HEAD')
    replacements={}
    for path,sha,fixture,anchor in FIXTURES:
        old=git(root,'show',BASE+':'+path,raw=True)
        require(hashlib.sha256(old).hexdigest()==sha and old.count(anchor)==1,'M02 original fixture drift '+path)
        relative='scripts/qa/fixtures/'+fixture
        snippet=git(root,'show',FROZEN_ACQUISITION+':'+relative,raw=True) if frozen else (root/relative).read_bytes()
        require(bool(snippet) and snippet.endswith(b'\n') and snippet not in old,'M02 fixture insertion drift')
        replacements[path]=old.replace(anchor,snippet+anchor,1)
    with tempfile.TemporaryDirectory() as temp:
        env={**os.environ,'GIT_INDEX_FILE':str(Path(temp)/'index'),'GIT_NO_REPLACE_OBJECTS':'1','GIT_CONFIG_NOSYSTEM':'1',
             'GIT_AUTHOR_NAME':'HookLab QA','GIT_AUTHOR_EMAIL':'qa@hooklab.invalid','GIT_COMMITTER_NAME':'HookLab QA','GIT_COMMITTER_EMAIL':'qa@hooklab.invalid',
             'GIT_AUTHOR_DATE':'2026-12-01T00:00:00Z','GIT_COMMITTER_DATE':'2026-12-01T00:00:00Z'}
        def run(*args,data=None):
            p=subprocess.run(['git','-C',str(root),*args],input=data,capture_output=True,timeout=60,env=env,check=False)
            require(p.returncode==0,'M02 predecessor derivation failed: '+args[0]);return p.stdout.decode().strip()
        run('read-tree',BASE)
        for path,content in replacements.items():
            blob=run('hash-object','-w','--stdin',data=content);run('update-index','--cacheinfo','100644',blob,path)
        tree=run('write-tree');commit=run('-c','commit.gpgsign=false','commit-tree',tree,'-p',BASE,data=b'M02 test-only predecessor action timing probe\n')
    require(set(git(root,'diff','--name-only',BASE,commit).splitlines())==set(replacements) and git(root,'rev-parse',commit+'^')==BASE,'M02 production predecessor drift')
    require(all(git(root,'show',commit+':'+p,raw=True)==v for p,v in replacements.items()),'M02 derived test bytes drift')
    return {'base_sha':BASE,'base_tree':TREE,'probe_sha':commit,'probe_tree':tree,'probe_files':{p:hashlib.sha256(v).hexdigest() for p,v in replacements.items()}}


def hosted_source(root):
    require(git(root,'status','--porcelain')=='','M02 acquisition source not clean')
    for _,_,fixture,_ in FIXTURES:
        path='scripts/qa/fixtures/'+fixture
        require((root/path).read_bytes()==git(root,'show','HEAD:'+path,raw=True),'M02 acquisition fixture drift')


def prepare(root,checkout):
    require(os.getenv('GITHUB_ACTIONS')=='true' and os.getenv('RUNNER_OS')=='Linux','HOSTED_ONLY')
    n.expected_identity();require(not checkout.exists(),'Existing predecessor checkout refused')
    hosted_source(root);source=derive(root);git(root,'worktree','add','--detach',str(checkout),source['probe_sha'])
    require(git(checkout,'status','--porcelain')=='' and git(checkout,'rev-parse','HEAD^{tree}')==source['probe_tree'],'M02 predecessor checkout drift')


def binding(out, identity, source, env, app, test, before, after):
    n.validate_environment(env)
    require(before==after and set(before)=={'size','rotation_state','viewport'} and full.valid_rotation_state(before['rotation_state']),'M02 display restoration drift')
    v=before['viewport']
    require(set(v)=={'source','hardware_accelerated','density','screen_px','insets_px','rotation'} and v['source']==source['probe_sha'] and v['hardware_accelerated'] is True and v['density']==2 and v['rotation']==0 and v['screen_px']==[env['width_px'],env['height_px']] and full.natural_size(v['screen_px'],v['rotation'])==(before['size'][1] or before['size'][0]),'M02 viewport drift')
    require(all(re.fullmatch('[0-9a-f]{64}',h) for h in (app,test)),'M02 APK hash drift')
    row=c.obj(out/'performance.json')
    require(set(row)=={'source','unit','real_activity','scope','synthetic_framework_only','installed_state_unchanged','appearance_unchanged','before_state_sha256','after_state_sha256','samples'} and row['source']==source['probe_sha'] and row['unit']=='nanoseconds' and row['real_activity'] is True and row['scope']=='legacy-m02-actions' and row['synthetic_framework_only'] is True and row['installed_state_unchanged'] is True and row['appearance_unchanged'] is True and re.fullmatch('[0-9a-f]{64}',row['before_state_sha256']) and row['before_state_sha256']==row['after_state_sha256'] and set(row['samples'])==set(OPS),'M02 measurement/state drift')
    caps={op:performance_proposal(row['samples'][op]) for op in OPS}
    return {'schema':SCHEMA,'acquisition_identity':identity,'predecessor':source,'environment':env,'app_apk_sha256':app,'test_apk_sha256':test,'display_before':before,'display_after':after,'performance_sha256':c.sha(out/'performance.json'),'samples':row['samples'],'prospective_caps_ns':caps,'admission':False,'physical_framework_qualified':False}


def safe_failure_frames(output, *classes):
    """Bounded allowlist of source locations; no arbitrary messages, credentials or UI data."""
    frames=[]
    for line in output.splitlines():
        match=re.fullmatch(r'\s*at com\.mikeyphw\.hooklab\.(qa|ui)\.([A-Za-z0-9_$]+)\.([A-Za-z0-9_$]+)\(([A-Za-z0-9_]+\.java):([1-9][0-9]{0,4})\)\s*',line)
        if match and match[2].split('$')[0] in classes and match[4]==match[2].split('$')[0]+'.java' and int(match[5])<=10000:
            value='com.mikeyphw.hooklab.'+match[1]+'.'+match[2]+'.'+match[3]+'('+match[4]+':'+match[5]+')'
            if value not in frames and len(frames)<32:frames.append(value)
    return frames


def capture(root,checkout,out):
    n.guard();ident=n.expected_identity();hosted_source(root);source=derive(root);out.mkdir(parents=True,exist_ok=False)
    try:capture_impl(root,checkout,out,ident,source)
    except (ValueError,OSError,subprocess.SubprocessError) as failure:
        c.write(out/'failure.json',{'schema':'hooklab.uxm.m02-legacy-failure.v1','identity':ident,'predecessor':source,'status':'FAILED_NOT_ADMISSION','error_type':type(failure).__name__});raise


def capture_impl(root,checkout,out,ident,source):
    require(git(checkout,'rev-parse','HEAD')==source['probe_sha'] and git(checkout,'status','--porcelain')=='','M02 predecessor build source drift')
    require(not any(os.environ.get(k) for k in ('HOOKLAB_SIGNING_KEYSTORE_PATH','HOOKLAB_SIGNING_STORE_PASSWORD','HOOKLAB_SIGNING_KEY_ALIAS','HOOKLAB_SIGNING_KEY_PASSWORD')),'Release credentials refused')
    renderer=n.configure_renderer()
    for pkg in n.OWNED_PACKAGES:
        p=subprocess.run(['adb','-s',n.SERIAL,'shell','pm','path',pkg],capture_output=True,text=True,timeout=20,check=False)
        require(p.returncode in (0,1) and not p.stdout.strip() and not p.stderr.strip(),'Preexisting emulator package refused')
    hashes=[]
    for pkg,pattern in ((n.PKG,'app/build/outputs/apk/debug/*.apk'),(n.PKG+'.test','app/build/outputs/apk/androidTest/debug/*.apk')):
        paths=list(checkout.glob(pattern));require(len(paths)==1,'M02 predecessor APK roster drift');apk=paths[0]
        h=n.digest(apk);n.install_apk(apk);n.installed_digest(pkg,h);hashes.append(h)
    app,test=hashes
    n.adb('shell','wm','size','780x1688');n.adb('shell','wm','density','320');n.adb('shell','settings','put','system','font_scale','1.0');n.adb('shell','cmd','uimode','night','yes')
    for name in ('window_animation_scale','transition_animation_scale','animator_duration_scale'):n.adb('shell','settings','put','global',name,'0')
    env=n.environment();require(all(env[k]==v for k,v in renderer.items()),'M02 predecessor renderer drift')
    probe={**ident,'source_sha':source['probe_sha'],'source_tree':source['probe_tree']}
    before=full.display_snapshot(out,probe,app,test)
    n.adb('shell','run-as',n.PKG,'rm','-f',full.BASE+'m02-legacy-actions-performance.json')
    n.clear_failure_checkpoint()
    p=subprocess.run(['adb','-s',n.SERIAL,'shell','am','instrument','-w','-r','-e','class',METHOD,n.PKG+'.test/androidx.test.runner.AndroidJUnitRunner'],capture_output=True,text=True,timeout=300,check=False)
    try:
        require(p.returncode==0,'M02 predecessor instrumentation transport failed');n.parse_instrumentation(p.stdout,METHOD)
    except ValueError:
        phases=set(re.findall(r'(?:^|\n)(?:INSTRUMENTATION_STATUS: stack=|Caused by: )?java\.lang\.AssertionError: CALIBRATION_PHASE_([A-Z0-9_]{1,64})(?:\r?\n|$)',p.stdout))
        allowed={'M02_SETUP','M02_CATALOG_SETUP','M02_CATALOG_TO_CONFIGURE','M02_SCOPE_FIXTURE'}|{f'PERF_{i}_HOOK_DETAIL_{part}' for i in range(1,4) for part in ('ACTION','READY','FRAME')}
        c.write(out/'instrumentation-failure.json',{'identity':ident,'predecessor':source,'method':METHOD,'returncode':p.returncode,'phases':sorted(phases&allowed),'source_frames':safe_failure_frames(p.stdout,'FrameworkFixtureTest','UxmPlatformCalibrationTest'),'status':'FAILED_NOT_ADMISSION'})
        raise
    (out/'performance.json').write_bytes(full.pull('m02-legacy-actions-performance.json'))
    after=full.display_snapshot(out,probe,app,test)
    n.installed_digest(n.PKG,app);n.installed_digest(n.PKG+'.test',test)
    c.write(out/'binding.json',binding(out,ident,source,env,app,test,before,after))



def verify(root,out,identity,*,frozen=False):
    c.roster(out,('performance.json','binding.json'));b=c.obj(out/'binding.json')
    require(b==binding(out,identity,derive(root,frozen=frozen),b['environment'],b['app_apk_sha256'],b['test_apk_sha256'],b['display_before'],b['display_after']),'M02 binding drift')
    return b


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('mode',choices=('prepare','capture','verify'));p.add_argument('--checkout',type=Path);p.add_argument('--out',type=Path);a=p.parse_args()
    if a.mode=='prepare':require(a.checkout is not None,'Checkout required');prepare(c.ROOT,a.checkout)
    elif a.mode=='capture':require(a.checkout is not None and a.out is not None,'Checkout and output required');capture(c.ROOT,a.checkout,a.out)
    else:require(a.out is not None,'Evidence directory required');hosted_source(c.ROOT);verify(c.ROOT,a.out,n.expected_identity());print('M02_PREDECESSOR_MEASUREMENTS_REHASHED_NOT_ADMISSION',flush=True)

if __name__=='__main__':main()
