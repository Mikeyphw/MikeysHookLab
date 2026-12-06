"""Compact search regression and privacy-safe failure receipts (not emulator proof)."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

QA = str(Path(__file__).resolve().parent)
if QA not in sys.path:
    sys.path.insert(0, QA)
import adaptive_matrix as matrix

ROOT = Path(__file__).resolve().parents[2]
ACTIVITY = ROOT / 'app/src/main/java/com/mikeyphw/hooklab/ui/MainActivity.java'
TEST = ROOT / 'app/src/androidTest/java/com/mikeyphw/hooklab/qa/AdaptiveUiTest.java'


class Hf07Tests(unittest.TestCase):
    def receipt(self):
        return {'schema': 'hooklab.uxr04.search-readiness.v1', 'source': 'a'*40,
                'test': 'adaptiveJourney', 'phase': 'SEARCH_OPEN', 'ime_expected': True,
                'minimum_px': 96, 'search_height_px': 104, 'visible_height_px': 76,
                'ime_bottom_px': 440, 'search_present': True, 'insets_present': True,
                'navigation_present': True, 'search_focused': True, 'search_text_matches': True,
                'search_visible': False, 'ime_matches': True, 'navigation_matches': True}

    def test_readiness_rejects_malformed_stale_or_private_data(self):
        row = self.receipt()
        with patch.object(matrix.n, 'raw', return_value=json.dumps(row).encode()):
            self.assertEqual(matrix.search_readiness('a'*40, matrix.JOURNEY, 'SEARCH_OPEN'), row)
            self.assertIsNone(matrix.search_readiness('b'*40, matrix.JOURNEY, 'SEARCH_OPEN'))
            self.assertIsNone(matrix.search_readiness('a'*40, matrix.JOURNEY, 'SEARCH_TYPE'))
            self.assertIsNone(matrix.search_readiness('a'*40, matrix.PERF, 'SEARCH_OPEN'))
        for key, value in [('search_text_matches', 'PRIVATE'), ('raw', 'PRIVATE'),
                           ('search_visible', True), ('ime_expected', False),
                           ('minimum_px', 48), ('visible_height_px', 105),
                           ('search_height_px', True), ('search_present', False),
                           ('insets_present', False), ('navigation_present', False)]:
            with self.subTest(key=key), patch.object(matrix.n, 'raw', return_value=json.dumps(dict(row, **{key: value})).encode()):
                self.assertIsNone(matrix.search_readiness('a'*40, matrix.JOURNEY, 'SEARCH_OPEN'))
        duplicate = json.dumps(row)[:-1] + ',"phase":"SEARCH_OPEN"}'
        for data in (duplicate.encode(), b'[]', b' '*4097, b'not json'):
            with self.subTest(data=data[:30]), patch.object(matrix.n, 'raw', return_value=data):
                self.assertIsNone(matrix.search_readiness('a'*40, matrix.JOURNEY, 'SEARCH_OPEN'))

    def test_other_search_phases_and_missing_field(self):
        for phase in matrix.SEARCH_READINESS_PHASES:
            row = dict(self.receipt(), phase=phase, ime_expected=phase in ('SEARCH_OPEN', 'SEARCH_TYPE'))
            with self.subTest(phase=phase), patch.object(matrix.n, 'raw', return_value=json.dumps(row).encode()):
                self.assertEqual(matrix.search_readiness('a'*40, matrix.JOURNEY, phase), row)
        row = dict(self.receipt(), search_present=False, search_focused=False, search_text_matches=False,
                   search_height_px=0, visible_height_px=0)
        with patch.object(matrix.n, 'raw', return_value=json.dumps(row).encode()):
            self.assertEqual(matrix.search_readiness('a'*40, matrix.JOURNEY, 'SEARCH_OPEN'), row)

    def test_instrument_failure_includes_only_safe_witness_and_clears_previous(self):
        row = self.receipt()
        result = subprocess.CompletedProcess([], 0, 'INSTRUMENTATION_STATUS_CODE: -2\nINSTRUMENTATION_CODE: -1\nPRIVATE', '')
        with tempfile.TemporaryDirectory() as tmp, patch.object(matrix, 'lock_matrix_rotation'), \
                patch.object(matrix.n, 'clear_failure_checkpoint'), patch.object(matrix.n, 'adb') as adb, \
                patch.object(matrix, 'checkpoint_phase', return_value='SEARCH_OPEN'), \
                patch.object(matrix.n, 'failure_checkpoint', return_value=None), \
                patch.object(matrix, 'catalog_readiness', return_value=None), \
                patch.object(matrix, 'run_instrumentation', return_value=result), \
                patch.object(matrix.n, 'raw', return_value=json.dumps(row).encode()):
            out = Path(tmp)
            with self.assertRaisesRegex(ValueError, 'instrumentation failed'):
                matrix.instrument(matrix.JOURNEY, matrix.config('api29-compact'), 'a'*40, out)
            data = (out/'failure.json').read_text()
            self.assertEqual(json.loads(data)['search_readiness'], row)
            self.assertNotIn('PRIVATE', data)
            self.assertIn('files/uxr04-adaptive/search-readiness.json', adb.call_args.args)
            self.assertIn('files/uxr04-adaptive/search-readiness.tmp', adb.call_args.args)

    def test_real_java_apps_projection(self):
        source = ROOT / 'app/src/main/java/com/mikeyphw/hooklab'
        with tempfile.TemporaryDirectory() as tmp:
            harness = Path(tmp)/'AppsScopeCheck.java'
            harness.write_text("""
