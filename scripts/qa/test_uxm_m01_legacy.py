"""Exact predecessor derivation and rejection controls; no synthetic native PASS."""
import copy
import tempfile
import unittest
from pathlib import Path

import uxm_m01_legacy as m
import uxm_calibration as c
import native_smoke as n
from qualification import git


class LegacySettingsTests(unittest.TestCase):
    def test_derivation_is_reproducible_and_test_only(self):
        a=m.derive(c.ROOT);b=m.derive(c.ROOT)
        self.assertEqual(a,b)
        self.assertEqual(git(c.ROOT,'diff','--name-only',m.BASE,a['probe_sha']),m.TEST_PATH)
        self.assertEqual(git(c.ROOT,'rev-parse',a['probe_sha']+'^'),m.BASE)
        old=git(c.ROOT,'show',m.BASE+':'+m.TEST_PATH,raw=True)
        new=git(c.ROOT,'show',a['probe_sha']+':'+m.TEST_PATH,raw=True)
        self.assertEqual(new.replace(m.PROBE,b'',1),old)

    def test_bound_acquisition_and_negative_controls(self):
        source=m.derive(c.ROOT);ident={'source_sha':'a'*40,'source_tree':'b'*40,'run_id':'1','run_attempt':'1'}
        env={'api':'36','abi':'x86_64','serial':n.SERIAL,'qemu':'1','fingerprint':'test/fingerprint',
             'emulator_version':'sdk-package:36.1.0','platform_tools_revision':'36.0.0','system_image_revision':'1',
             'width_px':780,'height_px':1688,'density_dpi':320,'font_scale':1.0,'offline':True,
             'renderer_profile':n.RENDERER_PROFILE,'hwui_renderer':'skiagl','gles_backend':'swiftshader'}
        display={'size':['1080x2400','780x1688'],'rotation_state':{'mode':'free','accelerometer':'1','user':'0'},
                 'viewport':{'source':source['probe_sha'],'hardware_accelerated':True,'density':2,'screen_px':[780,1688],'insets_px':[0,24,0,24],'rotation':0}}
        row={'source':source['probe_sha'],'unit':'nanoseconds','real_activity':True,'scope':'legacy-m01-settings',
             'installed_state_unchanged':True,'appearance_unchanged':True,'before_state_sha256':'c'*64,'after_state_sha256':'c'*64,
             'samples':{op:[100_000_000,200_000_000,210_000_000] for op in m.OPS}}
        with tempfile.TemporaryDirectory() as temp:
            out=Path(temp)/'legacy';out.mkdir();candidate=Path(temp)/'candidate';candidate.mkdir()
            c.write(out/'performance.json',row);original=m.binding(out,ident,source,env,'d'*64,'e'*64,display,display)
            self.assertEqual(original['caps_ns'],{op:300_000_000 for op in m.OPS});c.write(out/'binding.json',original)
            self.assertEqual(m.verify(c.ROOT,out,ident),original)
            for key,value in (('caps_ns',{}),('acquisition_identity',{**ident,'run_id':'2'}),('predecessor',{**source,'probe_sha':'f'*40})):
                c.write(out/'binding.json',{**original,key:value})
                with self.assertRaises(ValueError):m.verify(c.ROOT,out,ident)
            c.write(out/'binding.json',original)
            for change in (lambda r:r.update(scope='candidate-m01-tasks'),lambda r:r.update(appearance_unchanged=False),lambda r:r.update(source=ident['source_sha']),lambda r:r['samples'].update({'settings-open':[False,1,2]})):
                altered=copy.deepcopy(row);change(altered);c.write(out/'performance.json',altered)
                with self.assertRaises(ValueError):m.verify(c.ROOT,out,ident)
            c.write(out/'performance.json',row)
            self.assertEqual(m.verify(c.ROOT,out,ident),original)

    def test_hosted_workflow_gates_both_modes(self):
        workflow=(c.ROOT/'.github/workflows/hooklab-native-ui.yml').read_text()
        self.assertIn('  legacy_m01_timing:',workflow)
        self.assertIn('fetch-depth: 0',workflow[workflow.index('  legacy_m01_timing:'):])
        self.assertEqual(workflow.count('uxm_m01_legacy.py capture'),1)
        self.assertEqual(workflow.count('uxm_m01_legacy.py verify'),1)
        self.assertNotIn('uxm_m01_legacy.py compare',workflow)

if __name__=='__main__':unittest.main()
