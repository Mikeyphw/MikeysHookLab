"""Local verification of immutable acquired evidence and fail-closed candidate comparison."""
import copy
import difflib
import hashlib
import tempfile
import unittest
from pathlib import Path

import uxm_calibration as c
import uxm_m05_candidate as m
import uxm_m05_legacy as legacy
from qualification import git


class CandidateM05Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original = m.predecessor(c.ROOT)

    def test_frozen_acquisition_and_exact_additive_workflow(self):
        b = self.original
        self.assertEqual(len(b['samples']), 23)
        self.assertEqual(sum(len(x) for x in b['samples'].values()), 69)
        self.assertFalse(b['admission'])
        self.assertEqual(len(b['unmeasured']), 8)
        path = '.github/workflows/hooklab-native-ui.yml'
        old = git(c.ROOT, 'show', m.ACQUISITION+':'+path, raw=True).decode()
        new = git(c.ROOT, 'show', 'ed163d5eade448a7476bdc48796bf312f386b5db:'+path, raw=True).decode()
        self.assertEqual(hashlib.sha256(new.encode()).hexdigest(), 'ed9e2151d3fcc4db02623f6eb86af124d34519cb27206c8d865b7c2fd0188124')
        current=(c.ROOT/path).read_bytes()
        self.assertEqual(hashlib.sha256(current).hexdigest(), '61ee7b19089cc4ab8fd8c1117d2a261e440e0adbd36a9c8dca8d35b4733933cd')
        patch = ''.join(difflib.unified_diff(old.splitlines(True), new.splitlines(True), fromfile='before', tofile='after')).encode()
        expected = (c.ROOT/'scripts/qa/fixtures/m05-native-timing-workflow.patch').read_bytes()
        self.assertEqual(hashlib.sha256(expected).hexdigest(), '4d30abd14c8a263d5fcb6f62beef6b050f39e66a37bc402670073a4c7636a503')
        self.assertEqual(patch, expected)
        self.assertFalse(any(x.startswith(b'-') and not x.startswith(b'---') for x in patch.splitlines()))
        self.assertEqual(new.count('uxm_m05_candidate.py capture'), 2)
        self.assertEqual(new.count('uxm_m05_candidate.py verify'), 3)
        from test_uxm_m05_hf02 import assert_geometry_only_extension
        assert_geometry_only_extension(self, c.ROOT, m.ACQUISITION)
        for path in ('scripts/qa/fixtures/UxmM05RemainingBaselineTest.java',legacy.PROPOSAL):
            self.assertEqual((c.ROOT/path).read_bytes(),git(c.ROOT,'show',m.ACQUISITION+':'+path,raw=True))
        self.assertEqual(set(m.PATHS),{'files/hookpacks','files/repository-cache','shared_prefs'})

    def test_exact_roster_caps_and_refusal(self):
        original = self.original
        ident = {**original['acquisition_identity'], 'source_sha':'a'*40}
        row = {'source':ident['source_sha'], 'unit':'nanoseconds', 'scope':'candidate-m05-offline-disposable',
               'before_state_sha256':original['initial_state_sha256'], 'after_state_sha256':original['initial_state_sha256'],
               'fixture_sha256':original['fixture_sha256'], 'samples':{op:[1]*7 for op in legacy.OPS},
               **{k:True for k in m.FLAGS}}
        self.assertTrue(all(v['pass'] for v in m.compare(row, ident, original).values()))
        for k, bad in [('source','b'*40), ('privileged_actions_cancelled',False), ('after_state_sha256','e'*64),
                       ('fixture_sha256',{}), ('samples',{}), ('framework_disconnected',False)]:
            with self.subTest(field=k), self.assertRaises(ValueError):
                m.compare({**row,k:bad},ident,original)
        with self.assertRaises(ValueError):
            m.compare({**row,'before_state_sha256':'e'*64,'after_state_sha256':'e'*64},ident,original)
        op=legacy.OPS[0]; cap=original['prospective_caps_ns'][op]
        self.assertFalse(m.compare({**row,'samples':{**row['samples'],op:[1]*6+[2*cap+1]}},ident,original)[op]['pass'])
        for bad in ([1,2],[1,2,False],[0,1,2]):
            with self.assertRaises(ValueError):
                m.compare({**row,'samples':{**row['samples'],op:bad}},ident,original)
        with tempfile.TemporaryDirectory() as directory:
            out=Path(directory); c.write(out/'performance.json',row)
            display=copy.deepcopy(original['display_before']);display['viewport']['source']=ident['source_sha']
            app,test='b'*64,'c'*64
            binding=m.binding(out,ident,original['environment'],app,test,display,display)
            c.write(out/'binding.json',binding);self.assertEqual(m.verify(out,ident,app,test),binding)
            wrong=copy.deepcopy(display);wrong['viewport']['insets_px'][0]+=1
            with self.assertRaisesRegex(ValueError,'predecessor viewport mismatch'):
                m.binding(out,ident,original['environment'],app,test,wrong,wrong)
            c.write(out/'binding.json',{**binding,'admission':True})
            with self.assertRaises(ValueError): m.verify(out,ident,app,test)


if __name__ == '__main__':
    unittest.main()
