"""Source-bound Chrome target regression and privacy-safe failure witness."""
import difflib
import hashlib
import json
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch

import adaptive_matrix as a
from qualification import git

ROOT = Path(__file__).resolve().parents[2]
BASE = '140798cf6c87524d63178bd06574b4b154ab8274'
ADAPTIVE = 'app/src/androidTest/java/com/mikeyphw/hooklab/qa/AdaptiveUiTest.java'
PATCH = 'scripts/qa/fixtures/m05-hf02-geometry.patch'
PATCH_SHA = 'd09efe5a53cc985d53658609ca4723df132968163a20bdd42e4b582fd3beb71a'


def assert_geometry_only_extension(test, root, predecessor):
    old = git(root, 'show', predecessor + ':' + ADAPTIVE, raw=True)
    test.assertEqual(old, git(root, 'show', BASE + ':' + ADAPTIVE, raw=True))
    # Keep the original HF02 proof immutable, then bind any successor
    # instrumentation change to its separately reviewed delta.
    new = git(root, 'show', '1c5a27958a2751716eee69ef4e26054c191cfeac:'+ADAPTIVE, raw=True)
    actual = ''.join(difflib.unified_diff(old.decode().splitlines(True),
        new.decode().splitlines(True), fromfile='before', tofile='after')).encode()
    expected = (root / PATCH).read_bytes()
    test.assertEqual(hashlib.sha256(expected).hexdigest(), PATCH_SHA)
    test.assertEqual(actual, expected)
    test.assertFalse(any(line.startswith(b'-') and not line.startswith(b'---')
                         for line in actual.splitlines()))
    hf04 = git(root, 'show', 'de7a56f47a585e786cb854199307a03c90ee3f9b:'+ADAPTIVE, raw=True)
    test.assertEqual(new, hf04)
    hf06 = git(root, 'show', 'b047ff6e1a50c92d2f3c95b271c1a1e5f53b28cb:'+ADAPTIVE, raw=True)
    successor = ''.join(difflib.unified_diff(hf04.decode().splitlines(True),
        hf06.decode().splitlines(True), fromfile='before', tofile='after')).encode()
    reviewed = (root / 'scripts/qa/fixtures/m05-hf05-mcc.patch').read_bytes()
    test.assertEqual(hashlib.sha256(reviewed).hexdigest(), '5baf5d1f3fe1236b7b83b0126fa7884599a3bbee08e7cad566d0a73e402dbaac')
    test.assertEqual(successor, reviewed)
    # Preserve both historical deltas; separately bind the reviewed HF07 change.
    hf07 = git(root, 'show', 'c285b28ecac4b3ad9aca29f86326103a392cf43e:'+ADAPTIVE, raw=True)
    latest = ''.join(difflib.unified_diff(hf06.decode().splitlines(True),
        hf07.decode().splitlines(True), fromfile='before', tofile='after')).encode()
    reviewed_search = (root / 'scripts/qa/fixtures/m05-hf07-search.patch').read_bytes()
    test.assertEqual(hashlib.sha256(reviewed_search).hexdigest(), 'df6133486273749d4d8e8efa6afd9038d0c9743eee58bf16a8392fd1d88baf51')
    test.assertEqual(latest, reviewed_search)
    hf08 = git(root, 'show', '13da16b1b47ef46e265dc06685cde6855b73559f:'+ADAPTIVE, raw=True)
    mcc_actions = ''.join(difflib.unified_diff(hf07.decode().splitlines(True),
        hf08.decode().splitlines(True), fromfile='before', tofile='after')).encode()
    reviewed_actions = (root / 'scripts/qa/fixtures/m05-hf08-mcc-actions.patch').read_bytes()
    test.assertEqual(hashlib.sha256(reviewed_actions).hexdigest(), '3df2a642b625deb190bc67b6186514a13b4f351a77a1d7e10c92fa37d0786a55')
    test.assertEqual(mcc_actions, reviewed_actions)
    # Preserve the established rotation/transport delta against the exact
    # predecessor of the workspace-readiness repair, not the mutable checkout.
    rotation_source = git(root, 'show', '4e29868294f7403ab89020cc7d62c9fc221318eb:'+ADAPTIVE, raw=True)
    rotation = ''.join(difflib.unified_diff(hf08.decode().splitlines(True),
        rotation_source.decode().splitlines(True), fromfile='before', tofile='after')).encode()
    test.assertEqual(hashlib.sha256(rotation).hexdigest(),
                     'f53c480970c008ec1c4711c6f11b1ad60000c13ae21d096c10d86ce1fe8ca288')
    # Separately pin the complete HF02 workspace-only readiness delta. Any
    # other change to the instrumentation source remains a contract failure.
    current = (root / ADAPTIVE).read_bytes()
    workspace = ''.join(difflib.unified_diff(rotation_source.decode().splitlines(True),
        current.decode().splitlines(True), fromfile='before', tofile='after')).encode()
    reviewed_workspace = (root / 'scripts/qa/fixtures/qre35-hf02-workspace-readiness.patch').read_bytes()
    test.assertEqual(hashlib.sha256(reviewed_workspace).hexdigest(),
                     '8f4eeea362b2e916cf9957b6bf2557afa9927ff3a5c2b7cf0d82276aba34be67')
    test.assertEqual(workspace, reviewed_workspace)


