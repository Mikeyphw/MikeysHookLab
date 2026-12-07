"""HF25: strictly scoped expanded publisher-review timing policy."""
import copy
import tempfile
import unittest
from pathlib import Path

import uxm_calibration as c
import uxm_m04_candidate as m
import uxm_m04_legacy as legacy
import uxm_timing_policy as policy

OP = 'publisher-revoke-review'
CAP = 850_000_000
TARGET = 1_250_000_000
CEILING = 1_700_000_000
# Run 47893698698 attempt 1, artifact 16095003210, ZIP SHA-256
# dd77a6d1e997cd74c449cbff2d5f6446772ba0fa07ddd2ede7fff858e48a9744.
OBSERVED = [927987926, 1055469679, 1178727334, 1008040891, 1065900517, 964758905, 1126995111]


class HF25(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original = m.predecessor(c.ROOT)
        cls.ident = {**cls.original['acquisition_identity'], 'source_sha': 'a'*40}

    def row(self, samples):
        return {'source': self.ident['source_sha'], 'unit': 'nanoseconds', 'scope': 'candidate-m04-offline-disposable',
                'before_state_sha256': 'a'*64, 'after_state_sha256': 'a'*64,
                'fixture_sha256': self.original['fixture_sha256'], **{key: True for key in m.FLAGS},
                'samples': {**{op: [4]*7 for op in legacy.OPS}, OP: samples},
                'session_remove_phases': [[1, 1, 1, 1] for _ in range(7)],
                'session_remove_internal': [[0, 1, 1, 2, 2, 3, 4] for _ in range(7)]}

    def test_approved_scope_and_exact_boundary(self):
        self.assertEqual(self.original['prospective_caps_ns'][OP], CAP)
        self.assertFalse(policy.evaluate(OBSERVED, CAP)['pass'])
        for values, passed in ((OBSERVED, True), ([TARGET]*7, True), ([TARGET]*6+[CEILING], True),
                               ([TARGET+1]*4+[1]*3, False), ([1]*6+[CEILING+1], False)):
            with self.subTest(values=values):
                results = m.compare(self.row(values), self.ident, self.original)
                actual = results[OP]
                self.assertEqual(actual, policy.publisher_revoke_review(values, CAP))
                self.assertEqual(actual['pass'], passed)
                self.assertEqual(actual['samples'], values)
                self.assertEqual(actual['cap_ns'], CAP)
                self.assertEqual(actual['median_target_ns'], TARGET)
                self.assertEqual(actual['absolute_ceiling_ns'], CEILING)
                self.assertEqual(actual['comparison_kind'], 'expanded-journey')
                self.assertEqual(actual['policy'], 'hooklab.uxm.timing.publisher-revoke-review.hf25.v1')
                for op in set(legacy.OPS)-{OP, 'session-remove'}:
                    self.assertEqual(results[op], policy.evaluate([4]*7, self.original['prospective_caps_ns'][op]))
                removal = results['session-remove'].copy()
                for k in ('phase_names', 'phase_samples_ns', 'internal_mark_names', 'internal_marks_from_start_ns'):
                    removal.pop(k)
                self.assertEqual(removal, policy.session_remove([4]*7, 450_000_000))

    def test_invalid_samples_caps_and_state_fail_closed(self):
        for bad in ([1]*6, [1]*8, [True]*7, [0]*7, [-1]*7, [1.0]*7, [120_000_000_001]*7):
            with self.subTest(samples=bad), self.assertRaises(ValueError):
                policy.publisher_revoke_review(bad, CAP)
        for bad_cap in (CAP+1, CAP-1, float(CAP), True):
            with self.subTest(cap=bad_cap), self.assertRaises(ValueError):
                policy.publisher_revoke_review(OBSERVED, bad_cap)
        row = self.row(OBSERVED)
        for key, value in [('source', 'b'*40), ('after_state_sha256', 'b'*64), ('credential_cleared_on_stop', False),
                           ('framework_disconnected', False), ('appearance_unchanged', False)]:
            with self.subTest(field=key), self.assertRaises(ValueError):
                m.compare({**row, key: value}, self.ident, self.original)
        invalid = copy.deepcopy(row); del invalid['samples'][OP]
        with self.assertRaises(ValueError): m.compare(invalid, self.ident, self.original)

    def test_bound_verifier_refuses_old_or_tampered_comparisons(self):
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory); c.write(out/'performance.json', self.row(OBSERVED))
            display = copy.deepcopy(self.original['display_before']); display['viewport']['source'] = self.ident['source_sha']
            app, test = 'b'*64, 'c'*64
            bound = m.binding(out, self.ident, self.original['environment'], app, test, display, display)
            self.assertEqual(bound['timing_policy'], 'hooklab.uxm.timing.m04.hf25.v1')
            c.write(out/'binding.json', bound)
            self.assertEqual(m.verify(out, self.ident, app, test), bound)
            for k,v in [('median_target_ns', TARGET+1), ('cap_ns', CAP+1), ('samples', [1]*7), ('pass', False)]:
                bad = copy.deepcopy(bound); bad['comparison'][OP][k] = v; c.write(out/'binding.json', bad)
                with self.subTest(field=k), self.assertRaises(ValueError): m.verify(out, self.ident, app, test)
            c.write(out/'binding.json', {**bound, 'timing_policy': 'hooklab.uxm.timing.m04.hf21.v1'})
            with self.assertRaises(ValueError): m.verify(out, self.ident, app, test)
            c.write(out/'performance.json', self.row([TARGET+1]*7))
            c.write(out/'binding.json', m.binding(out, self.ident, self.original['environment'], app, test, display, display))
            with self.assertRaisesRegex(ValueError, 'exceeds measured cap'): m.verify(out, self.ident, app, test)


if __name__ == '__main__': unittest.main()
