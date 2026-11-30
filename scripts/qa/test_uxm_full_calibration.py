"""F08 failure, viewport and restoration controls; no emulator or approval claims."""
import io
from contextlib import redirect_stderr, redirect_stdout, ExitStack
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import native_smoke as n
import uxm_full_calibration as c

IDENT={'source_sha':'a'*40,'source_tree':'b'*40,'run_id':'1','run_attempt':'1'}
APP='c'*64
TEST='d'*64
ORIGINAL=('1080x2400','780x1688')
INITIAL={'source':'a'*40,'hardware_accelerated':True,'density':2,'screen_px':[780,1688],'insets_px':[0,90,0,48]}
MEASURED={**INITIAL,'screen_px':[640,1578]}

class FullInstrumentationTests(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory();self.addCleanup(folder.cleanup);self.root=Path(folder.name)
        self.stack=ExitStack();self.addCleanup(self.stack.close)
        self.clear=self.stack.enter_context(patch.object(n,'clear_failure_checkpoint'))
        self.query=self.stack.enter_context(patch.object(n,'failure_checkpoint'))
        self.run=self.stack.enter_context(patch.object(c.subprocess,'run'))
        self.err=self.stack.enter_context(redirect_stderr(io.StringIO()))
        self.stack.enter_context(redirect_stdout(io.StringIO()))
    def capture(self,method='fullComposition',case='dark-320',repeat='first',restoring=False):
        return c.instrument(method,self.root,IDENT,APP,TEST,case,repeat,restoring)
    def test_exact_success(self):
        klass=c.TEST[:-1];method='fullComposition'
        output=''.join(f'INSTRUMENTATION_STATUS: class={klass}\nINSTRUMENTATION_STATUS: test={method}\nINSTRUMENTATION_STATUS_CODE: {code}\n' for code in (1,0))+'OK (1 test)\nINSTRUMENTATION_CODE: -1\n'
        self.run.return_value=subprocess.CompletedProcess([],0,output,'')
        self.capture();self.clear.assert_called_once();self.query.assert_not_called();self.assertEqual(list(self.root.iterdir()),[])
    def test_failed_assertion_preserves_exact_safe_checkpoint(self):
        secret='raw UI or account text not permitted'
        self.run.return_value=subprocess.CompletedProcess([],0,'INSTRUMENTATION_STATUS_CODE: -2\n'+secret+'\nINSTRUMENTATION_CODE: -1\n','')
        cause={'schema':'hooklab.qa.failure.v1','source':'a'*40,'test':'fullComposition','phase':'FULL_COMPOSITION_GEOMETRY','exception_classes':['java.lang.AssertionError'],'accessibility_checks':[],'source_frames':[]}
        self.query.return_value=cause
        with self.assertRaisesRegex(ValueError,'TEST_FAILED fullComposition dark-320'):self.capture()
        r=c.read(self.root/'failure.json');self.assertEqual(r['cause_checkpoint'],cause);self.assertEqual(r['status_codes'],[['STATUS_CODE',-2],['CODE',-1]]);self.assertEqual((r['case'],r['repeat']),('dark-320','first'));self.assertEqual((r['app_apk_sha256'],r['android_test_apk_sha256']),(APP,TEST));self.assertNotIn(secret,str(r));self.assertNotIn(secret,self.err.getvalue())
        self.query.assert_called_once_with('a'*40,c.TEST+'fullComposition',c.PHASES['fullComposition'])
    def test_missing_checkpoint_preserves_only_bound_linkage_metadata(self):
        klass=c.TEST[:-1];method='fullComposition';secret='private raw method description'
        start=f'INSTRUMENTATION_STATUS: class={klass}\nINSTRUMENTATION_STATUS: test={method}\nINSTRUMENTATION_STATUS_CODE: 1\n'
        failed=f'INSTRUMENTATION_STATUS: class={klass}\nINSTRUMENTATION_STATUS: test={method}\nINSTRUMENTATION_STATUS: stack=java.lang.AssertionError: CALIBRATION_PHASE_FULL_COMPOSITION_SPEC\nCaused by: java.lang.NoSuchMethodError: {secret}\nINSTRUMENTATION_STATUS_CODE: -2\nINSTRUMENTATION_CODE: -1\n'
        self.query.return_value=None;self.run.return_value=subprocess.CompletedProcess([],0,start+failed,'')
        with self.assertRaisesRegex(ValueError,'TEST_FAILED'):self.capture()
        row=c.read(self.root/'failure.json');self.assertIsNone(row['cause_checkpoint']);self.assertEqual(row['stack_witness'],{'phase':'FULL_COMPOSITION_SPEC','linkage_classes':['java.lang.NoSuchMethodError']});self.assertNotIn(secret,str(row));self.assertNotIn(secret,self.err.getvalue())
        self.assertIsNone(c.failure_stack_witness(start+failed.replace('test=fullComposition','test=wrong'),'fullComposition'))
        self.assertIsNone(c.failure_stack_witness(start+failed.replace('FULL_COMPOSITION_SPEC','OTHER').replace('NoSuchMethodError','RuntimeException'),'fullComposition'))
    def test_api36_fixture_readers_do_not_use_api361_read_string(self):
        source=Path(__file__).resolve().parents[2]/'app/src/androidTest/java'
        paths=list(source.rglob('*.java'))
        self.assertTrue(paths)
        for f in paths:
            with self.subTest(path=f.name):
                self.assertNotRegex(f.read_text(),r'\bFiles\s*\.\s*(?:readString|writeString)\s*\(')
        for name,fixture in [('UxmPlatformCalibrationTest.java','full-spec.json'),('UxmJourneyTest.java','case.json')]:
            text=next(source.rglob(name)).read_text();self.assertIn(fixture,text);self.assertIn('QaFixtureInput.readUtf8(',text)
        self.assertIn('Files.readAllBytes(',next(source.rglob('QaFixtureInput.java')).read_text())
        text=next(source.rglob('UxmPlatformCalibrationTest.java')).read_text()
        self.assertEqual(text.count('catch(Exception|AssertionError|LinkageError failure)'),2)
    def test_timeout_and_restore_failure_are_separate(self):
        self.run.side_effect=subprocess.TimeoutExpired(['adb'],240,output=b'INSTRUMENTATION_STATUS_CODE: 1\nsecret\n')
        self.query.return_value=None
        with self.assertRaisesRegex(ValueError,'TIMEOUT fullComposition'):self.capture()
        first=(self.root/'failure.json').read_bytes()
        with self.assertRaisesRegex(ValueError,'TIMEOUT fullViewportWitness'):self.capture('fullViewportWitness','restore',None,True)
        self.assertEqual(first,(self.root/'failure.json').read_bytes());self.assertTrue((self.root/'restoration-instrumentation-failure.json').is_file());self.assertNotIn('secret',self.err.getvalue())
    def test_checkpoint_clear_refusal_never_reads_stale_checkpoint(self):
        self.clear.side_effect=OSError('unavailable')
        with self.assertRaisesRegex(ValueError,'CHECKPOINT_CLEAR_FAILED'):self.capture()
        self.run.assert_not_called();self.query.assert_not_called();self.assertIsNone(c.read(self.root/'failure.json')['cause_checkpoint'])
    def test_unknown_case_or_method_refused_before_adb(self):
        for method,case,repeat in [('wrong','dark-320','first'),('fullComposition','wrong','first'),('fullComposition','dark-320','third')]:
            with self.subTest(method=method,case=case,repeat=repeat),self.assertRaises(ValueError):self.capture(method,case,repeat)
        self.clear.assert_not_called();self.run.assert_not_called()

class RestorationTests(unittest.TestCase):
    def test_original_size_restored_even_if_capture_fails(self):
        for fail_restore in (False,True):
            with self.subTest(fail_restore=fail_restore),tempfile.TemporaryDirectory() as temp,ExitStack() as st:
                out=Path(temp)/'native';st.enter_context(redirect_stderr(io.StringIO()));st.enter_context(redirect_stdout(io.StringIO()))
                for name in ('guard','installed_digest'):
                    st.enter_context(patch.object(n,name))
                st.enter_context(patch.object(n,'expected_identity',return_value=IDENT));st.enter_context(patch.object(n,'one',side_effect=['app','test']));st.enter_context(patch.object(n,'digest',side_effect=[APP,TEST]));adb=st.enter_context(patch.object(n,'adb'))
                display=st.enter_context(patch.object(c,'display_size',side_effect=[ORIGINAL,('wrong','wrong') if fail_restore else ORIGINAL]));st.enter_context(patch.object(c,'probe',return_value=INITIAL));st.enter_context(patch.object(c,'configure_viewport',return_value=MEASURED))
                spec=c.canonical({'width':320,'height':720,'theme':'dark','screen_px':[640,1578],'insets_px':[0,90,0,48]})
                run=st.enter_context(patch.object(c.subprocess,'run'));st.enter_context(patch.object(c,'pull',return_value=spec));st.enter_context(patch.object(c,'instrument',side_effect=ValueError('original fixture failure')))
                with self.assertRaisesRegex(ValueError,'original fixture failure'):c.native(out)
                self.assertEqual(run.call_args.kwargs['input'],spec);adb.assert_any_call('shell','wm','size',ORIGINAL[1]);self.assertEqual(display.call_count,2)
                self.assertTrue((out/'original.json').exists());self.assertFalse((out/'binding.json').exists());self.assertEqual((out/'restoration-failure.json').exists(),fail_restore)
                if not fail_restore:self.assertEqual(c.read(out/'original.json'),c.read(out/'restored.json'))
    def test_configure_viewport_uses_actual_insets_and_fails_on_drift(self):
        second={**MEASURED,'insets_px':[0,92,0,48]};third={**second,'screen_px':[640,1580]}
        with patch.object(n,'adb') as adb,patch.object(c,'probe',side_effect=[INITIAL,second,third]):
            self.assertEqual(c.configure_viewport([320,720],Path('.'),IDENT,APP,TEST,'dark-320'),third)
            self.assertEqual([x.args for x in adb.call_args_list],[('shell','wm','size','640x1578'),('shell','wm','size','640x1580')])
        with patch.object(n,'adb'),patch.object(c,'probe',return_value=INITIAL),self.assertRaisesRegex(ValueError,'viewport mismatch'):
            c.configure_viewport([320,720],Path('.'),IDENT,APP,TEST,'dark-320')
    def test_admitted_journey_passes_source_bound_viewport_arguments_and_restores(self):
        import uxm_native as journey
        case={'fixture':'disconnected-debug','viewport':[320,720],'steps':[{'op':'back'}]}
        for restore_ok in (True,False):
            with self.subTest(restore_ok=restore_ok),tempfile.TemporaryDirectory() as temp,ExitStack() as st:
                out=Path(temp)/'native';st.enter_context(redirect_stderr(io.StringIO()));st.enter_context(redirect_stdout(io.StringIO()))
                st.enter_context(patch.object(journey.u,'validate',return_value={'activation':{'native_cases':{'home':case}}}))
                for name in ('guard','installed_digest'):st.enter_context(patch.object(n,name))
                st.enter_context(patch.object(n,'expected_identity',return_value=IDENT));st.enter_context(patch.object(n,'one',side_effect=['app','test']));st.enter_context(patch.object(n,'digest',side_effect=[APP,TEST,'e'*64]));adb=st.enter_context(patch.object(n,'adb'))
                st.enter_context(patch.object(journey,'instrument'));st.enter_context(patch.object(journey,'pull',side_effect=lambda name,path:path.write_text('{"source":"'+'a'*40+'"}')))
                st.enter_context(patch.object(journey,'stage_spec',side_effect=ValueError('primary journey failure')))
                st.enter_context(patch.object(c,'display_size',side_effect=[ORIGINAL,('1080x2400','640x1578'),ORIGINAL if restore_ok else ('wrong','wrong')]))
                probes=st.enter_context(patch.object(c,'probe',return_value=INITIAL));configure=st.enter_context(patch.object(c,'configure_viewport',return_value=MEASURED))
                with self.assertRaisesRegex(ValueError,'primary journey failure'):journey.capture(out)
                configure.assert_called_once_with([320,720],out,IDENT,APP,TEST,'journey:home')
                probes.assert_any_call(out,IDENT,APP,TEST,'initial');adb.assert_any_call('shell','wm','size',ORIGINAL[1])
                if restore_ok:probes.assert_any_call(out,IDENT,APP,TEST,'restore',restoring=True);self.assertFalse((out/'journey-restoration-failure.json').exists())
                else:self.assertTrue(c.read(out/'journey-restoration-failure.json')['primary_failure'])
    def test_failure_evidence_cannot_be_admitted(self):
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp);(p/'failure.json').write_text('{}')
            with self.assertRaisesRegex(ValueError,'roster/failure drift'):c.native_records(p,IDENT)

