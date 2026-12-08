"""Repository separation: exact Git export and standalone consumer regressions."""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))
import module_repository_seed as seed


def run(*args, **kw):
    return subprocess.run([str(x) for x in args],check=True,timeout=90,**kw)


class SeedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory(prefix='hooklab-sep01-')
        cls.addClassCleanup(cls.temp.cleanup)
        cls.root=Path(cls.temp.name)
        cls.host=cls.root/'host'
        run('git','clone','-q','--no-hardlinks','--no-checkout',seed.ROOT,cls.host)
        run('git','-C',cls.host,'remote','set-url','origin','https://github.com/'+seed.HOST+'.git')
        run('git','-C',cls.host,'checkout','--detach','-q',seed.BASE)
        cls.output=cls.root/'modules'
        cls.receipt=seed.export(cls.host,cls.output)
        cls.env=dict(os.environ,HOOKLAB_SDK_ROOT=str(cls.host))

    def check_seed(self,*args,env=None):
        return subprocess.run([sys.executable,'-B',str(self.output/'tools/check.py'),*map(str,args)],cwd=self.output,
                              env=self.env if env is None else env,capture_output=True,text=True,timeout=90)

    def test_exact_source_and_independent_inventory(self):
        self.assertEqual(self.receipt['source_commit'],seed.BASE)
        self.assertEqual(self.receipt['source_tree'],seed.TREE)
        self.assertEqual(self.receipt['status'],'SEED_EXPORTED_NOT_PUBLISHED')
        original=seed.source_inventory(self.host,seed.BASE)
        lock=json.loads((self.output/'host-lock.json').read_bytes())
        self.assertEqual(lock['seed_files'],{p:seed.digest(original[p]) for p in seed.PACK_FILES})
        for path in seed.PACK_FILES:
            if path!='scripts/qa/test_merlin_pack.py':self.assertEqual((self.output/path).read_bytes(),original[path])
        self.assertEqual(set(seed.seed_inventory(self.output)),set(seed.PACK_FILES)|set(seed.TEMPLATES)|{'host-lock.json','modules/merlin/manifest.json'})
        self.assertFalse((self.output/'sdk').exists())
        self.assertFalse((self.output/'runtime').exists())
        self.assertFalse((self.output/'app').exists())
        self.assertTrue(all(not p.endswith(('.apk','.der','.pem','.dex')) for p in seed.seed_inventory(self.output)))
        workflow=(self.output/'.github/workflows/modules.yml').read_text()
        self.assertIn(seed.BASE,workflow)
        self.assertNotIn('@@HOST_COMMIT@@',workflow)
        self.assertNotIn('secrets.',workflow)
        self.assertNotIn('gradlew',workflow)

    def test_reproducible_seed(self):
        with tempfile.TemporaryDirectory(dir=self.root) as td:
            out=Path(td)/'other'
            self.assertEqual(seed.export(self.host,out),self.receipt)
            self.assertEqual(seed.seed_inventory(out),seed.seed_inventory(self.output))

    def test_existing_and_symlink_destination_refused(self):
        with tempfile.TemporaryDirectory(dir=self.root) as td:
            root=Path(td);existing=root/'exists';existing.mkdir();marker=existing/'keep';marker.write_text('preserved')
            with self.assertRaises(ValueError):seed.export(self.host,existing)
            self.assertEqual(marker.read_text(),'preserved')
            link=root/'link';link.symlink_to(root/'missing',target_is_directory=True)
            with self.assertRaises(ValueError):seed.export(self.host,link)
            self.assertTrue(link.is_symlink())
            with self.assertRaises(ValueError):seed.export(self.host,self.host/'invalid-output')
            self.assertFalse((self.host/'invalid-output').exists())

    def test_atomic_noclobber(self):
        with tempfile.TemporaryDirectory(dir=self.root) as td:
            root=Path(td);stage=root/'stage';stage.mkdir();(stage/'new').write_text('new')
            out=root/'out';out.mkdir()
            with self.assertRaises(FileExistsError):seed.publish_new(stage,out)
            self.assertEqual(list(out.iterdir()),[])
            self.assertEqual((stage/'new').read_text(),'new')
            out.rmdir();seed.publish_new(stage,out)
            self.assertFalse(stage.exists());self.assertEqual((out/'new').read_text(),'new')

    def test_exact_parent_binding(self):
        for sha,tree in [('0'*40,seed.TREE),(seed.BASE,'0'*40)]:
            with self.assertRaises(ValueError):seed.prepare(self.host,sha,tree)
        try:
            run('git','-C',self.host,'remote','set-url','origin','https://github.com/foreign/HookLab.git')
            with self.assertRaises(ValueError):seed.prepare(self.host,seed.BASE,seed.TREE)
        finally:run('git','-C',self.host,'remote','set-url','origin','https://github.com/'+seed.HOST+'.git')

    def test_standalone_consumer(self):
        result=self.check_seed('test')
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        self.assertIn('MERLIN_DETECTION_CHECKS_PASS checks=36',result.stdout)
        self.assertIn('MERLIN_HOOK_FIXTURE_PASS checks=47',result.stdout)
        self.assertIn('Ran 5 tests',result.stderr)

    def test_tampered_sdk_and_extra_file_refused(self):
        target=next((self.host/'sdk/src/main/java').rglob('HookSdk.java'))
        old=target.read_bytes()
        try:
            target.write_bytes(old+b'\n// tamper\n')
            result=self.check_seed('test')
            self.assertEqual(result.returncode,2,result.stderr)
            self.assertIn('digest mismatch',result.stderr)
        finally:target.write_bytes(old)
        extra=target.parent/'Untracked.java';extra.write_text('class Untracked {}')
        try:self.assertEqual(self.check_seed('test').returncode,2)
        finally:extra.unlink()

    def test_tampered_lock_and_hook_scope_refused(self):
        lock=self.output/'host-lock.json';old=lock.read_bytes()
        try:
            value=json.loads(old);key=next(iter(value['host_files']));value['host_files'][key]='0'*64;lock.write_text(json.dumps(value))
            result=self.check_seed('test');self.assertEqual(result.returncode,2);self.assertIn('lock digest mismatch',result.stderr)
        finally:lock.write_bytes(old)
        manifest=self.output/'modules/merlin/manifest.json';old=manifest.read_bytes()
        try:
            value=json.loads(old);value['hooks'][0]['max_version']+=1;manifest.write_text(json.dumps(value))
            result=self.check_seed('test');self.assertNotEqual(result.returncode,0);self.assertIn('hook scope changed',result.stderr)
        finally:manifest.write_bytes(old)

    def test_local_d8_refused_without_mutation(self):
        with tempfile.TemporaryDirectory(dir=self.root) as td:
            out=Path(td)/'dex';env={**self.env,'GITHUB_ACTIONS':'false'}
            result=self.check_seed('build','--out',out,env=env)
            self.assertEqual(result.returncode,2);self.assertIn('hosted D8 build only',result.stderr);self.assertFalse(out.exists())

    def test_devtool_command_config_shape(self):
        import tomllib
        config=tomllib.loads((self.output/'.devtool.toml').read_text())
        self.assertEqual(config['targets']['merlin']['jobs']['source']['command'],['python3','-B','tools/check.py','test'])
        self.assertEqual(config['targets']['merlin']['workflows']['ci'],['job:source'])


if __name__=='__main__':unittest.main()
