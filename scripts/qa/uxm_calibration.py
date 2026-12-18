"""Acquire independent cross-renderer calibration candidates, never approve limits.

Browser and emulator acquisition are separate. Two hosted jobs recompute all
raster metrics from the original images. The host rehashes both receipts and
all inputs without requiring Pillow, NumPy or Playwright on Termux.
"""
from __future__ import annotations

import argparse
import hashlib
import math
import re
import statistics
import subprocess
import sys
from pathlib import Path

import uxm_contract as u
from qualification import canonical, git, require, strict_json

ROOT = Path(__file__).resolve().parents[2]
REL = u.REL + 'review-candidates/'
FIXTURE = 'independent-platform-swatch-v1'
WIDTHS = (280, 320, 360, 390)
HEIGHT = 384
THEMES = ('dark', 'light')
CAL = tuple(f'{theme}-{w}' for theme in THEMES for w in WIDTHS)
EXT = ('configuration-conflict', 'failed-save', 'loading-unknown', 'import-export-reset-undo', 'custom-ui-consent', 'process-death')
OPS = ('launch', 'catalog-open', 'search-edit', 'search-clear', 'catalog-recreate', 'diagnostics-open', 'home-return', 'catalog-reopen', 'group-open', 'group-back')
LIMIT = 32 * 1024 * 1024
TEST = 'com.mikeyphw.hooklab.qa.UxmPlatformCalibrationTest#'


def read(path):
    path = Path(path)
    require(path.is_file() and not path.is_symlink() and 0 < path.stat().st_size <= LIMIT, 'Missing/unsafe calibration input ' + path.name)
    return path.read_bytes()


def obj(path):
    return strict_json(read(path))


def sha(path):
    return hashlib.sha256(read(path)).hexdigest()


def write(path, data):
    path.write_bytes(canonical(data) + b'\n')


def roster(folder, expected):
    require(folder.is_dir() and not folder.is_symlink() and {p.name for p in folder.iterdir()} == set(expected), 'Calibration roster drift ' + folder.name)
    require(all(not p.is_symlink() for p in folder.iterdir()), 'Calibration symlink refused')


def png(path, size):
    from verify_ui_artifacts import png as checked_png
    return checked_png(path, tuple(size))


def spec(root=ROOT):
    old = u.validate(root)
    folder = root / REL
    s = obj(folder / 'calibration-manifest.json')
    require(set(s) == {'schema', 'approval', 'reference_sha256', 'extension_manifest_sha256', 'performance_spec_sha256', 'widths', 'height', 'themes', 'regions'}, 'Calibration spec keys')
    require(s['schema'] == 'hooklab.uxm.calibration-spec.v1' and s['approval'] == 'PENDING_REVIEW' and s['widths'] == list(WIDTHS) and s['height'] == HEIGHT and s['themes'] == list(THEMES), 'Calibration spec drift')
    require(s['reference_sha256'] == sha(folder/'calibration.html') and s['extension_manifest_sha256'] == sha(folder/'extensions/manifest.json') and s['performance_spec_sha256'] == sha(folder/'performance-observation.json'), 'Calibration source digest drift')
    require(s['regions'] == {'full':[0,0,'width',384],'typography':[12,12,'width-12',132],'controls':[12,144,'width-12',208],'status':[12,220,'width-12',310],'action':[12,320,'width-12',372]}, 'Calibration region drift')
    ex = obj(folder/'extensions/manifest.json')
    require(set(ex) == {'schema','approval','native_admission','cases'} and ex['schema'] == 'hooklab.uxm.extension-review-candidates.v1' and ex['approval'] == 'PENDING_REVIEW' and ex['native_admission'] is False, 'Extension approval drift')
    require([x['id'] for x in ex['cases']] == list(EXT) and {x['id'] for x in old['extensions'] if x['owner']=='UX-M03'} == set(EXT), 'Extension roster drift')
    roster(folder/'extensions', ['manifest.json', *(k+'.html' for k in EXT)])
    for x in ex['cases']:
        require(set(x)=={'id','owner','sha256','title','negative','review','viewport'} and x['owner']=='UX-M03' and x['viewport']==[390,700] and x['sha256']==sha(folder/'extensions'/(x['id']+'.html')) and all(isinstance(x[k],str) and x[k] for k in ('title','negative','review')),'Extension source drift')
    p = obj(folder/'performance-observation.json')
    require(p == {'schema':'hooklab.uxm.performance-observation.v1','status':'MEASURE_ONLY_PENDING_REVIEW','unit':'nanoseconds','samples_per_operation':3,'measurement':'elapsedRealtimeNanos: action through Espresso and main thread idle plus committed frame','operations':list(OPS),'budgets':None}, 'Performance acquisition spec drift')
    return s, ex, p


