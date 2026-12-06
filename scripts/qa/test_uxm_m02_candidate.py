"""Independent candidate evidence rejection and production JVM projection tests."""
import copy
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import uxm_m02_candidate as m
import visual_routes as v


class CandidateM02(unittest.TestCase):
    def setUp(self):
        self.old=m.predecessor(m.c.ROOT)
        self.ident={**self.old['acquisition_identity'],'source_sha':'a'*40,'source_tree':'b'*40}
        self.row={'source':self.ident['source_sha'],'unit':'nanoseconds','scope':'candidate-m02-actions','real_activity':True,'synthetic_framework_only':True,'appearance_unchanged':True,'installed_state_unchanged':True,'before_state_sha256':'c'*64,'after_state_sha256':'c'*64,'samples':{k:[1]*6+[n] for k,n in self.old['prospective_caps_ns'].items()}}
    def test_real_predecessor_caps_and_boundary(self):
        self.assertEqual(self.old['prospective_caps_ns'],{'catalog-row-to-tweaks':2800000000,'hook-detail':650000000,'app-scope-grant-confirm':1150000000,'app-scope-remove-confirm':2000000000})
        self.assertTrue(all(x['pass'] for x in m.compare(self.row,self.ident,self.old).values()))
        for k,cap in self.old['prospective_caps_ns'].items():
            r=copy.deepcopy(self.row);r['samples'][k][-1]=(2_000_000_000 if k=='hook-detail' else 2*cap)+1
            self.assertFalse(m.compare(r,self.ident,self.old)[k]['pass'])
    def test_hf16_actual_hook_detail_samples_and_new_boundaries(self):
        row=copy.deepcopy(self.row);op='hook-detail'
        row['samples'][op]=[816155478,728654238,886255066,1409017845,970294202,861990076,878428587]
        comparison=m.compare(row,self.ident,self.old)[op]
        self.assertEqual(comparison['cap_ns'],650_000_000)
        self.assertEqual(comparison['median_ns'],878428587)
        self.assertEqual(comparison['median_target_ns'],1_000_000_000)
        self.assertEqual(comparison['absolute_ceiling_ns'],2_000_000_000)
        self.assertTrue(comparison['pass'])
        for bad in ([1_000_000_001]*4+[1]*3,[1]*6+[2_000_000_001]):
            row['samples'][op]=bad
            self.assertFalse(m.compare(row,self.ident,self.old)[op]['pass'])
    def test_reject_unbound_or_incomplete_evidence(self):
        for change in (lambda r:r.update(source='b'*40),lambda r:r.update(appearance_unchanged=False),lambda r:r.update(after_state_sha256='a'*64),lambda r:r.update(admission=True),lambda r:r.update(synthetic_framework_only=False),lambda r:r['samples'].pop('hook-detail'),lambda r:r['samples'].update({'hook-detail':[True,2,3]}),lambda r:r['samples'].update({'hook-detail':[1,2]})):
            r=copy.deepcopy(self.row);change(r)
            with self.assertRaises(ValueError):m.compare(r,self.ident,self.old)
    def test_exact_binding_and_slow_refusal(self):
        env=self.old['environment'];display=copy.deepcopy(self.old['display_before']);display['viewport']['source']=self.ident['source_sha']
        with tempfile.TemporaryDirectory() as temp:
            out=Path(temp);app='d'*64;test='e'*64
            m.c.write(out/'performance.json',self.row);b=m.binding(out,self.ident,env,app,test,display,display);m.c.write(out/'binding.json',b)
            self.assertEqual(m.verify(out,self.ident,app,test),b);self.assertFalse(b['admission']);self.assertFalse(b['physical_framework_qualified'])
            with self.assertRaises(ValueError):m.verify(out,self.ident,test,app)
            with self.assertRaises(ValueError):m.binding(out,self.ident,{**env,'platform_tools_revision':'999.0'},app,test,display,display)
            m.c.write(out/'binding.json',{**b,'admission':True})
            with self.assertRaises(ValueError):m.verify(out,self.ident,app,test)
            self.row['samples']['hook-detail'][-1]=2_000_000_001;m.c.write(out/'performance.json',self.row);m.c.write(out/'binding.json',m.binding(out,self.ident,env,app,test,display,display))
            with self.assertRaisesRegex(ValueError,'exceeds measured cap'):m.verify(out,self.ident,app,test)
    def test_new_body_roster_preserves_old_readers(self):
        for schema,expected in ((v.M01_SCHEMA,'Tweak preference'),(v.M02_SCHEMA,'Activation'),(None,'Tweak preference')):
            self.assertEqual(v.native_policy({'navigation_schema':schema},'hook-detail')[4]['preference']['label'],expected)
        with patch.object(v,'successor_source',return_value=True),patch.object(v,'_source_bytes',return_value=b"M02_SCHEMA='hooklab.uxm.m02-navigation.v1'"):
            with self.assertRaises(ValueError):v.native_policy({'navigation_schema':v.M01_SCHEMA,'build_source':'a'*40},'hook-detail',True)
            self.assertEqual(v.native_policy({'navigation_schema':v.M02_SCHEMA,'build_source':'a'*40},'group-detail',True)[4]['evidence']['label'],'Activity')
    def test_actual_jvm_projection(self):
        base=m.c.ROOT/'app/src/main/java/com/mikeyphw/hooklab'
        with tempfile.TemporaryDirectory() as temp:
            subprocess.run(['javac','--release','17','-Xlint:all','-Werror','-d',temp,*[str(base/p) for p in ('core/TweakSpec.java','core/TweakCompatibility.java','ui/FrameworkSnapshot.java','ui/WorkspaceHookState.java')],str(m.c.ROOT/'scripts/qa/UxmM02StateChecks.java')],check=True,timeout=30)
            result=subprocess.run(['java','-cp',temp,'UxmM02StateChecks'],capture_output=True,text=True,check=True,timeout=30)
            self.assertIn('UXM_M02_STATE_PASS cases=653',result.stdout)

if __name__=='__main__':unittest.main()
