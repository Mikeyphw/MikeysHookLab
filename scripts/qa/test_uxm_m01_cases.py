"""Prospective M01 journey wiring and refusal controls (not hosted results)."""
import copy
import tempfile
import shutil
import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch
import uxm_contract as u
import uxm_m01_cases as cases
from uxm_admission import native_step
from qualification import canonical


class CandidateSpecTests(unittest.TestCase):
    def test_frozen_roster_and_fixture_are_exact(self):
        contract=u.validate(); spec=cases.pending_specs(contract)
        self.assertEqual(set(spec),{c['id'] for c in contract['cases'] if c['owner']=='UX-M01'})
        self.assertEqual(len(spec),11)
        self.assertEqual(spec['modules-compact']['viewport'],[320,720])
        self.assertEqual(spec['modules-360']['viewport'],[360,800])
        for key,row in spec.items():
            self.assertEqual(row['theme'],'dark')
            self.assertEqual(row['region_bounds']['full'],[0,0,*row['viewport']])
            for step in row['steps']:native_step(step)
        self.assertEqual(spec['modules-updates']['fixture'],'catalog-signed-readback-debug')
        self.assertIn({'op':'await','id':'module:chatgpt#1','contains':'Update available'},spec['modules-updates']['steps'])
        self.assertIn({'op':'expect','id':'app:com.openai.chatgpt#1','visible':True},spec['apps']['steps'])
        self.assertNotIn('app:chatgpt#1',str(spec['apps']))
        self.assertTrue(all(not row['native_admission'] for row in [u.load(u.ROOT,u.REL+'calibration/m01-technical-review.json')]))
        self.assertFalse(contract['activation']['admitted'])
    def test_no_candidate_overrides_admitted_case(self):
        contract=copy.deepcopy(u.validate());contract['activation']['native_cases']['home']={'existing':True}
        self.assertNotIn('home',cases.pending_specs(contract))
    def test_missing_and_mutated_review_refused(self):
        contract=u.validate()
        with patch.object(u,'read',return_value=b'changed'):
            with self.assertRaisesRegex(ValueError,'review drift'):cases.specs(contract)
        contract=copy.deepcopy(contract);contract['cases']=[c for c in contract['cases'] if c['id']!='apps']
        with self.assertRaisesRegex(ValueError,'roster drift'):cases.specs(contract)
    def test_await_is_strict_and_bounded(self):
        good={'op':'await','id':'module:chatgpt#1','contains':'Update available'};native_step(good)
        for bad in ({**good,'contains':''},{**good,'contains':True},{**good,'timeout':9999},{'op':'await','id':'module:chatgpt#1'}):
            with self.subTest(bad=bad),self.assertRaises(ValueError):native_step(bad)
        source=(u.ROOT/'app/src/androidTest/java/com/mikeyphw/hooklab/qa/UxmJourneyTest.java').read_text()
        self.assertIn('elapsedRealtime()+12000',source)
        self.assertIn('getGlobalVisibleRect(bounds)&&viewText(row).contains(witness)',source)
        self.assertIn('catalog-signed-readback-debug")?UxmCatalogFixture.openSigned()',source)
    def test_journey_execute_java_scope_compiles_and_old_collision_is_refused(self):
        # Compile the exact execute method with minimal signature-only test doubles.
        # This catches Java lexical/type errors without claiming Android compilation.
        source=(u.ROOT/'app/src/androidTest/java/com/mikeyphw/hooklab/qa/UxmJourneyTest.java').read_text()
        start=source.index('    private static void execute(')
        end=source.index('    /** Exercise real catalog identity',start)
        method=source[start:end]
        self.assertEqual(method.count('case "await": {'),1)
        self.assertEqual(method.count('\n            }\n            case "check":'),1)
        compiler=shutil.which('javac')
        self.assertIsNotNone(compiler,'JDK compiler required for journey scope regression')
        fixture=(u.ROOT/'scripts/qa/UxmJourneyScopeFixture.java').read_text()
        self.assertEqual(fixture.count('/* EXACT_EXECUTE_METHOD */'),1)
        broken=method.replace('case "await": {','case "await":',1).replace('\n            }\n            case "check":','\n            case "check":',1)
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'UxmJourneyScopeFixture.java'
            for implementation,expected_ok in ((broken,False),(method,True)):
                path.write_text(fixture.replace('/* EXACT_EXECUTE_METHOD */',implementation))
                result=subprocess.run([compiler,'--release','17','-XDrawDiagnostics','-d',folder,str(path)],text=True,capture_output=True,timeout=60)
                if expected_ok:
                    self.assertEqual(result.returncode,0,result.stderr)
                else:
                    self.assertNotEqual(result.returncode,0)
                    self.assertIn('compiler.err.already.defined: kindname.variable, found',result.stderr)
                    self.assertEqual(result.stderr.count('compiler.err.'),1,result.stderr)

    def test_native_driver_retains_fixture_and_refuses_cleanup_failure(self):
        import uxm_native as driver
        import native_smoke as n
        from contextlib import ExitStack
        identity={'source_sha':'a'*40};events=[]
        for failure in (False,True):
            with self.subTest(failure=failure),tempfile.TemporaryDirectory() as folder,ExitStack() as stack:
                out=Path(folder)/'native';events.clear()
                stack.enter_context(patch.object(driver.u,'validate',return_value={'activation':{'native_cases':{}}}))
                for name in ('guard','installed_digest'):stack.enter_context(patch.object(n,name))
                stack.enter_context(patch.object(n,'expected_identity',return_value=identity))
                stack.enter_context(patch.object(n,'one',return_value='apk'))
                stack.enter_context(patch.object(n,'digest',return_value='b'*64))
                def adb(*args):
                    if args[-1]=='files/uxm-catalog-fixture':
                        events.append('cleanup')
                        if failure:raise ValueError('cleanup refused')
                stack.enter_context(patch.object(n,'adb',side_effect=adb))
                stack.enter_context(patch.object(driver,'instrument',side_effect=lambda method,*args:events.append(method)))
                stack.enter_context(patch.object(driver,'pull',side_effect=lambda name,p:p.write_bytes(canonical({'source':identity['source_sha']}))))
                stack.enter_context(patch('uxm_catalog_update_fixture.stage',side_effect=lambda p:events.append('stage')))
                def capture(*args):
                    events.append('capture');self.assertNotIn('cleanup',events)
                    if failure:raise ValueError('primary failure')
                stack.enter_context(patch.object(driver,'capture_journeys',side_effect=capture))
                if failure:
                    with self.assertRaisesRegex(ValueError,'primary failure'):driver.capture(out)
                    self.assertTrue((out/'signed-fixture-cleanup-failure.json').is_file())
                else:driver.capture(out)
                self.assertEqual(events[-4:],['stage','signedUpdatesPredicate','capture','cleanup'])
    def test_candidate_receipt_is_never_admission(self):
        from PIL import Image,ImageDraw
        from uxm_visual import verify_candidate_case
        contract=u.validate();spec=cases.pending_specs(contract)['home'];key='home'
        identity={'source_sha':'a'*40,'source_tree':'b'*40,'run_id':'1','run_attempt':'1'};ah='c'*64;th='d'*64
        base={'api':'36','abi':'x86_64','fingerprint':'test-fixture','font_scale':1.,'renderer_profile':'test','hwui_renderer':'skiagl','gles_backend':'swiftshader','density_dpi':320}
        env={k:v for k,v in base.items() if k!='density_dpi'};env.update(theme='dark',density=2)
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder);browser=p/'browser';native=p/'native';out=p/'out'
            for d in (browser,native,out):d.mkdir()
            def write(path,obj):path.write_bytes(canonical(obj))
            def sha(path):return u.digest(path.read_bytes())
            w,h=spec['viewport'];ref=Image.new('RGB',(w,h),(3,4,5));ImageDraw.Draw(ref).rectangle((30,30,80,80),fill=(200,30,50));ref.save(browser/(key+'.png'))
            raw=Image.new('RGB',(2*w,2*h+20),(100,90,80));ImageDraw.Draw(raw).rectangle((100,100,200,200),fill=(12,34,56));raw.save(native/(key+'.png'))
            write(browser/(key+'.json'),{'components':contract['semantics'][key]['components']})
            geom={'case':key,'source':identity['source_sha'],'fixture':spec['fixture'],'journey_steps':len(spec['steps']),'theme':'dark','density':2,'insets_px':[0,10,0,10],'environment':env,'components':[{'id':'actual-native-test-view'}]}
            write(native/(key+'.json'),geom)
            receipt={**identity,'case':key,'fixture':spec['fixture'],'apk_sha256':ah,'test_apk_sha256':th,'spec_sha256':u.digest(canonical(spec)),'geometry_sha256':sha(native/(key+'.json')),'png_sha256':sha(native/(key+'.png')),'journey_steps':len(spec['steps']),'status':'PASS_CANDIDATE_INSTRUMENTATION'}
            write(native/(key+'-receipt.json'),receipt)
            args=(u.ROOT,key,spec,browser,native,identity,ah,th,out,base)
            result=verify_candidate_case(*args)
            self.assertEqual(result['status'],'CANDIDATE_ONLY_NOT_ADMITTED')
            self.assertEqual(result['visual_approval'],'PENDING');self.assertIsNotNone(result['semantic_error']);self.assertFalse(all(r['within_prospective_limits'] for r in result['raster'].values()))
            write(native/(key+'-receipt.json'),{**receipt,'status':'PASS_INSTRUMENTATION'})
            with self.assertRaisesRegex(ValueError,'identity drift'):verify_candidate_case(*args)
            write(native/(key+'-receipt.json'),receipt)
            with self.assertRaisesRegex(ValueError,'environment drift'):verify_candidate_case(*args[:-1],{**base,'fingerprint':'foreign'})
            raw.putpixel((0,0),(1,2,3));raw.save(native/(key+'.png'))
            with self.assertRaisesRegex(ValueError,'identity drift'):verify_candidate_case(*args)

if __name__=='__main__':unittest.main()
