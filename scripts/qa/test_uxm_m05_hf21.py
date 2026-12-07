"""HF21 exact expanded-journey policy, conservative diagnostics and interaction contracts."""
import copy
import json
import unittest
from pathlib import Path
from unittest.mock import patch

import native_smoke as n
import uxm_calibration as c
import uxm_m02_legacy as m02
import uxm_m03_candidate as m03
import uxm_m04_candidate as m04
import uxm_m04_legacy as legacy
import uxm_m05_legacy as m05
import uxm_timing_policy as policy

ROOT = Path(__file__).resolve().parents[2]
QA = ROOT / 'app/src/androidTest/java/com/mikeyphw/hooklab/qa'
PROD = ROOT / 'app/src/main/java/com/mikeyphw/hooklab'
MS = 1_000_000


class HF21(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original = m04.predecessor(ROOT)
        cls.ident = {'source_sha': 'a' * 40}

    def row(self, samples):
        return {'source': self.ident['source_sha'], 'unit': 'nanoseconds', 'scope': 'candidate-m04-offline-disposable',
                'before_state_sha256': 'a' * 64, 'after_state_sha256': 'a' * 64,
                'fixture_sha256': self.original['fixture_sha256'], **{key: True for key in m04.FLAGS},
                'samples': {**{op: [4] * 7 for op in legacy.OPS}, 'session-remove': samples},
                'session_remove_phases': [[1, 1, 1, x - 3] for x in samples],
                'session_remove_internal': [[0, 1, 1, None, 2, 3, None] for _ in samples]}

    def test_expanded_session_only_and_boundaries(self):
        actual = [1071047750, 780957090, 785239444, 915386152, 982064042, 951258802, 925848246]
        for samples, passed in ((actual, True), ([1200 * MS] * 7, True), ([1200 * MS] * 6 + [1800 * MS], True),
                                ([1200 * MS + 1] * 7, False), ([1000 * MS] * 6 + [1800 * MS + 1], False)):
            with self.subTest(samples=samples):
                result = m04.compare(self.row(samples), self.ident, self.original)
                removal = result['session-remove']
                self.assertEqual(removal['pass'], passed)
                self.assertEqual(removal['cap_ns'], 450 * MS)
                self.assertEqual(removal['median_target_ns'], 1200 * MS)
                self.assertEqual(removal['absolute_ceiling_ns'], 1800 * MS)
                self.assertEqual(removal['samples'], samples)
                for op in set(legacy.OPS) - {'session-remove', 'publisher-revoke-review'}:
                    self.assertEqual(result[op], policy.evaluate([4] * 7, self.original['prospective_caps_ns'][op]))
                self.assertEqual(result['publisher-revoke-review'], policy.publisher_revoke_review([4] * 7, 850 * MS))
        with self.assertRaises(ValueError): policy.session_remove(actual, 500 * MS)
        for bad in ([1] * 6, [True] * 7, [0] * 7, [1] * 8):
            with self.subTest(bad=bad), self.assertRaises(ValueError): policy.session_remove(bad, 450 * MS)

    def test_conserved_intervals_and_internal_diagnostics_refuse_tampering(self):
        original = self.row([1000 * MS] * 7)
        cases = [('session_remove_phases', []), ('session_remove_phases', [[1, 1, 1, 1]] * 7),
                 ('session_remove_internal', [[0, 1, None, 2, 3, 4, 5]] * 7),
                 ('session_remove_internal', [[0, 1, 1, None, 3, 2, None]] * 7),
                 ('session_remove_internal', [[0, 1, 1, 0, 2, 3, None]] * 7),
                 ('session_remove_internal', [[0, 1, 1, None, 2, 3, 2]] * 7),
                 ('session_remove_internal', [[0, 1, 1, 'secret', 2, 3, None]] * 7),
                 ('credential_cleared_on_stop', False), ('after_state_sha256', 'b' * 64)]
        for key, bad in cases:
            with self.subTest(key=key, bad=bad), self.assertRaises(ValueError): m04.compare({**original, key: bad}, self.ident, self.original)
        for key in ('session_remove_internal', 'session_remove_phases'):
            invalid = copy.deepcopy(original);del invalid[key]
            with self.assertRaises(ValueError): m04.compare(invalid, self.ident, self.original)

    def test_roster_documentation_and_preserved_scope(self):
        roster = [*c.M01_OPS, *m02.OPS, *m03.OPS, *m03.CONFLICT_OPS, 'chatgpt-draft-process-death-restoration', *legacy.OPS, *m05.OPS]
        self.assertEqual(len(roster), 67)
        doc = (ROOT/'docs/roadmaps/hooklab-uxm05-hf21.md').read_text()
        for op in roster:
            with self.subTest(op=op): self.assertIn(op, doc)

    def test_failure_diagnostics_scoped_to_tests_and_phases(self):
        for test, phase, operation, missing in [('m01CandidatePerformance','M01_3_MODULES_READY','M01_DESTINATION',['IME','SEARCH']),
                                                ('m03CandidatePerformance','M03_MEASURE_1','M03_POPUP',['FOCUSED'])]:
            row = {'schema':'hooklab.qa.failure.v1','source':'a'*40,'test':test,'phase':phase,'exception_classes':[],'accessibility_checks':[],'source_frames':[], 'readiness':{'operation':operation,'missing':missing}}
            def verify(value, test=test, phase=phase):
                with patch.object(n, 'raw', return_value=json.dumps(value).encode()):
                    return n.failure_checkpoint('a'*40, 'fixture#'+test, {phase})
            self.assertEqual(verify(row),row)
            for bad in ('PRIVATE_TEXT', 'M04_DIALOG'):
                candidate=copy.deepcopy(row);candidate['readiness']['operation']=bad;self.assertIsNone(verify(candidate))
            candidate=copy.deepcopy(row);candidate['readiness']['missing']=['secret'];self.assertIsNone(verify(candidate))
        self.assertIn('M01_8_HOME_ACTION', c.M01_PHASES)
        self.assertIn('M01_1_MODULES_READY', c.M01_PHASES)

    def test_real_interaction_paths_no_synthetic_dispatch_or_timing_subtraction(self):
        actions = (QA/'TransitionActions.java').read_text()
        self.assertEqual(actions.count('.perform(click())'), 1)
        self.assertIn('isPlatformPopup()', actions)
        self.assertIn('stable.observe', actions)
        self.assertNotIn('performClick(', actions)
        workspace = (PROD/'packs/PackManagerActivity.java').read_text()
        header = workspace.split('private void renderHeader(',1)[1].split('private void logs(',1)[0]
        self.assertNotIn('tabs.removeAllViews()', header);self.assertNotIn('smoothScrollTo(',header)
        self.assertIn('Model currentModel=latest',header);self.assertIn('WorkspaceUi.bindTab',header)
        self.assertIn('sameWorkspaceTabs(s,recreatedTabs)',(QA/'UxmPlatformCalibrationTest.java').read_text())
        editor = (PROD/'packs/ProfileEditor.java').read_text()
        self.assertIn('currentManagement(generation)&&update(draft.override',editor)
        self.assertIn('generation==managementGeneration',editor)
        self.assertIn('Spinner.MODE_DROPDOWN',editor)
        fixture = (QA.parent/'packs/UxmM03ConfigurationFixture.java').read_text()
        self.assertIn('v==spinner',fixture);self.assertIn('TransitionActions.popupChoice(name)',fixture)
        m04test=(QA/'UxmM04RepositoryCandidateTest.java').read_text()
        self.assertIn('append("session-remove",ended-removalStart)',m04test)
        self.assertIn('cleared(value);assertNull(credential(scenario))',m04test)
        repo=(PROD/'packs/RepositoryActivity.java').read_text()
        self.assertIn('debug()?new long[7]:null',repo);self.assertIn('Arrays.fill(credential',repo);self.assertIn('FLAG_SECURE',repo)
