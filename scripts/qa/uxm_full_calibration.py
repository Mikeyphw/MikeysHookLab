"""Independent full-viewport renderer evidence. No thresholds or native goldens.

Geometry comes from a real window and display screenshot. Restore the exact prior
emulator size override even when an acquisition fails. No local Android build.
"""
from __future__ import annotations

import argparse
import hashlib
import re
import subprocess
import sys
import time
from pathlib import Path

from phone_scope import phone_viewport
from qualification import canonical, require, strict_json
from uxm_admission import target_screen, viewport
from uxm_f07 import FOLDER, RASTER_ARGS, REVIEW

CASES={'dark-320':(320,720,'dark'),'dark-360':(360,800,'dark'),'dark-390':(390,844,'dark'),'light-390':(390,844,'light'),'dark-rail':(1024,844,'dark')}
NATIVE_CASES={k:v for k,v in CASES.items() if phone_viewport(v[:2])}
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
    'fullViewportWitness':frozenset('FULL_VIEWPORT_'+x for x in ('GUARD','ORIENTATION','LAUNCH','ORIENTATION_READY','FRAME','CAPTURE','WRITE')),
    'fullComposition':frozenset('FULL_COMPOSITION_'+x for x in ('GUARD','SPEC','ORIENTATION','LAUNCH','ORIENTATION_READY','INITIAL_FRAME','ATTACH','LAYOUT','FRAME','CAPTURE','GEOMETRY','WRITE')),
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

def instrument(method,out,ident,app_hash,test_hash,case,repeat=None,restoring=False,rotation=None):
    import native_smoke as n
    require(method in PHASES,'Unknown full calibration instrumentation method')
    neutral=None
    if case.startswith('neutral:'):
        from uxm_route_calibration import cases
        neutral=cases().get(case[8:])
        if neutral is None and case.startswith('neutral:workspace-'):
            from uxm_workspace_calibration import cases as workspace_cases
            neutral=workspace_cases().get(case[8:])
    require(case in CASES or neutral is not None or (method=='fullViewportWitness' and (case in ('initial','restore') or re.fullmatch(r'journey:[a-z0-9][a-z0-9-]{0,80}',case) is not None)),'Unknown full calibration case')
    require(repeat in (None,'first','second'),'Unknown full calibration repeat')
    # Snapshot and restoration are passive; do not freeze a free display merely
    # to manufacture a matching restoration witness. All acquisition probes and
    # compositions pass the exact requested rotation into the active runner.
    if case in ('initial','restore'):
        require(rotation is None and method=='fullViewportWitness','Passive viewport witness must not mutate rotation')
    elif case in CASES:
        expected=expected_rotation(CASES[case][:2]);require(rotation is None or (type(rotation) is int and rotation==expected),'Calibration case rotation differs');rotation=expected
    elif neutral is not None:
        require(type(rotation) is int and rotation==expected_rotation(neutral['viewport']),'Neutral case rotation differs')
    else:
        require(type(rotation) is int and rotation in (0,1),'Missing admitted journey rotation')
    name=TEST+method;output='';rc=None;reason='CHECKPOINT_CLEAR_FAILED'
    try:
        n.clear_failure_checkpoint();reason='TRANSPORT_FAILED'
        argv=['adb','-s',n.SERIAL,'shell','am','instrument','-w','-r','-e','class',name]
        if rotation is not None:argv+=['-e','uxm_calibration_rotation',str(rotation)]
        run=subprocess.run(argv+[n.PKG+'.test/androidx.test.runner.AndroidJUnitRunner'],capture_output=True,text=True,timeout=240,check=False)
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
def probe(out,ident,app_hash,test_hash,case,restoring=False,rotation=None):
    import native_smoke as n
    n.adb('shell','run-as',n.PKG,'rm','-f',BASE+'viewport.json');instrument('fullViewportWitness',out,ident,app_hash,test_hash,case,restoring=restoring,rotation=rotation)
    j=strict_json(pull('viewport.json'));require(type(j) is dict and set(j)=={'source','hardware_accelerated','density','screen_px','insets_px','rotation'} and j['source']==ident['source_sha'] and j['hardware_accelerated'] is True and type(j['density']) in (int,float) and j['density']==2 and type(j['rotation']) is int and j['rotation'] in range(4),'Invalid viewport probe');require(type(j['screen_px']) is list and len(j['screen_px'])==2 and all(type(x) is int and 0<x<=8192 for x in j['screen_px']) and type(j['insets_px']) is list and len(j['insets_px'])==4 and all(type(x) is int and 0<=x<=8192 for x in j['insets_px']),'Invalid viewport probe geometry');return j
