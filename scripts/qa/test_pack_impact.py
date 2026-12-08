"""Real Git tree regressions for reduced pack impact; no Gradle or emulator."""
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
import qualification as q
import pack_impact as p
import functional_ui as f
from test_qualification import ROOT, POLICY, write, commit, required


class PackImpactTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup);self.root=Path(temp.name)
        q.git(self.root,'init','-q');write(self.root,q.POLICY,json.dumps(POLICY));write(self.root,'tools/hooklabctl/go.mod','module fixture')
        for name in p.METADATA:
            write(self.root,name,(ROOT/name).read_text())
        for name in ('modules/merlin/src/Entrypoint.java','scripts/qa/test_merlin_pack.py','modules/merlin/src/DetectionTracker.java'):
            write(self.root,name,(ROOT/name).read_text())
        self.base=commit(self.root)
    def plan(self):
        return q.plan(self.root,commit(self.root),self.base,'pull_request','123','1')
    def add_pack(self):
        r=json.loads((self.root/p.REGISTRY).read_text());c=json.loads((self.root/p.CATALOG).read_text())
        generation=p.digest((p.digest((self.root/p.REGISTRY).read_bytes())+'\n'+p.digest((self.root/p.CATALOG).read_bytes())+'\n').encode())
        c['retired_generations'][generation]=sorted(h['id'] for h in r['hooks'] if h['module'] in c['packs'])
        c['packs']['example']=copy.deepcopy(c['packs']['merlin'])
        r['modules'].append(dict(id='example',group='group.example',title='Example',description='Reviewed fixture'))
        r['hooks'].append(dict(id='example.hook',module='example',package='org.example.host',min_version=1,max_version=1,title='Fixture',description='Reviewed fixture'))
        write(self.root,p.CATALOG,json.dumps(c));write(self.root,p.REGISTRY,json.dumps(r))
        write(self.root,p.SCOPE,(self.root/p.SCOPE).read_text()+'org.example.host\n')
        write(self.root,p.MANIFEST,(self.root/p.MANIFEST).read_text().replace('        <package android:name="com.labs.merlinbirdid.app" />\n','        <package android:name="com.labs.merlinbirdid.app" />\n        <package android:name="org.example.host" />\n'))
        write(self.root,'modules/example/src/Entrypoint.java','fixture')
        write(self.root,'scripts/qa/test_example_pack.py','fixture')
    def test_pack_runtime_only(self):
        write(self.root,'modules/merlin/src/DetectionTracker.java','changed');write(self.root,'modules/merlin/tests/NewChecks.java','new');plan=self.plan()
        self.assertEqual(required(plan),{'source','android','functional','go'});self.assertEqual(plan['functional_tests'],['packs']);self.assertEqual(plan['adaptive_cases'],[])
    def test_reviewed_legacy_pack_fixture(self):
        write(self.root,'scripts/qa/MerlinHookChecks.java','fixture');self.assertEqual(required(self.plan()),{'source','android','functional','go'})
    def test_unreviewed_shared_fixture(self):
        write(self.root,'scripts/qa/UnknownHookChecks.java','fixture');self.assertEqual(required(self.plan()),q.FULL|{'go'})
    def test_new_pack(self):
        self.add_pack();plan=self.plan();self.assertEqual(required(plan),{'source','android','ci24','functional','go'});self.assertEqual(plan['functional_tests'],['packs'])
    def test_new_hook_in_reviewed_pack(self):
        r=json.loads((self.root/p.REGISTRY).read_text());c=json.loads((self.root/p.CATALOG).read_text())
        generation=p.digest((p.digest((self.root/p.REGISTRY).read_bytes())+'\n'+p.digest((self.root/p.CATALOG).read_bytes())+'\n').encode())
        c['retired_generations'][generation]=sorted(h['id'] for h in r['hooks'] if h['module'] in c['packs'])
        h=copy.deepcopy(next(h for h in r['hooks'] if h['module']=='merlin'));h['id']='merlin.additional_fixture';r['hooks'].append(h)
        write(self.root,p.CATALOG,json.dumps(c));write(self.root,p.REGISTRY,json.dumps(r))
        plan=self.plan();self.assertEqual(required(plan),{'source','android','ci24','functional','go'});self.assertEqual(plan['functional_tests'],['packs'])
    def test_permission_change_fans_out(self):
        self.add_pack();write(self.root,p.MANIFEST,(self.root/p.MANIFEST).read_text().replace('<queries>','<uses-permission android:name="android.permission.CAMERA" />\n    <queries>'));self.assertEqual(required(self.plan()),q.FULL|{'go'})
    def test_missing_generation_fans_out(self):
        self.add_pack();c=json.loads((self.root/p.CATALOG).read_text());c['retired_generations'].pop(next(reversed(c['retired_generations'])));write(self.root,p.CATALOG,json.dumps(c));self.assertEqual(required(self.plan()),q.FULL|{'go'})
    def test_existing_hook_edit_fans_out(self):
        self.add_pack();r=json.loads((self.root/p.REGISTRY).read_text());r['hooks'][0]['max_version']=42;write(self.root,p.REGISTRY,json.dumps(r));self.assertEqual(required(self.plan()),q.FULL|{'go'})
    def test_shared_sdk_fans_out(self):
        write(self.root,'modules/merlin/src/DetectionTracker.java','changed');write(self.root,'sdk/src/Changed.java','changed');self.assertEqual(required(self.plan()),q.FULL|{'go'})
    def test_unreviewed_pack_fans_out(self):
        write(self.root,'modules/unreviewed/src/Entrypoint.java','unknown');self.assertEqual(required(self.plan()),q.FULL|{'go'})
    def test_ui_file_fans_out(self):
        write(self.root,'modules/merlin/ui/Provider.java','new UI');self.assertEqual(required(self.plan()),q.FULL|{'go'})
    def test_executable_mode_fans_out(self):
        (self.root/'modules/merlin/src/DetectionTracker.java').chmod(0o755);self.assertEqual(required(self.plan()),q.FULL|{'go'})
    def test_missing_driver_fans_out(self):
        (self.root/'scripts/qa/test_merlin_pack.py').unlink();write(self.root,'modules/merlin/src/DetectionTracker.java','changed');self.assertEqual(required(self.plan()),q.FULL|{'go'})
    def test_no_implicit_full_skip_on_policy_change(self):
        write(self.root,'modules/merlin/src/DetectionTracker.java','changed');write(self.root,'scripts/qa/qualification.py','change');self.assertEqual(required(self.plan()),q.FULL|{'go'})
    def test_pack_receipt_must_be_bound_to_exact_identity(self):
        root=self.root/'pack';ident={'source_sha':'a'*40,'source_tree':'b'*40,'run_id':'42','run_attempt':'2'}
        self.assertRaises(ValueError,f.pack_verify,self.root,None,ident)
        with patch.object(f.packs,'verify_artifacts') as verifier:
            f.pack_verify(self.root,root,ident)
            verifier.assert_called_once_with(root/'signed',root/'personal',self.root/'pack-art.json',{**ident,'run_id':42,'run_attempt':2},root/'hooklabctl')
    def test_workflow_wires_actual_signed_art_verification(self):
        text=(ROOT/'.github/workflows/hooklab-functional.yml').read_text()
        self.assertIn('mod02_hosted_packs.py build',text);self.assertIn('functional_ui.py verify',text)
        self.assertIn('packs',f.selected('packs'));self.assertEqual(f.METHODS['packs'],f.packs.TEST)
