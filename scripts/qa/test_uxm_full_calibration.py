"""F08 failure, viewport and restoration controls; no emulator or approval claims."""
import io
import shutil
import subprocess
import tempfile
import unittest
from contextlib import ExitStack, redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

import native_smoke as n
import uxm_full_calibration as c

IDENT={'source_sha':'a'*40,'source_tree':'b'*40,'run_id':'1','run_attempt':'1'}
APP='c'*64
TEST='d'*64
ORIGINAL=('1080x2400','780x1688')
INITIAL={'source':'a'*40,'hardware_accelerated':True,'density':2,'screen_px':[780,1688],'insets_px':[0,90,0,48],'rotation':0}
MEASURED={**INITIAL,'screen_px':[640,1578]}
FREE={'mode':'free','accelerometer':'1','user':'0'}
PORTRAIT=c.locked_state(0)
LANDSCAPE=c.locked_state(1)
SNAPSHOT={'size':list(ORIGINAL),'rotation_state':FREE,'viewport':INITIAL}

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
    def test_exact_runner_rotation_argument_and_passive_witnesses(self):
        def output(method):
            klass=c.TEST[:-1]
            return ''.join(f'INSTRUMENTATION_STATUS: class={klass}\nINSTRUMENTATION_STATUS: test={method}\nINSTRUMENTATION_STATUS_CODE: {code}\n' for code in (1,0))+'OK (1 test)\nINSTRUMENTATION_CODE: -1\n'
        for method,case,rotation in [('fullViewportWitness','dark-rail',1),('fullComposition','dark-rail',1),('fullComposition','dark-320',0),('fullViewportWitness','initial',None),('fullViewportWitness','restore',None),('fullViewportWitness','journey:rail',1)]:
            with self.subTest(method=method,case=case):
                self.run.return_value=subprocess.CompletedProcess([],0,output(method),'')
                c.instrument(method,self.root,IDENT,APP,TEST,case,rotation=rotation)
                argv=self.run.call_args.args[0]
                if rotation is None:self.assertNotIn('uxm_calibration_rotation',argv)
                else:self.assertEqual(argv[-4:-1],['-e','uxm_calibration_rotation',str(rotation)])
        for case,rotation in [('initial',0),('restore',1),('dark-rail',0),('journey:rail',None),('dark-320',True)]:
            with self.subTest(case=case,rotation=rotation),self.assertRaises(ValueError):
                c.instrument('fullViewportWitness',self.root,IDENT,APP,TEST,case,rotation=rotation)
    def test_java_runner_freezes_before_launch_and_observes_real_viewport(self):
        source=Path(__file__).resolve().parents[2]/'app/src/androidTest/java/com/mikeyphw/hooklab/qa'
        java=(source/'UxmPlatformCalibrationTest.java').read_text()
        self.assertIn('getUiAutomation().setRotation(rotation==1',java)
        self.assertIn('ROTATION_FREEZE_90:android.app.UiAutomation.ROTATION_FREEZE_0',java)
        self.assertIn('if(rotation==-1)return;',java)
        self.assertIn('display.getRotation()==rotation',java)
        self.assertIn('size.x==screen[0]&&size.y==screen[1]',java)
        self.assertIn('if(stable>=2)return',java)
        for method,launch,ready in [('fullViewportWitness','FULL_VIEWPORT_LAUNCH','FULL_VIEWPORT_ORIENTATION_READY'),('captureFullComposition','FULL_COMPOSITION_LAUNCH','FULL_COMPOSITION_ORIENTATION_READY')]:
            body=java[java.index('void '+method+'('):]
            self.assertLess(body.index('prepareCalibrationOrientation(rotation)'),body.index('phase="'+launch+'"'))
            self.assertLess(body.index('phase="'+ready+'"'),body.index('UxmM04RepositoryCandidateTest.viewportFrame(s)' if method=='fullViewportWitness' else 'frame(s)'))
        journey=(source/'UxmJourneyTest.java').read_text().split('void admittedJourney()',1)[1]
        self.assertLess(journey.index('prepareCalibrationOrientation(rotation)'),journey.index('ActivityScenario.launch'))
        self.assertLess(journey.index('awaitCalibrationOrientation'),journey.index('execute(s,'))
    def test_admitted_journey_driver_passes_exact_orientation(self):
        import uxm_native as journey
        self.run.return_value=subprocess.CompletedProcess([],0,'','')
        with patch.object(n,'parse_instrumentation'):
            journey.instrument('admittedJourney',1)
            self.assertEqual(self.run.call_args.args[0][-4:-1],['-e','uxm_calibration_rotation','1'])
            journey.instrument('foundationWitness');self.assertNotIn('uxm_calibration_rotation',self.run.call_args.args[0])
            for method,rotation in [('admittedJourney',None),('admittedJourney',2),('catalogPredicates',1)]:
                with self.assertRaises(ValueError):journey.instrument(method,rotation)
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
        original, workspace = text.split('private static boolean workspaceControl',1)
        guard='catch(Exception|AssertionError|LinkageError failure)'
        self.assertEqual(original.count(guard),5)
        for method in ("m03CandidatePerformance","m03CandidateDraftStage","m03CandidateDraftRestore"):
            body=original.split("@Test public void "+method+"()",1)[1].split("@Test",1)[0]
            self.assertEqual(body.count(guard),1)
            self.assertIn('QaFailureEvidence.record(app(),"'+method+'",phase,failure)',body)
        legacy_workspace, candidate = workspace.split('@Test public void m02CandidatePerformance()',1)
        for method, body in [('workspacePerformance',legacy_workspace),('m02CandidatePerformance',candidate)]:
            with self.subTest(method=method):
                self.assertEqual(body.count(guard),2)
                self.assertIn('catch(Exception|AssertionError|LinkageError cleanup)',body)
                self.assertIn('primary.addSuppressed(cleanup)',body)
                self.assertIn('QaFailureEvidence.record(app(),"'+method+'",phase,failure)',body)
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
    def setUp(self):
        sleeper=patch.object(c.time,'sleep');sleeper.start();self.addCleanup(sleeper.stop)
    def test_original_size_restored_even_if_capture_fails(self):
        for fail_restore in (False,True):
            with self.subTest(fail_restore=fail_restore),tempfile.TemporaryDirectory() as temp,ExitStack() as st:
                out=Path(temp)/'native';st.enter_context(redirect_stderr(io.StringIO()));st.enter_context(redirect_stdout(io.StringIO()))
                for name in ('guard','installed_digest'):
                    st.enter_context(patch.object(n,name))
                st.enter_context(patch.object(n,'expected_identity',return_value=IDENT));st.enter_context(patch.object(n,'one',side_effect=['app','test']));st.enter_context(patch.object(n,'digest',side_effect=[APP,TEST]));adb=st.enter_context(patch.object(n,'adb'))
                display=st.enter_context(patch.object(c,'display_size',return_value=('wrong','wrong') if fail_restore else ORIGINAL));st.enter_context(patch.object(c,'display_snapshot',return_value=SNAPSHOT));st.enter_context(patch.object(c,'probe',return_value=INITIAL));st.enter_context(patch.object(c,'configure_viewport',return_value=MEASURED));st.enter_context(patch.object(c,'set_rotation'));st.enter_context(patch.object(c,'rotation_state',return_value=FREE))
                spec=c.canonical({'width':320,'height':720,'theme':'dark','screen_px':[640,1578],'insets_px':[0,90,0,48],'rotation':0})
                run=st.enter_context(patch.object(c.subprocess,'run'));st.enter_context(patch.object(c,'pull',return_value=spec));st.enter_context(patch.object(c,'instrument',side_effect=ValueError('original fixture failure')))
                with self.assertRaisesRegex(ValueError,'original fixture failure'):c.native(out)
                self.assertEqual(run.call_args.kwargs['input'],spec);adb.assert_any_call('shell','wm','size',ORIGINAL[1]);self.assertEqual(display.call_count,1 if fail_restore else 6)
                self.assertTrue((out/'original.json').exists());self.assertFalse((out/'binding.json').exists());self.assertEqual((out/'restoration-failure.json').exists(),fail_restore)
                if not fail_restore:self.assertEqual(c.read(out/'original.json'),c.read(out/'restored.json'))
    def test_configure_viewport_uses_actual_insets_and_fails_on_drift(self):
        second={**MEASURED,'insets_px':[0,92,0,48]};third={**second,'screen_px':[640,1580]}
        with tempfile.TemporaryDirectory() as temp, patch.object(n,'adb') as adb,patch.object(c,'probe',side_effect=[INITIAL,second,third]),patch.object(c,'set_rotation'),patch.object(c,'rotation_state',return_value=PORTRAIT),patch.object(c,'display_size',side_effect=[('1080x2400','640x1578'),('1080x2400','640x1580')]):
            self.assertEqual(c.configure_viewport([320,720],Path(temp),IDENT,APP,TEST,'dark-320'),third)
            self.assertEqual([x.args for x in adb.call_args_list],[('shell','wm','size','640x1578'),('shell','wm','size','640x1580')])
        with tempfile.TemporaryDirectory() as temp,patch.object(n,'adb'),patch.object(c,'probe',return_value=INITIAL),patch.object(c,'set_rotation'),patch.object(c,'rotation_state',return_value=PORTRAIT),patch.object(c,'display_size',return_value=ORIGINAL),redirect_stderr(io.StringIO()):
            with self.assertRaisesRegex(ValueError,'viewport mismatch'):c.configure_viewport([320,720],Path(temp),IDENT,APP,TEST,'dark-320')
            report=c.read(Path(temp)/'viewport-failure.json');self.assertEqual(len(report['observations']),3);self.assertEqual(report['status'],'FAILED_NOT_APPROVAL');self.assertEqual(report['source_sha'],IDENT['source_sha'])
    def test_hosted_tablet_one_pixel_converges_on_fourth_correction(self):
        # Replay three actual observations; fourth is a controlled fixture.
        values=[(786,1845,93,48),(1680,2141,114,48),(1680,2162,115,64),(1680,2179,116,64),(1680,2180,116,64)]
        witnesses=[{**INITIAL,'screen_px':[w,h],'insets_px':[0,t,0,b]} for w,h,t,b in values]
        with tempfile.TemporaryDirectory() as temp,patch.object(n,'adb') as adb,patch.object(c,'probe',side_effect=witnesses),patch.object(c,'set_rotation'),patch.object(c,'rotation_state',return_value=PORTRAIT),patch.object(c,'display_size',side_effect=[('1080x2400',f'{w}x{h}') for w,h,_,_ in values[1:]]):
            self.assertEqual(c.configure_viewport([840,1000],Path(temp),IDENT,APP,TEST,'workspace-chatgpt-tablet'),witnesses[-1]);self.assertEqual(adb.call_count,4);adb.assert_called_with('shell','wm','size','1680x2180')
    def test_nonconverging_insets_stop_at_bound(self):
        initial={**INITIAL,'screen_px':[1680,2180],'insets_px':[0,116,0,64]}
        values=[{**initial,'screen_px':[1680,2180+i%2],'insets_px':[0,117-i%2,0,64]} for i in range(c.VIEWPORT_CORRECTION_ATTEMPTS)]
        with tempfile.TemporaryDirectory() as temp,patch.object(n,'adb') as adb,patch.object(c,'probe',side_effect=[initial,*values]),patch.object(c,'set_rotation'),patch.object(c,'rotation_state',return_value=PORTRAIT),patch.object(c,'display_size',side_effect=[('1080x2400',f"1680x{v['screen_px'][1]}") for v in values]),redirect_stderr(io.StringIO()):
            with self.assertRaisesRegex(ValueError,'viewport mismatch'):c.configure_viewport([840,1000],Path(temp),IDENT,APP,TEST,'fixture')
            self.assertEqual(adb.call_count,c.VIEWPORT_CORRECTION_ATTEMPTS);self.assertEqual(len(c.read(Path(temp)/'viewport-failure.json')['observations']),c.VIEWPORT_CORRECTION_ATTEMPTS)
    def test_rail_requires_real_landscape_and_natural_display_override(self):
        first={**INITIAL,'screen_px':[2048,1688],'insets_px':[40,90,48,0],'rotation':1}
        second={**first,'screen_px':[2136,1778],'insets_px':[40,92,48,0]}
        third={**second,'screen_px':[2136,1780]}
        with tempfile.TemporaryDirectory() as temp,patch.object(n,'adb') as adb,patch.object(c,'probe',side_effect=[first,second,third]),patch.object(c,'set_rotation') as rotation,patch.object(c,'rotation_state',return_value=LANDSCAPE),patch.object(c,'display_size',side_effect=[('1080x2400','1778x2136'),('1080x2400','1780x2136')]):
            self.assertEqual(c.configure_viewport([1024,844],Path(temp),IDENT,APP,TEST,'dark-rail'),third)
            self.assertEqual([x.args for x in adb.call_args_list],[('shell','wm','size','1688x2048'),('shell','wm','size','1778x2136'),('shell','wm','size','1780x2136')]);self.assertEqual([x.args for x in rotation.call_args_list],[(LANDSCAPE,)]*3)
        # A portrait measurement must fail before attempting measured correction.
        with tempfile.TemporaryDirectory() as temp,patch.object(n,'adb') as adb,patch.object(c,'probe',return_value=INITIAL),patch.object(c,'set_rotation'),patch.object(c,'rotation_state',return_value=LANDSCAPE),redirect_stderr(io.StringIO()):
            with self.assertRaisesRegex(ValueError,'orientation not measured'):c.configure_viewport([1024,844],Path(temp),IDENT,APP,TEST,'dark-rail')
            adb.assert_called_once_with('shell','wm','size','1688x2048');self.assertEqual(c.read(Path(temp)/'viewport-failure.json')['requested_rotation'],1)
    def test_post_runner_policy_drift_reasserts_only_after_correct_geometry(self):
        seed={**INITIAL,'screen_px':[2048,1688],'insets_px':[0,92,0,48],'rotation':1}
        final={**seed,'screen_px':[2048,1828]}
        with tempfile.TemporaryDirectory() as temp,patch.object(n,'adb') as adb,patch.object(c,'probe',side_effect=[seed,final]) as probe,patch.object(c,'set_rotation') as rot,patch.object(c,'rotation_state',side_effect=[PORTRAIT,LANDSCAPE,PORTRAIT,LANDSCAPE]),patch.object(c,'display_size',return_value=('1080x2400','1828x2048')):
            self.assertEqual(c.configure_viewport([1024,844],Path(temp),IDENT,APP,TEST,'dark-rail'),final)
            self.assertEqual([x.args for x in adb.call_args_list],[('shell','wm','size','1688x2048'),('shell','wm','size','1828x2048')]);self.assertEqual([x.args for x in rot.call_args_list],[(LANDSCAPE,)]*4)
            self.assertTrue(all(x.kwargs=={'rotation':1} for x in probe.call_args_list))
        with tempfile.TemporaryDirectory() as temp,patch.object(n,'adb'),patch.object(c,'probe',return_value=seed),patch.object(c,'set_rotation'),patch.object(c,'rotation_state',return_value=PORTRAIT),redirect_stderr(io.StringIO()):
            with self.assertRaisesRegex(ValueError,'policy not retained'):c.configure_viewport([1024,844],Path(temp),IDENT,APP,TEST,'dark-rail')
            record=c.read(Path(temp)/'viewport-failure.json');self.assertEqual(record['initial_viewport'],seed);self.assertEqual(record['initial_rotation'],PORTRAIT);self.assertEqual(record['seed_natural_size'],'1688x2048')
    def test_snapshot_and_restore_original_free_policy(self):
        with patch.object(c,'display_size',return_value=ORIGINAL),patch.object(c,'rotation_state',return_value=FREE),patch.object(c,'probe',return_value=INITIAL) as probe,patch.object(c,'set_rotation') as rot,patch.object(n,'adb') as adb:
            original=c.display_snapshot(Path('.'),IDENT,APP,TEST)
            self.assertEqual(original,SNAPSHOT);self.assertEqual(c.restore_display(original,Path('.'),IDENT,APP,TEST),SNAPSHOT)
            self.assertEqual([x.args for x in rot.call_args_list],[(PORTRAIT,),(FREE,)])
            adb.assert_called_once_with('shell','wm','size',ORIGINAL[1]);probe.assert_any_call(Path('.'),IDENT,APP,TEST,'restore',restoring=True);self.assertEqual(probe.call_count,4)
    def test_restore_attempts_original_rotation_even_if_size_restore_fails(self):
        with tempfile.TemporaryDirectory() as temp,patch.object(c,'set_rotation') as rot,patch.object(n,'adb',side_effect=OSError('size restore failed')),patch.object(c,'probe') as probe,redirect_stderr(io.StringIO()):
            with self.assertRaisesRegex(OSError,'size restore failed'):c.restore_display(SNAPSHOT,Path(temp),IDENT,APP,TEST)
            self.assertEqual(c.read(Path(temp)/'restoration-state.json')['failed_mutations'],['SIZE'])
            self.assertEqual([x.args for x in rot.call_args_list],[(PORTRAIT,),(FREE,)]);probe.assert_not_called()
    def test_rotation_lock_requires_two_exact_readbacks(self):
        with patch.object(n,'adb') as adb,patch.object(c,'rotation_state',side_effect=[FREE,LANDSCAPE,FREE,LANDSCAPE,LANDSCAPE]),patch.object(c.time,'sleep'):
            c.set_rotation(LANDSCAPE);self.assertEqual([x.args for x in adb.call_args_list],[('shell','settings','put','system','accelerometer_rotation','0'),('shell','settings','put','system','user_rotation','1'),('shell','wm','user-rotation','lock','1')])
        with patch.object(n,'adb') as adb,patch.object(c,'rotation_state',return_value=PORTRAIT),patch.object(c.time,'sleep'):
            with self.assertRaisesRegex(ValueError,'not stably confirmed'):c.set_rotation(LANDSCAPE)
            self.assertEqual(adb.call_count,6)
    def test_restore_absent_rotation_settings_as_absence_not_literal_null(self):
        absent={'mode':'free','accelerometer':'null','user':'null'}
        with patch.object(n,'adb') as adb,patch.object(c,'rotation_state',return_value=absent),patch.object(c.time,'sleep'):
            c.set_rotation(absent);self.assertEqual([x.args for x in adb.call_args_list],[('shell','wm','user-rotation','free'),('shell','settings','delete','system','accelerometer_rotation'),('shell','settings','delete','system','user_rotation')])
        with patch.object(n,'adb') as adb,patch.object(c,'rotation_state',return_value=FREE),patch.object(c.time,'sleep'):
            c.set_rotation(FREE);self.assertEqual(adb.call_args_list[-1].args,('shell','settings','put','system','user_rotation','0'))
        self.assertFalse(c.valid_rotation_state({'mode':'lock 1','accelerometer':'1','user':'1'}))
    def restore_model(self,viewport_sequence,fail_reset=False):
        """Model real WM transition: logical size and policy are independently read."""
        state={'size':ORIGINAL,'rotation':FREE};events=[]
        def adb(*args):
            value=args[-1];events.append(('size',value))
            if fail_reset and value=='reset':raise OSError('reset failed')
            state['size']=(ORIGINAL[0],None if value=='reset' else value)
        def rotate(value):events.append(('rotation',value));state['rotation']=value
        def probe(*args,**kwargs):
            if state['size'][1] is None:return {**INITIAL,'screen_px':[1080,2400]}
            return next(viewport_sequence)
        stack=ExitStack();stack.enter_context(patch.object(c,'set_rotation',side_effect=rotate));a=stack.enter_context(patch.object(n,'adb',side_effect=adb));stack.enter_context(patch.object(c,'display_size',side_effect=lambda:state['size']));stack.enter_context(patch.object(c,'rotation_state',side_effect=lambda:state['rotation']));w=stack.enter_context(patch.object(c,'probe',side_effect=probe));return stack,events,state,a,w
    def test_exact_restoration_refuses_changed_orientation_and_insets(self):
        for restored in ({**INITIAL,'rotation':1},{**INITIAL,'insets_px':[0,90,0,64]}):
            with self.subTest(restored=restored),tempfile.TemporaryDirectory() as temp,redirect_stderr(io.StringIO()),redirect_stdout(io.StringIO()):
                stack,_events,state,adb,probe=self.restore_model(iter([restored]*8))
                with stack,self.assertRaisesRegex(ValueError,'Measured display restoration failed'):c.restore_display(SNAPSHOT,Path(temp),IDENT,APP,TEST)
                report=c.read(Path(temp)/'restoration-state.json');self.assertEqual(report['observed_viewport'],restored);self.assertTrue(report['reset_attempted']);self.assertEqual(len(report['observations']),10);self.assertEqual(probe.call_count,10)
                self.assertEqual([x.args for x in adb.call_args_list],[('shell','wm','size',ORIGINAL[1]),('shell','wm','size','reset'),('shell','wm','size',ORIGINAL[1])]);self.assertEqual(state,{'size':ORIGINAL,'rotation':FREE})
    def test_observed_48_to_64_inset_transition_requires_two_exact_witnesses(self):
        wrong={**INITIAL,'insets_px':[0,90,0,64]}
        with tempfile.TemporaryDirectory() as temp,patch.object(c,'set_rotation'),patch.object(n,'adb') as adb,patch.object(c,'display_size',return_value=ORIGINAL),patch.object(c,'rotation_state',return_value=FREE),patch.object(c,'probe',side_effect=[wrong,wrong,INITIAL,INITIAL]) as probe,redirect_stdout(io.StringIO()):
            self.assertEqual(c.restore_display(SNAPSHOT,Path(temp),IDENT,APP,TEST),SNAPSHOT);self.assertEqual(probe.call_count,4);adb.assert_called_once_with('shell','wm','size',ORIGINAL[1]);self.assertEqual(list(Path(temp).iterdir()),[])
    def test_one_reset_then_exact_saved_geometry_and_policy(self):
        wrong={**INITIAL,'insets_px':[0,90,0,64]}
        with tempfile.TemporaryDirectory() as temp,redirect_stdout(io.StringIO()):
            stack,events,state,_adb,probe=self.restore_model(iter([wrong]*4+[INITIAL,INITIAL]))
            with stack:self.assertEqual(c.restore_display(SNAPSHOT,Path(temp),IDENT,APP,TEST),SNAPSHOT)
            self.assertEqual(probe.call_count,8);self.assertEqual(events,[('size',ORIGINAL[1]),('rotation',PORTRAIT),('rotation',FREE),('size','reset'),('rotation',PORTRAIT),('size',ORIGINAL[1]),('rotation',PORTRAIT),('rotation',FREE)]);self.assertEqual(state,{'size':ORIGINAL,'rotation':FREE})
    def test_reset_failure_still_restores_saved_override_and_rotation(self):
        wrong={**INITIAL,'insets_px':[0,90,0,64]}
        with tempfile.TemporaryDirectory() as temp,redirect_stderr(io.StringIO()),redirect_stdout(io.StringIO()):
            stack,_events,state,adb,_probe=self.restore_model(iter([wrong]*4),fail_reset=True)
            with stack,self.assertRaisesRegex(OSError,'reset failed'):c.restore_display(SNAPSHOT,Path(temp),IDENT,APP,TEST)
            self.assertEqual(adb.call_args_list[-1].args,('shell','wm','size',ORIGINAL[1]));self.assertEqual(state,{'size':ORIGINAL,'rotation':FREE});self.assertEqual(c.read(Path(temp)/'restoration-state.json')['failed_mutations'],['RESET_SIZE'])
    def test_physical_reset_witness_failure_preserves_saved_state(self):
        wrong={**INITIAL,'insets_px':[0,90,0,64]}
        with tempfile.TemporaryDirectory() as temp,redirect_stderr(io.StringIO()),redirect_stdout(io.StringIO()):
            stack,_events,state,_adb,probe=self.restore_model(iter([wrong]*4))
            original_probe=probe.side_effect
            def failure(*args,**kwargs):
                if state['size'][1] is None:raise ValueError('physical witness refused')
                return original_probe(*args,**kwargs)
            probe.side_effect=failure
            with stack,self.assertRaisesRegex(ValueError,'physical witness refused'):c.restore_display(SNAPSHOT,Path(temp),IDENT,APP,TEST)
            self.assertEqual(state,{'size':ORIGINAL,'rotation':FREE});self.assertEqual(c.read(Path(temp)/'restoration-state.json')['failed_mutations'],['RESET_WITNESS'])
    def test_restore_does_not_retry_failed_instrumentation_or_changed_policy(self):
        for changed in (False,True):
            with self.subTest(changed=changed),tempfile.TemporaryDirectory() as temp,patch.object(c,'set_rotation'),patch.object(n,'adb') as adb,patch.object(c,'display_size',return_value=ORIGINAL),patch.object(c,'rotation_state',side_effect=[FREE,LANDSCAPE] if changed else None,return_value=FREE),patch.object(c,'probe',side_effect=ValueError('test refused')) as probe,redirect_stderr(io.StringIO()):
                with self.assertRaises(ValueError):c.restore_display(SNAPSHOT,Path(temp),IDENT,APP,TEST)
                self.assertEqual(probe.call_count,0 if changed else 1);self.assertEqual(adb.call_count,1);self.assertFalse(c.read(Path(temp)/'restoration-state.json')['reset_attempted'])
    def test_initial_witness_is_stable_and_never_mutates(self):
        wrong={**INITIAL,'insets_px':[0,90,0,64]}
        with patch.object(c,'display_size',return_value=ORIGINAL),patch.object(c,'rotation_state',return_value=FREE),patch.object(c,'probe',side_effect=[wrong,INITIAL,INITIAL]) as probe,patch.object(n,'adb') as adb:
            self.assertEqual(c.display_snapshot(Path('.'),IDENT,APP,TEST),SNAPSHOT);self.assertEqual(probe.call_count,3);adb.assert_not_called()
        with patch.object(c,'display_size',return_value=ORIGINAL),patch.object(c,'rotation_state',return_value=FREE),patch.object(c,'probe',side_effect=[INITIAL,wrong,INITIAL,wrong]),patch.object(n,'adb') as adb:
            with self.assertRaisesRegex(ValueError,'did not settle'):c.display_snapshot(Path('.'),IDENT,APP,TEST)
            adb.assert_not_called()
    def test_no_override_does_not_invent_a_recovery_size(self):
        physical=('780x1688',None);original={**SNAPSHOT,'size':list(physical)};wrong={**INITIAL,'insets_px':[0,90,0,64]}
        with tempfile.TemporaryDirectory() as temp,patch.object(c,'set_rotation'),patch.object(n,'adb') as adb,patch.object(c,'display_size',return_value=physical),patch.object(c,'rotation_state',return_value=FREE),patch.object(c,'probe',return_value=wrong),redirect_stderr(io.StringIO()):
            with self.assertRaisesRegex(ValueError,'Measured display restoration failed'):c.restore_display(original,Path(temp),IDENT,APP,TEST)
            adb.assert_called_once_with('shell','wm','size','reset');self.assertFalse(c.read(Path(temp)/'restoration-state.json')['reset_attempted'])
    def test_locked_landscape_restore_uses_original_rotation_and_natural_size(self):
        original={'size':list(ORIGINAL),'rotation_state':LANDSCAPE,'viewport':{**INITIAL,'screen_px':[1688,780],'rotation':1}}
        with patch.object(c,'set_rotation') as rot,patch.object(n,'adb') as adb,patch.object(c,'display_size',return_value=ORIGINAL),patch.object(c,'rotation_state',return_value=LANDSCAPE),patch.object(c,'probe',return_value=original['viewport']):
            self.assertEqual(c.restore_display(original,Path('.'),IDENT,APP,TEST),original);self.assertEqual([x.args for x in rot.call_args_list],[(LANDSCAPE,),(LANDSCAPE,)]);adb.assert_called_once_with('shell','wm','size',ORIGINAL[1])
    def test_admitted_journey_passes_source_bound_viewport_arguments_and_restores(self):
        import uxm_native as journey
        case={'fixture':'disconnected-debug','viewport':[320,720],'steps':[{'op':'back'}]}
        for restore_ok in (True,False):
            with self.subTest(restore_ok=restore_ok),tempfile.TemporaryDirectory() as temp,ExitStack() as st:
                out=Path(temp)/'native';st.enter_context(redirect_stderr(io.StringIO()));st.enter_context(redirect_stdout(io.StringIO()))
                st.enter_context(patch.object(journey.u,'validate',return_value={'activation':{'native_cases':{'home':case}}}))
                for name in ('guard','installed_digest'):st.enter_context(patch.object(n,name))
                st.enter_context(patch.object(n,'expected_identity',return_value=IDENT));st.enter_context(patch.object(n,'one',side_effect=['app','test']));st.enter_context(patch.object(n,'digest',side_effect=[APP,TEST,'e'*64]));st.enter_context(patch.object(n,'adb'))
                st.enter_context(patch.object(journey,'instrument'));st.enter_context(patch.object(journey,'pull',side_effect=lambda name,path:path.write_text('{"source":"'+'a'*40+'"}')))
                st.enter_context(patch('uxm_catalog_update_fixture.stage'))
                st.enter_context(patch.object(journey,'stage_spec',side_effect=ValueError('primary journey failure')))
                st.enter_context(patch.object(c,'display_snapshot',return_value=SNAPSHOT));restore=st.enter_context(patch.object(c,'restore_display',return_value=SNAPSHOT) if restore_ok else patch.object(c,'restore_display',side_effect=ValueError('restore failed')));configure=st.enter_context(patch.object(c,'configure_viewport',return_value=MEASURED));st.enter_context(patch.object(c,'set_rotation'))
                with self.assertRaisesRegex(ValueError,'primary journey failure'):journey.capture(out)
                configure.assert_called_once_with([320,720],out,IDENT,APP,TEST,'journey:home');restore.assert_called_once_with(SNAPSHOT,out,IDENT,APP,TEST)
                if restore_ok:self.assertFalse((out/'journey-restoration-failure.json').exists())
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
assert result.wasSuccessful() and result.testsRun == 33
print('NATIVE_WITHOUT_PLAYWRIGHT_PASS', flush=True)
"""
        run = subprocess.run([sys.executable, '-B', '-c', script], cwd=Path(__file__).resolve().parent,
                             check=False, capture_output=True, text=True, timeout=120)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertIn('NATIVE_WITHOUT_PLAYWRIGHT_PASS', run.stdout)

if __name__=='__main__':unittest.main()