class PurePlacementTests(unittest.TestCase):
    def test_actual_api_compatible_utf8_reader(self):
        if not shutil.which('javac') or not shutil.which('java'):self.skipTest('JDK unavailable; hosted Android compile remains mandatory')
        source=Path(__file__).resolve().parents[2]/'app/src/androidTest/java/com/mikeyphw/hooklab/qa/QaFixtureInput.java'
        harness=r'''package com.mikeyphw.hooklab.qa;
import java.io.File;
import java.nio.file.Files;
import java.nio.charset.StandardCharsets;
import java.nio.charset.CharacterCodingException;
final class InputProbe {
    public static void main(String[] args) throws Exception {
        File input=new File(args[0]);
        String expected="{\"theme\":\"escuro\u00e9\"}\n";
        Files.write(input.toPath(),expected.getBytes(StandardCharsets.UTF_8));
        if(!QaFixtureInput.readUtf8(input).equals(expected))throw new AssertionError("UTF-8 fixture changed");
        Files.write(input.toPath(),new byte[]{(byte)0xc3,(byte)0x28});
        try{QaFixtureInput.readUtf8(input);throw new AssertionError("Malformed fixture accepted");}catch(CharacterCodingException good){}
        Files.delete(input.toPath());
        try{QaFixtureInput.readUtf8(input);throw new AssertionError("Missing fixture accepted");}catch(java.io.IOException good){}
    }
}'''
        with tempfile.TemporaryDirectory() as temp:
            h=Path(temp)/'InputProbe.java';h.write_text(harness)
            subprocess.run(['javac','--release','8','-Xlint:all,-options','-Werror','-d',temp,str(source),str(h)],check=True,capture_output=True,timeout=30)
            subprocess.run(['java','-cp',temp,'com.mikeyphw.hooklab.qa.InputProbe',str(Path(temp)/'fixture.json')],check=True,capture_output=True,timeout=30)
    def test_actual_java_placement_geometry(self):
        if not shutil.which('javac') or not shutil.which('java'):self.skipTest('JDK unavailable; hosted Android compile remains mandatory')
        source=Path(__file__).resolve().parents[2]/'app/src/androidTest/java/com/mikeyphw/hooklab/qa/FullViewportPlacement.java'
        harness='''package com.mikeyphw.hooklab.qa;
import java.util.Arrays;
final class PlacementProbe {
    static void eq(int[] a,int... b){if(!Arrays.equals(a,b))throw new AssertionError(Arrays.toString(a));}
    static void reject(Runnable r){try{r.run();throw new AssertionError("accepted clipped viewport");}catch(IllegalArgumentException good){}}
    public static void main(String[] args){
        int[] bounds=FullViewportPlacement.bounds(new int[]{640,1578},new int[]{0,90,0,48},640,1440);
        eq(bounds,0,90,640,1530);
        eq(FullViewportPlacement.margins(bounds,new int[]{0,0},new int[]{0,0,0,0},640,1578),0,90);
        eq(FullViewportPlacement.margins(bounds,new int[]{0,0},new int[]{0,90,0,48},640,1578),0,0);
        eq(FullViewportPlacement.margins(bounds,new int[]{0,90},new int[]{0,0,0,0},640,1440),0,0);
        reject(()->FullViewportPlacement.margins(bounds,new int[]{0,91},new int[]{0,0,0,0},640,1440));
        reject(()->FullViewportPlacement.margins(bounds,new int[]{0,0},new int[]{0,0,0,49},640,1578));
        reject(()->FullViewportPlacement.bounds(new int[]{640,1578},new int[]{0,90,0,49},640,1440));
        reject(()->FullViewportPlacement.bounds(new int[]{640,1578},new int[]{0,-1,0,48},640,1440));
        int[] rail=FullViewportPlacement.bounds(new int[]{2088,1826},new int[]{40,90,0,48},2048,1688);
        eq(FullViewportPlacement.margins(rail,new int[]{0,0},new int[]{40,0,0,0},2088,1826),0,90);
    }
}'''
        with tempfile.TemporaryDirectory() as temp:
            h=Path(temp)/'PlacementProbe.java';h.write_text(harness)
            subprocess.run(['javac','-Xlint:all','-Werror','-d',temp,str(source),str(h)],check=True,capture_output=True,timeout=30)
            subprocess.run(['java','-cp',temp,'com.mikeyphw.hooklab.qa.PlacementProbe'],check=True,capture_output=True,timeout=30)

