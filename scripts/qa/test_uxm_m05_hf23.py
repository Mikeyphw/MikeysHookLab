"""HF23 successor timing boundaries, frame wiring and diagnostics.

Historical HF22 samples are immutable diagnostic controls, not HF23 admission.
"""
import copy
import json
import unittest
from pathlib import Path
from unittest.mock import patch

import native_smoke as n
import uxm_calibration as c
import uxm_m03_candidate as m
import uxm_timing_policy as policy

ROOT = Path(__file__).resolve().parents[2]
QA = ROOT / 'app/src/androidTest/java/com/mikeyphw/hooklab/qa'
MS = 1_000_000
SOURCE = 'a' * 40
# Exact values published in run 47863022638, attempt 1, source 3584c5f...;
# ZIP SHA256 ff6cd2575854dd0e0eddc4ff57558d0c981778c3352cefb0b1ca624e4f9fa922.
OBSERVED = {
    'chatgpt-override-set': [3016976945, 2583075474, 2563314013, 2847359545, 2500374491, 2731075895, 2629084831],
    'chatgpt-override-inherit': [2676174195, 2569075396, 2813410972, 2637961004, 2723846767, 2764374750, 2533533516],
    'chatgpt-configuration-conflict-resolution-reload': [2045179016, 2238838096, 2478151832, 2277117551, 2309073039, 2125831361, 2033742500],
}


