"""Compile the actual workspace observer initializer and check all refresh guards.

The enclosing Android Activity is built on hosted CI. This isolated javac test
uses the exact production members and field order, not an Android API stub
or a substitute for the hosted build.
"""
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
ACTIVITY = ROOT / 'app/src/main/java/com/mikeyphw/hooklab/packs/PackManagerActivity.java'


class ConfigurationObserverTests(unittest.TestCase):
    def test_exact_members_compile_and_refresh_only_when_allowed(self):
        source = ACTIVITY.read_text(encoding='utf-8')
        initializer, = re.findall(r'^    private final Runnable configurationObserver=.*;$', source, re.M)
        callback, = re.findall(r'^    private void onConfigurationChanged\(\)\{[^\n]+\}$', source, re.M)
        visible, = re.findall(r'^    private boolean visible;$', source, re.M)
        busy, = re.findall(r'^    private boolean busy;$', source, re.M)
        session, = re.findall(r'^    private ConfigurationSession session;$', source, re.M)
        self.assertLess(source.index(initializer), source.index(visible))
        self.assertLess(source.index(session), source.index(initializer))
        self.assertLess(source.index(busy), source.index(initializer))
        self.assertIn('visible=true;hookControls.start();', source)
        self.assertIn('app.addObserver(configurationObserver)', source)
        self.assertIn('visible=false;hookControls.stop();', source)
        self.assertIn('app.removeObserver(configurationObserver)', source)
        fixture = '\n'.join((
            'public final class ObserverFixture {',
            '    private static final class ConfigurationSession {}',
            busy, session, initializer, visible, callback,
            '    private boolean active; private int calls;',
            '    private boolean alive(){return active;}',
            '    private void refresh(){calls++;}',
            '    public static void main(String[] args){',
            '        ObserverFixture f=new ObserverFixture();',
            '        for(int mask=0;mask<16;mask++){',
            '            f.visible=(mask&1)!=0; f.active=(mask&2)!=0;',
            '            f.busy=(mask&4)!=0;',
            '            f.session=(mask&8)!=0?new ConfigurationSession():null;',
            '            f.calls=0; f.configurationObserver.run();',
            '            if(f.calls!=(mask==11?1:0)) throw new AssertionError("mask="+mask);',
            '        }',
            '    }',
            '}',
        ))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            java = root / 'ObserverFixture.java'
            command = ['javac', '--release', '17', '-Xlint:all', '-Werror', '-XDrawDiagnostics', '-d', tmp, str(java)]
            # Reproduce the specific former javac diagnostic as a negative control.
            java.write_text(fixture.replace(initializer, '    private final Runnable configurationObserver=()->{if(visible&&alive()&&!busy&&session!=null)refresh();};'), encoding='utf-8')
            old = subprocess.run(command, capture_output=True, text=True, timeout=30)
            self.assertNotEqual(old.returncode, 0)
            self.assertIn('compiler.err.illegal.forward.ref', old.stderr)
            java.write_text(fixture, encoding='utf-8')
            new = subprocess.run(command, capture_output=True, text=True, timeout=30)
            self.assertEqual(new.returncode, 0, new.stdout+new.stderr)
            result = subprocess.run(['java', '-cp', tmp, 'ObserverFixture'], capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
            print('UXM03_OBSERVER_JAVAC_PASS negative=illegal.forward.ref cases=16')


if __name__ == '__main__':
    unittest.main()