def dimensions(key):
    theme, width = key.split('-')
    return theme, int(width), HEIGHT


def regions(key):
    _, w, h = dimensions(key)
    return {'full':[0,0,w,h], 'typography':[12,12,w-12,132], 'controls':[12,144,w-12,208], 'status':[12,220,w-12,310], 'action':[12,320,w-12,372]}


def browser_capture(out, executable=None):
    from playwright.sync_api import expect, sync_playwright
    _s, ex, _ = spec()
    out.mkdir(parents=True, exist_ok=False)
    folder = ROOT / REL
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=executable, headless=True, args=['--no-sandbox'])
        for key in CAL:
            theme, w, h = dimensions(key)
            ctx = browser.new_context(viewport={'width':w,'height':h}, device_scale_factor=1, locale='en-US', timezone_id='UTC', reduced_motion='reduce')
            ctx.route('**/*', lambda route: route.continue_() if route.request.url.startswith('file:') else route.abort())
            page=ctx.new_page();page.evaluate('(fixture)=>{window.calibrationInput=fixture}',{'theme':theme,'w':w});page.set_content((folder/'calibration.html').read_text(encoding='utf-8'));page.evaluate('document.fonts.ready')
            data=page.evaluate('window.calibration');require(data=={'w':w,'h':h,'theme':theme,'fixture':FIXTURE},'Browser calibration fixture mismatch')
            page.screenshot(path=out/(key+'.png'),animations='disabled',caret='hide');write(out/(key+'.json'),data);ctx.close()
        for x in ex['cases']:
            key=x['id'];ctx=browser.new_context(viewport={'width':390,'height':700},device_scale_factor=1,locale='en-US',timezone_id='UTC',reduced_motion='reduce');ctx.route('**/*',lambda route:route.continue_() if route.request.url.startswith('file:') else route.abort())
            page=ctx.new_page();page.set_content((folder/'extensions'/(key+'.html')).read_text(encoding='utf-8'));page.evaluate('document.fonts.ready');expect(page.get_by_role('heading')).to_have_text(x['title']);expect(page.get_by_role('status')).to_have_text('Review only; no change applied');page.locator('#negative').click();expect(page.get_by_role('status')).to_have_text(x['negative']);page.locator('#review').click();expect(page.get_by_role('status')).to_have_text(x['review']);page.mouse.move(0,0);page.evaluate('document.activeElement.blur()');
            require(page.evaluate('document.documentElement.scrollWidth===innerWidth'),'Extension horizontal overflow')
            page.screenshot(path=out/(key+'.png'),animations='disabled',caret='hide');write(out/(key+'.json'),{'id':key,'title':x['title'],'negative':x['negative'],'review':x['review'],'viewport':x['viewport'],'approval':'PENDING_REVIEW'});ctx.close()
        browser.close()


def browser_records(folder, ex):
    keys=(*CAL,*EXT);roster(folder,[k+ext for k in keys for ext in ('.png','.json')]);records={}
    for key in CAL:
        t,w,h=dimensions(key);p=folder/(key+'.json');require(obj(p)=={'w':w,'h':h,'theme':t,'fixture':FIXTURE},'Browser swatch mismatch');records[key]={'json':sha(p),'png':png(folder/(key+'.png'),(w,h))}
    for x in ex['cases']:
        k=x['id'];p=folder/(k+'.json');require(obj(p)=={**{f:x[f] for f in ('id','title','negative','review','viewport')},'approval':'PENDING_REVIEW'},'Extension evidence drift');records[k]={'json':sha(p),'png':png(folder/(k+'.png'),x['viewport'])}
    return records


def identity():
    import native_smoke as n
    return n.expected_identity()


def browser_pair(out, executable=None):
    out.mkdir(parents=True,exist_ok=False);browser_capture(out/'first',executable);browser_capture(out/'second',executable)
    _s,ex,_=spec();records=browser_records(out/'first',ex);require(records==browser_records(out/'second',ex),'Browser calibration repeat drift')
    write(out/'binding.json',{'identity':None if executable else identity(),'engine':'LOCAL_BROWSER_OVERRIDE' if executable else 'PINNED_PLAYWRIGHT','spec_sha256':sha(ROOT/REL/'calibration-manifest.json'),'records':records})
    print('UXM_CALIBRATION_BROWSER_PASS',len(records),flush=True)