def display_size():
    import native_smoke as n
    text=n.txt('shell','wm','size');m=re.fullmatch(r'Physical size: (\d+x\d+)(?:\nOverride size: (\d+x\d+))?',text);require(m is not None,'Unobservable display size override');return m.group(1),m.group(2)
def rotation_state():
    import native_smoke as n
    mode=n.txt('shell','wm','user-rotation');sensor=n.txt('shell','settings','get','system','accelerometer_rotation');user=n.txt('shell','settings','get','system','user_rotation')
    require(re.fullmatch(r'free|lock [0-3]',mode) is not None and sensor in ('0','1','null') and user in ('0','1','2','3','null'),'Unobservable display rotation state')
    return {'mode':mode,'accelerometer':sensor,'user':user}

def valid_rotation_state(state):
    if type(state) is not dict or set(state)!={'mode','accelerometer','user'} or state['accelerometer'] not in ('0','1','null') or state['user'] not in ('0','1','2','3','null'):return False
    if state['mode']=='free':return state['accelerometer'] in ('1','null')
    return type(state['mode']) is str and re.fullmatch(r'lock [0-3]',state['mode']) is not None and state['accelerometer'] in ('0','null') and state['user'] in ('null',state['mode'][-1])

def locked_state(rotation):
    require(type(rotation) is int and rotation in range(4),'Invalid requested rotation')
    return {'mode':f'lock {rotation}','accelerometer':'0','user':str(rotation)}

def set_rotation(state):
    import native_smoke as n

    # Same WindowManager + settings lock and two stable readbacks as the passing
    # adaptive matrix. Restore free/locked state, not only a guessed portrait lock.
    from adaptive_matrix import (
        ROTATION_OBSERVATIONS,
        ROTATION_POLL_SECONDS,
        ROTATION_REASSERT_AT,
    )
    require(valid_rotation_state(state),'Invalid saved rotation state')
    def request():
        keys={'accelerometer':'accelerometer_rotation','user':'user_rotation'}
        for key,setting in keys.items():
            if state[key]!='null':n.adb('shell','settings','put','system',setting,state[key])
        n.adb('shell','wm','user-rotation',*state['mode'].split())
        # WM may persist the selected settings. Restore genuine absence with
        # delete, never by writing the literal string 'null'. A free policy
        # may keep a different stored user preference than the active rotation.
        for key,setting in keys.items():
            if state[key]=='null':n.adb('shell','settings','delete','system',setting)
            elif key=='user' and state['mode']=='free':n.adb('shell','settings','put','system',setting,state[key])
    request();stable=0
    for poll in range(ROTATION_OBSERVATIONS):
        if poll==ROTATION_REASSERT_AT:request();stable=0
        stable=stable+1 if rotation_state()==state else 0
        if stable==2:return
        if poll+1<ROTATION_OBSERVATIONS:time.sleep(ROTATION_POLL_SECONDS)
    raise ValueError('Display rotation state not stably confirmed')

def expected_rotation(expected):
    return 1 if expected[0]>expected[1] else 0

def natural_size(screen,rotation):
    require(type(rotation) is int and rotation in range(4) and type(screen) is list and len(screen)==2 and all(type(x) is int and 0<x<=8192 for x in screen),'Invalid rotated display size')
    # wm size is in the natural display coordinate system; screenshots are in
    # the current logical orientation. Never rotate or stretch a raster to fit.
    dimensions=screen[::-1] if rotation%2 else screen
    return f'{dimensions[0]}x{dimensions[1]}'

