"""Exact predecessor derivation and rejection controls; no synthetic native PASS."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import uxm_calibration as c
import uxm_m01_baseline as candidate_module
import uxm_m01_legacy as m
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

    def test_original_hosted_binding_and_frozen_caps(self):
        original=m.verify_frozen(c.ROOT)
        self.assertEqual(original['acquisition_identity']['source_sha'],m.ACQUISITION_SHA)
        self.assertEqual(original['acquisition_identity']['run_id'],m.ACQUISITION_RUN)
        self.assertEqual(m.frozen_caps(c.ROOT),{'settings-open':1_400_000_000,'settings-back':500_000_000})
        with tempfile.TemporaryDirectory() as temp:
            import shutil
            root=Path(temp);out=root/m.FROZEN_REL
            shutil.copytree(c.ROOT/m.FROZEN_REL,out)
            for key,value in (('caps_ns',{'settings-open':9_000_000_000,'settings-back':9_000_000_000}),
                              ('acquisition_identity',{**original['acquisition_identity'],'run_id':'2'}),
                              ('candidate_identity',original['acquisition_identity'])):
                c.write(out/'binding.json',{**original,key:value})
                with self.assertRaisesRegex(ValueError,'digest drift'):m.frozen_caps(root)
            shutil.copyfile(c.ROOT/m.FROZEN_REL/'binding.json',out/'binding.json')
            row=c.obj(out/'performance.json');row['samples']['settings-open']=[2_000_000_000]*3
            c.write(out/'performance.json',row)
            with self.assertRaisesRegex(ValueError,'digest drift'):m.frozen_caps(root)

    def test_bound_comparison_and_negative_controls(self):
        original=m.verify_frozen(c.ROOT);ident={'source_sha':'a'*40,'source_tree':'b'*40,'run_id':'2','run_attempt':'1'}
        env=original['environment'];display=original['display_before'];out=c.ROOT/m.FROZEN_REL
        with tempfile.TemporaryDirectory() as temp:
            candidate=Path(temp);c.write(candidate/'binding.json',{'test_fixture':True})
            new={'environment':env,'display_before':{**display,'viewport':{**display['viewport'],'source':ident['source_sha']}},
                 'observations':{op:{'samples':[200_000_000]*8} for op in m.OPS}}
            with patch.object(candidate_module,'verify_with_baseline',return_value=new):
                result=m.compare(c.ROOT,out,candidate,Path(temp),ident)
                self.assertFalse(result['admission']);self.assertEqual(set(result['results']),set(m.OPS))
                self.assertEqual(result['identity'],ident)
                self.assertEqual(result['acquisition_identity'],original['acquisition_identity'])
                self.assertEqual(result['legacy_binding_sha256'],m.FROZEN_BINDING_SHA)
                self.assertEqual(result['acquisition_archive_sha256'],m.ACQUISITION_ARCHIVE_SHA)
                with self.assertRaisesRegex(ValueError,'Only the frozen'):m.compare(c.ROOT,candidate,candidate,Path(temp),ident)
                new['observations']['settings-open']['samples']=[1_700_000_001]*8
                with self.assertRaisesRegex(ValueError,'exceeds independent'):m.compare(c.ROOT,out,candidate,Path(temp),ident)
                new['observations']['settings-open']['samples']=[1_400_000_000]*7+[2_800_000_000]
                new['observations']['settings-back']['samples']=[500_000_000]*7+[1_000_000_001]
                with self.assertRaisesRegex(ValueError,'exceeds independent'):m.compare(c.ROOT,out,candidate,Path(temp),ident)
                new['observations']['settings-back']['samples']=[500_000_000]*7+[724_209_425]
                m.compare(c.ROOT,out,candidate,Path(temp),ident)
                new['environment']={**env,'fingerprint':'other'}
                with self.assertRaisesRegex(ValueError,'renderer drift'):m.compare(c.ROOT,out,candidate,Path(temp),ident)
                new['environment']=env
                new['display_before']['viewport']['insets_px']=[0,20,0,48]
                with self.assertRaisesRegex(ValueError,'display drift'):m.compare(c.ROOT,out,candidate,Path(temp),ident)

    def test_hosted_workflow_gates_both_modes(self):
        workflow=(c.ROOT/'.github/workflows/hooklab-native-ui.yml').read_text()
        self.assertIn('needs: [baseline, workspace]',workflow)
        self.assertIn('test "$BASELINE_RESULT" = success',workflow)
        self.assertIn('test "$WORKSPACE_RESULT" = skipped',workflow)
        self.assertNotIn('legacy_m01_timing:',workflow)
        self.assertNotIn('uxm_m01_legacy.py capture',workflow)
        self.assertEqual(workflow.count('uxm_m01_legacy.py compare'),1)
        self.assertIn('compare --out '+m.FROZEN_REL,workflow)

if __name__=='__main__':unittest.main()