SWATCH_PHASES = frozenset(('SETUP', *(f'SWATCH_{theme.upper()}_{w}' for theme in THEMES for w in WIDTHS)))
PERFORMANCE_PHASES = frozenset(('SETUP','WRITE_PERFORMANCE', *(f'PERF_{i}_{op.replace("-","_").upper()}_{step}' for i in range(1,4) for op in OPS for step in ('ACTION','READY','FRAME'))))


WORKSPACE_OPS = tuple(module+'-'+op for module in ('chatgpt',) for op in ('open','configure','recreate','logs','versions','overview'))
WORKSPACE_PHASES = frozenset(('WORKSPACE_SETUP','WORKSPACE_WRITE', *(f'WORKSPACE_{i}_{op.replace("-","_").upper()}_{step}' for i in range(1,4) for op in WORKSPACE_OPS for step in ('ACTION','READY','FRAME'))))


M01_OPS = ('apps-open', 'apps-search', 'apps-empty', 'apps-clear', 'apps-recreate', 'settings-open', 'settings-back')
M01_PHASES = frozenset(('M01_SETUP','M01_WRITE', *(f'M01_{i}_{step}' for i in range(1,9) for step in ('HOME_ACTION','HOME_READY','MODULES_ACTION','MODULES_READY','APPS_SEARCH_IME')), *(f'M01_{i}_{op.replace("-","_").upper()}_{step}' for i in range(1,9) for op in M01_OPS for step in ('ACTION','READY','FRAME'))))
M01_TEST = 'com.mikeyphw.hooklab.qa.UxmM01PerformanceTest#'


M02_PHASES = frozenset(("M02_SETUP","M02_CATALOG_SETUP","M02_CATALOG_TO_CONFIGURE","M02_HOOK_DETAIL","M02_SCOPE_FIXTURE","M02_PREFERENCE_FIXTURE",*(f"M02_SCOPE_{i}_{op}" for i in range(1,8) for op in ("INITIAL","GRANT","REMOVE")),*(f"M02_{i}_{op}" for i in range(1,8) for op in ("CATALOG_SETUP","CATALOG_TO_CONFIGURE","HOOK_DETAIL"))))

def instrument(method, out, ident, app_hash, test_hash):
    import native_smoke as n
    phases={'pairedSwatches':SWATCH_PHASES,'realActivityPerformance':PERFORMANCE_PHASES,'workspacePerformance':WORKSPACE_PHASES,'m01CandidatePerformance':M01_PHASES,'m02CandidatePerformance':M02_PHASES}
    require(method in phases,'Unknown calibration instrumentation test')
    name=(M01_TEST if method=='m01CandidatePerformance' else TEST)+method;output='';rc=None;reason='CHECKPOINT_CLEAR_FAILED'
    try:
        n.clear_failure_checkpoint();reason='TRANSPORT_FAILED'
        result=subprocess.run(['adb','-s',n.SERIAL,'shell','am','instrument','-w','-r','-e','class',name,n.PKG+'.test/androidx.test.runner.AndroidJUnitRunner'],check=False,capture_output=True,text=True,timeout=600 if method in ('m01CandidatePerformance','m02CandidatePerformance') else 300)
        rc=result.returncode;output=result.stdout
        require(rc==0,'Calibration instrumentation transport failed');reason='TEST_FAILED'
        n.parse_instrumentation(output,name)
    except (ValueError,OSError,subprocess.SubprocessError) as failure:
        if isinstance(failure,subprocess.TimeoutExpired):reason='TIMEOUT';output=failure.stdout or ''
        elif isinstance(failure,OSError):reason='SPAWN_FAILED'
        if isinstance(output,bytes):output=output.decode('utf-8','replace')
        codes=[]
        for line in (output or '').splitlines():
            match=re.fullmatch(r'INSTRUMENTATION_(STATUS_CODE|CODE): (-?\d{1,3})',line.strip())
            if match and len(codes)<32:codes.append([match[1],int(match[2])])
        cause=None if reason=='CHECKPOINT_CLEAR_FAILED' else n.failure_checkpoint(ident['source_sha'],name,phases[method])
        report={**ident,'schema':'hooklab.uxm.calibration-failure.v1','status':'FAILED_NOT_APPROVAL','test':name,'app_apk_sha256':app_hash,'android_test_apk_sha256':test_hash,'reason':reason,'transport_exit':rc,'status_codes':codes,'cause_checkpoint':cause}
        write(out/'failure.json',report)
        print('UXM_CALIBRATION_INSTRUMENTATION_FAILURE '+canonical(report).decode(),file=sys.stderr,flush=True)
        raise ValueError('Calibration instrumentation '+reason+' '+method) from None