# WindowManager's override and rotation settings can settle before SystemUI
# finishes switching its insets provider after a large-screen taskbar transition.
# Never substitute a newly observed inset for the preimage on restoration.
DISPLAY_WITNESS_ATTEMPTS=4
DISPLAY_WITNESS_INTERVAL=1.0

def settled_display_witness(size,rotation,out,ident,app_hash,test_hash,case,observations,expected=None):
    previous=None;stable=0
    for attempt in range(DISPLAY_WITNESS_ATTEMPTS):
        before_size=display_size();before_rotation=rotation_state()
        require(before_size==size and before_rotation==rotation,'Display state changed before passive witness')
        current=probe(out,ident,app_hash,test_hash,case,restoring=case=='restore')
        after_size=display_size();after_rotation=rotation_state()
        observations.append({'size':list(after_size),'rotation_state':after_rotation,'viewport':current})
        require(after_size==size and after_rotation==rotation,'Display state changed during passive witness')
        geometry_ok=natural_size(current['screen_px'],current['rotation'])==(size[1] or size[0])
        policy_ok=rotation['mode']=='free' or current['rotation']==int(rotation['mode'][-1])
        match=geometry_ok and policy_ok and (expected is None or current==expected)
        stable=stable+1 if match and current==previous else int(match)
        if stable==2:return current
        previous=current
        if attempt+1<DISPLAY_WITNESS_ATTEMPTS:time.sleep(DISPLAY_WITNESS_INTERVAL)
    return None

def display_snapshot(out,ident,app_hash,test_hash):
    size=display_size();rotation=rotation_state();observations=[]
    require(valid_rotation_state(rotation),'Invalid initial display rotation policy')
    initial=settled_display_witness(size,rotation,out,ident,app_hash,test_hash,'initial',observations)
    require(initial is not None,'Initial display state did not settle; no calibration mutations')
    return {'size':list(size),'rotation_state':rotation,'viewport':initial}