class GeometryRepairTests(unittest.TestCase):
    def row(self):
        return {'schema': 'hooklab.uxr04.target-geometry-failure.v1',
                'source': 'a'*40, 'test': 'adaptiveJourney', 'phase': 'CAPTURE_HOME',
                'id': 123, 'class': 'androidx.appcompat.view.menu.ActionMenuItemView',
                'width_px': 80, 'height_px': 96, 'visible_width_px': 80,
                'visible_height_px': 96, 'minimum_px': 96}

    def test_theme_and_actual_menu_allocation(self):
        styles = ET.parse(ROOT/'app/src/main/res/values/styles.xml')
        theme = styles.find(".//style[@name='Theme.HookLab']/item[@name='actionButtonStyle']")
        self.assertEqual(theme.text, '@style/Widget.HookLab.ActionButton')
        style = styles.find(".//style[@name='Widget.HookLab.ActionButton']")
        self.assertEqual(style.get('parent'), 'Widget.AppCompat.ActionButton')
        for dimension in ('minWidth', 'minHeight'):
            self.assertEqual(style.find(f"item[@name='android:{dimension}']").text, '48dp')
        flat = (ROOT/'app/src/main/java/com/mikeyphw/hooklab/ui/FlatUi.java').read_text()
        for marker in ('text.setMinWidth(minimum)', 'text.setMinHeight(minimum)',
                       'action instanceof TextView',
                       'android.text.TextUtils.isEmpty(((TextView)action).getText())',
                       'action.getMeasuredWidth()<dp(action,Ui08QualityPolicy.MIN_TOUCH_DP)',
                       'params.width=dp(action,Ui08QualityPolicy.MIN_TOUCH_DP);action.setLayoutParams(params)',
                       'setItemMinimumHeight(dp(nav,64))'):
            self.assertIn(marker, flat)
        self.assertIn('public static final int MIN_TOUCH_DP=48;',
                      (ROOT/'app/src/main/java/com/mikeyphw/hooklab/ui/Ui08QualityPolicy.java').read_text())

    def test_production_chrome_uses_public_menu_contract(self):
        flat = (ROOT/'app/src/main/java/com/mikeyphw/hooklab/ui/FlatUi.java').read_text()
        self.assertNotIn('androidx.appcompat.view.menu.', flat)
        self.assertNotIn('.hasText()', flat)
        self.assertNotIn('SuppressLint', flat)
        self.assertNotIn('RestrictedApi', flat)
        # The empty-text check must guard the width allocation rather than
        # forcing text-bearing action views to a fixed 48dp width.
        self.assertIn('if(action instanceof TextView\n'
                      '                            &&android.text.TextUtils.isEmpty(((TextView)action).getText())'
                      '\n                            &&params!=null', flat)

    def test_immutable_assertions_and_no_private_projection(self):
        assert_geometry_only_extension(self, ROOT, BASE)
        test = (ROOT/ADAPTIVE).read_text()
        self.assertIn('assertTrue("minimum action width",v.getMeasuredWidth()>=Math.round(48*density))', test)
        self.assertIn('assertTrue("minimum action height",v.getMeasuredHeight()>=Math.round(48*density))', test)
        witness = test.split('private void recordTargetGeometryFailure(', 1)[1].split('private void homeTargetGeometry', 1)[0]
        for private in ('getText(', 'getContentDescription(', 'getTag(', 'toString(v)', 'dumpWindowHierarchy'):
            self.assertNotIn(private, witness)

    def test_witness_rejects_stale_private_malformed_or_passing_data(self):
        row = self.row()
        with patch.object(a.n, 'raw', side_effect=lambda *args: json.dumps(row).encode()):
            self.assertEqual(a.target_geometry_failure('a'*40, a.JOURNEY, 'CAPTURE_HOME'), row)
            self.assertIsNone(a.target_geometry_failure('b'*40, a.JOURNEY, 'CAPTURE_HOME'))
            self.assertIsNone(a.target_geometry_failure('a'*40, a.PERF, 'CAPTURE_HOME'))
            self.assertIsNone(a.target_geometry_failure('a'*40, a.JOURNEY, 'CAPTURE_HOOKS'))
            for key, value in [('text', 'PRIVATE'), ('class', 'private.UserData'), ('width_px', True),
                               ('id', -2), ('height_px', -1), ('minimum_px', 80), ('width_px', 96),
                               ('visible_width_px', 10001), ('phase', 'HOME_SCROLL')]:
                with self.subTest(key=key, value=value):
                    before = row.copy(); row[key] = value
                    self.assertIsNone(a.target_geometry_failure('a'*40, a.JOURNEY, 'CAPTURE_HOME'))
                    row.clear(); row.update(before)
            row['width_px'] = 0; row['visible_width_px'] = 0; row['visible_height_px'] = 0
            self.assertEqual(a.target_geometry_failure('a'*40, a.JOURNEY, 'CAPTURE_HOME'), row)

    def test_capture_failure_preserves_status_and_exports_only_exact_witness(self):
        row = self.row()
        cls, method = a.JOURNEY.split('#')
        stdout = f'INSTRUMENTATION_STATUS: class={cls}\nINSTRUMENTATION_STATUS: test={method}\nINSTRUMENTATION_STATUS_CODE: -2\nINSTRUMENTATION_CODE: -1\nPRIVATE VIEW DUMP'
        proc = subprocess.CompletedProcess([], 0, stdout, '')
        with tempfile.TemporaryDirectory() as tmp, patch.object(a, 'lock_matrix_rotation'), \
                patch.object(a.n, 'clear_failure_checkpoint'), patch.object(a.n, 'adb') as adb, \
                patch.object(a, 'checkpoint_phase', return_value='CAPTURE_HOME'), \
                patch.object(a.n, 'failure_checkpoint', return_value=None), \
                patch.object(a, 'run_instrumentation', return_value=proc) as run, \
                patch.object(a.n, 'raw', return_value=json.dumps(row).encode()):
            with self.assertRaisesRegex(ValueError, 'instrumentation failed'):
                a.instrument(a.JOURNEY, a.config('api36-landscape'), 'a'*40, Path(tmp))
            failure = json.loads((Path(tmp)/'failure.json').read_text())
            self.assertEqual(failure['reason'], 'TEST_FAILED')
            self.assertEqual(failure['target_geometry_failure'], row)
            self.assertNotIn('PRIVATE', json.dumps(failure))
            self.assertTrue(any('files/uxr04-adaptive/target-geometry-failure.json' in call.args
                                for call in adb.call_args_list))
            run.assert_called_once()


if __name__ == '__main__':
    unittest.main()