def native_capture(out):
    import native_smoke as n
    from uxm_transport import read_evidence
    spec();ident=identity();n.guard();env=n.environment();out.mkdir(parents=True,exist_ok=False)
    ah=n.digest(n.one('app/build/outputs/apk/debug/*.apk'));th=n.digest(n.one('app/build/outputs/apk/androidTest/debug/*.apk'))
    n.installed_digest(n.PKG,ah);n.installed_digest(n.PKG+'.test',th)
    names=[k+suffix for k in CAL for suffix in ('.json','.png')]+['performance.json'];base='files/uxm-calibration/'
    for name in names:n.adb('shell','run-as',n.PKG,'rm','-f',base+name)
    instrument('pairedSwatches',out,ident,ah,th)
    for name in names[:-1]:
        (out/name).write_bytes(read_evidence(base+name,limit=LIMIT));read(out/name)
    instrument('realActivityPerformance',out,ident,ah,th)
    name=names[-1];(out/name).write_bytes(read_evidence(base+name,limit=LIMIT));read(out/name)
    n.installed_digest(n.PKG,ah);n.installed_digest(n.PKG+'.test',th)
    records,performance=native_records(out,ident,env)
    write(out/'binding.json',{'identity':ident,'environment':env,'apk_sha256':ah,'test_apk_sha256':th,'records':records,'performance_sha256':sha(out/'performance.json'),'performance_summary':performance})
    print('UXM_CALIBRATION_NATIVE_ACQUIRED',len(records),len(performance),flush=True)


def native_records(folder,ident,environment):
    import native_smoke as n
    n.validate_environment(environment);records={}
    for key in CAL:
        t,w,h=dimensions(key);g=folder/(key+'.json');j=obj(g)
        require(set(j)=={'source','fixture','theme','width_dp','height_dp','density','hardware_accelerated','bounds_px','screen_px'} and j['source']==ident['source_sha'] and j['fixture']==FIXTURE and j['theme']==t and j['width_dp']==w and j['height_dp']==h and j['density']==2 and j['hardware_accelerated'] is True,'Native calibration identity drift')
        b=j['bounds_px'];screen=j['screen_px'];require(screen==[environment['width_px'],environment['height_px']] and len(b)==4 and all(type(x)is int for x in b) and b[2]-b[0]==w*2 and b[3]-b[1]==h*2 and 0<=b[0]<b[2]<=screen[0] and 0<=b[1]<b[3]<=screen[1],'Native calibration viewport drift')
        records[key]={'json':sha(g),'png':png(folder/(key+'.png'),screen),'bounds_px':b}
    j=obj(folder/'performance.json');require(set(j)=={'source','unit','real_activity','samples'} and j['source']==ident['source_sha'] and j['unit']=='nanoseconds' and j['real_activity'] is True and set(j['samples'])==set(OPS),'Native performance roster drift')
    performance={}
    for k in OPS:
        v=j['samples'][k];require(type(v)is list and len(v)==3 and all(type(x)is int and 0<x<=120_000_000_000 for x in v),'Invalid performance observation');performance[k]={'samples':v,'median':statistics.median(v)}
    return records,performance


def binding(root,browser,native,baseline,ident):
    _s,ex,_p=spec(root);roster(browser,['first','second','binding.json']);roster(native,['binding.json','performance.json',*(k+suffix for k in CAL for suffix in ('.json','.png'))]);records=browser_records(browser/'first',ex);require(records==browser_records(browser/'second',ex),'Browser repeat drift');spec_sha=sha(root/REL/'calibration-manifest.json')
    require(obj(browser/'binding.json')=={'identity':ident,'engine':'PINNED_PLAYWRIGHT','spec_sha256':spec_sha,'records':records},'Browser hosted binding drift')
    nr=obj(baseline/'receipt.json');require(all(nr[k]==v for k,v in ident.items()),'Legacy native source/run mismatch');b=obj(native/'binding.json');env=b['environment'];require(sha(baseline/'environment.json')==nr['environment_sha256'] and env==obj(baseline/'environment.json'),'Calibration renderer differs from native baseline');actual,perf=native_records(native,ident,env)
    require(b=={'identity':ident,'environment':env,'apk_sha256':nr['app_apk_sha256'],'test_apk_sha256':nr['android_test_apk_sha256'],'records':actual,'performance_sha256':sha(native/'performance.json'),'performance_summary':perf},'Native calibration binding drift')
    require(all(re.fullmatch('[0-9a-f]{64}',b[k]) for k in ('apk_sha256','test_apk_sha256')),'Invalid native APK pin')
    return {'schema':'hooklab.uxm.calibration-receipt.v1','identity':ident,'spec_sha256':spec_sha,'browser':records,'native':actual,'environment':env,'apk_sha256':b['apk_sha256'],'test_apk_sha256':b['test_apk_sha256'],'performance':perf,'performance_sha256':b['performance_sha256'],'approval':'PENDING_REVIEW','admission':False,'budgets':None}


