"""Pure JVM production catalog and caller boundary checks (no Android SDK)."""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
JAVA=ROOT/'app/src/main/java/com/mikeyphw/hooklab'

class UnifiedCatalogTest(unittest.TestCase):
    def test_actual_registry_search_routes_and_state(self):
        self.assertIsNotNone(shutil.which('javac'))
        files=[JAVA/x for x in ('core/TweakSpec.java','core/TweakCompatibility.java','core/HookGroupCatalog.java','ui/FrameworkSnapshot.java','ui/UnifiedCatalog.java','ui/CatalogNavigation.java')]
        files+=list((ROOT/'sdk/src/main/java').rglob('*.java'))+list((ROOT/'runtime/src/main/java').rglob('*.java'))
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(['javac','--release','17','-d',tmp,*map(str,files),str(ROOT/'scripts/qa/UnifiedCatalogChecks.java')],check=True,timeout=60)
            result=subprocess.check_output(['java','-cp',tmp+os.pathsep+str(ROOT/'runtime/src/main/resources'),'com.mikeyphw.hooklab.ui.UnifiedCatalogChecks'],text=True,timeout=30)
        self.assertIn('TOTAL=53',result)
        self.assertEqual(sum(s.startswith('PASS ') for s in result.splitlines()),53)

    def test_real_callers_share_registry_projection(self):
        main=(JAVA/'ui/MainActivity.java').read_text()
        manager=(JAVA/'packs/PackManagerActivity.java').read_text()
        self.assertIn('new UnifiedCatalog(environment.all())',main)
        self.assertIn('unifiedCatalog.searchModules(catalogQuery',main)
        self.assertIn('unifiedCatalog.searchApps(catalogQuery',main)
        self.assertIn('unifiedCatalog.group(group.id)',main)
        self.assertIn('CatalogNavigation.routeForItem(item)',main)
        self.assertIn('CatalogNavigation.shouldDismissIme(catalogSearch.hasFocus(),catalogKeyboard)',main)
        route=main.split('private void goTo(int target, boolean refreshSamePage)',1)[1].split('void onStart()',1)[0]
        self.assertLess(route.index('rememberCatalog();'),route.index('CatalogNavigation.shouldDismissIme('))
        self.assertLess(route.index('CatalogNavigation.shouldDismissIme('),route.index('ime.hideSoftInputFromWindow('))
        restore=main.split('private void restoreCatalog()',1)[1].split('private void revealFocusedCatalogSearch()',1)[0]
        self.assertIn('generation!=userInteractionGeneration',restore)
        self.assertIn('if(restoreSearch)',restore)
        self.assertIn('(row==null||!row.requestFocus())&&heading!=null&&heading==catalogHeading',restore)
        self.assertIn('heading.requestFocus()',restore)
        self.assertIn('catalogHeading=title',main)
        self.assertIn('catalogHeading=null',main)
        self.assertIn('workspaceIntent(this,module.descriptor.id)',main)
        self.assertIn('unifiedCatalog.target(UnifiedCatalog.Kind.APP,pkg)',main)
        self.assertIn('unifiedCatalog.owner(spec.id)',main)
        self.assertIn('new UnifiedCatalog(TweakCatalog.all())',manager)
        self.assertIn('CatalogHolder.INSTANCE.descriptors(module.id)',manager)
        self.assertIn('CatalogHolder.INSTANCE.module(id)',manager)
        self.assertNotIn('CatalogHolder.INSTANCE.modules()',manager)
        self.assertIn('MainActivity.modulesIntent(this)',manager)
        self.assertIn('MainActivity.workspaceHookIntent(this,id)',manager)
