"""Neutral geometry/identity and restoration controls; no browser or Android dependency."""
import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import native_smoke as n
import uxm_full_calibration as f
import uxm_route_calibration as c

HASH='a'*64
IDENT={'source_sha':'a'*40,'source_tree':'b'*40,'run_id':'1','run_attempt':'1'}
APP='c'*64
TEST='d'*64

def specimen(case='shell-rail'):
    row=c.cases()[case];w,h=row['viewport'];screen=[0,0,w,h]
    nav=[0,0,230,h] if w>=760 else [0,h-70,w,h]
    content=[230,0,w,h] if w>=760 else [0,0,w,h-70]
    ops=[{'kind':'fill','box':screen,'clip':screen,'color':'#ff202020','radius':0},{'kind':'text','box':[250,20,290,40] if w>=760 else [20,20,100,40],'clip':screen,'color':'#ffffffff','size':14,'bold':False,'chars':8},{'kind':'icon','box':[20,20,40,40],'clip':screen,'color':'#ffffffff'}]
    regions={'full':screen,'content':content,'navigation':nav,'header':[content[0],0,w,100]}
    if case.startswith(('apps','modules')) or case=='shell-short-search':regions['controls']=[content[0],100,w,160]
    if case.endswith('-empty'):regions['empty']=[content[0],180,w,240]
    spec={'schema':c.SCHEMA,'case':case,'viewport':row['viewport'],'theme':row['theme'],'reference_geometry_sha256':HASH,'ops':ops,'regions':regions,'approval':c.REVIEW,'admission':False}
    geometry={'chrome':{'viewport':row['viewport'],'content':content,'mobile':w<760,'nav':nav if w<760 else None}}
    return spec,row,geometry

class NeutralSpec(unittest.TestCase):
    def test_exact_roster(self):
        rows=c.cases();self.assertEqual(len(rows),15);self.assertEqual(rows['shell-rail']['viewport'],[1024,844]);self.assertEqual(rows['shell-short-search']['viewport'],[360,500])
        for key in rows:
            s,r,g=specimen(key);self.assertEqual(c.validate_spec(s,r,HASH,g),s)
    def reject(self,edit,case='shell-rail'):
        s,r,g=specimen(case);edit(s)
        with self.assertRaises(ValueError):c.validate_spec(s,r,HASH,g)
    def test_wrong_rail(self):self.reject(lambda s:s['regions'].update(navigation=[0,0,88,844]))
    def test_wrong_case(self):self.reject(lambda s:s.update(case='elsewhere'))
    def test_approval_refused(self):self.reject(lambda s:s.update(approval='APPROVED',admission=True))
    def test_geometry_digest(self):self.reject(lambda s:s.update(reference_geometry_sha256='b'*64))
    def test_text_injection(self):self.reject(lambda s:s['ops'][1].update(text='private'))
    def test_unknown_primitive(self):self.reject(lambda s:s['ops'][1].update(kind='image'))
    def test_out_of_bounds_clip(self):self.reject(lambda s:s['ops'][1].update(clip=[0,0,9999,844]))
    def test_no_visible_overlap(self):self.reject(lambda s:s['ops'][1].update(box=[-40,-40,-20,-20]))
    def test_bad_color(self):self.reject(lambda s:s['ops'][0].update(color='#xyz'))
    def test_translucent_background(self):self.reject(lambda s:s['ops'][0].update(color='#00202020'))
    def test_unknown_region(self):self.reject(lambda s:s['regions'].update(unreviewed=[0,0,20,20]))
    def test_missing_empty(self):self.reject(lambda s:s['regions'].pop('empty'),'modules-empty')
    def test_wrong_short_screen(self):self.reject(lambda s:s.update(viewport=[360,800]),'shell-short-search')
    def test_measured_chrome_mismatch(self):
        s,r,g=specimen('shell-short-search');g['chrome']['nav'][1]-=2
        with self.assertRaises(ValueError):c.validate_spec(s,r,HASH,g)
    def test_missing_control_region(self):self.reject(lambda s:s['regions'].pop('controls'),'shell-short-search')
    def test_unknown_runner_case(self):
        with tempfile.TemporaryDirectory() as d, self.assertRaises(ValueError):f.instrument('fullComposition',Path(d),IDENT,APP,TEST,'neutral:unknown',rotation=0)
    def test_wrong_runner_orientation(self):
        with tempfile.TemporaryDirectory() as d, self.assertRaises(ValueError):f.instrument('fullComposition',Path(d),IDENT,APP,TEST,'neutral:shell-rail',rotation=0)

class NeutralLifecycle(unittest.TestCase):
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
            with patch.object(n,'guard'),patch.object(n,'expected_identity',return_value=IDENT),patch.object(n,'digest',return_value=APP),patch.object(n,'one'),patch.object(n,'installed_digest'),patch.object(c,'browser_binding'),patch.object(f,'display_snapshot',return_value=original),patch.object(f,'configure_viewport',side_effect=setup),patch.object(c,'capture_case',side_effect=capture),patch.object(f,'restore_display',side_effect=restore),patch.object(c,'native_records',return_value={}):
                if fail_capture or fail_restore:
                    with self.assertRaisesRegex(ValueError,'primary capture fault' if fail_capture else 'cleanup fault'):c.native(out,None,None,None)
                    self.assertFalse((out/'binding.json').exists());self.assertEqual((out/'restoration-failure.json').exists(),fail_restore)
                else:
                    c.native(out,None,None,None);self.assertEqual(len([x for x in order if x[0]=='capture']),15);self.assertEqual(len([x for x in order if x[0]=='size']),5);self.assertEqual(c.obj(out/'binding.json')['approval'],c.REVIEW)
                self.assertEqual(order[-1],('restore',None))
    def test_complete_matrix(self):self.exercise()
    def test_capture_failure_restores(self):self.exercise(fail_capture=True)
    def test_restore_failure_refuses_binding(self):self.exercise(fail_restore=True)
    def test_primary_error_preserved(self):self.exercise(fail_capture=True,fail_restore=True)

if __name__=='__main__':unittest.main()
