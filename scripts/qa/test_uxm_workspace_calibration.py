"""Source-bound roster, refusal and cleanup controls for workspace acquisition."""
import copy
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import native_smoke as n
import uxm_full_calibration as f
import uxm_workspace_calibration as c
from uxm_calibration import WORKSPACE_OPS

IDENT={'source_sha':'a'*40,'source_tree':'b'*40,'run_id':'1','run_attempt':'1'}
HASH='a'*64
APP='c'*64
TEST='d'*64

class WorkspaceSpec(unittest.TestCase):
    def specimen(self,key):
        row=c.cases()[key];w,h=row['viewport'];screen=[0,0,w,h]
        regions={x:screen for x in ('full','content','header','controls')}
        regions['status' if row['kind']=='extension' else 'navigation']=screen
        ops=[{'kind':'fill','box':screen,'clip':screen,'color':'#ff101010','radius':0},{'kind':'text','box':[10,10,60,40],'clip':screen,'color':'#ffffffff','size':14,'bold':False,'chars':5},{'kind':'icon','box':[10,40,40,60],'clip':screen,'color':'#ffffffff'}]
        return {'schema':c.route.SCHEMA,'case':key,'viewport':row['viewport'],'theme':row['theme'],'reference_geometry_sha256':HASH,'ops':ops,'regions':regions,'approval':c.REVIEW,'admission':False},row
    def test_exact_roster_and_java_viewports(self):
        rows=c.cases();self.assertEqual(len(rows),39);self.assertEqual(sum(r['kind']=='frozen' for r in rows.values()),27);self.assertEqual(len({r['reference_id'] for r in rows.values() if r['kind']=='extension'}),6)
        p=c.ROOT/'app/src/androidTest/java/com/mikeyphw/hooklab/qa/NeutralRouteComposition.java'
        matches=re.findall(r'case "(workspace-[^"]+)":return w==(\d+)&&h==(\d+)&&theme.equals\("([^"]+)"\);',p.read_text());self.assertEqual(len(matches),39)
        self.assertEqual({k:([int(w),int(h)],t) for k,w,h,t in matches},{k:(v['viewport'],v['theme']) for k,v in rows.items()})
        for k in rows:
            s,r=self.specimen(k);self.assertEqual(c.validate_spec(s,r,HASH),s)
    def test_wrong_approval_or_primitive(self):
        for edit in (lambda s:s.update(admission=True),lambda s:s.update(approval='APPROVED'),lambda s:s['ops'][1].update(text='secret'),lambda s:s['ops'][0].update(color='#00101010'),lambda s:s['regions'].update(arbitrary=[0,0,4,4]),lambda s:s['regions'].pop('controls'),lambda s:s.update(reference_geometry_sha256='b'*64)):
            s,r=self.specimen('workspace-chatgpt-tweaks');edit(s)
            with self.subTest(edit=edit), self.assertRaises(ValueError):c.validate_spec(s,r,HASH)
    def test_extension_does_not_admit_navigation(self):
        s,r=self.specimen('workspace-extension-failed-save-negative');s['regions']['navigation']=s['regions']['full']
        with self.assertRaises(ValueError):c.validate_spec(s,r,HASH)
    def test_wrong_rotation_or_unknown_case(self):
        with tempfile.TemporaryDirectory() as d:
            for key,rotation in [('workspace-chatgpt-wide',0),('workspace-unregistered',1)]:
                with self.assertRaises(ValueError):f.instrument('fullComposition',Path(d),IDENT,APP,TEST,'neutral:'+key,rotation=rotation)
    def test_f09_roster_unchanged(self):self.assertEqual(len(c.route.cases()),15)
    def test_workflow_requires_acquisition_and_independent_verification(self):
        native=(c.ROOT/'.github/workflows/hooklab-native-ui.yml').read_text();aggregate=(c.ROOT/'.github/workflows/android.yml').read_text()
        for command in ('browser','native','performance','"$mode"'):
            self.assertIn('uxm_workspace_calibration.py '+command,native)
        self.assertIn('uxm_workspace_calibration.py verify',aggregate);self.assertIn('uxm-workspace-calibration-receipt.json',aggregate)
        self.assertIn('uxm_route_calibration.py verify',aggregate)

class WorkspacePerformance(unittest.TestCase):
    def test_read_only_evidence_and_refusals(self):
        data={'source':IDENT['source_sha'],'unit':'nanoseconds','real_activity':True,'scope':'legacy-module-actions','installed_state_unchanged':True,'before_state_sha256':HASH,'after_state_sha256':HASH,'samples':{k:[1,2,3] for k in WORKSPACE_OPS}}
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);c.write(p/'performance.json',data);self.assertEqual(len(c.performance_records(p,IDENT)),12)
            for edit in (lambda x:x.update(after_state_sha256='b'*64),lambda x:x.update(installed_state_unchanged=False),lambda x:x['samples'].pop(WORKSPACE_OPS[0]),lambda x:x['samples'].update({WORKSPACE_OPS[0]:[1,2,False]}),lambda x:x['samples'].update({WORKSPACE_OPS[0]:[1,2,120_000_000_001]}),lambda x:x.update(source='e'*40),lambda x:x.update(scope='migrated-approved')):
                bad=copy.deepcopy(data);edit(bad);c.write(p/'performance.json',bad)
                with self.subTest(edit=edit),self.assertRaises(ValueError):c.performance_records(p,IDENT)

class WorkspaceLifecycle(unittest.TestCase):
    def exercise(self,fail_capture=False,fail_restore=False):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/'out';order=[];original={'size':['1080x2400','780x1688'],'rotation_state':{},'viewport':{}}
            def setup(size,*args):order.append(('size',tuple(size)));return {'rotation':int(size[0]>size[1])}
            def capture(*args):
                order.append(('capture',args[5]));
                if fail_capture:raise ValueError('primary capture fault')
            def restore(*args):
                order.append(('restore',None))
                if fail_restore:raise ValueError('cleanup fault')
                return original
            with patch.object(n,'guard'),patch.object(n,'expected_identity',return_value=IDENT),patch.object(n,'digest',return_value=APP),patch.object(n,'one'),patch.object(n,'installed_digest'),patch.object(c,'verify_browser'),patch.object(f,'display_snapshot',return_value=original),patch.object(f,'configure_viewport',side_effect=setup),patch.object(c,'capture_case',side_effect=capture),patch.object(f,'restore_display',side_effect=restore),patch.object(c,'native_records',return_value={}):
                if fail_capture or fail_restore:
                    with self.assertRaisesRegex(ValueError,'primary capture fault' if fail_capture else 'cleanup fault'):c.native(out,None)
                    self.assertFalse((out/'binding.json').exists());self.assertEqual((out/'restoration-failure.json').exists(),fail_restore)
                else:
                    c.native(out,None);self.assertEqual(len([x for x in order if x[0]=='capture']),39);self.assertFalse(c.obj(out/'binding.json')['admission'])
                self.assertEqual(order[-1],('restore',None))
    def test_complete(self):self.exercise()
    def test_capture_failure_restores(self):self.exercise(fail_capture=True)
    def test_restore_failure_refuses_binding(self):self.exercise(fail_restore=True)
    def test_primary_error_preserved(self):self.exercise(fail_capture=True,fail_restore=True)

if __name__=='__main__':unittest.main()
