"""Guarded API29/API36 package preparation regressions; no local ADB or Gradle."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import adaptive_matrix as adaptive
import native_smoke as n

ROOT=Path(__file__).resolve().parents[2]
BOOT='01234567-89ab-cdef-0123-456789abcdef'

def result(stdout='',stderr='',rc=0):
    return subprocess.CompletedProcess([],rc,stdout,stderr)

class AdaptivePreparationTests(unittest.TestCase):
    def exercise(self, responses, *, api=29, ready=None, error=None, env=None):
        witness=(api,BOOT)
        with patch.dict(os.environ,{'GITHUB_ACTIONS':'true','RUNNER_OS':'Linux'} if env is None else env,clear=True),patch.object(n,'_guard_witness',witness),patch.object(n,'await_hosted_emulator',side_effect=ready if ready is not None else lambda api:witness),patch.object(n,'guard') as guard,patch.object(n.time,'sleep'),patch.object(n.subprocess,'run',side_effect=responses) as query:
            if error:
                with self.assertRaisesRegex(ValueError,error):n.require_clean_owned_packages(api)
            else:n.require_clean_owned_packages(api)
            return [call.args[0] for call in query.call_args_list],guard.call_count

    def test_clean_api29_and_api36(self):
        for api in (29,36):
            calls,guards=self.exercise([result('0\n'),result()]*2,api=api)
            self.assertEqual(guards,0)
            self.assertEqual(calls,[['adb','-s',n.SERIAL,'shell','-T','am','get-current-user'],['adb','-s',n.SERIAL,'shell','-T','pm','list','packages','-u','--user','0',n.PKG]]*2)

    def test_retained_or_preexisting_namespace_refuses_without_mutation(self):
        for name in (n.PKG,n.PKG+'.test',n.PROBE_TARGET,n.PKG+'.unknown'):
            calls,guards=self.exercise([result('0'),result('package:'+name+'\n')],error='PREEXISTING_PACKAGE')
            self.assertEqual((len(calls),guards),(2,0))

    def test_error_not_confused_with_absence_or_installed_app(self):
        for response,reason in ((result('private unexpected output'),'MALFORMED'),(result(stderr='unknown'),'QUERY_FAILED'),(result(rc=1),'QUERY_FAILED'),(result('package:foreign.app'),'MALFORMED')):
            calls,guards=self.exercise([result('0'),response],error=reason)
            self.assertEqual((len(calls),guards),(2,0))

    def test_only_explicit_transient_retry_and_two_new_samples(self):
        responses=[result('0'),result(),result('0'),result(stderr='adb: device offline',rc=1),result('0'),result(),result('0'),result()]
        calls,guards=self.exercise(responses)
        self.assertEqual((len(calls),guards),(8,1))
        self.assertTrue(all('install' not in c and 'uninstall' not in c for c in calls))

    def test_retry_exhaustion_and_boot_drift(self):
        calls,guards=self.exercise([result('0'),result(stderr="cmd: Can't find service: package",rc=1)]*4,error='NOT_STABLY_ABSENT')
        self.assertEqual((len(calls),guards),(8,3))
        calls,guards=self.exercise([result('0'),result()],ready=[(29,BOOT),(29,'different')],error='EMULATOR_CHANGED')
        self.assertEqual((len(calls),guards),(2,0))

    def test_wrong_user_or_nonhost_never_queries_packages(self):
        calls,guards=self.exercise([result('10')],error='USER_UNVERIFIED');self.assertEqual((len(calls),guards),(1,0))
        calls,guards=self.exercise([],env={},error='HOSTED_ONLY');self.assertEqual((len(calls),guards),(0,0))
        with patch.object(n,'_guard_witness',None),patch.dict(os.environ,{'GITHUB_ACTIONS':'true','RUNNER_OS':'Linux'},clear=True),patch.object(n.subprocess,'run') as query,self.assertRaisesRegex(ValueError,'GUARD_REQUIRED'):
            n.require_clean_owned_packages(29)
        query.assert_not_called()

    def test_adaptive_failure_never_installs_and_keeps_receipt(self):
        ident={'source_sha':'a'*40,'source_tree':'b'*40,'run_id':'7','run_attempt':'1','repository':'Mikeyphw/MikeysHookLab'}
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{},clear=True),patch.object(n,'expected_identity',return_value=ident),patch.object(n,'guard'),patch.object(adaptive,'shared_apks',return_value={'fixture':True}),patch('rerun_artifacts.identity_for',return_value=ident),patch.object(n,'require_clean_owned_packages',side_effect=ValueError('PACKAGE_PREPARATION_PREEXISTING_PACKAGE')),patch.object(n,'install_apk') as install:
            out=Path(d)/'out'
            with self.assertRaisesRegex(ValueError,'PREEXISTING_PACKAGE'):adaptive.run(out,'api29-compact',Path(d)/'apks')
            install.assert_not_called();receipt=json.loads((out/'receipt.json').read_text());self.assertEqual(receipt['status'],'FAIL_EMULATOR_PREPARATION');self.assertEqual(receipt['completed_tests'],[])

    def test_workflow_explicitly_wipes_only_hosted_disposable_matrix(self):
        text=(ROOT/'.github/workflows/hooklab-ui-extended.yml').read_text()
        self.assertEqual(text.count('-no-snapshot -wipe-data'),1)
        self.assertIn('Actual production Activity matrix case',text)

    def test_postmerge_roster_preserves_exact_pr_workflow(self):
        pr=json.loads((ROOT/'config/delivery-required-ci.json').read_text());push=json.loads((ROOT/'config/delivery-postmerge-ci.json').read_text())
        self.assertEqual(push,{**pr,'event':'push','excluded_pr_workflows':[]})
        workflow=(ROOT/'.github/workflows/android.yml').read_text()
        self.assertIn('name: HookLab Android CI\n',workflow)
        self.assertIn('  push:\n    branches: [main]\n',workflow)

if __name__=='__main__':unittest.main()
