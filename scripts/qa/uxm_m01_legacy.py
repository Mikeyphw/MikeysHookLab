"""Source-bound predecessor Settings measurement without admitting redesigned routes.

The deterministic derived tree changes exactly one instrumentation source file.
Neither production code nor the reviewed calibration limits are replaced.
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

BASE = 'f508ea8b020e4536930559aab38d588d024577bb'
TREE = '55e3297b2b5f304e6626531283d2c945ddcefd9b'
TEST_PATH = 'app/src/androidTest/java/com/mikeyphw/hooklab/qa/UxmPlatformCalibrationTest.java'
TEST_SHA = '0cd1964d4224cd4129fe9fded94760d3b87fd191149555518b3a87e980854e5a'
METHOD = c.TEST + 'm01LegacySettingsPerformance'
PROBE = b'''    // Test-only predecessor probe: no production source or persisted configuration changes.
    @Test public void m01LegacySettingsPerformance()throws Exception{
        guard();Context ctx=app();
        android.content.SharedPreferences prefs=ctx.getSharedPreferences("appearance",Context.MODE_PRIVATE);
        Map<String,?> original=new LinkedHashMap<>(prefs.getAll());
        PackStore store=new PackStore(new File(ctx.getFilesDir(),"hookpacks").toPath());
        String before=store.state().reviewDigest();Map<String,JSONArray> data=new LinkedHashMap<>();
        for(int i=1;i<=3;i++){
            try(ActivityScenario<MainActivity> s=ActivityScenario.launch(MainActivity.class)){
                ready(s,r->route(r,201,R.string.app_name));frame(s);
                timed(data,i,"settings-open",s,()->{
                    View root=ready(s,r->route(r,201,R.string.app_name));
                    onView(allOf(withId(100),isDisplayed())).inRoot(withDecorView(is(root))).perform(click());
                },r->route(r,201,R.string.settings)&&r.findViewWithTag("r04:action:"+R.string.r03_theme)!=null);
                timed(data,i,"settings-back",s,()->pressBack(),r->route(r,201,R.string.app_name));
            }
        }
        assertEquals(original,prefs.getAll());String after=store.state().reviewDigest();assertEquals(before,after);guard();
        JSONObject samples=new JSONObject();for(Map.Entry<String,JSONArray> e:data.entrySet())samples.put(e.getKey(),e.getValue());
        json("m01-legacy-settings-performance.json",new JSONObject().put("source",ctx.getString(R.string.hooklab_build_source)).put("unit","nanoseconds").put("real_activity",true).put("scope","legacy-m01-settings").put("installed_state_unchanged",true).put("appearance_unchanged",true).put("before_state_sha256",before).put("after_state_sha256",after).put("samples",samples));
    }

'''
OPS = ('settings-open', 'settings-back')
SCHEMA = 'hooklab.uxm.m01-legacy-settings.v1'
FROZEN_REL = 'design/hooklab/03_UXM/calibration/m01-legacy-settings'
FROZEN_BINDING_SHA = 'e0c6dea694e5d842adbfd34aac363a728fe88f6a57f5c585dd2ab179a14b73d7'
FROZEN_PERFORMANCE_SHA = '6cfa8c0ca2406991559ab25ff833603e0645ed5295aa3d817cf5c1d7b3ce2375'
ACQUISITION_SHA = '3adac06c9f19e21b31fd4a0f0c619f38515d8477'
ACQUISITION_TREE = '3f3c9c63ad929f34d7806fa0750f2bcab642853b'
ACQUISITION_RUN = '46655463356'
ACQUISITION_ATTEMPT = '1'
ACQUISITION_ARTIFACT = 15493027008
ACQUISITION_ARCHIVE_SHA = '9f023c158b18c916dd16a5f1ee9d55b62ebef3abf86eb5560eeb2a242b75d265'


def frozen_caps(root):
    """Verify immutable hosted inputs without requiring Git history (shallow workers)."""
    out=root/FROZEN_REL
    c.roster(out,('performance.json','binding.json'))
    require(c.sha(out/'binding.json')==FROZEN_BINDING_SHA and
            c.sha(out/'performance.json')==FROZEN_PERFORMANCE_SHA,'Frozen Settings evidence digest drift')
    b=c.obj(out/'binding.json');ident=b['acquisition_identity'];samples=c.obj(out/'performance.json')['samples']
    require(b['schema']==SCHEMA and b['admission'] is False and
            ident['source_sha']==ACQUISITION_SHA and ident['source_tree']==ACQUISITION_TREE and
            ident['repository']=='Mikeyphw/MikeysHookLab' and ident['run_id']==ACQUISITION_RUN and
            ident['run_attempt']==ACQUISITION_ATTEMPT and b['performance_sha256']==FROZEN_PERFORMANCE_SHA and
            b['samples']==samples and set(samples)==set(OPS), 'Frozen Settings identity drift')
    caps={op:performance_proposal(samples[op]) for op in OPS}
    require(b['caps_ns']==caps,'Frozen Settings cap drift')
    return caps


def verify_frozen(root):
    """Independently rederive the exact original acquisition; never use the new run identity."""
    frozen_caps(root)
    require(git(root,'rev-parse',ACQUISITION_SHA+'^{tree}')==ACQUISITION_TREE,'Acquisition tree drift')
    git(root,'merge-base','--is-ancestor',ACQUISITION_SHA,'HEAD')
    out=root/FROZEN_REL
    return verify(root,out,c.obj(out/'binding.json')['acquisition_identity'])


def performance_proposal(samples):
    # Same bounded max*1.25, rounded upward to 50 ms, as F07 calibration.
    require(type(samples) is list and len(samples)==3 and all(type(v) is int and 0<v<=120_000_000_000 for v in samples),
            "Invalid predecessor samples")
    q=50_000_000
    return (max(samples)*5+4*q-1)//(4*q)*q


def derive(root):
    require(git(root, 'rev-parse', BASE+'^{tree}') == TREE, 'Predecessor tree drift')
    git(root, 'merge-base', '--is-ancestor', BASE, 'HEAD')
    old = git(root, 'show', BASE+':'+TEST_PATH, raw=True)
    require(hashlib.sha256(old).hexdigest() == TEST_SHA, 'Predecessor instrumentation drift')
    fixture = PROBE
    anchor = b'    @Test public void realActivityPerformance()throws Exception{'
    require(old.count(anchor) == 1, 'Predecessor test insertion drift')
    expected = old.replace(anchor, fixture+anchor)
    with tempfile.TemporaryDirectory() as temp:
        env = {**os.environ, 'GIT_INDEX_FILE': str(Path(temp)/'index'),
               'GIT_NO_REPLACE_OBJECTS':'1','GIT_CONFIG_NOSYSTEM':'1',
               'GIT_AUTHOR_NAME':'HookLab QA','GIT_AUTHOR_EMAIL':'qa@hooklab.invalid',
               'GIT_COMMITTER_NAME':'HookLab QA','GIT_COMMITTER_EMAIL':'qa@hooklab.invalid',
               'GIT_AUTHOR_DATE':'2026-12-01T00:00:00Z','GIT_COMMITTER_DATE':'2026-12-01T00:00:00Z'}
        def run(*args, data=None):
            p=subprocess.run(['git','-C',str(root),*args],input=data,check=False,capture_output=True,timeout=60,env=env)
            require(p.returncode==0,'Predecessor derivation failed: '+args[0]);return p.stdout.decode().strip()
        run('read-tree',BASE)
        blob=run('hash-object','-w','--stdin',data=expected)
        run('update-index','--cacheinfo','100644',blob,TEST_PATH)
        tree=run('write-tree')
        commit=run('-c','commit.gpgsign=false','commit-tree',tree,'-p',BASE,data=b'M01 test-only predecessor Settings probe\n')
    require(git(root,'diff','--name-only',BASE,commit)==TEST_PATH and
            git(root,'show',commit+':'+TEST_PATH,raw=True)==expected and
            git(root,'rev-parse',commit+'^')==BASE,'Production predecessor drift')
    return {'base_sha':BASE,'base_tree':TREE,'probe_sha':commit,'probe_tree':tree,
            'probe_file_sha256':hashlib.sha256(expected).hexdigest()}


def prepare(root, checkout):
    require(os.getenv('GITHUB_ACTIONS')=='true' and os.getenv('RUNNER_OS')=='Linux','HOSTED_ONLY')
    n.expected_identity(); require(not checkout.exists(),'Existing predecessor checkout refused')
    source=derive(root);git(root,'worktree','add','--detach',str(checkout),source['probe_sha'])
    require(git(checkout,'status','--porcelain')=='' and git(checkout,'rev-parse','HEAD^{tree}')==source['probe_tree'],'Predecessor checkout drift')


def binding(out, identity, source, env, app, test, before, after):
    n.validate_environment(env)
    require(before==after and set(before)=={'size','rotation_state','viewport'} and full.valid_rotation_state(before['rotation_state']),'Legacy display restoration drift')
    v=before['viewport']
    require(set(v)=={'source','hardware_accelerated','density','screen_px','insets_px','rotation'} and v['source']==source['probe_sha'] and v['hardware_accelerated'] is True and v['density']==2 and v['rotation']==0 and v['screen_px']==[env['width_px'],env['height_px']] and full.natural_size(v['screen_px'],v['rotation'])==(before['size'][1] or before['size'][0]),'Legacy viewport drift')
    require(all(re.fullmatch('[0-9a-f]{64}',h) for h in (app,test)),'Legacy APK hash drift')
    row=c.obj(out/'performance.json')
    require(set(row)=={'source','unit','real_activity','scope','installed_state_unchanged','appearance_unchanged','before_state_sha256','after_state_sha256','samples'} and row['source']==source['probe_sha'] and row['unit']=='nanoseconds' and row['real_activity'] is True and row['scope']=='legacy-m01-settings' and row['installed_state_unchanged'] is True and row['appearance_unchanged'] is True and re.fullmatch('[0-9a-f]{64}',row['before_state_sha256']) and row['before_state_sha256']==row['after_state_sha256'] and set(row['samples'])==set(OPS),'Legacy measurement drift')
    caps={op:performance_proposal(row['samples'][op]) for op in OPS}
    return {'schema':SCHEMA,'acquisition_identity':identity,'predecessor':source,'environment':env,
            'app_apk_sha256':app,'test_apk_sha256':test,'display_before':before,'display_after':after,
            'performance_sha256':c.sha(out/'performance.json'),'samples':row['samples'],'caps_ns':caps,'admission':False}


def capture(root, checkout, out):
    n.guard();ident=n.expected_identity();source=derive(root)
    out.mkdir(parents=True,exist_ok=False)
    try:
        capture_impl(root,checkout,out,ident,source)
    except (ValueError,OSError,subprocess.SubprocessError) as failure:
        c.write(out/'failure.json',{'schema':'hooklab.uxm.m01-legacy-settings-failure.v1',
            'identity':ident,'predecessor':source,'status':'FAILED_NOT_ADMISSION','error_type':type(failure).__name__})
        raise


def capture_impl(root,checkout,out,ident,source):
    require(git(checkout,'rev-parse','HEAD')==source['probe_sha'] and git(checkout,'status','--porcelain')=='','Legacy build source drift')
    require(not any(os.environ.get(k) for k in ('HOOKLAB_SIGNING_KEYSTORE_PATH','HOOKLAB_SIGNING_STORE_PASSWORD','HOOKLAB_SIGNING_KEY_ALIAS','HOOKLAB_SIGNING_KEY_PASSWORD')),'Release credentials refused')
    renderer=n.configure_renderer()
    for pkg in n.OWNED_PACKAGES:
        p=subprocess.run(['adb','-s',n.SERIAL,'shell','pm','path',pkg],check=False,capture_output=True,text=True,timeout=20)
        require(p.returncode in (0,1) and not p.stdout.strip() and not p.stderr.strip(),'Preexisting emulator package refused')
    hashes=[]
    for pkg,pattern in ((n.PKG,'app/build/outputs/apk/debug/*.apk'),(n.PKG+'.test','app/build/outputs/apk/androidTest/debug/*.apk')):
        paths=list(checkout.glob(pattern));require(len(paths)==1,'Legacy APK roster drift');apk=paths[0]
        h=n.digest(apk);n.install_apk(apk);n.installed_digest(pkg,h);hashes.append(h)
    app,test=hashes
    n.adb('shell','wm','size','780x1688');n.adb('shell','wm','density','320');n.adb('shell','settings','put','system','font_scale','1.0');n.adb('shell','cmd','uimode','night','yes')
    for name in ('window_animation_scale','transition_animation_scale','animator_duration_scale'):n.adb('shell','settings','put','global',name,'0')
    env=n.environment();require(all(env[k]==v for k,v in renderer.items()),'Legacy renderer drift')
    probe={**ident,'source_sha':source['probe_sha'],'source_tree':source['probe_tree']}
    before=full.display_snapshot(out,probe,app,test)
    n.adb('shell','run-as',n.PKG,'rm','-f',full.BASE+'m01-legacy-settings-performance.json')
    n.clear_failure_checkpoint()
    p=subprocess.run(['adb','-s',n.SERIAL,'shell','am','instrument','-w','-r','-e','class',METHOD,n.PKG+'.test/androidx.test.runner.AndroidJUnitRunner'],check=False,capture_output=True,text=True,timeout=300)
    require(p.returncode==0,'Legacy instrumentation transport failed');n.parse_instrumentation(p.stdout,METHOD)
    (out/'performance.json').write_bytes(full.pull('m01-legacy-settings-performance.json'))
    after=full.display_snapshot(out,probe,app,test)
    n.installed_digest(n.PKG,app);n.installed_digest(n.PKG+'.test',test)
    c.write(out/'binding.json',binding(out,ident,source,env,app,test,before,after))


def verify(root, out, identity):
    c.roster(out,('performance.json','binding.json'));b=c.obj(out/'binding.json')
    require(b==binding(out,identity,derive(root),b['environment'],b['app_apk_sha256'],b['test_apk_sha256'],b['display_before'],b['display_after']),'Legacy binding drift')
    return b


def compare(root, out, candidate_out, baseline, identity, baseline_identity=None):
    import uxm_m01_baseline as candidate
    require(out.resolve()==(root/FROZEN_REL).resolve(),'Only the frozen original acquisition is accepted')
    b=verify_frozen(root)
    new=candidate.verify_with_baseline(candidate_out,baseline,identity,baseline_identity)
    require(b['environment']==new['environment'],'Legacy and candidate renderer drift')
    def display(d):return {**d,'viewport':{k:v for k,v in d['viewport'].items() if k!='source'}}
    require(display(b['display_before'])==display(new['display_before']),'Legacy and candidate display drift')
    import uxm_timing_policy as policy
    results={}
    for op in OPS:
        cap=b['caps_ns'][op]
        outcome=policy.evaluate(new['observations'][op]['samples'],cap,count=policy.SEARCH_TRIALS)
        require(outcome['pass'],f'{op} exceeds independent stabilization budget: {outcome}')
        results[op]={**outcome,'status':'WITHIN_STABILIZATION_BUDGET'}
    return {'schema':'hooklab.uxm.m01-settings-comparison.v2','timing_policy':policy.POLICY,'identity':identity,
            'acquisition_identity':b['acquisition_identity'], 'acquisition_artifact_id':ACQUISITION_ARTIFACT,
            'acquisition_archive_sha256':ACQUISITION_ARCHIVE_SHA,
            'legacy_binding_sha256':FROZEN_BINDING_SHA,'candidate_binding_sha256':c.sha(candidate_out/'binding.json'),
            'results':results,'admission':False,'visual_approved':False}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('mode',choices=('prepare','capture','verify','compare'))
    for arg in ('checkout','out','candidate','baseline','receipt'):p.add_argument('--'+arg,type=Path)
    a=p.parse_args()
    if a.mode=='prepare':require(a.checkout is not None,'Checkout required');prepare(c.ROOT,a.checkout)
    elif a.mode=='capture':require(a.checkout is not None and a.out is not None,'Checkout and output required');capture(c.ROOT,a.checkout,a.out)
    elif a.mode=='verify':
        require(a.out is not None,'Legacy evidence directory required');verify(c.ROOT,a.out,n.expected_identity());print('M01_PREDECESSOR_MEASUREMENTS_REHASHED_NOT_ADMISSION',flush=True)
    else:
        require(all(v is not None for v in (a.out,a.candidate,a.baseline,a.receipt)),'Comparison arguments missing')
        from rerun_artifacts import identity_for
        ident=n.expected_identity();result=compare(c.ROOT,a.out,a.candidate,a.baseline,identity_for(a.candidate,ident),identity_for(a.baseline,ident));
        with a.receipt.open('xb') as f:f.write(c.canonical(result)+b'\n')
        print('M01_SETTINGS_COMPARISON_PASS_NOT_ADMISSION',flush=True)

if __name__=='__main__':main()
