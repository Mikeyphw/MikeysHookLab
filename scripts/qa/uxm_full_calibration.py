"""Independent full-viewport renderer evidence. No thresholds or native goldens.

Geometry comes from a real window and display screenshot. Restore the exact prior
emulator size override even when an acquisition fails. No local Android build.
"""
from __future__ import annotations
import argparse,hashlib,os,re,subprocess,sys
from pathlib import Path
from qualification import canonical,require,strict_json
from uxm_admission import target_screen,viewport
from uxm_f07 import FOLDER,REVIEW,RASTER_ARGS

CASES={'dark-320':(320,720,'dark'),'dark-360':(360,800,'dark'),'dark-390':(390,844,'dark'),'light-390':(390,844,'light'),'dark-rail':(1024,844,'dark')}
TEST='com.mikeyphw.hooklab.qa.UxmPlatformCalibrationTest#'
BASE='files/uxm-calibration/'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return strict_json(p.read_bytes())
def write(p,x):p.write_bytes(canonical(x)+b'\n')
def regions(w,h):return {'full':[0,0,w,h],'header':[88 if w>=600 else 0,0,w,146],'controls':[88 if w>=600 else 0,146,w,214],'rows':[88 if w>=600 else 0,214,w,534],'status-action':[88 if w>=600 else 0,534,w,660],'navigation':[0,0,88,h] if w>=600 else [0,h-56,w,h]}
def browser(out,executable=None):
    from playwright.sync_api import sync_playwright
    from uxm_visual import image
    out.mkdir(parents=True,exist_ok=False)
    with sync_playwright() as p:
        b=p.chromium.launch(executable_path=executable,headless=True,args=list(RASTER_ARGS))
        for repeat in ('first','second'):
            dest=out/repeat;dest.mkdir()
            for key,(w,h,t) in CASES.items():
                ctx=b.new_context(viewport={'width':w,'height':h},device_scale_factor=1,locale='en-US',timezone_id='UTC');ctx.route('**/*',lambda r:r.abort());page=ctx.new_page();page.evaluate('(t)=>window.calibrationTheme=t',t);page.set_content((FOLDER/'composition.html').read_text());page.evaluate('document.fonts.ready');page.evaluate('window.render()');page.screenshot(path=dest/(key+'.png'));ctx.close();image(dest/(key+'.png'),[w,h]);write(dest/(key+'.json'),{'fixture':'neutral-full-composition-v1','theme':t,'viewport':[w,h]})
        b.close()
    records=browser_records(out);ident=None if executable else __import__('native_smoke').expected_identity();write(out/'binding.json',{'identity':ident,'engine':'LOCAL_BROWSER_OVERRIDE' if executable else 'PINNED_PLAYWRIGHT','source_sha256':sha(FOLDER/'composition.html'),'records':records,'approval':REVIEW})
    print('UXM_FULL_BROWSER_REPEAT_PASS',len(records),flush=True)
def browser_records(out):
    from uxm_visual import image
    records={}
    for key,(w,h,t) in CASES.items():
        for repeat in ('first','second'):
            d=out/repeat;require({x.name for x in d.iterdir()}=={k+s for k in CASES for s in ('.json','.png')},'Full browser roster drift');require(read(d/(key+'.json'))=={'fixture':'neutral-full-composition-v1','theme':t,'viewport':[w,h]},'Full browser fixture drift');image(d/(key+'.png'),[w,h])
        r={s:sha(out/'first'/(key+'.'+s)) for s in ('png','json')};require(r=={s:sha(out/'second'/(key+'.'+s)) for s in ('png','json')},'Full browser repeat drift');records[key]=r
    return records