def restore_display(original,out,ident,app_hash,test_hash):
    import native_smoke as n
    size=tuple(original['size']);rotation=original['rotation_state'];initial=original['viewport'];failures=[];observations=[];observed_size=None;observed_rotation=None;restored=None;phase='RESTORE_MUTATIONS';reset_attempted=False
    def mutate(name,action):
        try:action()
        except (ValueError,OSError,subprocess.SubprocessError) as failure:failures.append((name,failure))
    def restore_mutations():
        # Restore natural size BEFORE rotating away from the large display:
        # otherwise SystemUI can enter portrait while it is still tablet-sized.
        # Even when the reset or size command fails, attempt orientation/policy
        # and exact original override independently. No failure is swallowed.
        mutate('SIZE',lambda:n.adb('shell','wm','size',size[1] or 'reset'))
        mutate('ORIENTATION',lambda:set_rotation(locked_state(initial['rotation'])))
        mutate('POLICY',lambda:set_rotation(rotation))
        if failures:raise failures[0][1]
    try:
        restore_mutations()
        phase='RESTORE_READBACK';observed_size=display_size();observed_rotation=rotation_state()
        require(observed_size==size and observed_rotation==rotation,'Display override/rotation restoration failed')
        phase='RESTORE_WITNESS';restored=settled_display_witness(size,rotation,out,ident,app_hash,test_hash,'restore',observations,initial)
        # A persistent inset-only/geometry mismatch after stable policy is not
        # proof of restoration. On this disposable hosted emulator, rebuild the
        # display override once through its real physical size, then reapply
        # the exact saved override and policy. No new navigation-mode setting,
        # raster manipulation, app-data reset or repeat of a failed test.
        if restored is None and size[1] is not None:
            reset_attempted=True;phase='RESTORE_RESET';print('UXM_DISPLAY_RESTORE_RECONFIGURE '+canonical({'observations':observations}).decode(),flush=True)
            # Confirm the intermediate physical display actually settled.
            # Preserve the exact original override and policy even when the
            # reset or its passive witness fails; propagate the first fault.
            physical=(size[0],None);locked=locked_state(initial['rotation'])
            mutate('RESET_SIZE',lambda:n.adb('shell','wm','size','reset'))
            mutate('RESET_ORIENTATION',lambda:set_rotation(locked))
            if not failures:
                def physical_witness():
                    require(settled_display_witness(physical,locked,out,ident,app_hash,test_hash,'restore',observations) is not None,'Physical reset display did not settle')
                mutate('RESET_WITNESS',physical_witness)
            restore_mutations()
            phase='RESTORE_RESET_WITNESS';restored=settled_display_witness(size,rotation,out,ident,app_hash,test_hash,'restore',observations,initial)
        observed_size=display_size();observed_rotation=rotation_state()
        require(restored==initial and observed_size==size and observed_rotation==rotation,'Measured display restoration failed')
        print('UXM_DISPLAY_RESTORED_EXACT',len(observations),'reset='+str(reset_attempted).lower(),flush=True)
        return {'size':list(size),'rotation_state':rotation,'viewport':restored}
    except (ValueError,OSError,subprocess.SubprocessError):
        # Fixed phase IDs and validated state/geometry only; retain the original
        # primary error and do not let diagnostic transport mask it.
        if observations:
            observed_size=tuple(observations[-1]['size']);observed_rotation=observations[-1]['rotation_state'];restored=observations[-1]['viewport']
        report={**ident,'schema':'hooklab.uxm.display-restoration-state.v1','status':'FAILED_NOT_APPROVAL','app_apk_sha256':app_hash,'android_test_apk_sha256':test_hash,'phase':phase,'failed_mutations':[name for name,_ in failures],'observed_size':list(observed_size) if observed_size else None,'observed_rotation':observed_rotation,'observed_viewport':restored,'observations':observations,'reset_attempted':reset_attempted}
        write(out/'restoration-state.json',report)
        print('UXM_DISPLAY_RESTORATION_STATE '+canonical(report).decode(),file=sys.stderr,flush=True)
        raise

VIEWPORT_CORRECTION_ATTEMPTS=6

def configure_viewport(expected,out,ident,app_hash,test_hash,case):
    import native_smoke as n
    rotation=expected_rotation(expected);state=locked_state(rotation);observations=[];initial=None;initial_rotation=None;seed=None
    try:
        # The passing adaptive matrix sizes the natural display before requesting
        # landscape. A tall previous phone override is not a usable rail probe.
        # The seed is NOT accepted geometry: actual insets determine the final size.
        if rotation==1:
            seed=natural_size([expected[0]*2,expected[1]*2],rotation)
            n.adb('shell','wm','size',seed)
        set_rotation(state);current=probe(out,ident,app_hash,test_hash,case,rotation=rotation);initial=current;initial_rotation=rotation_state()
        require(current['rotation']==rotation,'Requested calibration orientation not measured')
        # UiAutomation teardown may restore the previous platform policy. The
        # Activity witness must be correct first; reassert only the same lock,
        # then independently confirm settings and still require exact geometry.
        if initial_rotation!=state:set_rotation(state)
        require(rotation_state()==state,'Requested calibration rotation policy not retained')
        # Large-screen system-bar insets can change with each measured override.
        # Allow a bounded fourth/fifth/sixth correction, not a retry of a failed
        # instrumentation test. Stop early on three identical non-solutions.
        for _ in range(VIEWPORT_CORRECTION_ATTEMPTS):
            target=target_screen(expected,2,current['insets_px']);natural=natural_size(target,rotation)
            n.adb('shell','wm','size',natural);set_rotation(state);current=probe(out,ident,app_hash,test_hash,case,rotation=rotation)
            observed_size=display_size();observed_rotation=rotation_state()
            observation={'target_screen_px':target,'target_natural_size':natural,'observed_size':list(observed_size),'observed_rotation':observed_rotation,'viewport':current};observations.append(observation)
            require(current['rotation']==rotation,'Requested calibration orientation not measured')
            if observed_rotation!=state:set_rotation(state)
            observation['confirmed_rotation']=rotation_state()
            require(observation['confirmed_rotation']==state,'Requested calibration rotation policy not retained')
            if observed_size[1]==natural and current['screen_px']==target and target_screen(expected,2,current['insets_px'])==target:
                viewport(current['screen_px'],current['density'],current['insets_px'],expected)
                return current
            if len(observations)>=3 and observations[-3:]==[observation]*3:break
        raise ValueError('Measured native content viewport mismatch; no resize-to-fit')
    except (ValueError,OSError,subprocess.SubprocessError):
        report={**ident,'schema':'hooklab.uxm.full-calibration-viewport-failure.v1','status':'FAILED_NOT_APPROVAL','app_apk_sha256':app_hash,'android_test_apk_sha256':test_hash,'case':case,'expected_viewport':expected,'requested_rotation':rotation,'seed_natural_size':seed,'initial_viewport':initial,'initial_rotation':initial_rotation,'observations':observations}
        write(out/'viewport-failure.json',report)
        print('UXM_FULL_CALIBRATION_VIEWPORT_FAILURE '+canonical(report).decode(),file=sys.stderr,flush=True)
        raise