def compute(root,browser,native,baseline,ident):
    from PIL import Image
    from visual import metrics
    result=binding(root,browser,native,baseline,ident);raster={}
    for k in CAL:
        _,w,h=dimensions(k)
        with Image.open(browser/'first'/(k+'.png')) as ref, Image.open(native/(k+'.png')) as raw:
            require(ref.format==raw.format=='PNG' and ref.size==(w,h),'Calibration PNG decoder drift');a=ref.convert('RGB');b=raw.convert('RGB').crop(tuple(result['native'][k]['bounds_px'])).resize((w,h),Image.Resampling.BOX)
            require(any(lo!=hi for lo,hi in a.getextrema()) and any(lo!=hi for lo,hi in b.getextrema()),'Blank calibration swatch')
            raster[k]={name:metrics(a.crop(tuple(box)),b.crop(tuple(box))) for name,box in regions(k).items()}
    result['raster']=raster;return result


def verify_host(root,browser,native,baseline,report,independent,ident):
    base=binding(root,browser,native,baseline,ident);result=obj(report);require(read(report)==read(independent),'Independent calibration receipt differs');require(set(result)==set(base)|{'raster'} and all(result[k]==v for k,v in base.items()),'Calibration report binding drift');require(set(result['raster'])==set(CAL),'Calibration report case roster drift')
    for k,row in result['raster'].items():
        require(set(row)==set(regions(k)),'Calibration region roster drift')
        for m in row.values():
            require(set(m)=={'changed_pixel_ratio','ssim','mean_abs_rgb','max_rgb_delta'} and all(type(m[k]) in (float,int) and math.isfinite(m[k]) and low<=m[k]<=high for k,low,high in [('changed_pixel_ratio',0,1),('ssim',-1,1),('mean_abs_rgb',0,255),('max_rgb_delta',0,255)]),'Invalid calibration metric')
    print('UXM_CALIBRATION_EVIDENCE_REHASH_PASS; REVIEW_PENDING',flush=True)
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='mode',required=True);sub.add_parser('contract');b=sub.add_parser('browser');b.add_argument('--out',type=Path,required=True);b.add_argument('--browser-path');n=sub.add_parser('native');n.add_argument('--out',type=Path,required=True)
    for mode in ('compare','verify','verify-host'):
        q=sub.add_parser(mode)
        for name in ('browser','native','baseline','report'):q.add_argument('--'+name,type=Path,required=True)
        if mode=='verify-host':
            q.add_argument('--independent',type=Path,required=True);q.add_argument('--root',type=Path,required=True)
            for name in ('source','tree','run-id','attempt'):q.add_argument('--'+name,required=True)
    a=p.parse_args()
    if a.mode=='contract':spec();print('UXM_CALIBRATION_CONTRACT_PASS');return
    if a.mode=='browser':browser_pair(a.out,a.browser_path);return
    if a.mode=='native':native_capture(a.out);return
    if a.mode=='verify-host':
        ident={'schema':'hooklab.native.smoke.v1','source_sha':a.source,'source_tree':a.tree,'run_id':a.run_id,'run_attempt':a.attempt,'repository':'Mikeyphw/MikeysHookLab','hosted_emulator_only':True,'physical_device_qualified':False,'release_qualified':False,'visual_approved':False}
        require(git(a.root,'rev-parse','HEAD')==a.source and git(a.root,'rev-parse','HEAD^{tree}')==a.tree,'Calibration checkout drift');verify_host(a.root,a.browser,a.native,a.baseline,a.report,a.independent,ident);return
    from rerun_artifacts import identity_for
    result=compute(ROOT,a.browser,a.native,a.baseline,identity_for(a.baseline,identity()));data=canonical(result)+b'\n'
    if a.mode=='compare':
        with a.report.open('xb') as f:f.write(data)
    else:require(read(a.report)==data,'Independent calibration recomputation differs')
    print('UXM_CALIBRATION_'+a.mode.upper()+'_PASS; REVIEW_PENDING',flush=True)


if __name__=='__main__':main()
