"""HF16 policy boundaries, exact diagnostic attribution, and rollback controls."""
import tempfile
import unittest
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import patch

import uxm_candidate_campaign as campaign
import uxm_timing_policy as policy
from uxm_candidate_failure import terminal_details

IDENT={'source_sha':'a'*40,'run_id':'12','run_attempt':'1'}
MS=1_000_000


class HF16(unittest.TestCase):
    def test_median_and_absolute_ceiling_independently_enforced(self):
        cap=400*MS
        single=[310*MS]*6+[650*MS]
        self.assertTrue(policy.evaluate(single,cap)['pass'])
        self.assertEqual(policy.evaluate(single,cap)['median_target_ns'],500*MS)
        self.assertFalse(policy.evaluate([501*MS]*4+[310*MS]*3,cap)['pass'])
        self.assertFalse(policy.evaluate([310*MS]*6+[801*MS],cap)['pass'])
        for bad in ([1]*3,[1]*8,[1]*6+[True],[1]*6+[0],[1]*6+[-1]):
            with self.subTest(samples=bad),self.assertRaises(ValueError):policy.evaluate(bad,cap)

    def test_first_search_is_not_discarded_or_subtracted(self):
        warm=[469*MS,516*MS,600*MS,800*MS,900*MS,1000*MS,1500*MS]
        first=3647*MS
        result=policy.search([first,*warm]);self.assertTrue(result['pass'])
        self.assertEqual(result['samples'],warm);self.assertEqual(result['first_search_ns'],first)
        self.assertEqual(result['median_target_ns'],1000*MS);self.assertEqual(result['absolute_ceiling_ns'],2000*MS)
        self.assertFalse(policy.search([6000*MS+1,*warm])['pass'])
        self.assertFalse(policy.search([first,*([1000*MS+1]*7)])['pass'])
        self.assertFalse(policy.search([first,*([500*MS]*6),2000*MS+1])['pass'])

    def test_terminal_diagnostics_exact_test_and_allowlist(self):
        klass='com.mikeyphw.hooklab.qa.UxmM04RepositoryCandidateTest'
        expected=klass+'#candidateRepositoryPerformance'
        stack='INSTRUMENTATION_STATUS: stack=java.lang.AssertionError: CALIBRATION_PHASE_VERSION_HISTORY_CANCEL\nCaused by: androidx.test.espresso.NoMatchingViewException: private-token\n  at '+klass+'.dialog(UxmM04RepositoryCandidateTest.java:55)\n at com.untrusted.Private.log(Private.java:1)\n'
        def terminal(test):return stack+'INSTRUMENTATION_STATUS: class='+klass+'\nINSTRUMENTATION_STATUS: test='+test+'\nINSTRUMENTATION_STATUS_CODE: -2\n'
        result=terminal_details(terminal('candidateRepositoryPerformance'),expected,{'VERSION_HISTORY_CANCEL'},(klass,))
        self.assertEqual(result['phases'],['VERSION_HISTORY_CANCEL'])
        self.assertIn('androidx.test.espresso.NoMatchingViewException',result['exception_classes'])
        self.assertEqual(result['source_frames'],[klass+'.dialog(UxmM04RepositoryCandidateTest.java:55)'])
        self.assertNotIn('private-token',str(result))
        self.assertEqual(terminal_details(terminal('other'),expected,{'VERSION_HISTORY_CANCEL'},(klass,))['exception_classes'],[])

    def test_real_isolation_transaction_with_fake_adb_state(self):
        originals={campaign.STATE[0]:'installed',campaign.STATE[-1]:'prefs'}
        for fail in (False,True):
            with self.subTest(fail=fail):
                state=dict(originals);backup=campaign.transaction_paths(IDENT)[-1]
                def adb(*args,state=state):
                    if 'mv' in args:state[args[-1]]=state.pop(args[-2])
                    elif 'mkdir' in args:state[args[-1]]='directory'
                    elif 'rm' in args:state.pop(args[-1])
                    elif 'rmdir' in args:
                        self.assertFalse(any(p.startswith(args[-1]+'/') for p in state));state.pop(args[-1])
                with patch.object(campaign.transport,'boot_identity',return_value='a'*8+'-aaaa-aaaa-aaaa-'+'a'*12),patch.object(campaign.transport,'ensure_same_boot',return_value=False),patch.object(campaign,'apk_pair',return_value=('a'*64,'b'*64)),patch.object(campaign.n,'installed_digest'),patch.object(campaign.n,'guard'),patch.object(campaign.n,'adb',side_effect=adb),patch.object(campaign,'exists',side_effect=lambda p,state=state:p in state):
                    try:
                        with campaign.isolated_stage(IDENT):
                            self.assertFalse(any(p in state for p in campaign.STATE))
                            for path in campaign.STATE:state[path]='disposable'
                            if fail:raise ValueError('stage failed')
                    except ValueError as exc:
                        self.assertTrue(fail);self.assertEqual(str(exc),'stage failed')
                    self.assertEqual({p:state[p] for p in campaign.STATE if p in state},originals)
                    self.assertNotIn(backup,state)
                    self.assertFalse(any(p.startswith(backup+'/') for p in state))

    def test_stranded_nested_transaction_retains_originals(self):
        backup=campaign.transaction_paths(IDENT)[-1];nested=campaign.transaction_paths(IDENT)[0]
        state={campaign.STATE[0]:'original'}
        def adb(*args):
            if 'mv' in args:state[args[-1]]=state.pop(args[-2])
            elif 'mkdir' in args:state[args[-1]]='directory'
            elif 'rm' in args or 'rmdir' in args:self.fail('unsafe destructive cleanup')
        with patch.object(campaign.transport,'boot_identity',return_value='a'*8+'-aaaa-aaaa-aaaa-'+'a'*12),patch.object(campaign.transport,'ensure_same_boot',return_value=False),patch.object(campaign,'apk_pair',return_value=('a'*64,'b'*64)),patch.object(campaign.n,'installed_digest'),patch.object(campaign.n,'guard'),patch.object(campaign.n,'adb',side_effect=adb),patch.object(campaign,'exists',side_effect=lambda p:p in state):
            with self.assertRaisesRegex(ValueError,'Unresolved nested'),campaign.isolated_stage(IDENT):state[nested]='recovery'
            self.assertEqual(state[backup+'/0'],'original');self.assertIn(nested,state)
            with self.assertRaisesRegex(ValueError,'Unresolved campaign'),campaign.isolated_stage(IDENT):self.fail('unsafe entry')

    def test_success_without_restoration_cannot_pass(self):
        with tempfile.TemporaryDirectory() as folder:
            values=iter(({'state':'original'},{'state':'changed'}));calls=[]
            rc=campaign.run_campaign(Path(folder),'shared',IDENT,observe=lambda:next(values),execute=lambda a:calls.append(a) or 0,recover=lambda:None,isolate=lambda _:nullcontext())
            report=campaign.c.obj(Path(folder)/'hooklab-uxm-candidate-campaign.json')
            self.assertEqual(rc,1);self.assertEqual(len(calls),1)
            self.assertEqual(report['stages'][0]['status'],'FAILED_STATE_RESTORATION')
            self.assertTrue(all(r['status']=='NOT_RUN_UNSAFE_PREDECESSOR' for r in report['stages'][1:]))


if __name__=='__main__':unittest.main()
