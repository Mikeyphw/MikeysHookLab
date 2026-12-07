"""Local verification of immutable acquired evidence and fail-closed candidate comparison."""
import copy
import difflib
import hashlib
import tempfile
import unittest
from pathlib import Path

import uxm_calibration as c
import uxm_m04_candidate as m
import uxm_m04_legacy as legacy
from qualification import git


class CandidateM04Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original = m.predecessor(c.ROOT)

    def test_frozen_acquisition_and_exact_additive_workflow(self):
        b = self.original
        self.assertEqual(len(b['samples']), 22)
        self.assertEqual(sum(len(x) for x in b['samples'].values()), 66)
        self.assertFalse(b['admission'])
        self.assertEqual(len(b['unmeasured']), 6)
        path = '.github/workflows/hooklab-native-ui.yml'
        old = git(c.ROOT, 'show', m.ACQUISITION+':'+path, raw=True).decode()
        new = git(c.ROOT, 'show', '53c74321eb570cb9c8cb43f2710836f7e6e60905:'+path, raw=True).decode()
        patch = ''.join(difflib.unified_diff(old.splitlines(True), new.splitlines(True), fromfile='before', tofile='after')).encode()
        expected = (c.ROOT/'scripts/qa/fixtures/m04-native-timing-workflow.patch').read_bytes()
        self.assertEqual(hashlib.sha256(expected).hexdigest(), 'cb7a8b5f4d5eb6542795f96e1111556cb17f63e1dce7a782ef8632e8ff63058e')
        self.assertEqual(patch, expected)
        self.assertFalse(any(x.startswith(b'-') and not x.startswith(b'---') for x in patch.splitlines()))
        self.assertEqual(new.count('uxm_m04_candidate.py capture'), 2)
        self.assertEqual(new.count('uxm_m04_candidate.py verify'), 3)

    def test_exact_roster_caps_and_refusal(self):
        original = self.original
        ident = {**original['acquisition_identity'], 'source_sha':'a'*40}
        row = {'source':ident['source_sha'], 'unit':'nanoseconds', 'scope':'candidate-m04-offline-disposable',
               'before_state_sha256':'a'*64, 'after_state_sha256':'a'*64,
               'fixture_sha256':original['fixture_sha256'], 'samples':{op:[4]*7 for op in legacy.OPS}, 'session_remove_phases':[[1,1,1,1] for _ in range(7)], 'session_remove_internal':[[0,1,1,2,2,3,4] for _ in range(7)],
               **{k:True for k in m.FLAGS}}
        self.assertTrue(all(v['pass'] for v in m.compare(row, ident, original).values()))
        for k, bad in [('source','b'*40), ('credential_cleared_on_stop',False), ('after_state_sha256','e'*64),
                       ('fixture_sha256',{}), ('samples',{}), ('framework_disconnected',False)]:
            with self.subTest(field=k), self.assertRaises(ValueError):
                m.compare({**row,k:bad},ident,original)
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
            c.write(out/'binding.json',{**binding,'admission':True})
            with self.assertRaises(ValueError): m.verify(out,ident,app,test)


if __name__ == '__main__':
    unittest.main()
