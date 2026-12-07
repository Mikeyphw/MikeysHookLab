"""Real source-bound instrumentation on the existing hosted emulator."""
from __future__ import annotations
import argparse,subprocess,sys
from pathlib import Path
from qualification import canonical,strict_json,require
import native_smoke as n
import uxm_contract as u
TEST='com.mikeyphw.hooklab.qa.UxmJourneyTest#';BASE='files/uxm-native/'
def instrument(method,rotation=None):
 require((method=='admittedJourney' and type(rotation) is int and rotation in (0,1)) or (method in ('foundationWitness','catalogPredicates','signedUpdatesPredicate') and rotation is None),'Invalid journey rotation request')
 ident=TEST+method;argv=['adb','-s',n.SERIAL,'shell','am','instrument','-w','-r','-e','class',ident]
 if rotation is not None:argv+=['-e','uxm_calibration_rotation',str(rotation)]
 run=subprocess.run(argv+[n.PKG+'.test/androidx.test.runner.AndroidJUnitRunner'],capture_output=True,text=True,timeout=240);require(run.returncode==0,'UX-M instrumentation transport failed '+method);n.parse_instrumentation(run.stdout,ident);print('UXM_NATIVE_INSTRUMENTATION_PASS',method,flush=True)
def write(path,obj):path.write_bytes(canonical(obj)+b'\n')
def pull(name,path):
 path.write_bytes(n.raw('exec-out','run-as',n.PKG,'cat',BASE+name));require(0<path.stat().st_size<=16*1024*1024,'invalid native evidence size')
def stage_spec(spec):
 raw=canonical(spec);subprocess.run(['adb','-s',n.SERIAL,'shell','-T','run-as',n.PKG,'sh','-c',"'mkdir -p files/uxm-native && rm -f files/uxm-native/case-result.json files/uxm-native/case.png && cat > files/uxm-native/case.json'"],input=raw,check=True,timeout=30);require(n.raw('exec-out','run-as',n.PKG,'cat',BASE+'case.json')==raw,'native case staging changed')
def capture(out):
 c=u.validate();identity=n.expected_identity();n.guard();out.mkdir(parents=True,exist_ok=False);ah=n.digest(n.one('app/build/outputs/apk/debug/*.apk'));th=n.digest(n.one('app/build/outputs/apk/androidTest/debug/*.apk'));n.installed_digest(n.PKG,ah);n.installed_digest(n.PKG+'.test',th)
 # Existing production Activity witness; never a migrated route or golden.
 n.adb('shell','run-as',n.PKG,'rm','-f',BASE+'foundation.json');instrument('foundationWitness');pull('foundation.json',out/'foundation.json');data=strict_json((out/'foundation.json').read_bytes());require(data['source']==identity['source_sha'],'legacy build source mismatch');write(out/'foundation-receipt.json',{**identity,'apk_sha256':ah,'test_apk_sha256':th,'geometry_sha256':n.digest(out/'foundation.json'),'status':'PASS_REAL_UNIFIED_ACTIVITY'})
 instrument('catalogPredicates')
 from uxm_catalog_update_fixture import stage
 import tempfile
 from uxm_m01_cases import pending_specs
 candidates=pending_specs(c);admitted=c['activation']['native_cases']
 with tempfile.TemporaryDirectory() as folder:
  # The signed bytes are needed by every signed-case adapter, not just the
  # initial predicate. Clean even if staging or a later capture fails.
  primary=None
  try:
   stage(Path(folder)/'signed-catalog');instrument('signedUpdatesPredicate')
   capture_journeys(out,identity,ah,th,admitted,candidates)
  except BaseException as failure:
   primary=failure;raise
  finally:
   try:n.adb('shell','run-as',n.PKG,'rm','-rf','files/uxm-catalog-fixture')
   except (ValueError,OSError,subprocess.SubprocessError):
    write(out/'signed-fixture-cleanup-failure.json',{**identity,'schema':'hooklab.uxm.signed-fixture-cleanup-failure.v1','status':'FAILED_NOT_APPROVAL','primary_failure':primary is not None})
    print('UXM_SIGNED_FIXTURE_CLEANUP_FAILED',file=sys.stderr,flush=True)
    if primary is None:raise
def capture_journeys(out,identity,ah,th,admitted,candidates):
 from uxm_admission import FIXTURES
 from uxm_full_calibration import configure_viewport,display_snapshot,restore_display,set_rotation,locked_state
 if not admitted and not candidates:return
 original=display_snapshot(out,identity,ah,th);primary=None
 try:
  previous=None
  for key,spec in {**admitted,**candidates}.items():
   if spec['viewport']!=previous:
    current=configure_viewport(spec['viewport'],out,identity,ah,th,'journey:'+key);previous=list(spec['viewport'])
   require(spec['fixture'] in FIXTURES,'unknown fixture adapter');stage_spec({**spec,'id':key});set_rotation(locked_state(current['rotation']));instrument('admittedJourney',current['rotation']);pull('case-result.json',out/(key+'.json'));pull('case.png',out/(key+'.png'));data=strict_json((out/(key+'.json')).read_bytes());data['environment']={**n.renderer_environment(),'api':n.txt('shell','getprop','ro.build.version.sdk'),'abi':n.txt('shell','getprop','ro.product.cpu.abi'),'fingerprint':n.txt('shell','getprop','ro.build.fingerprint'),'font_scale':float(n.txt('shell','settings','get','system','font_scale')),'theme':data['theme'],'density':data['density']};write(out/(key+'.json'),data);n.installed_digest(n.PKG,ah);n.installed_digest(n.PKG+'.test',th);write(out/(key+'-receipt.json'),{**identity,'case':key,'fixture':spec['fixture'],'apk_sha256':ah,'test_apk_sha256':th,'spec_sha256':u.digest(canonical(spec)),'geometry_sha256':n.digest(out/(key+'.json')),'png_sha256':n.digest(out/(key+'.png')),'journey_steps':len(spec['steps']),'status':'PASS_INSTRUMENTATION' if key in admitted else 'PASS_CANDIDATE_INSTRUMENTATION'})
 except BaseException as failure:
  primary=failure
  raise
 finally:
  try:
   restore_display(original,out,identity,ah,th)
  except (ValueError,OSError,subprocess.SubprocessError):
   write(out/'journey-restoration-failure.json',{**identity,'schema':'hooklab.uxm.journey-restoration-failure.v1','status':'FAILED_NOT_APPROVAL','app_apk_sha256':ah,'android_test_apk_sha256':th,'original_size':original['size'],'original_rotation':original['rotation_state'],'primary_failure':primary is not None})
   print('UXM_NATIVE_JOURNEY_RESTORATION_FAILED',file=sys.stderr,flush=True)
   if primary is None:raise
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);capture(p.parse_args().out)
