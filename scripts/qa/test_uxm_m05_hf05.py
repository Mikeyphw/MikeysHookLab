"""Fail-closed regressions for HF04 hosted qualification failures."""
import copy
import unittest
from pathlib import Path
from unittest.mock import patch

import adaptive_matrix as matrix
import visual_body as body
import visual_routes as routes

ROOT = Path(__file__).resolve().parents[2]
JAVA = ROOT / 'app/src/main/java/com/mikeyphw/hooklab'


class Hf05Tests(unittest.TestCase):
    def test_exact_palette_and_source_schema(self):
        for route in ('mcc', 'group-detail'):
            expected = routes.native_policy({'navigation_schema': routes.M05_SCHEMA}, route)[4]
            g = {'navigation_schema': routes.M05_SCHEMA, 'build_source': 'a'*40,
                 'palette': {**body.M01_PALETTE[routes.THEME[route]], 'warn': body.PALETTE[routes.THEME[route]]['warn']},
                 'body_controls': {k: {'label': item['label'], 'instances': [{'clickable': True, 'enabled': True, 'visible': False, 'geometry': None}]} for k, item in expected.items()}}
            body.validate(g, route)
            for key in g['palette']:
                with self.subTest(route=route, key=key):
                    bad = copy.deepcopy(g)
                    bad['palette'][key] = '#010203'
                    with self.assertRaisesRegex(ValueError, 'fixed palette mismatch'):
                        body.validate(bad, route)
            g['navigation_schema'] = routes.M02_SCHEMA
            with self.assertRaisesRegex(ValueError, 'fixed palette mismatch'):
                body.validate(g, route)
            g['palette'] = body.PALETTE[routes.THEME[route]]
            body.validate(g, route)
        old = b"M01_SCHEMA='hooklab.uxm.m01-navigation.v1'\nM02_SCHEMA='hooklab.uxm.m02-navigation.v1'"
        new = old + b"\nM05_SCHEMA='hooklab.uxm.m05-navigation.v1'"
        for source, schema in ((old, routes.M02_SCHEMA), (new, routes.M05_SCHEMA)):
            with patch.object(routes, '_source_bytes', return_value=source):
                row = {'build_source': 'a'*40, 'navigation_schema': schema}
                routes.native_policy(row, 'group-detail', require_source=True)
                row['navigation_schema'] = routes.M05_SCHEMA if schema == routes.M02_SCHEMA else routes.M02_SCHEMA
                with self.assertRaisesRegex(ValueError, 'schema drift'):
                    routes.native_policy(row, 'group-detail', require_source=True)

    def test_real_home_shortcut_not_retired_tab(self):
        rid = matrix.CONTROL_IDS['home_diagnostics']
        xml = matrix.ET.fromstring(f'<hierarchy><node package="{matrix.n.PKG}" text="Diagnostics" clickable="true" enabled="true" bounds="[1,1][90,90]"/>'
            f'<node package="{matrix.n.PKG}" resource-id="{rid}" clickable="true" enabled="true" bounds="[10,100][310,200]"/></hierarchy>')
        with patch.object(matrix, 'live_xml', return_value=xml), patch.object(matrix.n, 'adb') as adb:
            matrix.tap_control('Open diagnostics timeline', matrix.config('api36-390'), resource='home_diagnostics', scroll=True)
            adb.assert_called_once_with('shell', 'input', 'tap', '160', '150')
        source = (ROOT/'scripts/qa/adaptive_matrix.py').read_text()
        journey = source.split('def process_death(cfg):', 1)[1].split('\ndef ', 1)[0]
        self.assertIn("resource='home_diagnostics',scroll=True", journey)
        self.assertNotIn("scope='primary_navigation'", journey)
        self.assertIn("'am','kill',n.PKG", journey)
        self.assertIn('before!=after', journey)
        self.assertIn('diagnosticsAction.setId(R.id.hooklab_home_diagnostics)', (JAVA/'ui/MainActivity.java').read_text())

    def test_real_mcc_negative_action_and_idle_readback(self):
        test = (ROOT/'app/src/androidTest/java/com/mikeyphw/hooklab/qa/AdaptiveUiTest.java').read_text()
        journey = test.split('phase("MCC_CANCEL")', 1)[1].split('assertNull(app.currentService())', 1)[0]
        for phase in ('MCC_WRITE_READY', 'MCC_WRITE_OPEN', 'MCC_REVIEW_READY', 'MCC_REVIEW_CANCEL', 'MCC_REVIEW_DISMISSED'):
            self.assertIn(phase, matrix.PHASES)
            self.assertIn(f'phase("{phase}")', journey)
        for marker in ('withId(R.id.hooklab_mcc_write)', 'withId(android.R.id.button2)', 'withText(android.R.string.cancel)', 'withText(R.string.ui07_mcc_idle)', 'isDialog()'):
            self.assertIn(marker, journey)
        mcc = (JAVA/'mcc/MccControlActivity.java').read_text()
        self.assertIn('setNine.setId(R.id.hooklab_mcc_write)', mcc)
        self.assertIn('.setNegativeButton(android.R.string.cancel,null)', mcc)
        self.assertIn('-> operation(false)', mcc)

    def test_render_local_app_snapshot(self):
        main = (JAVA/'ui/MainActivity.java').read_text()
        for marker in ('apps.computeIfAbsent(pkg,icons::load)', 'appIdentity(pkg,app)', 'v->openCatalogApp(pkg),app)', 'if(changed&&page==MODULES&&catalogResults!=null)', 'if(hadUpdates&&page==MODULES&&catalogResults!=null)', 'icons.invalidate(pkg)', 'icons.clear()'):
            self.assertIn(marker, main)
        self.assertNotIn('static java.util.Map<String,AppIconProvider.Entry>', main)
