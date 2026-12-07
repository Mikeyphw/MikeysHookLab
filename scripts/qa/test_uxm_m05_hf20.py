"""HF20 transport recovery and exact UI-contract regressions."""
import copy
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import native_smoke as n
import uxm_candidate_campaign as campaign
import uxm_transport as t
import uxm_workspace_calibration as w

ROOT=Path(__file__).resolve().parents[2]
QA=ROOT/'app/src/androidTest/java/com/mikeyphw/hooklab/qa'
BOOT='aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa'
OTHER='bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb'
IDENT={'source_sha':'a'*40,'source_tree':'b'*40,'run_id':'1','run_attempt':'1'}
APP='c'*64
TEST='d'*64


class HF20(unittest.TestCase):
    def test_transport_inventory_refuses_foreign_and_unauthorized(self):
        with patch.dict(os.environ,{'GITHUB_ACTIONS':'true','RUNNER_OS':'Linux'}):
            for rows,expected in [('', 'absent'),('emulator-5554\toffline\n','offline'),('emulator-5554\tdevice\n','device')]:
                with self.subTest(rows=rows),patch.object(t.subprocess,'run',return_value=subprocess.CompletedProcess([],0,'List of devices attached\n'+rows,'')):
                    self.assertEqual(t.inventory(),expected)
            for rows in ['emulator-5554\tunauthorized\n','phone\tdevice\n','emulator-5554\tdevice\nphone\tdevice\n']:
                with self.subTest(rows=rows),patch.object(t.subprocess,'run',return_value=subprocess.CompletedProcess([],0,'List of devices attached\n'+rows,'')),self.assertRaises(ValueError):
                    t.inventory()
        with patch.dict(os.environ,{},clear=True),self.assertRaisesRegex(ValueError,'HOSTED_ONLY'):
            t.inventory()

    def test_same_boot_only_and_one_targeted_reconnect(self):
        with patch.object(t,'inventory',side_effect=['offline','offline','device','device']),patch.object(t,'_read_boot',return_value=BOOT),patch.object(n,'guard') as guard,patch.object(t.subprocess,'run') as command,patch.object(t.time,'sleep'):
            self.assertTrue(t.ensure_same_boot(BOOT));guard.assert_called_once();command.assert_called_once_with(['adb','-s',n.SERIAL,'reconnect'],capture_output=True,timeout=5,check=False)
        with patch.object(t,'inventory',return_value='device'),patch.object(t,'_read_boot',return_value=OTHER),patch.object(n,'guard') as guard,patch.object(t.subprocess,'run') as command,self.assertRaisesRegex(ValueError,'identity changed'):
            t.ensure_same_boot(BOOT)
        guard.assert_not_called();command.assert_not_called()
        with patch.object(t,'inventory',return_value='device'),patch.object(t,'_read_boot',return_value=BOOT),patch.object(n,'guard') as guard:
            self.assertFalse(t.ensure_same_boot(BOOT));guard.assert_not_called()

    def test_transport_exhaustion_and_racing_disconnect(self):
        with patch.object(t,'inventory',return_value='offline') as inv,patch.object(t.subprocess,'run') as command,patch.object(t.time,'sleep'),self.assertRaisesRegex(ValueError,'recovery exhausted'):
            t.ensure_same_boot(BOOT)
        self.assertEqual(inv.call_count,t.ATTEMPTS);command.assert_called_once()
        with patch.object(t,'inventory',return_value='device'),patch.object(t,'_read_boot',side_effect=[subprocess.CalledProcessError(1,['adb']),BOOT,BOOT]),patch.object(n,'guard'),patch.object(t.time,'sleep'):
            self.assertTrue(t.ensure_same_boot(BOOT))

    def test_workspace_recovery_never_admits_partial_capture(self):
        for primary,restore_first in ((True,False),(False,False),(False,True)):
            with self.subTest(primary=primary,restore_first=restore_first),tempfile.TemporaryDirectory() as d:
                out=Path(d)/'out';original={'size':['1080x2400','780x1688'],'rotation_state':{},'viewport':{}}
                restore=[subprocess.CalledProcessError(1,['adb']),original] if restore_first else [original]
                with patch.object(n,'guard'),patch.object(n,'expected_identity',return_value=IDENT),patch.object(n,'one'),patch.object(n,'digest',side_effect=[APP,TEST]),patch.object(n,'installed_digest'),patch.object(t,'boot_identity',return_value=BOOT),patch.object(t,'ensure_same_boot',side_effect=[False,True] if restore_first else [True]),patch.object(w,'verify_browser'),patch.object(w.full,'display_snapshot',return_value=original),patch.object(w,'cases',return_value={'case':{'viewport':[393,800]}}),patch.object(w.full,'configure_viewport',return_value={}),patch.object(w,'capture_case',side_effect=ValueError('primary capture fault') if primary else None) as capture,patch.object(w.full,'restore_display',side_effect=restore) as restore_call,patch.object(w,'native_records') as records:
                    with self.assertRaisesRegex(ValueError,'primary capture fault' if primary else 'transport interrupted'):
                        w.native(out,None)
                    capture.assert_called_once();self.assertEqual(restore_call.call_count,2 if restore_first else 1);records.assert_not_called()
                    self.assertEqual(w.obj(out/'restored.json'),original);self.assertTrue((out/'transport-interruption.json').is_file());self.assertFalse((out/'binding.json').exists())
                    self.assertFalse((out/'restoration-failure.json').exists())

    def test_isolation_reconnect_preserves_original_and_refuses_success(self):
        originals={'files':'directory',campaign.STATE[0]:'original',campaign.STATE[-1]:'prefs'}
        for recovered in (True,False):
            state=dict(originals);backup=campaign.transaction_paths(IDENT)[-1]
            def adb(*args,state=state):
                if 'mv' in args:state[args[-1]]=state.pop(args[-2])
                elif 'mkdir' in args:state[args[-1]]='directory'
                elif 'rm' in args or 'rmdir' in args:state.pop(args[-1])
            with self.subTest(recovered=recovered),patch.object(n,'guard'),patch.object(n,'adb',side_effect=adb),patch.object(n,'installed_digest'),patch.object(campaign,'apk_pair',return_value=(APP,TEST)),patch.object(campaign,'exists',side_effect=lambda p,state=state:p in state),patch.object(t,'boot_identity',return_value=BOOT),patch.object(t,'ensure_same_boot',return_value=True,side_effect=None if recovered else ValueError('Emulator boot identity changed')),self.assertRaises(ValueError),campaign.isolated_stage(IDENT):
                state[campaign.STATE[0]]='disposable'
            if recovered:self.assertEqual(state,originals)
            else:self.assertEqual(state[backup+'/0'],'original')

    def test_navigation_and_timing_semantics(self):
        fixture=(QA.parent/'packs/UxmM03ConfigurationFixture.java').read_text()
        self.assertIn('workspaceTab(0,R.string.mod03_overview)',fixture);self.assertIn('workspaceTab(1,R.string.mod03_configure)',fixture)
        self.assertIn('uxm02:heading:',fixture);self.assertIn('ViewMatchers.isSelected()',fixture)
        actions=(QA/'TransitionActions.java').read_text()
        self.assertIn('requestRectangleOnScreen',actions);self.assertIn('sameInstance(current)',actions);self.assertNotIn('performClick(',actions)
        m04=(QA/'UxmM04RepositoryCandidateTest.java').read_text()
        self.assertIn('assertNull(credential(scenario))',m04);self.assertIn('cleared(value)',m04)
        self.assertIn('registerFrameCommitCallback(latch::countDown)',m04);self.assertIn('await(10,TimeUnit.SECONDS)',m04)
        repository=(ROOT/'app/src/main/java/com/mikeyphw/hooklab/packs/RepositoryActivity.java').read_text()
        self.assertIn('SOFT_INPUT_STATE_ALWAYS_HIDDEN',repository);self.assertIn('FLAG_SECURE',repository);self.assertIn('Arrays.fill(credential',repository)

    def test_diagnostic_dispatch_is_scoped_and_sanitized(self):
        row={'schema':'hooklab.qa.failure.v1','source':'a'*40,'test':'m03CandidatePerformance','phase':'M03_LIFECYCLE','exception_classes':['androidx.test.espresso.PerformException'],'accessibility_checks':[],'source_frames':[],'readiness':{'operation':'M03_TAB','missing':['DISPATCH']}}
        def verify(value):
            with patch.object(n,'raw',return_value=json.dumps(value).encode()):
                return n.failure_checkpoint('a'*40,'fixture#m03CandidatePerformance',{'M03_LIFECYCLE'})
        self.assertEqual(verify(row),row)
        for operation in ('M04_DIALOG','PRIVATE_CONTENT'):
            invalid=copy.deepcopy(row);invalid['readiness']['operation']=operation;self.assertIsNone(verify(invalid))


if __name__=='__main__':unittest.main()