import com.mikeyphw.hooklab.ui.FrameworkSnapshot;
import java.util.*;
public final class AppsScopeCheck {
    private static void check(boolean condition) {
        if (!condition) throw new AssertionError("scope projection mismatch");
    }
    public static void main(String[] args) {
        String pkg="com.example.app", other="com.example.other";
        var packages=List.of(pkg,other);
        var loading=FrameworkSnapshot.loading();
        var disconnected=FrameworkSnapshot.disconnected();
        var partial=FrameworkSnapshot.connected("LSPosed","1",102,null,Map.of(),null);
        check(loading.sameCatalogScope(disconnected,packages));
        check(disconnected.sameCatalogScope(partial,packages));
        check(loading.sameCatalogScope(FrameworkSnapshot.unavailable(),packages));
        check(loading.sameCatalogScope(FrameworkSnapshot.unsupported(82),packages));
        check(partial.catalogScope(pkg)==null);
        var approved=FrameworkSnapshot.connected("LSPosed","1",102,Set.of(pkg),Map.of(),false);
        var changed=FrameworkSnapshot.connected("LSPosed","2",103,Set.of(pkg,"com.example.extra"),
            Map.of("hook",new FrameworkSnapshot.Flag(true,true,1305L)),true);
        var denied=FrameworkSnapshot.connected("LSPosed","1",102,Set.of(),Map.of(),false);
        check(approved.sameCatalogScope(changed,packages));
        check(!approved.sameCatalogScope(changed,List.of("com.example.extra")));
        check(!approved.sameCatalogScope(denied,packages));
        check(!approved.sameCatalogScope(loading,packages));
        check(!loading.sameCatalogScope(denied,packages));
        check(Boolean.TRUE.equals(approved.catalogScope(pkg)));
        check(Boolean.FALSE.equals(approved.catalogScope(other)));
        check(Boolean.FALSE.equals(denied.catalogScope(pkg)));
        System.out.println("PASS apps scope projection 13 assertions");
    }
}
""")
            files = [source/p for p in ('core/TweakSpec.java', 'core/TweakCompatibility.java', 'ui/FrameworkSnapshot.java')]
            subprocess.run(['javac', '--release', '17', '-Xlint:all', '-Werror', '-d', tmp,
                            *map(str, files), str(harness)], check=True, timeout=30)
            output = subprocess.check_output(['java', '-cp', tmp, 'AppsScopeCheck'], text=True, timeout=30)
            self.assertIn('PASS apps scope projection 13 assertions', output)

    def test_apps_render_skips_only_unchanged_projection(self):
        source = ACTIVITY.read_text()
        callback = source.split('stateStore.start(next -> {', 1)[1].split('super.onStop()', 1)[0]
        self.assertLess(callback.index('snapshot = next;'), callback.index('previous.sameCatalogScope'))
        self.assertIn('if(page==APPS&&previous.sameCatalogScope(next,unifiedCatalog.apps().keySet()))return;', callback)
        self.assertIn('Boolean scope=snapshot.catalogScope(pkg);', source)
        self.assertIn('generation!=userInteractionGeneration', callback)
        self.assertIn('catalogSearch.hasFocus()&&imeVisible){revealFocusedCatalogSearch();return;}', callback)
        self.assertIn('renderCatalogResults();', callback)
        self.assertIn('icons.invalidate(pkg);', source)
        self.assertIn('icons.clear();', source)

    def test_production_reveal_bound_to_current_focus_and_viewport(self):
        source = ACTIVITY.read_text()
        helper = source.split('private void revealFocusedCatalogSearch(){', 1)[1].split('private LinearLayout cardTo', 1)[0]
        for text in ('!imeVisible', '!catalogRoute(page)', 'field!=catalogSearch', '!field.hasFocus()',
                     '!field.isAttachedToWindow()', 'isFinishing()', 'isDestroyed()',
                     'generation!=userInteractionGeneration', 'field.getWidth()<=0', 'field.getHeight()<=0',
                     'field.requestRectangleOnScreen', 'field.post('):
            self.assertIn(text, helper)
        for text in ('requestFocus(', 'showSoftInput(', 'performClick(', 'setText(', 'scrollTo('):
            self.assertNotIn(text, helper)
        self.assertIn('if(opening&&preserve)revealFocusedCatalogSearch();', source)
        self.assertIn('if(b-t<ob-ot&&imeVisible)revealFocusedCatalogSearch();', source)
        test = TEST.read_text().split('private void awaitSearch(', 1)[1].split('private void checkCatalogHitTargets', 1)[0]
        for text in ('search.hasFocus()', 'query.contentEquals(search.getText())', 'bounds.height()>=minimum',
                     'Math.round(48*', 'Type.ime())==imeExpected', 'nav.isShown()==(rail||!imeExpected)',
                     'for(boolean ready:sample)observed[0]&=ready', 'i<50', 'SystemClock.sleep(200)',
                     'fail("actual search focus, text, keyboard or navigation state not observed")'):
            self.assertIn(text, test)
        for text in ('requestFocus(', 'showSoftInput(', 'performClick(', 'put("query"', 'put("text"'):
            self.assertNotIn(text, test)


if __name__ == '__main__':
    unittest.main()
