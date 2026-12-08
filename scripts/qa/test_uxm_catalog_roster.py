"""Actual registry/fixture policy and strict instrumentation transport controls."""
import contextlib
import io
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import uxm_native as driver

ROOT=Path(__file__).resolve().parents[2]
UI=ROOT/'app/src/androidTest/java/com/mikeyphw/hooklab/ui'
CORE=ROOT/'app/src/main/java/com/mikeyphw/hooklab/core'

class CatalogRosterTests(unittest.TestCase):
    def test_real_registry_and_roster_policy(self):
        with tempfile.TemporaryDirectory() as folder:
            sources=(sorted(ROOT.glob('sdk/src/main/java/**/*.java'))+sorted(ROOT.glob('runtime/src/main/java/**/*.java'))+
                     [CORE/'TweakSpec.java',CORE/'TweakCompatibility.java',UI/'UxmCatalogRoster.java',ROOT/'scripts/qa/UxmCatalogRosterChecks.java'])
            subprocess.run(['javac','--release','17','-Xlint:all','-Werror','-d',folder,*map(str,sources)],check=True,timeout=60)
            cp=folder+os.pathsep+str(ROOT/'runtime/src/main/resources')
            out=subprocess.check_output(['java','-cp',cp,'com.mikeyphw.hooklab.ui.UxmCatalogRosterChecks'],text=True,timeout=30)
            self.assertRegex(out,r'^UXM_CATALOG_ROSTER_PASS assertions=[1-9][0-9]+\s*$')
            print(out.strip())
    def test_actual_fixture_reviews_before_creating_preferences(self):
        source=(UI/'UxmCatalogFixture.java').read_text()
        self.assertLess(source.index('UxmCatalogRoster.review(TweakCatalog.all())'),source.index('appearance=fresh('))
        self.assertIn('fe.putBoolean(TweakKeys.enabled(s.id),row.enabled)',source)
        self.assertIn('assertEquals(expected.keySet(),result[0].flags.keySet())',source)
        self.assertNotIn('assertEquals(5,expected.size())',source)
    def test_failed_instrumentation_exports_only_allowlisted_fields(self):
        method='catalogPredicates';ident=driver.TEST+method
        secret='PRIVATE_UI_OR_ACCOUNT_VALUE'
        raw=f'INSTRUMENTATION_STATUS: stack=java.lang.AssertionError: {secret}\n at com.mikeyphw.hooklab.ui.UxmCatalogRoster.review(UxmCatalogRoster.java:43)\n at org.example.Untrusted.secret(Private.java:4)\nINSTRUMENTATION_STATUS_CODE: -2\nINSTRUMENTATION_CODE: -1\n'
        for result,reason in ((subprocess.CompletedProcess([],0,raw,''),'TEST_FAILED'),(subprocess.CompletedProcess([],1,raw,secret),'TRANSPORT_FAILED'),(subprocess.TimeoutExpired([],240,output=raw.encode()),'TIMEOUT'),(OSError(secret),'SPAWN_FAILED')):
            with self.subTest(reason=reason),contextlib.redirect_stderr(io.StringIO()) as err,patch.object(driver.subprocess,'run') as run:
                if isinstance(result,Exception):run.side_effect=result
                else:run.return_value=result
                with self.assertRaisesRegex(ValueError,reason+' '+method):driver.instrument(method)
                text=err.getvalue();self.assertNotIn(secret,text);self.assertNotIn('Untrusted',text)
                data=json.loads(text.split(' ',1)[1]);self.assertEqual(data['test_id'],ident);self.assertEqual(data['reason'],reason)
                if reason!='SPAWN_FAILED':
                    self.assertEqual(data['source_frames'][0]['method'],'review');self.assertEqual(data['exception_types'],['java.lang.AssertionError'])
                    self.assertEqual(data['status_codes'],[{'kind':'STATUS_CODE','code':-2},{'kind':'CODE','code':-1}])
    def test_exact_instrumentation_success_and_wrong_roster(self):
        klass,method=(driver.TEST+'catalogPredicates').split('#')
        def raw(name):
            return ''.join(f'INSTRUMENTATION_STATUS: class={klass}\nINSTRUMENTATION_STATUS: test={name}\nINSTRUMENTATION_STATUS_CODE: {code}\n' for code in (1,0))+'OK (1 test)\nINSTRUMENTATION_CODE: -1\n'
        with patch.object(driver.subprocess,'run',return_value=subprocess.CompletedProcess([],0,raw(method),'')),contextlib.redirect_stdout(io.StringIO()) as out:
            driver.instrument(method);self.assertIn('UXM_NATIVE_INSTRUMENTATION_PASS',out.getvalue())
        with patch.object(driver.subprocess,'run',return_value=subprocess.CompletedProcess([],0,raw('otherMethod'),'')),contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaisesRegex(ValueError,'TEST_FAILED'):driver.instrument(method)