def native(out):
    import native_smoke as n
    n.guard();ident=n.expected_identity();out.mkdir(parents=True,exist_ok=False);app=n.digest(n.one('app/build/outputs/apk/debug/*.apk'));test=n.digest(n.one('app/build/outputs/apk/androidTest/debug/*.apk'));n.installed_digest(n.PKG,app);n.installed_digest(n.PKG+'.test',test);original=display_snapshot(out,ident,app,test);write(out/'original.json',original)
    primary=None
    try:
        for key,(w,h,t) in NATIVE_CASES.items():
            current=configure_viewport([w,h],out,ident,app,test,key)
            spec=canonical({'width':w,'height':h,'theme':t,'screen_px':current['screen_px'],'insets_px':current['insets_px'],'rotation':current['rotation']});subprocess.run(['adb','-s',n.SERIAL,'shell','-T','run-as',n.PKG,'sh','-c',"'cat > files/uxm-calibration/full-spec.json'"],input=spec,check=True,timeout=30);require(pull('full-spec.json')==spec,'Full calibration spec changed')
            for repeat in ('first','second'):
                set_rotation(locked_state(current['rotation']));dest=out/repeat;dest.mkdir(exist_ok=True);n.adb('shell','run-as',n.PKG,'rm','-f',BASE+'full.json',BASE+'full.png');instrument('fullComposition',out,ident,app,test,key,repeat);(dest/(key+'.json')).write_bytes(pull('full.json'));(dest/(key+'.png')).write_bytes(pull('full.png'));print('UXM_FULL_NATIVE_CAPTURE',key,repeat,flush=True)
    except BaseException as failure:
        primary=failure
        raise
    finally:
        try:
            write(out/'restored.json',restore_display(original,out,ident,app,test))
        except (ValueError,OSError,subprocess.SubprocessError):
            report={**ident,'schema':'hooklab.uxm.full-calibration-restoration-failure.v1','status':'FAILED_NOT_APPROVAL','app_apk_sha256':app,'android_test_apk_sha256':test,'original_size':original['size'],'original_rotation':original['rotation_state'],'primary_failure':primary is not None}
            write(out/'restoration-failure.json',report)
            print('UXM_FULL_CALIBRATION_RESTORATION_FAILURE '+canonical(report).decode(),file=sys.stderr,flush=True)
            if primary is None:raise
    n.installed_digest(n.PKG,app);n.installed_digest(n.PKG+'.test',test);write(out/'binding.json',{'identity':ident,'apk_sha256':app,'test_apk_sha256':test,'records':native_records(out,ident),'approval':REVIEW})
