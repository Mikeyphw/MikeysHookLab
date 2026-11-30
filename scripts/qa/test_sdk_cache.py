"""SDK package cache identity, corruption and rollback controls (no SDK needed)."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import sdk_cache as c


class SdkCacheTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.base=Path(self.tmp.name);self.root=self.base/'sdk';self.root.mkdir()
        self.snapshot=self.base/'cache';self.versions={p:'3.0.0' for p in c.PACKAGES['build']}
        for p in self.versions:self.package(p)

    def package(self,p,revision=3):
        root=c.package_path(self.root,p);root.mkdir(parents=True,exist_ok=True)
        (root/'package.xml').write_text(f'<repository><localPackage path="{p}"><revision><major>{revision}</major></revision></localPackage></repository>')
        for name in c.REQUIRED[p]:
            (root/name).write_text(name);(root/name).chmod(0o755)
        return root

    def test_catalogue_revisions_exact(self):
        platform,tools=self.versions
        text=f'Installed packages:\n{platform} | 2 | installed\nAvailable Packages:\n{tools} | 3.0 | available\nAvailable Updates:\n{platform} | 2 | 3\n'
        self.assertEqual(c.resolve_catalogue(text,self.versions),self.versions)
        for invalid in (text.replace('3.0 |','3 rc1 |'),text.replace(f'{tools} | 3.0 | available',''),text+f'{platform} | 2 | 4\n'):
            with self.subTest(invalid=invalid),self.assertRaises(ValueError):c.resolve_catalogue(invalid,self.versions)

    def test_roundtrip_replaces_exact_package_only(self):
        c.save(self.root,self.snapshot,self.versions)
        unrelated=self.root/'platform-tools';unrelated.mkdir();(unrelated/'adb').write_text('preserved')
        for p in self.versions:self.package(p,revision=1)
        c.activate(self.root,self.snapshot,self.versions)
        for p,v in self.versions.items():c.package_identity(c.package_path(self.root,p),p,v)
        self.assertEqual((unrelated/'adb').read_text(),'preserved')
        self.assertEqual(list(self.root.glob('.hooklab-sdk-*')),[])

    def test_corruption_and_extra_paths_refused_before_mutation(self):
        for kind in ('bytes','mode','extra','stale','symlink','duplicate'):
            with self.subTest(kind=kind):
                c.save(self.root,self.snapshot,self.versions)
                path=c.package_path(self.snapshot/'packages',next(iter(self.versions)))
                target=path/'android.jar'
                if kind=='bytes':target.write_text('bad')
                elif kind=='mode':target.chmod(0o600)
                elif kind=='extra':(self.snapshot/'packages'/'rogue').write_text('bad')
                elif kind=='stale':
                    manifest=self.snapshot/'manifest.json';data=json.loads(manifest.read_text());data['versions'][next(iter(self.versions))]='2.0.0';manifest.write_text(json.dumps(data))
                elif kind=='symlink':target.unlink();target.symlink_to(self.root/'platforms')
                else:
                    manifest=self.snapshot/'manifest.json';manifest.write_text(manifest.read_text().rstrip()[:-1]+',"schema":1}')
                before=c.inventory(self.root)
                with self.assertRaises(ValueError):c.activate(self.root,self.snapshot,self.versions)
                self.assertEqual(c.inventory(self.root),before)

    def test_rehashed_wrong_package_and_foreign_paths_refused(self):
        for kind in ('revision','path'):
            c.save(self.root,self.snapshot,self.versions)
            if kind=='revision':
                xml=c.package_path(self.snapshot/'packages',next(iter(self.versions)))/'package.xml';xml.write_text(xml.read_text().replace('<major>3','<major>2'))
            else:(self.snapshot/'packages'/'not-sdk').write_text('bad')
            manifest=self.snapshot/'manifest.json';data=json.loads(manifest.read_text());data['inventory']=c.inventory(self.snapshot/'packages');manifest.write_text(json.dumps(data))
            with self.assertRaises(ValueError):c.activate(self.root,self.snapshot,self.versions)

    def test_rollback_second_package_activation(self):
        c.save(self.root,self.snapshot,self.versions)
        for p in self.versions:self.package(p,revision=1)
        before=c.inventory(self.root);original=Path.rename
        def fail_second(path,dest):
            if 'new/build-tools/36.0.0' in str(path):raise OSError('injected rename failure')
            return original(path,dest)
        with patch.object(Path,'rename',fail_second),self.assertRaises(OSError):c.activate(self.root,self.snapshot,self.versions)
        self.assertEqual(c.inventory(self.root),before)

    def test_install_fallback_and_save(self):
        import os,sys
        with patch.dict(os.environ,{'ANDROID_HOME':str(self.root),'RUNNER_TEMP':str(self.base),'GITHUB_OUTPUT':str(self.base/'out')}),patch.object(sys,'argv',['sdk_cache.py','prepare','--group','build']),patch.object(c,'manager') as manager:
            state=self.base/'hooklab-sdk-build.json';state.write_text(json.dumps(self.versions))
            scratch=self.base/'hooklab-sdk-build';scratch.mkdir();(scratch/'bad').touch()
            c.main();manager.assert_called_once_with(self.root,*c.PACKAGES['build']);c.verify(scratch,self.versions)
            self.assertIn('save=true',(self.base/'out').read_text())

    def test_valid_restore_never_installs_and_uncached_install(self):
        import os,sys
        scratch=self.base/'hooklab-sdk-build';c.save(self.root,scratch,self.versions)
        with patch.dict(os.environ,{'ANDROID_HOME':str(self.root),'RUNNER_TEMP':str(self.base),'GITHUB_OUTPUT':str(self.base/'out')}),patch.object(sys,'argv',['sdk_cache.py','prepare','--group','build']),patch.object(c,'manager') as manager:
            state=self.base/'hooklab-sdk-build.json';state.write_text(json.dumps(self.versions))
            c.main();manager.assert_not_called();state.unlink();c.main();manager.assert_called_once_with(self.root,*c.PACKAGES['build'])

    def test_already_installed_skips_expensive_cache_transfer(self):
        import os,sys
        catalogue='Installed packages:\n'+'\n'.join(f'{p} | 3 | fixture' for p in self.versions)
        env={'ANDROID_HOME':str(self.root),'RUNNER_TEMP':str(self.base),'GITHUB_OUTPUT':str(self.base/'out'),'RUNNER_OS':'Linux','RUNNER_ARCH':'X64'}
        with patch.dict(os.environ,env),patch.object(sys,'argv',['sdk_cache.py','key','--group','build']),patch.object(c,'manager',side_effect=[catalogue,'19.0\n']):
            c.main();self.assertEqual((self.base/'out').read_text(),'key=\n');self.assertFalse((self.base/'hooklab-sdk-build.json').exists())
        self.package(next(iter(self.versions)),revision=1)
        with patch.dict(os.environ,env),patch.object(sys,'argv',['sdk_cache.py','key','--group','build']),patch.object(c,'manager',side_effect=[catalogue,'19.0\n']):
            c.main();self.assertIn('key=hooklab-sdk-v1-Linux-X64-build-',(self.base/'out').read_text());self.assertEqual(json.loads((self.base/'hooklab-sdk-build.json').read_text()),self.versions)

    def test_workflow_keeps_exact_optional_cache_and_sdk_manager_fallback(self):
        root=Path(__file__).resolve().parents[2]
        action=(root/'.github/actions/hooklab-sdk-cache/action.yml').read_text()
        self.assertEqual(action.count('continue-on-error: true'),2);self.assertNotIn('restore-keys:',action)
        self.assertIn('sdk_cache.py prepare',action);self.assertIn('sdk_cache.py key',action)
        for name in ('android','hooklab-ci24','hooklab-ui-extended','hooklab-native-ui','hooklab-functional'):
            self.assertIn('uses: ./.github/actions/hooklab-sdk-cache',(root/f'.github/workflows/{name}.yml').read_text())
