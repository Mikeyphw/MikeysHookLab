"""Source-bound baseline on a disposable hosted Android API36 emulator only."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

PKG='com.mikeyphw.hooklab'; SERIAL='emulator-5554'
from visual_routes import DISCONNECTED, THEME
from visual_routes import NAV as ROUTES

TEST='com.mikeyphw.hooklab.qa.NativeBaselineTest#realActivityOfflineNavigation'
FIXTURE='com.mikeyphw.hooklab.qa.DiagnosticFixtureTest#importedFixtureProjectionAndFilter'
FRAMEWORK_TEST='com.mikeyphw.hooklab.ui.FrameworkFixtureTest#connectedCommandsStaleCallbackAndClock'
TERMUX_TEST='com.mikeyphw.hooklab.termux.TermuxBridgeFixtureTest#syntheticAuthorizationAndReceipt'
PROBE_TEST='com.mikeyphw.hooklab.qa.ProbeArtFixtureTest#verifiedDexAndBothProbeWindows'
PROBE_TARGET='com.mikeyphw.hooklab.probetarget'
# Exact owned test APK roster, shared by installation and installed-byte verification.
OWNED_PACKAGES=(PKG, PKG+'.test', PROBE_TARGET)
TESTS=[TEST,TEST,FIXTURE,FRAMEWORK_TEST,TERMUX_TEST,PROBE_TEST]
FRAMEWORK_EVIDENCE={'schema':'hooklab.framework.fixture.v1','synthetic':True,'runtime_qualified':False,'real_activity':True,'assertions':['connected_actual_activity','confirmed_write_readback','denied_write_no_optimism','scope_denial','scope_pending_across_recreation','stale_callback_rejected','scope_approval_readback','same_package_independent_hooks','injected_clock_capture_marker','capture_restart_same_route','health_exact_same_package_routes','health_navigation_no_writes','filtered_multi_app_route','catalog_recreate_and_return','catalog_navigation_no_writes','installed_package_icon_identity','missing_and_unknown_icon_states','no_real_framework']}
FIXTURE_EVIDENCE={'schema':'hooklab.diagnostics.fixture.v1','synthetic':True,'runtime_qualified':False,'real_activity':True,'framework_disconnected':True,'assertions':['three_normalized_events','actual_timeline_projection','filter_one_of_three','raw_marker_not_rendered','store_unchanged','no_framework_service','filter_cancel_preserves_applied','stable_inspector_identity_recreate','isolated_workspaces','clear_filter','single_import_sheet_cancel','unsafe_uri_refused','redaction_preview_cancel_clipboard_unchanged']}

def require(ok,msg):
    if not ok:raise ValueError(msg)
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def adb(*args):return subprocess.check_output(['adb','-s',SERIAL,*args],timeout=30).strip().replace(b'\r',b'')
def txt(*args):return adb(*args).decode('utf-8')
def raw(*args):return subprocess.check_output(['adb','-s',SERIAL,*args],timeout=30)
def git(*args):return subprocess.check_output(['git',*args],text=True,timeout=25).strip()
# Only these explicit pre-dispatch failures are retryable. A timeout or an
# ambiguous acknowledgement may have performed the operation; never replay it.
_PRE_DISPATCH = {
    'adb: device offline': 'DEVICE_OFFLINE',
    'error: device offline': 'DEVICE_OFFLINE',
    'adb: no devices/emulators found': 'DEVICE_ABSENT',
    'error: no devices/emulators found': 'DEVICE_ABSENT',
    "cmd: Can't find service: package": 'PACKAGE_SERVICE_UNAVAILABLE',
    'Error: Could not access the Package Manager.  Is the system running?': 'PACKAGE_SERVICE_UNAVAILABLE',
}

def adb_failure(result):
    lines = [line.strip() for line in (result.stdout+'\n'+result.stderr).splitlines() if line.strip()]
    # Never log raw adb output (paths, device text, or arbitrary app messages).
    # A retry requires an exact pre-dispatch message and no success/unknown line.
    meaningful = [line for line in lines if line not in ('Performing Streamed Install','Performing Push Install')]
    if result.returncode != 0 and meaningful and all(line in _PRE_DISPATCH for line in meaningful):
        return _PRE_DISPATCH[meaningful[0]], True
    for line in meaningful:
        match = re.search(r'\b(INSTALL_FAILED_[A-Z0-9_]{1,64}|INSTALL_PARSE_FAILED_[A-Z0-9_]{1,64})\b', line)
        if match:
            return match.group(1), False
    return 'UNCLASSIFIED_ADB_FAILURE', False


_guard_witness=None

def await_hosted_emulator(api=None, *, timeout=45, clock=time.monotonic, sleep=time.sleep):
    require(os.getenv('GITHUB_ACTIONS')=='true' and os.getenv('RUNNER_OS')=='Linux','HOSTED_ONLY')
    require(api in (None,29,36),'EXPECTED_API_EMULATOR_REQUIRED')
    deadline=clock()+timeout
    stable=0;last='DEVICE_NOT_READY';observed_api=None;boot=None
    def query(*args):
        remaining=deadline-clock()
        require(remaining>0,'EMULATOR_READINESS_DEADLINE '+last)
        return subprocess.run(['adb',*args],check=False,capture_output=True,text=True,timeout=min(remaining,10))
    while clock()<deadline:
        try:
            devices=query('devices')
            require(devices.returncode==0 and not devices.stderr.strip(),'ADB inventory unavailable')
            rows=[x.split() for x in devices.stdout.splitlines()[1:] if x.strip()]
            require(not rows or (len(rows)==1 and rows[0][0]==SERIAL and len(rows[0])==2),'unexpected ADB device inventory')
            if rows==[[SERIAL,'device']]:
                values=[]
                for command in (('getprop','ro.kernel.qemu'),('getprop','ro.build.version.sdk'),('getprop','sys.boot_completed'),('cat','/proc/sys/kernel/random/boot_id'),('pm','path','android'),('settings','get','system','accelerometer_rotation')):
                    result=query('-s',SERIAL,'shell',*command)
                    if result.returncode or result.stderr.strip():
                        last,_=adb_failure(result);break
                    values.append(result.stdout.strip())
                if len(values)>=2:
                    require(values[0]=='1' and values[1] in ('29','36') and (api is None or values[1]==str(api)),'EXPECTED_API_EMULATOR_REQUIRED')
                if len(values)==6 and values[2]=='1' and re.fullmatch(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}',values[3]) and values[4].startswith('package:/system/') and values[5] in ('0','1','null'):
                    if boot is not None:require(boot==values[3] and observed_api==values[1],'emulator boot identity changed')
                    boot=values[3];observed_api=values[1];stable+=1
                    if stable==2:return int(observed_api),boot
                else:stable=0
            else:
                require(not rows or rows==[[SERIAL,'offline']],'unexpected ADB device state')
                stable=0;last='DEVICE_NOT_READY'
        except subprocess.TimeoutExpired:
            stable=0;last='ADB_READINESS_QUERY_TIMEOUT'
        remaining=deadline-clock()
        if remaining>0:sleep(min(.5,remaining))
    raise ValueError('EMULATOR_READINESS_DEADLINE '+last)


def guard(api=36):
    global _guard_witness
    witness=await_hosted_emulator(api)
    require(_guard_witness is None or _guard_witness==witness,'emulator changed during acquisition')
    _guard_witness=witness
    # Adapted from Cinderbox R48 offline gate: ConnectivityService and setting
    # readback, Wi-Fi independent, and explicit absence of default network.
    adb('shell','cmd','connectivity','airplane-mode','enable');adb('shell','svc','wifi','disable')
    require(txt('shell','cmd','connectivity','airplane-mode')=='enabled','airplane mode not enabled')
    require(txt('shell','settings','get','global','airplane_mode_on')=='1' and txt('shell','settings','get','global','wifi_on')=='0','radio setting mismatch')
    for _ in range(12):
        m=re.search(r'(?m)^\s*Active default network:\s*(\S+)\s*$',txt('shell','dumpsys','connectivity'))
        require(m is not None,'default network unobservable')
        if m.group(1).lower() in ('none','null'):return
        time.sleep(1)
    raise ValueError('active default network')

def require_clean_owned_packages(api):
    """Read-only, bounded preparation on the already guarded disposable guest.

    A filtered Package Manager listing has an explicit success/empty result on
    API29 and API36, unlike `pm path`'s absence/error ambiguity. Include retained
    package records so a stale installation or app data never qualifies as fresh.
    No uninstall, replacement, data clearing, boot reset or test replay here.
    """
    require(os.getenv('GITHUB_ACTIONS')=='true' and os.getenv('RUNNER_OS')=='Linux','HOSTED_ONLY')
    witness=_guard_witness
    require(api in (29,36) and witness is not None and witness[0]==api,'PACKAGE_PREPARATION_GUARD_REQUIRED')
    require(await_hosted_emulator(api)==witness,'PACKAGE_PREPARATION_EMULATOR_CHANGED')
    stable=0
    for attempt in range(4):
        # The installation and digest verification target the owner (user 0).
        current=subprocess.run(['adb','-s',SERIAL,'shell','-T','am','get-current-user'],check=False,capture_output=True,text=True,timeout=20)
        require(current.returncode==0 and not current.stderr.strip() and current.stdout.strip()=='0','PACKAGE_PREPARATION_USER_UNVERIFIED')
        result=subprocess.run(['adb','-s',SERIAL,'shell','-T','pm','list','packages','-u','--user','0',PKG],check=False,capture_output=True,text=True,timeout=20)
        if result.returncode!=0:
            code,retry=adb_failure(result)
            require(retry,'PACKAGE_PREPARATION_QUERY_FAILED '+code)
            stable=0
            if attempt==3:break
            guard(api)
            require(_guard_witness==witness,'PACKAGE_PREPARATION_EMULATOR_CHANGED')
            continue
        require(not result.stderr.strip(),'PACKAGE_PREPARATION_QUERY_FAILED')
        rows=[line.strip() for line in result.stdout.splitlines() if line.strip()]
        require(len(rows)<=128 and all(re.fullmatch(r'package:[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)+',row) and PKG in row[8:] for row in rows),'PACKAGE_PREPARATION_QUERY_MALFORMED')
        # The only accepted result is a clean owned namespace. Even a real
        # preexisting test APK is an isolation failure, never silently removed.
        require(not rows,'PACKAGE_PREPARATION_PREEXISTING_PACKAGE')
        require(await_hosted_emulator(api)==witness,'PACKAGE_PREPARATION_EMULATOR_CHANGED')
        stable+=1
        if stable==2:return
        time.sleep(.5)
    raise ValueError('PACKAGE_PREPARATION_NOT_STABLY_ABSENT')

def install_apk(apk):
    # Preserve strict acknowledgement and installed-byte verification by callers.
    # A bounded retry is allowed only when ADB explicitly refused before dispatch.
    for attempt in range(2):
        result=subprocess.run(['adb','-s',SERIAL,'install','--no-incremental','-t',str(apk)],check=False,capture_output=True,text=True,timeout=180)
        if result.returncode:
            code,retry=adb_failure(result)
            print('APK_INSTALL_FAILURE rc='+str(result.returncode)+' class='+code+' attempt='+str(attempt+1),flush=True)
            if retry and attempt==0:
                require(_guard_witness is not None,'install retry requires verified emulator witness')
                require(await_hosted_emulator(_guard_witness[0])==_guard_witness,'install retry emulator identity changed');continue
            raise ValueError('APK installation command failed rc='+str(result.returncode)+' class='+code)
        output=result.stdout.strip().splitlines()
        require(not result.stderr.strip() and output in (['Success'],['Performing Streamed Install','Success'],['Performing Push Install','Success']),'APK installation did not report unambiguous success')
        return

def installed_path(package):
    require(package in OWNED_PACKAGES,'unexpected package identity')
    result=subprocess.run(['adb','-s',SERIAL,'shell','-T','pm','path','--user','0',package],check=False,capture_output=True,text=True,timeout=30)
    require(result.returncode==0 and not result.stderr.strip(),'installed package path query failed '+package)
    path=result.stdout.strip()
    require(re.fullmatch(r'package:/data/app/(?:~~[A-Za-z0-9_+=-]+/)?'+re.escape(package)+r'-[A-Za-z0-9_+=-]+/base\.apk',path) is not None,'unexpected installed APK path or splits '+package)
    return path.removeprefix('package:')

def installed_digest(package, expected):
    # Hash bytes on the emulator; do not hash exec-out diagnostics as APK bytes.
    # Modern adb shell protocol preserves the remote exit status and separates stderr.
    require(re.fullmatch('[a-f0-9]{64}',expected) is not None,'invalid expected APK digest')
    path=installed_path(package)
    def checksum(prefix):
        return subprocess.run(['adb','-s',SERIAL,'shell','-T',*prefix,'sha256sum',path],check=False,capture_output=True,text=True,timeout=90)
    result=checksum([]);method='shell'
    if result.returncode!=0 and re.search(r'permission denied|operation not permitted',result.stderr+'\n'+result.stdout,re.IGNORECASE):
        # Debug/test APK owner may read its own installed APK when shell cannot.
        # No root, no chmod, and never retry a successfully computed mismatch.
        result=checksum(['run-as',package]);method='run-as'
    require(result.returncode==0 and not result.stderr.strip(),'installed APK hash command failed '+package+' method='+method+' rc='+str(result.returncode))
    match=re.fullmatch(r'([a-fA-F0-9]{64})[ \t]+\*?'+re.escape(path),result.stdout.strip())
    require(match is not None,'invalid installed APK hash response '+package+' method='+method)
    observed=match.group(1).lower()
    require(installed_path(package)==path,'installed APK path changed '+package)
    require(observed==expected,'installed APK hash mismatch '+package+' expected='+expected+' observed='+observed+' method='+method)
    print('INSTALLED_APK_VERIFIED '+package+' sha256='+observed+' method='+method,flush=True)
    return observed

def one(pattern):
    paths=list(Path('.').glob(pattern));require(len(paths)==1 and paths[0].is_file(),'APK missing/ambiguous');return paths[0]
def verify(out,expected):
    from PIL import Image
    require(out.is_dir() and not out.is_symlink(),'native evidence directory missing/unsafe')
    receipt_path=out/'receipt.json';require(receipt_path.is_file() and not receipt_path.is_symlink() and receipt_path.stat().st_size<65536,'native receipt missing/unsafe')
    receipt=json.loads(receipt_path.read_text());require(all(receipt.get(k)==v for k,v in expected.items()),'native receipt mismatch')
    require(receipt.get('status')=='BASELINE_PASS_NOT_VISUAL_APPROVAL' and receipt.get('tests')==TESTS,'test not qualified')
    require(receipt.get('app_apk_sha256')==receipt.get('installed_apk_sha256') and receipt.get('android_test_apk_sha256')==receipt.get('installed_test_apk_sha256'),'installed APK differs')
    for k in ('app_apk_sha256','android_test_apk_sha256','debug_certificate_sha256','installed_apk_sha256','installed_test_apk_sha256'):
        require(re.fullmatch('[a-f0-9]{64}',receipt.get(k,'')),'invalid identity '+k)
    validate_receipt_files(out,receipt)
    from visual import native_controls, strict_regression
    tolerances={'bounds_dp':2,'font_sp':1,'rgb_delta':0,'native_ssim_min':.99,'native_changed_pixel_max':.01}
    repeat={}
    for name in ROUTES:
        a=out/(name+'.png');b=out/(name+'-repeat.png');g=json.loads((out/(name+'.json')).read_text());other=json.loads((out/(name+'-repeat.json')).read_text())
        require(g['insets_px']==other['insets_px'],'system insets changed')
        left,top,right,bottom=g['insets_px'];area=(left,top,780-right,1688-bottom)
        with Image.open(a) as im,Image.open(b) as im2:
            for img in (im,im2):require(img.size==(780,1688) and img.format=='PNG' and any(lo!=hi for lo,hi in img.convert('RGB').getextrema()),'wrong/blank screenshot')
            repeat[name]=strict_regression(native_controls(g,name),native_controls(other,name),im.crop(area),im2.crop(area),tolerances)
    require(repeat==receipt['repeat_calibration'],'native repeat calibration drift')
    return receipt

def validate_geometry(g,route,root=None):
    from visual_routes import native_policy
    expected={'route','selected_menu','real_activity','disconnected','density','width_dp','font_scale','insets_px','views','semantic_controls','build_source','theme','framework_fixture','body_controls','palette'}
    require(set(g) in (expected,expected|{'navigation_schema'}),'unexpected native hierarchy metadata')
    menu,_,_,_,_=native_policy(g,route,require_source=True,root=root)
    require(g['route']==route and g['selected_menu']==menu and g['real_activity'] is True and g['disconnected'] is DISCONNECTED[route] and g['framework_fixture'] is (not DISCONNECTED[route]) and g['theme']==THEME[route] and re.fullmatch('[0-9a-f]{40}',g['build_source']) and g['width_dp']==390 and g['density']==2 and g['font_scale']==1 and 10<len(g['views'])<=4000,'wrong native geometry')
    insets=g['insets_px'];require(isinstance(insets,list) and len(insets)==4 and all(type(x) is int and 0<=x<=200 for x in insets),'invalid system insets')
    for row in g['views']:
        keys={'class','clickable','enabled','focusable','heading','bounds_px','width_dp','height_dp'}
        require(set(row) in (keys,keys|{'text_size_px','text_color'}),'non-allowlisted hierarchy field')
        require(re.fullmatch('[A-Za-z0-9_$]+',row['class']) and all(type(row[k]) is bool for k in ('clickable','enabled','focusable','heading')),'invalid hierarchy identity')
        b=row['bounds_px'];require(len(b)==4 and all(type(x) is int for x in b) and 0<=b[0]<b[2]<=780 and 0<=b[1]<b[3]<=1688,'invalid visible native bounds')
    from visual_body import validate as validate_body
    validate_body(g,route)
    from visual import native_controls
    native_controls(g,route)

def validate_receipt_files(out,receipt,root=None):
    from release_isolation import verify as verify_release
    expected_files={'receipt.json','fixture.json','framework-fixture.json','release-isolation.json','environment.json'}|{n+s for n in ROUTES for s in ('.png','.json','-repeat.png','-repeat.json')}
    require({p.name for p in out.iterdir()}==expected_files and all(p.is_file() and not p.is_symlink() for p in out.iterdir()),'unexpected native evidence files')
    for name,expected in [('fixture',FIXTURE_EVIDENCE),('framework-fixture',FRAMEWORK_EVIDENCE)]:
        p=out/(name+'.json');require(p.stat().st_size<=4096 and json.loads(p.read_text())==expected and receipt.get(name.replace('-','_')+'_sha256')==digest(p),'fixture evidence mismatch '+name)
    require(re.fullmatch('[a-f0-9]{64}',receipt.get('probe_target_apk_sha256','')) and receipt['probe_target_apk_sha256']==receipt.get('installed_probe_target_apk_sha256'),'owned probe target APK drift')
    isolation=out/'release-isolation.json';require(digest(isolation)==receipt['release_isolation_sha256'],'release isolation hash drift');verify_release(json.loads(isolation.read_text()),receipt['app_apk_sha256'],receipt['android_test_apk_sha256'])
    env=out/'environment.json';e=json.loads(env.read_text());require(digest(env)==receipt['environment_sha256'],'environment evidence hash drift');validate_environment(e)
    for suffix,field in [('', 'screenshots'),('-repeat','repeat_screenshots')]:
        seen=set();records={}
        for route in ROUTES:
            image=out/(route+suffix+'.png');geo=out/(route+suffix+'.json');require(0<image.stat().st_size<=12*1024*1024 and 0<geo.stat().st_size<=2*1024*1024,'invalid evidence size');h=digest(image);require(h not in seen,'duplicate screenshot');seen.add(h)
            geometry=json.loads(geo.read_text());validate_geometry(geometry,route,root);require(geometry['build_source']==receipt['source_sha'],'installed build source drift');records[route]={'png':h,'geometry':digest(geo)}
        require(records==receipt[field],'native screenshot hash drift')
    require(set(receipt['repeat_calibration'])==set(ROUTES),'repeat calibration missing')
    for result in receipt['repeat_calibration'].values():require(result['ssim']>=.99 and result['changed_pixel_ratio']<=.01,'native repeat not within strict thresholds')

def parse_instrumentation(output,test_id):
    require('OK (1 test)' in output and 'INSTRUMENTATION_CODE: -1' in output and not any(x in output for x in ('FAILURES!!!','INSTRUMENTATION_FAILED','INSTRUMENTATION_ABORTED')),'instrumentation terminal failure')
    klass,method=test_id.split('#');records=[];current={}
    for line in output.splitlines():
        m=re.fullmatch(r'INSTRUMENTATION_STATUS: (class|test)=(.*)',line.strip())
        if m:current[m.group(1)]=m.group(2)
        m=re.fullmatch(r'INSTRUMENTATION_STATUS_CODE: (-?\d+)',line.strip())
        if m:records.append((int(m.group(1)),current.get('class'),current.get('test')));current={}
    require(records==[(1,klass,method),(0,klass,method)],'instrumentation exact test roster failed')

# SDK metadata is read-only. Do not invoke a second emulator process while the
# hosted runner owns the live AVD (F02 failed with emulator -version exit 127).
SDK_REVISION=re.compile(r'[0-9]+(?:\.[0-9]+){0,3}(?:[- ](?:rc|beta|alpha|preview)[- ]?[0-9]+)?',re.IGNORECASE)
SDK_PACKAGES={'emulator_version':'emulator','platform_tools_revision':'platform-tools','system_image_revision':'system-images/android-36/google_apis/x86_64'}

def sdk_revision(sdk,package):
    require(package in SDK_PACKAGES.values(),'unexpected SDK package')
    folder=sdk/package;path=folder/'source.properties'
    require(path.is_file() and not path.is_symlink() and 0<path.stat().st_size<=65536,'SDK revision metadata missing/unsafe '+package)
    props={}
    for line in path.read_text(encoding='utf-8').splitlines():
        line=line.strip()
        if not line or line.startswith(('#','!')):continue
        key,sep,value=line.partition('=')
        key=key.strip()
        if key in ('Pkg.Revision','Pkg.Path'):
            require(sep and key not in props,'ambiguous SDK package metadata '+package)
            props[key]=value.strip()
    rev=props.get('Pkg.Revision','')
    require(SDK_REVISION.fullmatch(rev) is not None and len(rev)<=80,'invalid SDK package revision '+package)
    if 'Pkg.Path' in props:require(props['Pkg.Path']==package.replace('/',';'),'SDK package path mismatch '+package)
    return rev

def sdk_environment(sdk):
    require(sdk.is_absolute() and sdk.is_dir(),'SDK root missing/invalid')
    revisions={key:sdk_revision(sdk,package) for key,package in SDK_PACKAGES.items()}
    # Explicitly identify this as the installed SDK package revision, not a
    # claim to have executed or independently fingerprinted the emulator binary.
    revisions['emulator_version']='sdk-package:'+revisions['emulator_version']
    return revisions

# One measured GLES backend, not a claim inferred from the workflow command.
# The renderer is verified on the already booted guest; never start a second emulator.
RENDERER_PROFILE='swiftshader-gles-skiagl-coldboot-v1'
def gles_backend(surfaceflinger):
    lines=re.findall(r'(?m)^\s*GLES:\s*([^\r\n]+)$',surfaceflinger)
    require(len(lines)==1 and 0<len(lines[0])<=512 and 'swiftshader' in lines[0].lower(),'unexpected guest GLES backend')
    return 'swiftshader'

def configure_renderer():
    if txt('shell','getprop','debug.hwui.renderer')!='skiagl':
        adb('shell','setprop','debug.hwui.renderer','skiagl')
    return renderer_environment()

def renderer_environment():
    renderer=txt('shell','getprop','debug.hwui.renderer')
    require(renderer=='skiagl','unexpected guest HWUI renderer')
    return {'renderer_profile':RENDERER_PROFILE,'hwui_renderer':renderer,'gles_backend':gles_backend(txt('shell','dumpsys','SurfaceFlinger'))}

def validate_environment(e):
    require(set(e)=={'api','abi','serial','qemu','fingerprint','emulator_version','platform_tools_revision','system_image_revision','width_px','height_px','density_dpi','font_scale','offline','renderer_profile','hwui_renderer','gles_backend'} and e['api']=='36' and e['abi']=='x86_64' and e['qemu']=='1' and e['serial']==SERIAL and e['offline'] is True and [e['width_px'],e['height_px'],e['density_dpi'],e['font_scale']]==[780,1688,320,1.0],'environment evidence drift')
    require(e['renderer_profile']==RENDERER_PROFILE and e['hwui_renderer']=='skiagl' and e['gles_backend']=='swiftshader','renderer evidence drift')
    require(isinstance(e['fingerprint'],str) and 0<len(e['fingerprint'])<=256,'invalid emulator fingerprint')
    version=e['emulator_version'];require(isinstance(version,str) and version.startswith('sdk-package:') and SDK_REVISION.fullmatch(version.removeprefix('sdk-package:')) is not None,'invalid emulator package evidence')
    for key in ('platform_tools_revision','system_image_revision'):
        require(isinstance(e[key],str) and SDK_REVISION.fullmatch(e[key]) is not None,'invalid SDK package evidence '+key)

def environment():
    sdk=Path(os.environ['ANDROID_HOME']);revisions=sdk_environment(sdk)
    value={'api':txt('shell','getprop','ro.build.version.sdk'),'abi':txt('shell','getprop','ro.product.cpu.abi'),'serial':SERIAL,'qemu':txt('shell','getprop','ro.kernel.qemu'),'fingerprint':txt('shell','getprop','ro.build.fingerprint'),**revisions,**renderer_environment(),'width_px':780,'height_px':1688,'density_dpi':320,'font_scale':1.0,'offline':True}
    validate_environment(value)
    print('SDK_PACKAGE_REVISIONS_VERIFIED '+json.dumps(revisions,sort_keys=True),flush=True)
    return value

def expected_identity():
    source=os.environ['SOURCE_SHA'];require(re.fullmatch('[0-9a-f]{40}',source) and git('rev-parse','HEAD')==source,'source drift')
    require(os.environ.get('GITHUB_REPOSITORY')=='Mikeyphw/MikeysHookLab','wrong repository')
    require(all(re.fullmatch('[1-9][0-9]*',os.environ.get(k,'')) for k in ('GITHUB_RUN_ID','GITHUB_RUN_ATTEMPT')),'invalid run identity')
    return {'schema':'hooklab.native.smoke.v1','source_sha':source,'source_tree':git('rev-parse','HEAD^{tree}'),'run_id':os.environ['GITHUB_RUN_ID'],'run_attempt':os.environ['GITHUB_RUN_ATTEMPT'],'repository':'Mikeyphw/MikeysHookLab','hosted_emulator_only':True,'physical_device_qualified':False,'release_qualified':False,'visual_approved':False}

FAILURE_STAGES=frozenset(('PRECONDITIONS','MAIN_LAUNCH','DISCONNECTED_SETTLE','HOME_CAPTURE','HOOKS_TAP','HOOKS_CAPTURE','R02_EXPAND','R02_GROUP_CAPTURE','R02_HOOK_CAPTURE','R02_BY_APP_CAPTURE','R02_CATALOG_ROUTES','R02_CATALOG_SEARCH_REVEAL','R02_CATALOG_SEARCH_EDIT','R02_CATALOG_SEARCH_IME','R02_CATALOG_SEARCH_RESULT','R02_SINGLE_GROUP','R02_ICON_PROVIDER','DIAGNOSTICS_TAP','DIAGNOSTICS_CAPTURE','HOME_TAP','HOME_RECREATE','SETTINGS_LAUNCH','SETTINGS_ASSERTIONS','SETTINGS_CLOSE','TERMUX_SETTINGS','TERMUX_RESULT','FRAMEWORK_SETUP','FRAMEWORK_PREFERENCES','FRAMEWORK_SCOPE','FRAMEWORK_GROUP','HEALTH_EXACT_ROUTE','CAPTURE_START','CAPTURE_ACTIVE_RENDER','CAPTURE_MARKER','CAPTURE_STOP','CAPTURE_RESTART','FRAMEWORK_RECEIPT','R03_CONNECTED','R03_SETTINGS','R03_SCOPE','R03_ABOUT','R03_HELP','R03_PRIVACY','R03_LIGHT','R03_MCC'))
# Restrict exported frames to our three instrumentation classes. Raw stack/message/UI text
# can contain private or attacker-controlled data; it is never written or printed.
FRAME_CLASSES={t.split('#')[0]:t.split('#')[0].rsplit('.',1)[-1]+'.java' for t in TESTS}
SAFE_FRAME_METHODS=frozenset(('realActivityOfflineNavigation','capture','semantic','project','label','find','containsText','importedFixtureProjectionAndFilter','connectedCommandsStaleCallbackAndClock','press','readyText','switchState','await','awaitPending','settledScreenshot','awaitCommittedFrame','captureGeometry','syntheticAuthorizationAndReceipt','captureWholeApp','bodyEvidence','bodyControl'))
SAFE_EXCEPTION_TYPES=frozenset(('java.lang.AssertionError','java.lang.IllegalStateException','java.lang.IllegalArgumentException','java.lang.NullPointerException','java.lang.RuntimeException','java.lang.SecurityException','androidx.test.espresso.PerformException','androidx.test.espresso.NoMatchingViewException','androidx.test.espresso.AmbiguousViewMatcherException','androidx.test.espresso.AppNotIdleException','androidx.test.espresso.NoActivityResumedException','androidx.test.espresso.base.RootViewPicker$RootViewWithoutFocusException'))

def failure_details(output,test_id,ordinal,completed,rc,reason,roster=None):
    tests=TESTS if roster is None else roster
    require(test_id in TESTS and test_id in tests and ordinal==len(completed)+1 and list(completed)==tests[:ordinal-1] and ordinal<=len(tests) and tests[ordinal-1]==test_id,'failure roster drift')
    require(reason in ('TEST_FAILED','TRANSPORT_FAILED','TIMEOUT','SPAWN_FAILED'),'invalid failure reason')
    if isinstance(output,bytes):output=output.decode('utf-8','replace')
    stages=[];frames=[];exceptions=[];codes=[]
    for line in (output or '').splitlines():
        line=line.strip()
        if line.startswith('INSTRUMENTATION_STATUS: stack='):line=line.split('=',1)[1].strip()
        match=re.fullmatch(r'(?:Caused by: )?([A-Za-z0-9_.$]+)(?::(?: UXR00_STAGE_([A-Z_]+)|.*))?',line)
        if match and match[1] in SAFE_EXCEPTION_TYPES:
            if match[1] not in exceptions:exceptions.append(match[1])
            if match[2] in FAILURE_STAGES and match[2] not in stages:stages.append(match[2])
        match=re.fullmatch(r'at ([A-Za-z0-9_.$]+)\.([A-Za-z0-9_$]+)\(([A-Za-z0-9_]+\.java):(\d{1,5})\)',line)
        if match and match[1] in FRAME_CLASSES and match[2] in SAFE_FRAME_METHODS and match[3]==FRAME_CLASSES[match[1]] and 0<int(match[4])<=10000:
            frame={'class':match[1],'method':match[2],'file':match[3],'line':int(match[4])}
            if frame not in frames and len(frames)<16:frames.append(frame)
        match=re.fullmatch(r'INSTRUMENTATION_(STATUS_CODE|CODE): (-?\d{1,3})',line)
        if match and len(codes)<32:codes.append({'kind':match[1],'code':int(match[2])})
    return {'test_id':test_id,'ordinal':ordinal,'completed_tests':list(completed),'child_exit_code':rc,'reason':reason,'stage':stages[0] if len(stages)==1 else 'UNKNOWN','exception_types':exceptions,'source_frames':frames,'status_codes':codes}

FAILURE_CHECKS=frozenset(('TouchTargetSizeCheck','TextContrastCheck','DuplicateSpeakableTextCheck','SpeakableTextPresentCheck','RedundantDescriptionCheck','EditableContentDescCheck','ClickableSpanCheck','ImageContrastCheck','TraversalOrderCheck','AccessibilityViewCheckException'))
FAILURE_CAUSE_CLASS=re.compile(r'(?:java\.lang|androidx\.test\.espresso(?:\.[a-z]+)*|com\.google\.android\.apps\.common\.testing\.accessibility\.framework(?:\.[a-z]+)*)\.[A-Za-z0-9_$]+')
FAILURE_CAUSE_FRAME=re.compile(r'com\.mikeyphw\.hooklab\.(?:(?:qa|ui)\.[A-Za-z0-9_$]+|packs\.(?:ChatGptProfileFixture|UxmM03ConfigurationFixture(?:\$[A-Za-z0-9_$]+)?))\.[A-Za-z0-9_$]+\([A-Za-z0-9_]+\.java:[1-9][0-9]{0,4}\)')
def clear_failure_checkpoint():
    adb('shell','run-as',PKG,'rm','-f','files/uxr04-adaptive/failure-detail.json','files/uxr04-adaptive/failure-detail.tmp')
def failure_checkpoint(source,test_id,phases):
    try:
        data=raw('exec-out','run-as',PKG,'cat','files/uxr04-adaptive/failure-detail.json')
        if not 0<len(data)<=16384:return None
        row=json.loads(data)
        required={'schema','source','test','phase','exception_classes','accessibility_checks','source_frames'}
        if set(row) not in (required,required|{'readiness'}) or row['schema']!='hooklab.qa.failure.v1' or row['source']!=source or row['test']!=test_id.split('#')[-1] or row['phase'] not in phases:return None
        for key,limit,matcher in [('exception_classes',8,lambda x:FAILURE_CAUSE_CLASS.fullmatch(x)),('accessibility_checks',10,lambda x:x in FAILURE_CHECKS),('source_frames',32,lambda x:FAILURE_CAUSE_FRAME.fullmatch(x))]:
            values=row[key]
            if not isinstance(values,list) or len(values)>limit or any(not isinstance(x,str) or not matcher(x) for x in values) or len(set(values))!=len(values):return None
        if 'readiness' in row:
            readiness=row['readiness']
            operations={'M01_DESTINATION','M02_SCOPE_FRAME','M02_ROUTE_FRAME','CALIBRATION_FRAME','CALIBRATION_NAVIGATION','M03_POPUP','M03_FRAME','M03_TAB','M03_CONTROL','M03_DIALOG','M03_CONFLICT_RELOAD','M03_LATEST_USE','M03_USE_CANCEL','M03_USE_CONFIRM','M04_DIALOG','WORKSPACE_TAB','WORKSPACE_DESTINATION'}
            conditions={'TARGET','ATTACHED','FOCUSED','SHOWN','ENABLED','CLICKABLE','VISIBLE','TITLE','STABLE','HARDWARE','SIZE','SELECTED','HEADING','DISPATCH','ACTIVITY','DESTINATION','SEARCH','IME','NAVIGATION','OBSERVER','FRAME'}
            if not isinstance(readiness,dict) or set(readiness)!={'operation','missing'} or readiness['operation'] not in operations:return None
            operation=readiness['operation']
            expected_tests={'M01':{'m01CandidatePerformance'},'M02':{'m02CandidatePerformance'},'CALIBRATION':{'pairedSwatches','realActivityPerformance','fullComposition'},'M03':{'m03CandidatePerformance','m03CandidateDraftStage','m03CandidateDraftRestore'},'M04':{'candidateRepositoryPerformance'},'WORKSPACE':{'workspacePerformance'}}
            if operation=='CALIBRATION_NAVIGATION':
                if row['test'] not in {'realActivityPerformance','fullComposition','m01CandidatePerformance','candidateRemainingPerformance'}:return None
            elif row['test'] not in expected_tests[operation.split('_',1)[0]]:return None
            missing=readiness['missing']
            if not isinstance(missing,list) or not 0<len(missing)<=len(conditions) or any(not isinstance(x,str) or x not in conditions for x in missing) or len(set(missing))!=len(missing):return None
        return row
    except (OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError):return None

def run_instrumentation(out,ident,test_id,completed,roster=None):
    ordinal=len(completed)+1;reason='TRANSPORT_FAILED';output='';rc=None
    try:
        if test_id==FRAMEWORK_TEST:clear_failure_checkpoint()
        result=subprocess.run(['adb','-s',SERIAL,'shell','am','instrument','-w','-r','-e','class',test_id,PKG+'.test/androidx.test.runner.AndroidJUnitRunner'],check=False,capture_output=True,text=True,timeout=480 if test_id==TEST else 240)
        rc=result.returncode;output=result.stdout
        require(rc==0,'instrumentation child failed '+test_id)
        reason='TEST_FAILED';parse_instrumentation(output,test_id)
    except (ValueError,OSError,subprocess.SubprocessError) as failure:
        if isinstance(failure,subprocess.TimeoutExpired):reason='TIMEOUT';output=failure.stdout or ''
        elif isinstance(failure,OSError):reason='SPAWN_FAILED'
        details=failure_details(output,test_id,ordinal,completed,rc,reason,roster)
        details['cause_checkpoint']=failure_checkpoint(ident['source_sha'],test_id,FAILURE_STAGES) if test_id==FRAMEWORK_TEST else None
        if details['cause_checkpoint'] is not None:details['stage']=details['cause_checkpoint']['phase']
        # Receipt is exact-source/run bound, not a success or a full visual receipt.
        record={**ident,'status':'INSTRUMENTATION_FAILED','failure':details}
        (out/'receipt.json').write_text(json.dumps(record,indent=2,sort_keys=True)+'\n')
        print('INSTRUMENTATION_FAILURE '+json.dumps(details,sort_keys=True),file=sys.stderr,flush=True)
        raise ValueError('instrumentation '+reason+' '+test_id) from None
    completed.append(test_id)
    (out/'receipt.json').write_text(json.dumps({**ident,'status':'IN_PROGRESS','completed_tests':completed},sort_keys=True)+'\n')
    print('INSTRUMENTATION_PASS',test_id,flush=True)

def compare_native_repeats(out,ident,completed,records,repeat_records):
    from PIL import Image
    from visual import compare_controls, metrics, native_controls, strict_regression
    repeat={};failures=[];repeat_details={};tolerances={'bounds_dp':2,'font_sp':1,'rgb_delta':0,'native_ssim_min':.99,'native_changed_pixel_max':.01}
    for name in ROUTES:
        try:
            g=json.loads((out/(name+'.json')).read_text());other=json.loads((out/(name+'-repeat.json')).read_text());require(g['insets_px']==other['insets_px'],'system insets changed');l,t,r,b=g['insets_px'];area=(l,t,780-r,1688-b)
            with Image.open(out/(name+'.png')) as a,Image.open(out/(name+'-repeat.png')) as b:
                require(a.size==b.size==(780,1688),'native dimensions changed')
                first,second=a.crop(area),b.crop(area)
                expected,actual=native_controls(g,name),native_controls(other,name)
                repeat_details[name]={'metrics':metrics(first,second),'controls':compare_controls(expected,actual,tolerances)}
                repeat[name]=strict_regression(expected,actual,first,second,tolerances)
        except (OSError,ValueError,KeyError,TypeError,AssertionError):
            failures.append(name);repeat_details.setdefault(name,{'status':'INVALID_OR_INCONSISTENT_CAPTURE'})
    if failures:
        receipt={**ident,'status':'NATIVE_REPEAT_FAILED','completed_tests':completed,'failed_routes':failures,'screenshots':records,'repeat_screenshots':repeat_records,'repeat_details':repeat_details,'tolerances':tolerances,'fixture_sha256':digest(out/'fixture.json'),'framework_fixture_sha256':digest(out/'framework-fixture.json'),'environment_sha256':digest(out/'environment.json')}
        (out/'receipt.json').write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\n')
        print('NATIVE_REPEAT_FAILED '+json.dumps({'routes':failures,'details':repeat_details},sort_keys=True),file=sys.stderr,flush=True)
        raise ValueError('native repeat regression '+','.join(failures))
    return repeat

def run(out,probe_dir):
    ident=expected_identity();require(not out.exists(),'fresh output required');out.mkdir(parents=True);(out/'receipt.json').write_text(json.dumps({**ident,'status':'IN_PROGRESS','completed_tests':[]}));guard()
    configured_renderer=configure_renderer()
    for name in OWNED_PACKAGES:
        res=subprocess.run(['adb','-s',SERIAL,'shell','pm','path',name],check=False,capture_output=True,text=True,timeout=20);require(not res.stdout.strip(),'preexisting app refused')
    app=one('app/build/outputs/apk/debug/*.apk');test=one('app/build/outputs/apk/androidTest/debug/*.apk')
    cert=subprocess.check_output([str(Path(os.environ['ANDROID_HOME'])/'build-tools/36.0.0/apksigner'),'verify','--print-certs',str(app)],text=True,timeout=30)
    m=re.search(r'Signer #1 certificate SHA-256 digest: ([0-9a-fA-F]{64})',cert);require(m is not None,'debug signer unavailable')
    from mod01_probe_apk import check as probe_check
    require(probe_dir.is_dir() and not probe_dir.is_symlink() and {x.name for x in probe_dir.iterdir()}=={'target.apk','probe-receipt.json'},'probe artifact roster')
    target=probe_dir/'target.apk';release=one('app/build/outputs/apk/release/*.apk')
    probe_receipt=probe_dir/'probe-receipt.json';require(probe_receipt.is_file() and not probe_receipt.is_symlink() and probe_receipt.stat().st_size<65536,'probe receipt unsafe')
    from rerun_artifacts import identity_for
    build_ident=identity_for(probe_dir,ident)
    if build_ident==ident:probe=probe_check(Path.cwd(),app,release,target)
    else:probe=probe_check(Path.cwd(),app,release,target,{k:build_ident[k] for k in ('source_sha','source_tree','repository','run_id','run_attempt')})
    require(json.loads(probe_receipt.read_text())==probe,'probe APK source/attempt mismatch')
    target_cert=subprocess.check_output([str(Path(os.environ['ANDROID_HOME'])/'build-tools/36.0.0/apksigner'),'verify','--print-certs',str(target)],text=True,timeout=30)
    require(re.findall(r'Signer #1 certificate SHA-256 digest: ([0-9a-fA-F]{64})',target_cert)==[m.group(1)],'probe target signer mismatch')
    for apk in (app,test,target):install_apk(apk)
    target_hash=digest(target);installed_digest(PROBE_TARGET,target_hash)
    ah,th=digest(app),digest(test)
    installed_digest(PKG,ah);installed_digest(PKG+'.test',th)
    adb('shell','wm','size','780x1688');adb('shell','wm','density','320');adb('shell','settings','put','system','font_scale','1.0');adb('shell','cmd','uimode','night','yes')
    for name in ('window_animation_scale','transition_animation_scale','animator_duration_scale'):adb('shell','settings','put','global',name,'0')
    require(not any(os.environ.get(k) for k in ('HOOKLAB_SIGNING_KEYSTORE_PATH','HOOKLAB_SIGNING_STORE_PASSWORD','HOOKLAB_SIGNING_KEY_ALIAS','HOOKLAB_SIGNING_KEY_PASSWORD')),'release credentials refused in UI workflow')
    from release_isolation import check as release_check
    release=one('app/build/outputs/apk/release/*.apk');isolation=release_check(app,release,test)
    def dump(path,value):path.write_text(json.dumps(value,indent=2,sort_keys=True)+'\n')
    dump(out/'release-isolation.json',isolation);initial_environment=environment();require(all(initial_environment[k]==v for k,v in configured_renderer.items()),'renderer changed before capture');dump(out/'environment.json',initial_environment)
    completed=[]
    def instrument(test_id):run_instrumentation(out,ident,test_id,completed)
    def capture(suffix):
        records={}
        for name in ROUTES:
            for ext in ('.json','.png'):
                p=out/(name+suffix+ext);p.write_bytes(raw('exec-out','run-as',PKG,'cat','files/uxr00-native-smoke/'+name+ext))
            records[name]={'png':digest(out/(name+suffix+'.png')),'geometry':digest(out/(name+suffix+'.json'))}
        return records
    instrument(TEST);records=capture('');require(renderer_environment()==configured_renderer,'renderer changed after first capture')
    instrument(TEST);repeat_records=capture('-repeat');require(renderer_environment()==configured_renderer,'renderer changed after repeat capture')
    # Run the independent functional fixtures even if the already captured
    # pixels later fail strict comparison. No retry or selection of a passing pair.
    instrument(FIXTURE);instrument(FRAMEWORK_TEST);instrument(TERMUX_TEST);instrument(PROBE_TEST)
    for name in ('fixture','framework-fixture'):
        f=out/(name+'.json');f.write_bytes(raw('exec-out','run-as',PKG,'cat','files/uxr00-native-smoke/'+f.name))
    repeat=compare_native_repeats(out,ident,completed,records,repeat_records)
    receipt={**ident,'status':'BASELINE_PASS_NOT_VISUAL_APPROVAL','tests':TESTS,'fixture_sha256':digest(out/'fixture.json'),'framework_fixture_sha256':digest(out/'framework-fixture.json'),'release_isolation_sha256':digest(out/'release-isolation.json'),'environment_sha256':digest(out/'environment.json'),'app_apk_sha256':ah,'android_test_apk_sha256':th,'installed_apk_sha256':installed_digest(PKG,ah),'installed_test_apk_sha256':installed_digest(PKG+'.test',th),'debug_certificate_sha256':m.group(1).lower(),'probe_target_apk_sha256':target_hash,'installed_probe_target_apk_sha256':installed_digest(PROBE_TARGET,target_hash),'screenshots':records,'repeat_screenshots':repeat_records,'repeat_calibration':repeat}
    dump(out/'receipt.json',receipt)
    try:verify(out,ident)
    except (OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError):
        dump(out/'receipt.json',{**ident,'status':'EVIDENCE_VERIFICATION_FAILED','completed_tests':completed});raise
    print('NATIVE_BASELINE_PASS_NOT_VISUAL_APPROVAL')

def main():
    p=argparse.ArgumentParser();p.add_argument('command',choices=['run','verify']);p.add_argument('--out',type=Path,required=True);p.add_argument('--probe-dir',type=Path);a=p.parse_args()
    try:
        if a.command=='run':
            require(a.probe_dir is not None,'exact probe artifact directory required');run(a.out,a.probe_dir)
        else:verify(a.out,expected_identity());print('NATIVE_BASELINE_INDEPENDENT_VERIFY_PASS')
        return 0
    except (OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError) as e:print('NATIVE_SMOKE_REFUSED',e,file=sys.stderr);return 2
if __name__=='__main__':raise SystemExit(main())
