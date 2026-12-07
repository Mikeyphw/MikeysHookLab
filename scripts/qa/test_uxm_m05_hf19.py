"""Exercise actual JVM readiness/layout policies and sanitized failure transport."""
import copy
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import native_smoke

ROOT = Path(__file__).resolve().parents[2]
QA = ROOT / 'app/src/androidTest/java/com/mikeyphw/hooklab/qa'
UI = ROOT / 'app/src/main/java/com/mikeyphw/hooklab/ui'


class HF19(unittest.TestCase):
    def test_actual_readiness_and_layout_policy(self):
        program = '''
import java.util.EnumSet;
import com.mikeyphw.hooklab.qa.TransitionReadiness;
import static com.mikeyphw.hooklab.qa.TransitionReadiness.Condition.*;
import static com.mikeyphw.hooklab.qa.TransitionReadiness.Operation.*;
import com.mikeyphw.hooklab.ui.UiLayoutPolicy;
public final class TransitionCheck {
    static void need(boolean v) { if(!v) throw new AssertionError(); }
    public static void main(String[] args) {
        var gate=new TransitionReadiness(); var ok=EnumSet.noneOf(TransitionReadiness.Condition.class);
        Object root=new Object(), button=new Object(), other=new Object(), heading=new Object();
        need(!gate.observe(root,button,heading,"a",ok));
        need(gate.observe(root,button,heading,"a",ok));
        need(!gate.observe(root,button,heading,"b",ok));
        need(gate.observe(root,button,heading,"b",ok));
        need(!gate.observe(root,other,heading,"b",ok));
        need(!gate.observe(other,other,heading,"b",ok));
        need(!gate.observe(other,other,root,"b",ok));
        need(gate.observe(other,other,root,"b",ok));
        for(var condition:TransitionReadiness.Condition.values()) {
            need(!gate.observe(other,other,root,"b",EnumSet.of(condition)));
            var failure=gate.failure(M04_DIALOG);
            need(failure.operation==M04_DIALOG && failure.missing().equals(EnumSet.of(condition)));
            failure.missing().clear();need(failure.missing().contains(condition));
            need(!gate.observe(other,other,root,"b",ok));
            need(gate.observe(other,other,root,"b",ok));
        }
        need(!gate.observe(root,null,null,null,ok));need(gate.failure(M03_LATEST_USE).missing().contains(TARGET));
        need(UiLayoutPolicy.reviewMessageHeightDp(720)==288);
        need(UiLayoutPolicy.reviewMessageHeightDp(320)==128);
        need(UiLayoutPolicy.reviewMessageHeightDp(2000)==360);
        need(UiLayoutPolicy.reviewMessageHeightDp(0)==1);
    }
}
'''
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            java = folder / 'TransitionCheck.java'
            java.write_text(program, encoding='utf-8')
            subprocess.run(['javac', '--release', '17', '-Xlint:all', '-Werror', '-d', str(folder), str(QA / 'TransitionReadiness.java'), str(UI / 'UiLayoutPolicy.java'), str(java)], check=True, timeout=40)
            subprocess.run(['java', '-cp', str(folder), 'TransitionCheck'], check=True, timeout=20)

    def test_readiness_diagnostic_allowlist(self):
        row = {'schema': 'hooklab.qa.failure.v1', 'source': 'a' * 40, 'test': 'm03CandidatePerformance', 'phase': 'M03_USE_LATEST', 'exception_classes': ['java.lang.AssertionError'], 'accessibility_checks': [], 'source_frames': [], 'readiness': {'operation': 'M03_LATEST_USE', 'missing': ['TARGET', 'TITLE']}}
        def validate(value):
            with patch.object(native_smoke, 'raw', return_value=json.dumps(value).encode()):
                return native_smoke.failure_checkpoint('a' * 40, 'fixture#m03CandidatePerformance', {'M03_USE_LATEST'})
        self.assertEqual(validate(row), row)
        for key, value in [('operation', 'PRIVATE_UI_TEXT'), ('operation', 'M04_DIALOG'), ('operation', []), ('missing', []), ('missing', ['TARGET', 'TARGET']), ('missing', ['private draft']), ('missing', 'VISIBLE'), ('missing', [{}]), ('raw', 'secret')]:
            candidate = copy.deepcopy(row)
            candidate['readiness'][key] = value
            self.assertIsNone(validate(candidate), key)
        legacy = dict(row)
        del legacy['readiness']
        self.assertEqual(validate(legacy), legacy)
        self.assertIsNone(validate(dict(row, source='b' * 40)))

    def test_integration_preserves_real_actions(self):
        actions = (QA / 'TransitionActions.java').read_text(encoding='utf-8')
        self.assertEqual(actions.count('.perform(click())'), 1)
        self.assertIn('isDisplayingAtLeast(90)', actions)
        self.assertIn('sameInstance(current)', actions)
        self.assertNotIn('performClick(', actions)
        fixture = (QA.parent / 'packs/UxmM03ConfigurationFixture.java').read_text(encoding='utf-8')
        self.assertIn('latestReview(false)', fixture)
        self.assertIn('latestReview(true)', fixture)
        self.assertIn('assertEquals(0,c.fixture.attempts())', fixture)
        workspace = (QA / 'UxmPlatformCalibrationTest.java').read_text(encoding='utf-8')
        self.assertIn('button.isSelected()', workspace)
        self.assertIn('uxm02:heading:', workspace)
        self.assertIn('workspaceFrame(s,title,tab)', workspace)
        body = (UI / 'RemainingSurfaceUi.java').read_text(encoding='utf-8')
        self.assertIn('reviewMessageHeightDp', body)
        self.assertIn('scroll.addView(text', body)
        self.assertIn('setFilterTouchesWhenObscured(true)', body)
