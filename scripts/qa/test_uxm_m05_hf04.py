"""Regression checks for rail allocation and M04 readiness."""
import unittest

import uxm_calibration as c
import uxm_m04_candidate as candidate
import uxm_m04_legacy as legacy
from qualification import git

BASE = 'e3e3d3e014d06335c0903ac5d9d91c9d12cfa9c6'
FLAT = 'app/src/main/java/com/mikeyphw/hooklab/ui/FlatUi.java'


class Hf04Tests(unittest.TestCase):
    def test_menu_fill_before_measure_and_after_layout(self):
        source = (c.ROOT/FLAT).read_text()
        before, after = source.split('Runnable update=', 1)
        self.assertIn('fillRailMenuWidth(nav);', before)
        self.assertIn('if(nav instanceof com.google.android.material.navigationrail.NavigationRailView)fillRailMenuWidth(nav);', after)
        helper = after.split('private static void fillRailMenuWidth', 1)[1].split('private static void ensureTarget', 1)[0]
        for marker in ('if(menu!=null&&menu!=parent)return;', 'if(menu==null||menu==rail)return;', 'if(ancestor!=rail)return;', 'params.width=android.view.ViewGroup.LayoutParams.MATCH_PARENT;', 'menu.setLayoutParams(params);'):
            self.assertIn(marker, helper)
        self.assertNotIn('NavigationRailMenuView', helper)
        self.assertNotIn('SuppressLint', source)

    def test_accessibility_gate_unchanged(self):
        path = 'app/src/androidTest/java/com/mikeyphw/hooklab/qa/AdaptiveUiTest.java'
        raw = (c.ROOT/path).read_bytes()
        self.assertEqual(git(c.ROOT, 'show', 'de7a56f47a585e786cb854199307a03c90ee3f9b:'+path, raw=True), git(c.ROOT, 'show', BASE+':'+path, raw=True))
        from test_uxm_m05_hf02 import assert_geometry_only_extension
        assert_geometry_only_extension(self, c.ROOT, '140798cf6c87524d63178bd06574b4b154ab8274')
        self.assertIn(b'assertTrue("minimum action width",v.getMeasuredWidth()>=Math.round(48*density))', raw)

    def test_readiness_outside_timed_action(self):
        for path in (legacy.SOURCE, 'app/src/androidTest/java/com/mikeyphw/hooklab/qa/UxmM04RepositoryCandidateTest.java'):
            with self.subTest(path=path):
                raw = (c.ROOT/path).read_text()
                helper = raw.split('private static void waitAboutTab(', 1)[1].split('private void measure(', 1)[0]
                self.assertIn('isDisplayingAtLeast(90).matches(v)', helper)
                self.assertIn('current==previous&&bounds.equals(previousBounds)', helper)
                self.assertIn('v.hasWindowFocus()', helper)
                self.assertNotIn('click()', helper)
                self.assertIn('waitAboutTab(about);', raw)
                self.assertIn('measure("about-open",()->onView(about).perform(scrollTo(),click()),', raw)

    def test_frozen_probe_distinct_and_unchanged(self):
        frozen = legacy.derive(c.ROOT, frozen=True)
        live = legacy.derive(c.ROOT)
        self.assertNotEqual(frozen['probe_sha'], live['probe_sha'])
        self.assertEqual(frozen['probe_sha'], '25a8ac91bb64c40e75d0a905c81b2fa19e174c46')
        self.assertEqual(frozen['probe_tree'], 'b5bf00dd879be61c85478c1565d3cf6dbe84f1d3')
        for path in (candidate.FROZEN/'binding.json', candidate.FROZEN/'performance.json'):
            self.assertEqual((c.ROOT/path).read_bytes(), git(c.ROOT, 'show', BASE+':'+str(path), raw=True))
        with self.assertRaisesRegex(ValueError, 'frozen identity drift'):
            legacy.verify(c.ROOT, c.ROOT/candidate.FROZEN, {'source_sha': BASE}, frozen=True)