PHASES={
    'fullViewportWitness':frozenset('FULL_VIEWPORT_'+x for x in ('GUARD','LAUNCH','FRAME','CAPTURE','WRITE')),
    'fullComposition':frozenset('FULL_COMPOSITION_'+x for x in ('GUARD','SPEC','LAUNCH','INITIAL_FRAME','ATTACH','LAYOUT','FRAME','CAPTURE','GEOMETRY','WRITE')),
}
def failure_stack_witness(output,method):
    """Allowlisted failure metadata even when the app checkpoint is absent.

    Never admit an assertion as successful evidence or retain arbitrary stack text.
    Bind the diagnostic to the exact runner test records, including the failed status.
    """
    name=TEST+method;klass,test=name.split('#');records=[];current={}
    for line in output.splitlines():
        match=re.fullmatch(r'INSTRUMENTATION_STATUS: (class|test)=(.*)',line.strip())
        if match:current[match[1]]=match[2]
        match=re.fullmatch(r'INSTRUMENTATION_STATUS_CODE: (-?\d+)',line.strip())
        if match:records.append((int(match[1]),current.get('class'),current.get('test')));current={}
    if records not in ([(1,klass,test),(-2,klass,test)],[(1,klass,test),(-1,klass,test)]):return None
    phases=set();classes=set()
    for line in output.splitlines():
        match=re.fullmatch(r'(?:INSTRUMENTATION_STATUS: stack=|Caused by: )?java\.lang\.AssertionError: CALIBRATION_PHASE_([A-Z0-9_]{1,64})',line.strip())
        if match and match[1] in PHASES[method]:phases.add(match[1])
        match=re.fullmatch(r'(?:INSTRUMENTATION_STATUS: stack=|Caused by: )?(java\.lang\.(?:NoSuchMethodError|NoSuchFieldError|NoClassDefFoundError|VerifyError|IncompatibleClassChangeError|ExceptionInInitializerError))(?::[^\r\n]*)?',line.strip())
        if match:classes.add(match[1])
    return {'phase':next(iter(phases)) if len(phases)==1 else None,'linkage_classes':sorted(classes)} if phases or classes else None

def instrument(method,out,ident,app_hash,test_hash,case,repeat=None,restoring=False):
    import native_smoke as n
    require(method in PHASES,'Unknown full calibration instrumentation method')
    require(case in CASES or (method=='fullViewportWitness' and (case in ('initial','restore') or re.fullmatch(r'journey:[a-z0-9][a-z0-9-]{0,80}',case) is not None)),'Unknown full calibration case')
    require(repeat in (None,'first','second'),'Unknown full calibration repeat')
    name=TEST+method;output='';rc=None;reason='CHECKPOINT_CLEAR_FAILED'
    try:
        n.clear_failure_checkpoint();reason='TRANSPORT_FAILED'
        run=subprocess.run(['adb','-s',n.SERIAL,'shell','am','instrument','-w','-r','-e','class',name,n.PKG+'.test/androidx.test.runner.AndroidJUnitRunner'],capture_output=True,text=True,timeout=240)
        rc=run.returncode;output=run.stdout;require(rc==0,'Full calibration transport failed '+method);reason='TEST_FAILED';n.parse_instrumentation(output,name)
    except (ValueError,OSError,subprocess.SubprocessError) as failure:
        if isinstance(failure,subprocess.TimeoutExpired):reason='TIMEOUT';output=failure.stdout or ''
        elif isinstance(failure,OSError) and reason!='CHECKPOINT_CLEAR_FAILED':reason='SPAWN_FAILED'
        if isinstance(output,bytes):output=output.decode('utf-8','replace')
        codes=[]
        for line in (output or '').splitlines():
            match=re.fullmatch(r'INSTRUMENTATION_(STATUS_CODE|CODE): (-?\d{1,3})',line.strip())
            if match and len(codes)<32:codes.append([match[1],int(match[2])])
        cause=None if reason=='CHECKPOINT_CLEAR_FAILED' else n.failure_checkpoint(ident['source_sha'],name,PHASES[method])
        report={**ident,'schema':'hooklab.uxm.full-calibration-failure.v1','status':'FAILED_NOT_APPROVAL','test':name,'case':case,'repeat':repeat,'app_apk_sha256':app_hash,'android_test_apk_sha256':test_hash,'reason':reason,'transport_exit':rc,'status_codes':codes,'cause_checkpoint':cause,'stack_witness':failure_stack_witness(output,method)}
        write(out/('restoration-instrumentation-failure.json' if restoring else 'failure.json'),report)
        print('UXM_FULL_CALIBRATION_INSTRUMENTATION_FAILURE '+canonical(report).decode(),file=sys.stderr,flush=True)
        raise ValueError('Full calibration instrumentation '+reason+' '+method+' '+case) from None
    print('UXM_FULL_CALIBRATION_INSTRUMENTATION_PASS',method,case,repeat or '-',flush=True)