class HostDependencyBoundaryTests(unittest.TestCase):
    def test_native_suite_without_playwright(self):
        import sys
        script = r"""
import importlib.abc, sys, unittest
from pathlib import Path
import tempfile
class HostedOnly(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split('.')[0] == 'playwright':
            raise ModuleNotFoundError('hosted-only Playwright blocked', name=fullname)
sys.meta_path.insert(0, HostedOnly())
import uxm_reference as reference
import uxm_f07 as prospective
import uxm_full_calibration as full
import test_uxm_full_calibration as tests
assert reference.COLLECT and prospective.RASTER_ARGS and full.CASES
assert not any(x == 'playwright' or x.startswith('playwright.') for x in sys.modules)
with tempfile.TemporaryDirectory() as folder:
    out = Path(folder) / 'not-created'
    for acquire in (reference.capture, prospective.capture, full.browser):
        try:
            acquire(out)
        except ModuleNotFoundError as exc:
            assert exc.name.startswith('playwright'), exc
        else:
            raise AssertionError('browser acquisition silently accepted missing Playwright')
        assert not out.exists()
suite = unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromTestCase(cls) for cls in (tests.FullInstrumentationTests, tests.RestorationTests, tests.PurePlacementTests))
result = unittest.TextTestRunner(verbosity=2).run(suite)
assert result.wasSuccessful() and result.testsRun == 13
print('NATIVE_WITHOUT_PLAYWRIGHT_PASS', flush=True)
"""
        run = subprocess.run([sys.executable, '-B', '-c', script], cwd=Path(__file__).resolve().parent,
                             capture_output=True, text=True, timeout=120)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertIn('NATIVE_WITHOUT_PLAYWRIGHT_PASS', run.stdout)

if __name__=='__main__':unittest.main()
