"""Source guard and pure JVM behavior; no Android runtime or Gradle claim."""
from pathlib import Path
import re, shutil, subprocess, tempfile, unittest, xml.etree.ElementTree as ET
ROOT=Path(__file__).resolve().parents[2]
JAVA=ROOT/'app/src/main/java/com/mikeyphw/hooklab'
class NavigationContract(unittest.TestCase):
    def test_pure_production_routes_and_cache(self):
        self.assertIsNotNone(shutil.which('javac'),'JDK required for pure navigation checks')
        with tempfile.TemporaryDirectory() as t:
            files=[JAVA/x for x in ('core/TweakSpec.java','core/HookGroupCatalog.java','core/HookDetailRoute.java','core/CatalogRoutes.java','ui/RouteTrail.java','ui/IconStateCache.java')]
            files += list((ROOT/'sdk/src/main/java').rglob('*.java')) + list((ROOT/'runtime/src/main/java').rglob('*.java'))
            subprocess.run(['javac','--release','17','-d',t,*map(str,files),str(ROOT/'scripts/qa/NavigationChecks.java')],check=True,timeout=30)
            result=subprocess.check_output(['java','-cp',t+__import__('os').pathsep+str(ROOT/'runtime/src/main/resources'),'com.mikeyphw.hooklab.ui.NavigationChecks'],text=True,timeout=30)
            self.assertIn('TOTAL=22',result);self.assertEqual(sum(l.startswith('PASS ') for l in result.splitlines()),22)
    def test_navigation_boundaries(self):
        s=(JAVA/'ui/MainActivity.java').read_text()
        for name in ('showApp','openCatalogGroup','openCatalogApp','showGroup','catalogHeader','catalogCard','openModule','renderCatalogResults'):
            m=re.search(r'private (?:void|LinearLayout) '+name+r'\(',s);self.assertIsNotNone(m,name)
            end=re.search(r'\n    (?:private|public|@Override|protected) ',s[m.end():]);body=s[m.start():m.end()+end.start()] if end else s[m.start():]
            self.assertNotRegex(body,r'saveTweak\(|requestScope\(|removeScope\(|setSafetyLock\(|Runtime\.getRuntime|setOnLongClickListener')
        self.assertIn('unifiedCatalog.target(UnifiedCatalog.Kind.APP,pkg)',s)
        self.assertIn('unifiedCatalog.group(group.id)',s)
        # Scope mutation is explicitly user-confirmed from the package destination;
        # navigation and row taps must never mutate framework or pack state.
        package=s.split('private void packageDetail(){',1)[1].split('private void apps()',1)[0]
        self.assertIn('if(ready(expected)&&approved!=null)button(summary,',package)
        self.assertIn('v->{if(approved)removeScope(expected,pkg);else requestScope(expected,pkg);}',package)
        self.assertIn('!stateStore.pendingScope(pkg)',package)
        self.assertNotRegex(package,r'saveTweak\(|setSafetyLock\(|Runtime\.getRuntime')
        self.assertIn('catalogResults.findViewWithTag(tag)',s)
        self.assertIn('out.putString("catalogFocusedRow",catalogFocusedRow)',s)
    def test_visibility_and_shared_provider(self):
        manifest=ET.parse(ROOT/'app/src/main/AndroidManifest.xml').getroot();a='{http://schemas.android.com/apk/res/android}'
        self.assertFalse(any(e.get(a+'name')=='android.permission.QUERY_ALL_PACKAGES' for e in manifest.findall('uses-permission')))
        s=(JAVA/'ui/AppIconProvider.java').read_text();self.assertIn('getApplicationIcon(app)',s);self.assertIn('Availability.UNKNOWN',s);self.assertIn('NameNotFoundException',s);self.assertIn('private static final int MAX=32',s)
        self.assertNotIn('java.net',s)
if __name__=='__main__':unittest.main()