class HF23(unittest.TestCase):
    def test_exact_reference_and_successor_boundary(self):
        original = m.predecessor(ROOT)
        caps = {**original['synthetic_service_prospective_caps_ns'], **original['neutral_reference']['prospective_caps_ns']}
        self.assertEqual(set(policy.M03_EXPANDED), set(OBSERVED))
        for op, (cap, target, ceiling, reference) in policy.M03_EXPANDED.items():
            with self.subTest(operation=op):
                self.assertEqual(caps[op], cap)
                self.assertFalse(policy.evaluate(OBSERVED[op], cap)['pass'])
                result = policy.m03_journey(op, OBSERVED[op], cap, reference)
                self.assertTrue(result['pass'])
                self.assertEqual(result['samples'], OBSERVED[op])
                self.assertEqual(result['cap_ns'], cap)
                self.assertEqual(result['comparison_kind'], 'expanded-journey')
                self.assertEqual(result['policy'], policy.M03_POLICY)
                self.assertTrue(policy.m03_journey(op, [target]*6+[ceiling], cap, reference)['pass'])
                self.assertFalse(policy.m03_journey(op, [target+1]*7, cap, reference)['pass'])
                self.assertFalse(policy.m03_journey(op, [1]*6+[ceiling+1], cap, reference)['pass'])
                for bad, bad_cap, bad_reference in (([1]*6, cap, reference), ([True]*7, cap, reference), ([1]*7, cap+1, reference), ([1]*7, cap, 'wrong'), ([0]*7, cap, reference)):
                    with self.assertRaises(ValueError):
                        policy.m03_journey(op, bad, bad_cap, bad_reference)
        # Exactly eight other measured operations retain the existing policy.
        remaining = set(m.OPS)|set(m.CONFLICT_OPS)|{x+'-draft-process-death-restoration' for x in m.MODULES}
        remaining -= set(OBSERVED)
        self.assertEqual(len(remaining), 8)
        for op in remaining:
            reference = 'predecessor' if op in m.legacy.OPS else 'neutral-reference'
            self.assertEqual(policy.m03_journey(op,[1]*7,caps[op],reference), {**policy.evaluate([1]*7,caps[op]),'baseline':reference})

    def test_scoped_diagnostic_roster(self):
        self.assertEqual(len(c.M02_PHASES), 48)
        for trial in range(1,8):
            for operation in ('INITIAL','GRANT','REMOVE'):
                phase = f'M02_SCOPE_{trial}_{operation}'
                row = {'schema':'hooklab.qa.failure.v1','source':SOURCE,'test':'m02CandidatePerformance','phase':phase,
                       'exception_classes':[],'accessibility_checks':[],'source_frames':[],
                       'readiness':{'operation':'M02_SCOPE_FRAME','missing':['FOCUSED','OBSERVER']}}
                self.assertIn(phase,c.M02_PHASES)
                def verify(item):
                    with patch.object(n,'raw',return_value=json.dumps(item).encode()):
                        return n.failure_checkpoint(SOURCE,c.TEST+'m02CandidatePerformance',c.M02_PHASES)
                self.assertEqual(verify(row),row)
                for bad in ({**row,'phase':'M02_SCOPE_8_GRANT'}, {**row,'test':'m03CandidatePerformance'},
                            {**row,'readiness':{'operation':'M03_FRAME','missing':['FOCUSED']}},
                            {**row,'readiness':{'operation':'M02_SCOPE_FRAME','missing':['PRIVATE_TEXT']}}):
                    self.assertIsNone(verify(bad))
                drift=copy.deepcopy(row);drift['readiness']['missing']=['FOCUSED','FOCUSED'];self.assertIsNone(verify(drift))
        for operation in ('CATALOG_SETUP','CATALOG_TO_CONFIGURE','HOOK_DETAIL'):
            for trial in range(1,8):self.assertIn(f'M02_{trial}_{operation}',c.M02_PHASES)

    def test_shared_frame_and_scope_contract(self):
        src = (QA/'ActivityFrameWitness.java').read_text()
        self.assertEqual(src.count('registerFrameCommitCallback(callback);'),2) # register and unregister
        self.assertIn('stable.observe(r,d.target,d.content,current,missing)',src)
        self.assertIn('a!=owner[0]||r!=root[0]||d.target!=target[0]||d.content!=content[0]',src)
        self.assertNotIn('performClick(',src)
        self.assertNotIn('requestFocus(',src)
        fixture = (QA.parent/'ui/FrameworkFixtureTest.java').read_text()
        scope = fixture.split('private static void m02ScopeFrame(',1)[1].split('private static void press(',1)[0]
        for token in ('ActivityFrameWitness.await(s', 'label.contentEquals', 'port.answer(true)', 'assertEquals(Collections.singleton(PKG),port.scope)',
                      'assertEquals(calls+1,port.scopeCalls.get())','assertEquals(calls+2,port.scopeCalls.get())','assertEquals(0,port.writes.get())',
                      'RootMatchers.isDialog()', 'hasDescendant(withText(R.string.scope_remove))'):
            self.assertIn(token,scope)
        self.assertNotIn('registerFrameCommitCallback',scope)
        calibration = (QA/'UxmPlatformCalibrationTest.java').read_text()
        self.assertNotIn('registerFrameCommitCallback',calibration)
        self.assertIn('ActivityFrameWitness.awaitDestination(s,root->',calibration)
        self.assertIn('new ActivityFrameWitness.Destination(button,heading,missing)',calibration)
        self.assertIn('ActivityFrameWitness.awaitResumed(a->a instanceof MainActivity&&hookId.equals',calibration)
        self.assertIn('frame(s,destination,TransitionReadiness.Operation.CALIBRATION_FRAME)',calibration)
        m01=(QA/'UxmM01PerformanceTest.java').read_text()
        self.assertIn('frame(s,predicate,TransitionReadiness.Operation.M01_DESTINATION)',m01)

    def test_attempt_bound_sdk_failure_not_admission(self):
        path=ROOT/'.github/workflows/hooklab-ui-extended.yml'
        workflow=path.read_text()
        # Downloads, uploads and aggregate select the same attempt; failed SDK
        # installation never produces an accepted empty/mixed-attempt matrix.
        for token in ('name: hooklab-matrix-apks-${{ github.run_id }}-${{ github.run_attempt }}',
                      'name: hooklab-extended-${{ github.run_id }}-${{ github.run_attempt }}-${{ matrix.case }}',
                      'pattern: hooklab-extended-${{ github.run_id }}-${{ github.run_attempt }}-*',
                      'if-no-files-found: error','Verify exact matrix roster and all evidence'):
            self.assertIn(token,workflow)
        self.assertIn('ReactiveCircus/android-emulator-runner@a421e43855164a8197daf9d8d40fe71c6996bb0d',workflow)


if __name__=='__main__':unittest.main()
