"""Cold-search diagnostics and recreation ownership regressions."""
import copy
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

# Native forward validation imports this module from the repository root.
qa_path=str(Path(__file__).resolve().parent)
if qa_path not in sys.path:sys.path.insert(0,qa_path)
import uxm_m01_baseline as m

ROOT = Path(__file__).resolve().parents[2]
UI = ROOT / 'app/src/main/java/com/mikeyphw/hooklab/ui'


class Hf09Tests(unittest.TestCase):
    def test_search_diagnostics_exact_source_roster_and_sums(self):
        ident = {'source_sha': 'a'*40}
        values = [[10, 20, 30, 40, 50, 60], [1, 2, 3, 4, 5, 6], [0, 2, 3, 4, 5, 6]] + [[1, 2, 3, 4, 5, 6] for _ in range(5)]
        observations = {'apps-search': {'samples': [sum(x) for x in values]}}
        row = {'schema': 'hooklab.uxm.m01-search-phases.v2', 'source': ident['source_sha'],
               'unit': 'nanoseconds', 'samples': values}
        def encode(obj):
            return json.dumps(obj).encode()
        self.assertEqual(m.search_diagnostics(encode(row), observations, ident)[0],
                         dict(zip(m.SEARCH_PHASES, values[0])))
        for edit in (lambda r: r.update(source='b'*40), lambda r: r.update(extra='private'),
                     lambda r: r.update(unit='milliseconds'), lambda r: r['samples'].pop(),
                     lambda r: r['samples'][0].append(0), lambda r: r['samples'][0].__setitem__(0, True),
                     lambda r: r['samples'][0].__setitem__(0, -1), lambda r: r['samples'][0].__setitem__(0, 11)):
            with self.subTest(edit=edit):
                invalid = copy.deepcopy(row); edit(invalid)
                with self.assertRaises(ValueError):
                    m.search_diagnostics(encode(invalid), observations, ident)
        for bad in (b'[]', b' '*4097, encode(row)[:-1]+b',"source":"'+b'a'*40+b'"}'):
            with self.assertRaises(ValueError):
                m.search_diagnostics(bad, observations, ident)

    def test_actual_cold_measurement_and_gate_preserved(self):
        src = (ROOT/'app/src/androidTest/java/com/mikeyphw/hooklab/qa/UxmM01PerformanceTest.java').read_text()
        timed = src.split('Ready predicate,long[] searchMarks)', 1)[1].split('@Test', 1)[0]
        self.assertLess(timed.index('long start=SystemClock.elapsedRealtimeNanos()'), timed.index('action.run()'))
        self.assertLess(timed.index('action.run()'), timed.index('ready(s,predicate)'))
        self.assertLess(timed.index('frame(s,predicate,TransitionReadiness.Operation.M01_DESTINATION)'), timed.index('elapsed=end-start'))
        search = src.split('long[] marks=new long[7];', 1)[1].split('timed(rows,i,"apps-empty"', 1)[0]
        previous = -1
        for item in ('if(!apps(r,"",false,false,true,true))return false', 'if(field.hasFocus())return false',
                     'if(fullyVisible.get())onView(', 'perform(scrollTo(),stableSearchTap(root))',
                     'ready(s,r->apps(r,"",true,true,true,true),r->appsMissing(r,"",true,true,true,true))', 'perform(replaceText(CHATGPT))',
                     'r->apps(r,CHATGPT,true,true,true,false)'):
            self.assertGreater(search.index(item), previous); previous = search.index(item)
        self.assertNotIn('showSoftInput', search)
        self.assertIn('check_stabilization_candidate(c.ROOT, observations)', (ROOT/'scripts/qa/uxm_m01_baseline.py').read_text())

    def test_real_search_and_icon_lifecycle_ownership(self):
        main = (UI/'MainActivity.java').read_text()
        search = main.split('private void hooksCatalog()', 1)[1].split('renderCatalogResults();', 1)[0]
        for text in ('TYPE_TEXT_FLAG_NO_SUGGESTIONS', 'IME_FLAG_NO_PERSONALIZED_LEARNING',
                     'IMPORTANT_FOR_AUTOFILL_NO', 'search.setSaveEnabled(false)', 'search.setText(catalogQuery)'):
            self.assertIn(text, search)
        self.assertIn('if(!isChangingConfigurations())icons.clear()', main)
        self.assertIn('clearAppPresentation();', main.split('void onStop()', 1)[1].split('void onDestroy()', 1)[0])
        provider = (UI/'AppIconProvider.java').read_text()
        self.assertIn('cache.get(pkg,version,info.lastUpdateTime)', provider)
        self.assertIn('cache.invalidate(pkg);return fallback(pkg,Availability.NOT_INSTALLED)', provider)
        self.assertIn('!configuration.equals(now)', provider)
        self.assertIn('!java.util.Objects.equals(themeKey,theme)', provider)
        self.assertIn('state.newDrawable(context.getResources(),context.getTheme())', provider)
        retained = (UI/'CatalogIconState.java').read_text()
        self.assertNotIn('Context ', retained); self.assertNotIn('View ', retained)
        self.assertIn('icons.cache.clear()', retained)

    def test_framework_fixture_retained_icon_provider_does_not_shadow_port(self):
        # The real Android fixture uses a lambda nested in a method that owns
        # two FakePorts. Compile the actual declaration names in their same
        # lexical scopes without requiring the Android SDK on the host.
        fixture = (ROOT/'app/src/androidTest/java/com/mikeyphw/hooklab/ui/FrameworkFixtureTest.java').read_text()
        method = fixture.split('void connectedCommandsStaleCallbackAndClock()', 1)[1]
        ports = re.search(r'FakePort (\w+)=new FakePort\(app,"first"\),(\w+)=new FakePort\(app,"replacement"\);', method)
        self.assertIsNotNone(ports)
        icon_block = method.split('stage="R02_ICON_PROVIDER";', 1)[1].split('stage="R02_CATALOG_ROUTES";', 1)[0]
        provider = re.search(r'AppIconProvider (\w+)=new AppIconProvider\(a,Set.of\(a.getPackageName\(\),PKG\),retained,"theme-a"\);', icon_block)
        self.assertIsNotNone(provider)
        port, replacement = ports.groups()
        name = provider.group(1)
        self.assertIn(f'AppIconProvider.Entry initialIcon={name}.load(a.getPackageName());', icon_block)
        def witness(local):
            return ('class FixtureScope { void exercise() { '
                    f'Object {port}=null,{replacement}=null; '
                    f'java.util.function.Consumer<Object> action = a -> {{ Object {local}=a; }};'
                    ' } }')
        with tempfile.TemporaryDirectory() as tmp:
            java = Path(tmp)/'FixtureScope.java'
            java.write_text(witness(port))
            rejected = subprocess.run(['javac', '--release', '17', '-d', tmp, str(java)],
                                      capture_output=True, text=True, timeout=30, check=False)
            self.assertNotEqual(0, rejected.returncode)
            self.assertIn('already defined', rejected.stderr)
            java.write_text(witness(name))
            accepted = subprocess.run(['javac', '--release', '17', '-d', tmp, str(java)],
                                      capture_output=True, text=True, timeout=30, check=False)
            self.assertEqual(0, accepted.returncode, accepted.stderr)