def native_records(out,ident):
    require({p.name for p in out.iterdir()}-{'binding.json'}=={'original.json','restored.json','first','second'},'Full native evidence roster/failure drift')
    from uxm_visual import image
    original=read(out/'original.json');require(original==read(out/'restored.json') and set(original)=={'size','rotation_state','viewport'} and valid_rotation_state(original['rotation_state']),'Display restoration witness differs');witness=original['viewport'];require(witness['source']==ident['source_sha'] and natural_size(witness['screen_px'],witness['rotation'])==(original['size'][1] or original['size'][0]),'Restoration source/rotation geometry differs');records={}
    for key,(w,h,t) in NATIVE_CASES.items():
        records[key]={}
        for repeat in ('first','second'):
            d=out/repeat;require({x.name for x in d.iterdir()}=={k+s for k in NATIVE_CASES for s in ('.json','.png')},'Full native roster drift');p=d/(key+'.json');j=read(p);require(j['source']==ident['source_sha'] and j['fixture']=='neutral-full-composition-v1' and j['theme']==t and j['viewport']==[w,h] and j['hardware_accelerated'] is True and type(j.get('rotation')) is int and j['rotation']==expected_rotation([w,h]),'Full native identity/rotation drift');require(viewport(j['screen_px'],j['density'],j['insets_px'],[w,h])==j['bounds_px'],'Full calibration viewport mismatch');image(d/(key+'.png'),j['screen_px']);records[key][repeat]={'json':sha(p),'png':sha(d/(key+'.png')),'bounds_px':j['bounds_px']}
    return records
def compute(browser_path,native_path,baseline,ident):
    from PIL import Image
    from uxm_visual import image
    from visual import metrics
    bb=read(browser_path/'binding.json');br=browser_records(browser_path);require(bb=={'identity':ident,'engine':'PINNED_PLAYWRIGHT','source_sha256':sha(FOLDER/'composition.html'),'records':br,'approval':REVIEW},'Full browser source binding drift');nr=native_records(native_path,ident);nb=read(native_path/'binding.json');legacy=read(baseline/'receipt.json');require(all(legacy[k]==v for k,v in ident.items()) and nb=={'identity':ident,'apk_sha256':legacy['app_apk_sha256'],'test_apk_sha256':legacy['android_test_apk_sha256'],'records':nr,'approval':REVIEW},'Full native source binding drift');r={}
    for k,(w,h,t) in NATIVE_CASES.items():
        a=image(browser_path/'first'/(k+'.png'),[w,h]);r[k]={}
        for repeat in ('first','second'):
            b=image(native_path/repeat/(k+'.png')).crop(tuple(nr[k][repeat]['bounds_px'])).resize((w,h),Image.Resampling.BOX);r[k][repeat]={name:metrics(a.crop(tuple(box)),b.crop(tuple(box))) for name,box in regions(w,h).items()}
    return {'schema':'hooklab.uxm.full-composition.v1','identity':ident,'browser':br,'native':nr,'apk_sha256':nb['apk_sha256'],'test_apk_sha256':nb['test_apk_sha256'],'raster':r,'approval':REVIEW,'admission':False,'budgets':None}
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('mode',choices=('browser','native','compare','verify'));p.add_argument('--out',type=Path,required=True);p.add_argument('--browser-path');p.add_argument('--browser',type=Path);p.add_argument('--native',type=Path);p.add_argument('--baseline',type=Path);a=p.parse_args()
    if a.mode=='browser':browser(a.out,a.browser_path);return
    if a.mode=='native':native(a.out);return
    import native_smoke as n
    from rerun_artifacts import identity_for
    data=canonical(compute(a.browser,a.native,a.baseline,identity_for(a.baseline,n.expected_identity())))+b'\n'
    if a.mode=='compare':
        with a.out.open('xb') as f:f.write(data)
    else:require(a.out.read_bytes()==data,'Full calibration independent recomputation drift')
    print('UXM_FULL_COMPOSITION_'+a.mode.upper()+'_PASS; REVIEW_PENDING',flush=True)
if __name__=='__main__':main()
