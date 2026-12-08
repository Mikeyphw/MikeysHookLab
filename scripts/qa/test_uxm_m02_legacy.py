"""Independent test-only source derivation and failure/evidence controls."""
import copy
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

# Native forward validation imports this module from the repository root.
qa_path=str(Path(__file__).resolve().parent)
if qa_path not in sys.path:sys.path.insert(0,qa_path)
import uxm_calibration as c
import uxm_m01_legacy as old
import uxm_m02_legacy as m
from qualification import git


class LegacyM02Tests(unittest.TestCase):
    def test_exact_two_file_predecessor(self):
        a=m.derive(c.ROOT);self.assertEqual(a,m.derive(c.ROOT))
        self.assertEqual(git(c.ROOT,'rev-parse',a['probe_sha']+'^'),m.BASE)
        self.assertEqual(set(git(c.ROOT,'diff','--name-only',m.BASE,a['probe_sha']).splitlines()),{x[0] for x in m.FIXTURES})
        for path,sha,fixture,anchor in m.FIXTURES:
            original=git(c.ROOT,'show',m.BASE+':'+path,raw=True)
            snippet=(c.ROOT/'scripts/qa/fixtures'/fixture).read_bytes()
            result=git(c.ROOT,'show',a['probe_sha']+':'+path,raw=True)
            self.assertEqual(result.replace(snippet,b'',1),original)
            self.assertEqual(a['probe_files'][path],__import__('hashlib').sha256(result).hexdigest())

    def test_frozen_proof_and_new_scope_probe_remain_separate(self):
        from uxm_m02_candidate import predecessor
        frozen=predecessor(c.ROOT)
        self.assertEqual(frozen['predecessor'],m.derive(c.ROOT,frozen=True))
        self.assertNotEqual(frozen['predecessor']['probe_sha'],m.derive(c.ROOT)['probe_sha'])
        self.assertFalse(frozen['admission'])

    def test_failure_source_frame_allowlist(self):
        good='com.mikeyphw.hooklab.ui.FrameworkFixtureTest.m02ScopeFrame(FrameworkFixtureTest.java:125)'
        output='\n'.join(['    at '+good,'    at '+good,
            '    at com.mikeyphw.hooklab.ui.FrameworkFixtureTest.m02ScopeFrame(Secret.java:125)',
            '    at com.mikeyphw.hooklab.ui.FrameworkFixtureTest.m02ScopeFrame(FrameworkFixtureTest.java:99999)',
            '    at com.mikeyphw.hooklab.ui.Unrelated.hidden(Unrelated.java:1)',
            'credential=not-a-frame'])
        self.assertEqual(m.safe_failure_frames(output,'FrameworkFixtureTest'),[good])
        self.assertEqual(m.safe_failure_frames(output,'UxmM04RepositoryBaselineTest'),[])

    def test_hosted_only_and_existing_checkout_refusal(self):
        with tempfile.TemporaryDirectory() as temp:
            out=Path(temp)/'probe'
            with patch.dict(os.environ,{'GITHUB_ACTIONS':'false'},clear=False):
                with self.assertRaisesRegex(ValueError,'HOSTED_ONLY'):m.prepare(c.ROOT,out)
                with self.assertRaisesRegex(ValueError,'HOSTED_ONLY'):m.capture(c.ROOT,out,out)
            self.assertFalse(out.exists())
            out.mkdir()
            with patch.dict(os.environ,{'GITHUB_ACTIONS':'true','RUNNER_OS':'Linux'},clear=False),patch.object(m.n,'expected_identity',return_value={}),self.assertRaisesRegex(ValueError,'Existing predecessor checkout refused'):
                m.prepare(c.ROOT,out)

    def test_actual_binding_and_mutations(self):
        source=m.derive(c.ROOT)
        frozen=c.obj(c.ROOT/old.FROZEN_REL/'binding.json');env=frozen['environment'];display=copy.deepcopy(frozen['display_before']);display['viewport']['source']=source['probe_sha']
        ident=frozen['acquisition_identity'];digest='a'*64
        row={'source':source['probe_sha'],'unit':'nanoseconds','real_activity':True,'scope':'legacy-m02-actions','synthetic_framework_only':True,'installed_state_unchanged':True,'appearance_unchanged':True,'before_state_sha256':digest,'after_state_sha256':digest,'samples':{op:[100_000_000,150_000_000,200_000_000] for op in m.OPS}}
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp)
            def bind(value=row,before=display,after=display,apk=digest):
                c.write(folder/'performance.json',value);return m.binding(folder,ident,source,env,apk,digest,before,after)
            result=bind();self.assertEqual(result['prospective_caps_ns'],{op:250_000_000 for op in m.OPS});self.assertFalse(result['admission']);self.assertFalse(result['physical_framework_qualified'])
            c.write(folder/'binding.json',result);self.assertEqual(m.verify(c.ROOT,folder,ident),result)
            for key,value in [('source','c'*40),('appearance_unchanged',False),('synthetic_framework_only',False),('after_state_sha256','b'*64),('real_activity',False)]:
                with self.subTest(key=key),self.assertRaisesRegex(ValueError,'measurement/state drift'):bind({**row,key:value})
            for samples in ([0,1,2],[True,1,2],[1,2],[1,2,120_000_000_001]):
                with self.subTest(samples=samples),self.assertRaisesRegex(ValueError,'Invalid predecessor samples'):bind({**row,'samples':{**row['samples'],m.OPS[0]:samples}})
            with self.assertRaises(ValueError):bind({**row,'samples':{op:row['samples'][op] for op in m.OPS[1:]}})
            with self.assertRaises(ValueError):bind(after={**display,'size':['unrelated',None]})
            with self.assertRaises(ValueError):bind(apk='invalid')
            result=bind();c.write(folder/'binding.json',{**result,'admission':True})
            with self.assertRaisesRegex(ValueError,'binding drift'):m.verify(c.ROOT,folder,ident)
            c.write(folder/'binding.json',result);(folder/'failure.json').write_text('{}')
            with self.assertRaises(ValueError):m.verify(c.ROOT,folder,ident)

    def test_independent_hosted_workflow_and_production_workflow_unchanged(self):
        p=c.ROOT/'.github/workflows/hooklab-uxm02-acquisition.yml'
        # The successful acquisition workflow is an immutable reviewed input.
        # Exact bytes enforce permissions, dependency independence, runner and all other settings
        # without introducing an undeclared PyYAML dependency into the ordinary source job.
        original=git(c.ROOT,'show','4f70f7208201756b235916b99dac05efa8f536f8:'+str(p.relative_to(c.ROOT)),raw=True)
        from test_uxm_m05_hf01 import migrated_workflow
        self.assertEqual(p.read_bytes(), migrated_workflow(original, "02"))
        self.assertIn('fetch-depth: 0',p.read_text())
        self.assertNotIn('continue-on-error',p.read_text());self.assertIn('uxm_m02_legacy.py verify',p.read_text())
        self.assertIn('hooklab-predecessor-build',p.read_text());self.assertIn('api-level: 36',p.read_text())
        for name in ('android.yml','hooklab-ci24.yml'):
            path='.github/workflows/'+name
            original=git(c.ROOT,'show','654f1eb4e8a63b6be4e73f70d9ea4d34cf5d0fb4:'+path,raw=True)
            if name=='android.yml':
                from reviewed_ci_migration import assert_reviewed_workflow
                assert_reviewed_workflow(self,name,original)
            else:self.assertEqual((c.ROOT/path).read_bytes(),original)

    def test_native_workflow_additions_exact(self):
        import difflib
        import hashlib
        path='.github/workflows/hooklab-native-ui.yml'
        old=git(c.ROOT,'show','654f1eb4e8a63b6be4e73f70d9ea4d34cf5d0fb4:'+path,raw=True).decode()
        new=git(c.ROOT,'show','d24a105234bc2e53303e53f38ef6eb1a7a5c8dad:'+path,raw=True).decode()
        from test_uxm_m03_candidate import verify_workflow
        verify_workflow()
        patch=''.join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile='before',tofile='after'))
        expected=(c.ROOT/'scripts/qa/fixtures/m02-native-timing-workflow.patch').read_bytes()
        self.assertEqual(hashlib.sha256(expected).hexdigest(),'e87fc0fc746d24886d2f371a0b3d5aaf42e3b15cd22c9438dd67bad57a8e2fec')
        self.assertEqual(patch.encode(),expected)
        self.assertFalse(any(line.startswith('-') and not line.startswith('---') for line in patch.splitlines()))

if __name__=='__main__':unittest.main()