def pull(name):
    import native_smoke as n
    raw=n.raw('exec-out','run-as',n.PKG,'cat',BASE+name);require(0<len(raw)<=16*1024*1024,'Full calibration evidence size');return raw
def probe(out,ident,app_hash,test_hash,case,restoring=False):
    import native_smoke as n
    n.adb('shell','run-as',n.PKG,'rm','-f',BASE+'viewport.json');instrument('fullViewportWitness',out,ident,app_hash,test_hash,case,restoring=restoring)
    j=strict_json(pull('viewport.json'));require(j['source']==ident['source_sha'] and j['hardware_accelerated'] is True and j['density']==2,'Invalid viewport probe');return j
def display_size():
    import native_smoke as n
    text=n.txt('shell','wm','size');m=re.fullmatch(r'Physical size: (\d+x\d+)(?:\nOverride size: (\d+x\d+))?',text);require(m is not None,'Unobservable display size override');return m.group(1),m.group(2)
def configure_viewport(expected,out,ident,app_hash,test_hash,case):
    import native_smoke as n
    current=probe(out,ident,app_hash,test_hash,case)
    for _ in range(3):
        target=target_screen(expected,2,current['insets_px']);n.adb('shell','wm','size',f'{target[0]}x{target[1]}');current=probe(out,ident,app_hash,test_hash,case)
        if current['screen_px']==target and target_screen(expected,2,current['insets_px'])==target:break
    viewport(current['screen_px'],current['density'],current['insets_px'],expected)
    return current

def native(out):
    import native_smoke as n
    n.guard();ident=n.expected_identity();out.mkdir(parents=True,exist_ok=False);app=n.digest(n.one('app/build/outputs/apk/debug/*.apk'));test=n.digest(n.one('app/build/outputs/apk/androidTest/debug/*.apk'));n.installed_digest(n.PKG,app);n.installed_digest(n.PKG+'.test',test);original=display_size();initial=probe(out,ident,app,test,'initial');write(out/'original.json',{'size':list(original),'viewport':initial})
    primary=None
    try:
        for key,(w,h,t) in CASES.items():
            current=configure_viewport([w,h],out,ident,app,test,key)
            spec=canonical({'width':w,'height':h,'theme':t,'screen_px':current['screen_px'],'insets_px':current['insets_px']});subprocess.run(['adb','-s',n.SERIAL,'shell','-T','run-as',n.PKG,'sh','-c',"'cat > files/uxm-calibration/full-spec.json'"],input=spec,check=True,timeout=30);require(pull('full-spec.json')==spec,'Full calibration spec changed')
            for repeat in ('first','second'):
                dest=out/repeat;dest.mkdir(exist_ok=True);n.adb('shell','run-as',n.PKG,'rm','-f',BASE+'full.json',BASE+'full.png');instrument('fullComposition',out,ident,app,test,key,repeat);(dest/(key+'.json')).write_bytes(pull('full.json'));(dest/(key+'.png')).write_bytes(pull('full.png'));print('UXM_FULL_NATIVE_CAPTURE',key,repeat,flush=True)
    except BaseException as failure:
        primary=failure
        raise
    finally:
        try:
            n.adb('shell','wm','size',original[1] or 'reset');require(display_size()==original,'Display override restoration failed');restored=probe(out,ident,app,test,'restore',restoring=True);require(restored==initial,'Measured display restoration failed');write(out/'restored.json',{'size':list(original),'viewport':restored})
        except (ValueError,OSError,subprocess.SubprocessError):
            report={**ident,'schema':'hooklab.uxm.full-calibration-restoration-failure.v1','status':'FAILED_NOT_APPROVAL','app_apk_sha256':app,'android_test_apk_sha256':test,'original_size':list(original),'primary_failure':primary is not None}
            write(out/'restoration-failure.json',report)
            print('UXM_FULL_CALIBRATION_RESTORATION_FAILURE '+canonical(report).decode(),file=sys.stderr,flush=True)
            if primary is None:raise
    n.installed_digest(n.PKG,app);n.installed_digest(n.PKG+'.test',test);write(out/'binding.json',{'identity':ident,'apk_sha256':app,'test_apk_sha256':test,'records':native_records(out,ident),'approval':REVIEW})
