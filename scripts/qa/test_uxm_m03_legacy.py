"""Independent test-only source derivation and failure/evidence controls."""
import copy
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import uxm_m03_legacy as m
import uxm_m01_legacy as old
import uxm_calibration as c
from qualification import git


WORKFLOW_SHA = '6ac3cac7db33288348374fdae20d01c8ebe8c7d5096cff0d51f23f2ea245c763'

class LegacyM03Tests(unittest.TestCase):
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

    def test_hosted_only_and_existing_checkout_refusal(self):
        with tempfile.TemporaryDirectory() as temp:
            out=Path(temp)/'probe'
            with patch.dict(os.environ,{'GITHUB_ACTIONS':'false'},clear=False):
                with self.assertRaisesRegex(ValueError,'HOSTED_ONLY'):m.prepare(c.ROOT,out)
                with self.assertRaisesRegex(ValueError,'HOSTED_ONLY'):m.capture(c.ROOT,out,out)
            self.assertFalse(out.exists())
            out.mkdir()
            with patch.dict(os.environ,{'GITHUB_ACTIONS':'true','RUNNER_OS':'Linux'},clear=False),patch.object(m.n,'expected_identity',return_value={}):
                with self.assertRaisesRegex(ValueError,'Existing predecessor checkout refused'):m.prepare(c.ROOT,out)

    def test_actual_binding_and_mutations(self):
        source=m.derive(c.ROOT)
        frozen=c.obj(c.ROOT/old.FROZEN_REL/'binding.json');env=frozen['environment'];display=copy.deepcopy(frozen['display_before']);display['viewport']['source']=source['probe_sha']
        ident=frozen['acquisition_identity'];digest='a'*64
        row={'source':source['probe_sha'],'unit':'nanoseconds','real_activity':True,'scope':'legacy-m03-synthetic-service','synthetic_framework_only':True,'independent_fixture_server_readback':True,'cancel_no_write':True,'installed_state_unchanged':True,'appearance_unchanged':True,'before_state_sha256':digest,'after_state_sha256':digest,'samples':{op:[100_000_000,150_000_000,200_000_000] for op in m.OPS}}
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp)
            common={'source':source['probe_sha'],'reference_only':True,'before_state_sha256':digest,'after_state_sha256':digest}
            c.write(folder/'reference-conflict.json',{**common,'unit':'nanoseconds','samples':{op:[100_000_000,150_000_000,200_000_000] for op in m.CONFLICT_OPS}})
            for index,module in enumerate(m.MODULES):
                for i in range(1,4):
                    p=100+index*10+i*2;d={**common,'module':module,'nonce':m.nonce(ident,module,i),'document_sha256':m.reference_digest(module),'editing':'quiet'}
                    c.write(folder/f'reference-stage-{module}-{i}.json',{**d,'pid':p})
                    c.write(folder/f'reference-restore-{module}-{i}.json',{**d,'previous_pid':p,'restored_pid':p+1,'nanoseconds':200_000_000})
            def bind(value=row,before=display,after=display,apk=digest):
                c.write(folder/'performance.json',value);return m.binding(folder,ident,source,env,apk,digest,before,after)
            result=bind();self.assertEqual(result['synthetic_service_prospective_caps_ns'],{op:250_000_000 for op in m.OPS});self.assertFalse(result['admission']);self.assertFalse(result['physical_framework_qualified']);self.assertEqual(result['new_actions_without_predecessor'],list(m.UNMEASURED));self.assertNotIn('prospective_caps_ns',result)
            c.write(folder/'binding.json',result);self.assertEqual(m.verify(c.ROOT,folder,ident),result)
            self.assertFalse(result['neutral_reference']['reviewed']);self.assertFalse(result['neutral_reference']['production_admission'])
            ref=folder/'reference-restore-chatgpt-1.json';original=c.obj(ref)
            for key,value in [('previous_pid',1),('restored_pid',original['previous_pid']),('nonce','wrong'),('reference_only',False),('document_sha256','b'*64),('nanoseconds',0),('after_state_sha256','b'*64)]:
                c.write(ref,{**original,key:value})
                with self.subTest(reference_key=key),self.assertRaises(ValueError):bind()
            c.write(ref,original)
            self.assertEqual(bind(),result)
            for key,value in [('source','c'*40),('appearance_unchanged',False),('synthetic_framework_only',False),('independent_fixture_server_readback',False),('cancel_no_write',False),('after_state_sha256','b'*64),('real_activity',False)]:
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

    def test_workflow_is_independent_and_prior_files_unchanged(self):
        import hashlib
        p=c.ROOT/'.github/workflows/hooklab-uxm03-acquisition.yml'
        from test_uxm_m05_hf01 import migrated_workflow
        original=git(c.ROOT,'show','ed163d5eade448a7476bdc48796bf312f386b5db:'+str(p.relative_to(c.ROOT)),raw=True)
        self.assertEqual(hashlib.sha256(original).hexdigest(),WORKFLOW_SHA)
        self.assertEqual(p.read_bytes(),migrated_workflow(original,'03'))
        self.assertIn('uxm_m03_legacy.py verify',p.read_text())
        self.assertNotIn('continue-on-error',p.read_text())
        self.assertIn('fetch-depth: 0',p.read_text())
        for name in ('android.yml','hooklab-ci24.yml','hooklab-uxm02-acquisition.yml'):
            path='.github/workflows/'+name
            original=git(c.ROOT,'show','d24a105234bc2e53303e53f38ef6eb1a7a5c8dad:'+path,raw=True)
            self.assertEqual((c.ROOT/path).read_bytes(),migrated_workflow(original,'02') if name=='hooklab-uxm02-acquisition.yml' else original)

        from test_uxm_m03_candidate import verify_workflow
        verify_workflow()

if __name__=='__main__':unittest.main()
