"""Ensure MCC source admission cannot alter unrelated historical CI policy."""
import subprocess
import unittest

from reviewed_ci_migration import ROOT, SEP06_ANDROID_PREIMAGE, assert_mcc_source_delta


class Sep06WorkflowDeltaTests(unittest.TestCase):
    def test_precise_source_check_and_negative_deltas(self):
        path='.github/workflows/android.yml'
        before=subprocess.check_output(['git','show',SEP06_ANDROID_PREIMAGE+':'+path],cwd=ROOT)
        after=(ROOT/path).read_bytes()
        assert_mcc_source_delta(self,before,after)
        for mutated in (
            before,
            after.replace(b'mcc_external.py --remote',b'mcc_external.py'),
            after.replace(b'GH_TOKEN: ${{ github.token }}\n        run: python3 -B scripts/qa/mcc_external.py',
                          b'GH_TOKEN: ${{ secrets.OTHER_TOKEN }}\n        run: python3 -B scripts/qa/mcc_external.py'),
            after.replace(b'python3 -B scripts/check_contract.py',b'true',1),
            after+b'\n',
        ):
            self.assertNotEqual(mutated,after)
            with self.subTest(mutated=mutated[-90:]), self.assertRaises(AssertionError):
                assert_mcc_source_delta(self,before,mutated)
        with self.assertRaises(AssertionError):
            assert_mcc_source_delta(self,before+b'\n',after)
