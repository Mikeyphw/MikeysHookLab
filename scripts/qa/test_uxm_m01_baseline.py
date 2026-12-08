"""Fail-closed controls for the new read-only M01 measurement campaign."""
import copy
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

# Native forward validation imports this module from the repository root.
qa_path=str(Path(__file__).resolve().parent)
if qa_path not in sys.path:sys.path.insert(0,qa_path)
import native_smoke as n
import uxm_calibration as c
import uxm_m01_baseline as m

IDENT = {'source_sha': 'a'*40, 'source_tree': 'b'*40, 'run_id': '1', 'run_attempt': '1'}
APP = 'c'*64
TEST = 'd'*64


class M01Baseline(unittest.TestCase):
    def observation(self):
        return {'source': IDENT['source_sha'], 'unit': 'nanoseconds', 'real_activity': True, 'scope': m.SCOPE,
                'installed_state_unchanged': True, 'appearance_restored': True, 'before_state_sha256': APP,
                'after_state_sha256': APP, 'samples': {x: list(range(1,9)) for x in c.M01_OPS}}

    def write_observation(self, out):
        row=self.observation()
        c.write(out/'performance.json',row)
        c.write(out/'search-phases.json',{'schema':'hooklab.uxm.m01-search-phases.v2','source':IDENT['source_sha'],'unit':'nanoseconds','samples':[[0,0,x,0,0,0] for x in row['samples']['apps-search']]})

    def test_exact_roster_and_rejections(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)
            row = self.observation(); c.write(out/'performance.json', row)
            self.assertEqual(set(m.records(out, IDENT)), set(c.M01_OPS))
            for edit in (lambda r: r.update(appearance_restored=False), lambda r: r.update(after_state_sha256=TEST),
                         lambda r: r.update(scope='legacy-m01-tasks'), lambda r: r.update(source='f'*40),
                         lambda r: r['samples'].pop('apps-open'), lambda r: r['samples'].update({'apps-open':[True, 2, 3]}),
                         lambda r: r['samples'].update({'apps-open':[1, 2]}), lambda r: r.update(admission=True)):
                changed = copy.deepcopy(row); edit(changed); c.write(out/'performance.json', changed)
                with self.assertRaises(ValueError): m.records(out, IDENT)

    def test_exact_binding_and_mutations(self):
        display = {'size': ['1080x2400', '780x1688'], 'rotation_state': {}, 'viewport': {
            'source':IDENT['source_sha'], 'hardware_accelerated': True, 'density': 2, 'screen_px':[780,1688],
            'insets_px':[0,24,0,24], 'rotation':0}}
        env = {'width_px':780,'height_px':1688}
        with tempfile.TemporaryDirectory() as folder, patch.object(n,'validate_environment'), patch.object(m.full,'valid_rotation_state',return_value=True):
            out = Path(folder); self.write_observation(out)
            expected = m.binding(out,IDENT,env,APP,TEST,display,display); c.write(out/'binding.json',expected)
            self.assertEqual(m.verify(out,IDENT,APP,TEST),expected)
            self.assertEqual(expected['schema'], 'hooklab.uxm.m01-candidate-performance.v2')
            self.assertEqual(expected['prospective_budget_comparison']['settings-open']['status'], 'WITHIN_STABILIZATION_BUDGET')
            self.assertEqual(expected['unmeasured_action_equivalence'], ['app-scope-confirm','module-configure-target'])
            for changed in ({**expected,'admission':True},{**expected,'budgets':{}},{**expected,'test_apk_sha256':APP},
                            {**expected,'schema':'hooklab.uxm.m01-legacy-baseline.v1'},
                            {**expected,'technical_review_sha256':'0'*64},
                            {**expected,'settings_acquisition_binding_sha256':'0'*64},
                            {**expected,'prospective_budget_comparison':{}},
                            {**expected,'unmeasured_action_equivalence':[]},
                            {**expected,'display_after':{**display,'size':['780x1688',None]}},
                            {**expected,'performance_sha256':TEST}):
                c.write(out/'binding.json',changed)
                with self.assertRaises(ValueError):m.verify(out,IDENT,APP,TEST)
            c.write(out/'binding.json',expected);row=self.observation();row['samples']['apps-open']=[2,3,4,5,6,7,8,9];c.write(out/'performance.json',row)
            with self.assertRaises(ValueError):m.verify(out,IDENT,APP,TEST)

    def test_complete_overrun_capture_is_retained_but_never_qualified(self):
        import json
        display = {'size': ['1080x2400', '780x1688'], 'rotation_state': {}, 'viewport': {
            'source': IDENT['source_sha'], 'hardware_accelerated': True, 'density': 2, 'screen_px': [780, 1688],
            'insets_px': [0, 24, 0, 24], 'rotation': 0}}
        env = {'width_px': 780, 'height_px': 1688}
        row = self.observation()
        row['samples']['apps-search'] = [6_000_000_001]+[666_738_041]*7
        row['samples']['apps-recreate'] = [378_850_425]*7+[800_000_001]
        phases = {'schema': 'hooklab.uxm.m01-search-phases.v2', 'source': IDENT['source_sha'],
                  'unit': 'nanoseconds', 'samples': [[0, 0, x, 0, 0, 0] for x in row['samples']['apps-search']]}
        with (tempfile.TemporaryDirectory() as folder, patch.object(n, 'guard'),
              patch.object(n, 'expected_identity', return_value=IDENT), patch.object(n, 'environment', return_value=env),
              patch.object(n, 'validate_environment'), patch.object(n, 'installed_digest'), patch.object(n, 'adb'),
              patch.object(m, 'apk_pair', return_value=(APP, TEST)), patch.object(c, 'instrument'),
              patch.object(m.full, 'display_snapshot', return_value=display), patch.object(m.full, 'valid_rotation_state', return_value=True),
              patch.object(m.full, 'pull', side_effect=[json.dumps(row).encode(), json.dumps(phases).encode()])):
            out = Path(folder) / 'capture'
            m.capture(out)
            b = c.obj(out / 'binding.json')
            self.assertFalse(b['admission'])
            comparisons = b['prospective_budget_comparison']
            self.assertEqual(comparisons['apps-search']['status'], 'EXCEEDS_STABILIZATION_BUDGET')
            self.assertEqual(comparisons['apps-search']['cap_ns'], 1_000_000_000)
            self.assertEqual(comparisons['apps-recreate']['cap_ns'], 400_000_000)
            with self.assertRaisesRegex(ValueError, 'apps-search exceeds.*apps-recreate exceeds'):
                m.verify(out, IDENT, APP, TEST)
            b['prospective_budget_comparison']['apps-search']['status'] = 'WITHIN_STABILIZATION_BUDGET'
            c.write(out / 'binding.json', b)
            with self.assertRaisesRegex(ValueError, 'binding drift'):
                m.verify(out, IDENT, APP, TEST)
            row['appearance_restored'] = False
            c.write(out / 'performance.json', row)
            with self.assertRaises(ValueError):
                m.binding(out, IDENT, env, APP, TEST, display, display)

    def test_all_budget_verifiers_remain_required_after_acquisition(self):
        import re
        workflow = (c.ROOT / '.github/workflows/hooklab-native-ui.yml').read_text()
        for job in ('baseline', 'workspace'):
            section = re.split(r'(?m)^  [a-z][a-z_]*:\s*$', workflow.split(f'\n  {job}:\n', 1)[1], maxsplit=1)[0]
            mode = "standalone" if job == "baseline" else "shared"
            from uxm_candidate_campaign import stages
            planned = stages(Path("/tmp/campaign"), mode)
            captures = list(re.finditer(r"uxm_candidate_campaign\.py --mode " + mode, section))
            verifiers = list(re.finditer(r'uxm_m0([1-5])_\w+\.py verify', section))
            self.assertEqual(len(captures), 1)
            self.assertEqual([name for name, _ in planned[:5]], ['M01','M02','M03','M04','M05'])
            self.assertEqual([argv[0] for _, argv in planned[:5]], ['uxm_m01_baseline.py']+[f'uxm_m0{i}_candidate.py' for i in range(2,6)])
            self.assertTrue(all(argv[1]=='capture' for _, argv in planned[:5]))
            self.assertEqual(sorted(x.group(1) for x in verifiers), list('12345'))
            self.assertLess(captures[-1].end(), verifiers[0].start())
            self.assertEqual(verifiers[-1].group(1), '1')
            for check in verifiers:
                step = section[section.rfind('\n      - ', 0, check.start()):].split('\n      - ', 2)[1]
                self.assertIn('always() && !cancelled()', step)
                self.assertNotIn('continue-on-error', step)
                self.assertNotIn('|| true', step)

    def test_independent_baseline_rejects_environment_and_source_drift(self):
        env={'api':'36','abi':'x86_64','serial':n.SERIAL,'qemu':'1','fingerprint':'test/fingerprint',
             'emulator_version':'sdk-package:36.1.0','platform_tools_revision':'36.0.0', 'system_image_revision':'1',
             'width_px':780,'height_px':1688,'density_dpi':320,'font_scale':1.0,'offline':True,
             'renderer_profile':n.RENDERER_PROFILE,'hwui_renderer':'skiagl','gles_backend':'swiftshader'}
        display={'size':['1080x2400','780x1688'],'rotation_state':{'mode':'free','accelerometer':'1','user':'0'},
                 'viewport':{'source':IDENT['source_sha'],'hardware_accelerated':True,'density':2,
                             'screen_px':[780,1688],'insets_px':[0,24,0,24],'rotation':0}}
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder); out=root/'out'; baseline=root/'baseline';out.mkdir();baseline.mkdir()
            self.write_observation(out);c.write(out/'binding.json',m.binding(out,IDENT,env,APP,TEST,display,display))
            c.write(baseline/'environment.json',env); receipt={**IDENT,'status':'BASELINE_PASS_NOT_VISUAL_APPROVAL',
                'app_apk_sha256':APP,'android_test_apk_sha256':TEST,'environment_sha256':c.sha(baseline/'environment.json')}
            c.write(baseline/'receipt.json',receipt);self.assertEqual(m.verify_with_baseline(out,baseline,IDENT)['scope'],m.SCOPE)
            for changed in ({**receipt,'source_sha':'f'*40},{**receipt,'android_test_apk_sha256':APP},
                            {**receipt,'environment_sha256':TEST},{**receipt,'status':'APPROVED'}):
                c.write(baseline/'receipt.json',changed)
                with self.assertRaises(ValueError):m.verify_with_baseline(out,baseline,IDENT)
            c.write(baseline/'environment.json',{**env,'fingerprint':'different'});c.write(baseline/'receipt.json',{**receipt,'environment_sha256':c.sha(baseline/'environment.json')})
            with self.assertRaises(ValueError):m.verify_with_baseline(out,baseline,IDENT)

    def test_workflow_reuses_apks_and_verifies_both_execution_paths(self):
        source=(c.ROOT/'.github/workflows/hooklab-native-ui.yml').read_text()
        self.assertEqual(source.count('uxm_candidate_campaign.py --mode '),2)
        self.assertEqual(source.count('uxm_m01_baseline.py verify'),3)
        self.assertIn('needs: [baseline, workspace]',source)
        self.assertIn('hooklab-uxm-m01-candidate-performance-${{ github.run_id }}-${{ github.run_attempt }}',source)
        from uxm_candidate_campaign import stages
        self.assertEqual([name for name,_ in stages(Path('/tmp/campaign'),'shared')],['M01','M02','M03','M04','M05','WORKSPACE_NATIVE','WORKSPACE_PERFORMANCE'])

    def test_failure_checkpoint_roster_and_exact_instrumentation(self):
        import subprocess
        name=c.M01_TEST+'m01CandidatePerformance';klass=c.M01_TEST[:-1];method='m01CandidatePerformance'
        terminal=f'INSTRUMENTATION_STATUS: class={klass}\nINSTRUMENTATION_STATUS: test={method}\nINSTRUMENTATION_STATUS_CODE: 1\nINSTRUMENTATION_STATUS: class={klass}\nINSTRUMENTATION_STATUS: test={method}\nINSTRUMENTATION_STATUS_CODE: 0\nOK (1 test)\nINSTRUMENTATION_CODE: -1\n'
        with tempfile.TemporaryDirectory() as folder, patch.object(n,'clear_failure_checkpoint'), patch.object(n,'failure_checkpoint') as query, patch.object(c.subprocess,'run',return_value=subprocess.CompletedProcess([],0,terminal,'')) as child:
            c.instrument(method,Path(folder),IDENT,APP,TEST)
            self.assertIn(name,child.call_args.args[0]); query.assert_not_called()
        legacy_phases={'M01_SETUP','M01_WRITE'}|{f'M01_{i}_{op.replace("-","_").upper()}_{step}' for i in range(1,9) for op in c.M01_OPS for step in ('ACTION','READY','FRAME')}
        setup_phases={f'M01_{i}_{step}' for i in range(1,9) for step in ('HOME_ACTION','HOME_READY','MODULES_ACTION','MODULES_READY')}
        self.assertEqual(len(legacy_phases),170)
        self.assertEqual(len(setup_phases),32)
        self.assertEqual(c.M01_PHASES,legacy_phases|setup_phases|{f'M01_{i}_APPS_SEARCH_IME' for i in range(1,9)})
        self.assertIn('M01_3_SETTINGS_BACK_FRAME',c.M01_PHASES)
        java=c.ROOT/'app/src/androidTest/java/com/mikeyphw/hooklab/qa'
        evidence=(java/'QaFailureEvidence.java').read_text()
        for k in ('workspacePerformance','m01CandidatePerformance'):self.assertIn('"'+k+'"',evidence)
        test=(java/'UxmM01PerformanceTest.java').read_text()
        for op in c.M01_OPS:self.assertIn('"'+op+'"',test)
        self.assertIn('candidate-m01-tasks',test); self.assertIn('m01-candidate-performance.json',test)
        self.assertNotIn('legacy-m01-tasks',test)
        self.assertIn('restore(prefs,beforePrefs)',test); self.assertIn('assertEquals(before,after)',test)


if __name__=='__main__': unittest.main()
