"""The exact local signed input format is exercised by production JVM readers."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import uxm_catalog_update_fixture as fixture


class SignedCatalogFixtureTests(unittest.TestCase):
    def test_production_pack_cache_and_update_projection(self):
        root=fixture.ROOT
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder);data=path/'fixture';classes=path/'classes';classes.mkdir()
            fixture.generate(data)
            sources=sorted(root.glob('sdk/src/main/java/**/*.java'))+sorted(root.glob('runtime/src/main/java/**/*.java'))
            sources += [root/'scripts/qa/UxmCatalogUpdateChecks.java']
            base=root/'app/src/main/java/com/mikeyphw/hooklab'
            sources += [base/x for x in ('packs/distribution/GithubRepository.java','core/TweakSpec.java','core/TweakCompatibility.java','core/HookGroupCatalog.java','ui/FrameworkSnapshot.java','ui/UnifiedCatalog.java','ui/CatalogUpdates.java')]
            subprocess.run(['javac','--release','17','-Xlint:all','-Werror','-d',str(classes),*map(str,sources)],check=True,timeout=60)
            result=subprocess.run(['java','-cp',str(classes)+':'+str(root/'runtime/src/main/resources'),'UxmCatalogUpdateChecks',str(data),str(path/'store')],check=True,capture_output=True,text=True,timeout=30)
            self.assertIn('UXM_SIGNED_CATALOG_FIXTURE_PASS NOT_ACTIVATED NOT_QUALIFIED',result.stdout)
            self.assertEqual({x.name for x in data.iterdir()},set(fixture.FILES))
            with self.assertRaises(ValueError):fixture.generate(data)

if __name__=='__main__':unittest.main()