def native_records(out,ident):
    require({p.name for p in out.iterdir()}-{'binding.json'}=={'original.json','restored.json','first','second'},'Full native evidence roster/failure drift')
    from uxm_visual import image
    require(read(out/'original.json')==read(out/'restored.json'),'Display restoration witness differs');records={}
    for key,(w,h,t) in CASES.items():
        records[key]={}
        for repeat in ('first','second'):
            d=out/repeat;require({x.name for x in d.iterdir()}=={k+s for k in CASES for s in ('.json','.png')},'Full native roster drift');p=d/(key+'.json');j=read(p);require(j['source']==ident['source_sha'] and j['fixture']=='neutral-full-composition-v1' and j['theme']==t and j['viewport']==[w,h] and j['hardware_accelerated'] is True,'Full native identity drift');require(viewport(j['screen_px'],j['density'],j['insets_px'],[w,h])==j['bounds_px'],'Full calibration viewport mismatch');image(d/(key+'.png'),j['screen_px']);records[key][repeat]={'json':sha(p),'png':sha(d/(key+'.png')),'bounds_px':j['bounds_px']}
    return records
def compute(browser_path,native_path,baseline,ident):
    from PIL import Image
    from uxm_visual import image
    from visual import metrics
    bb=read(browser_path/'binding.json');br=browser_records(browser_path);require(bb=={'identity':ident,'engine':'PINNED_PLAYWRIGHT','source_sha256':sha(FOLDER/'composition.html'),'records':br,'approval':REVIEW},'Full browser source binding drift');nr=native_records(native_path,ident);nb=read(native_path/'binding.json');legacy=read(baseline/'receipt.json');require(all(legacy[k]==v for k,v in ident.items()) and nb=={'identity':ident,'apk_sha256':legacy['app_apk_sha256'],'test_apk_sha256':legacy['android_test_apk_sha256'],'records':nr,'approval':REVIEW},'Full native source binding drift');r={}
    for k,(w,h,t) in CASES.items():
        a=image(browser_path/'first'/(k+'.png'),[w,h]);r[k]={}
        for repeat in ('first','second'):
            b=image(native_path/repeat/(k+'.png')).crop(tuple(nr[k][repeat]['bounds_px'])).resize((w,h),Image.Resampling.BOX);r[k][repeat]={name:metrics(a.crop(tuple(box)),b.crop(tuple(box))) for name,box in regions(w,h).items()}
    return {'schema':'hooklab.uxm.full-composition.v1','identity':ident,'browser':br,'native':nr,'apk_sha256':nb['apk_sha256'],'test_apk_sha256':nb['test_apk_sha256'],'raster':r,'approval':REVIEW,'admission':False,'budgets':None}
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('mode',choices=('browser','native','compare','verify'));p.add_argument('--out',type=Path,required=True);p.add_argument('--browser-path');p.add_argument('--browser',type=Path);p.add_argument('--native',type=Path);p.add_argument('--baseline',type=Path);a=p.parse_args()
    if a.mode=='browser':browser(a.out,a.browser_path);return
    if a.mode=='native':native(a.out);return
    import native_smoke as n
    data=canonical(compute(a.browser,a.native,a.baseline,n.expected_identity()))+b'\n'
    if a.mode=='compare':
        with a.out.open('xb') as f:f.write(data)
    else:require(a.out.read_bytes()==data,'Full calibration independent recomputation drift')
    print('UXM_FULL_COMPOSITION_'+a.mode.upper()+'_PASS; REVIEW_PENDING',flush=True)
if __name__=='__main__':main()
