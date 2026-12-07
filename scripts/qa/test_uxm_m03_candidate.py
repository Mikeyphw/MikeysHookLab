"""Local verifier regressions. Synthetic input is test-only, never hosted evidence."""
import copy
import difflib
import hashlib
import tempfile
import unittest
from pathlib import Path

import uxm_calibration as c
import uxm_m03_candidate as m
import uxm_m03_legacy as legacy
from qualification import git


def verify_workflow():
    path='.github/workflows/hooklab-native-ui.yml'
    old=git(c.ROOT,'show','248a9a4167dc3e5b634e0c2102ce2f566d66b27e:'+path,raw=True).decode()
    new=git(c.ROOT,'show','db14b8d3b6b16c26361d2bdedd903ccf6e095020:'+path,raw=True).decode()
    patch=''.join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile='before',tofile='after')).encode()
    expected=(c.ROOT/'scripts/qa/fixtures/m03-native-timing-workflow.patch').read_bytes()
    if hashlib.sha256(expected).hexdigest()!='d54adb207e2e597f4fda142ea619dda7c237b4e1aed7617c4c57ab5d68c600f4' or patch!=expected or any(l.startswith(b'-') and not l.startswith(b'---') for l in patch.splitlines()):raise AssertionError('M03 additive workflow drift')

class CandidateM03Tests(unittest.TestCase):
    def test_acquisition_and_exact_workflow(self):
        b=m.predecessor(c.ROOT);self.assertFalse(b['admission']);self.assertFalse(b['neutral_reference']['reviewed']);self.assertEqual(len(b['samples']),16);self.assertEqual(len(b['neutral_reference']['samples']),6);verify_workflow()
    def test_source_bound_timing_and_restore_refusals(self):
        original=m.predecessor(c.ROOT);ident={**original['acquisition_identity'],'source_sha':'a'*40,'run_id':'42','run_attempt':'1'};state='f'*64
        common={'source':ident['source_sha'],'before_state_sha256':state,'after_state_sha256':state}
        samples={op:[1]*7 for op in (*m.OPS,*m.CONFLICT_OPS)}
        row={**common,'unit':'nanoseconds','scope':'candidate-m03-synthetic-service','samples':samples,**{k:True for k in ('real_activity','synthetic_framework_only','independent_fixture_server_readback','cancel_no_write','installed_state_unchanged','appearance_unchanged')}}
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp);c.write(folder/'performance.json',row)
            def progress(samples):
                c.write(folder/'progress.json',{'schema':'hooklab.m03.progress.v1','source':ident['source_sha'],'status':'DIAGNOSTIC_NOT_ADMISSION','rows':[{'trial':i,'operation':op,'elapsed_ns':samples[op][i-1],'components_ns':[0,0,0,samples[op][i-1]]} for i in range(1,8) for op in m.PROGRESS_OPS]})
            progress(samples)
            for j,module in enumerate(m.MODULES):
                for i in range(1,8):
                    pid=100+j*20+i*2;value={**common,'module':module,'nonce':legacy.nonce(ident,module,i),'editing':'quiet','document_sha256':legacy.reference_digest(module),'revision':f'{pid:032x}'}
                    c.write(folder/f'stage-{module}-{i}.json',{**value,'pid':pid});c.write(folder/f'restore-{module}-{i}.json',{**value,'previous_pid':pid,'restored_pid':pid+1,'nanoseconds':3})
            result=m.records(folder,ident,original);self.assertEqual(len(result),11);self.assertTrue(all(x['pass'] for x in result.values()));self.assertEqual(sum(x['baseline']=='neutral-reference' for x in result.values()),3)
            path=folder/'restore-chatgpt-1.json';saved=c.obj(path)
            for key,bad in [('previous_pid',1),('restored_pid',saved['previous_pid']),('nonce','bad'),('revision','e'*32),('document_sha256','e'*64),('nanoseconds',0)]:
                c.write(path,{**saved,key:bad});
                with self.subTest(field=key),self.assertRaises(ValueError):m.records(folder,ident,original)
            c.write(path,saved)
            for key,bad in [('source','b'*40),('cancel_no_write',False),('independent_fixture_server_readback',False),('after_state_sha256','e'*64)]:
                c.write(folder/'performance.json',{**row,key:bad})
                with self.subTest(field=key),self.assertRaises(ValueError):m.records(folder,ident,original)
            c.write(folder/'performance.json',row)
            op=m.OPS[0];cap=result[op]['cap_ns'];bad_samples={**samples,op:[1]*6+[2*cap+1]};c.write(folder/'performance.json',{**row,'samples':bad_samples});progress(bad_samples);self.assertFalse(m.records(folder,ident,original)[op]['pass'])
            c.write(folder/'performance.json',row);progress(samples)
            display=copy.deepcopy(original['display_before']);display['viewport']['source']=ident['source_sha'];env=original['environment'];app='b'*64;test='c'*64
            binding=m.binding(folder,ident,env,app,test,display,display);c.write(folder/'binding.json',binding);self.assertEqual(m.verify(folder,ident,app,test),binding)
            c.write(folder/'binding.json',{**binding,'admission':True})
            with self.assertRaises(ValueError):m.verify(folder,ident,app,test)
if __name__=='__main__':unittest.main()
