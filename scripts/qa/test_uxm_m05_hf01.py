"""Exact observer compilation regression and isolated predecessor download recovery."""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import predecessor_build as pb
from qualification import git

ROOT = Path(__file__).resolve().parents[2]
BASE = 'ed163d5eade448a7476bdc48796bf312f386b5db'
ACTIVITY = 'app/src/main/java/com/mikeyphw/hooklab/ui/MainActivity.java'


def migrated_workflow(original, milestone):
    """Only the reviewed dependency preparation replacement is admitted."""
    text = original.decode()
    path = f"      - '.github/workflows/hooklab-uxm{milestone}-acquisition.yml'\n"
    old = f'''      - name: Build exact test-only predecessor APK pair
        run: |
          python3 -B scripts/qa/uxm_m{milestone}_legacy.py prepare --checkout "$RUNNER_TEMP/m{milestone}-predecessor" &&
          (cd "$RUNNER_TEMP/m{milestone}-predecessor" && bash scripts/ci_gradle_retry.sh bash gradlew --no-daemon --console=plain :app:assembleDebug :app:assembleDebugAndroidTest)
'''
    new = f'''      - name: Derive exact test-only predecessor
        run: python3 -B scripts/qa/uxm_m{milestone}_legacy.py prepare --checkout "$RUNNER_TEMP/m{milestone}-predecessor"
      - name: Build exact test-only predecessor APK pair
        uses: ./.github/actions/hooklab-predecessor-build
        with:
          checkout: m{milestone}-predecessor
'''
    if text.count(path) != 1 or text.count(old) != 1:
        raise ValueError('unexpected historical acquisition workflow')
    text = text.replace(path, path+"      - '.github/actions/hooklab-predecessor-build/action.yml'\n      - 'scripts/qa/predecessor_build.py'\n").replace(old, new)
    # HF07 owner-authorized manual-only acquisition; all execution bytes remain exact.
    start=text.index('  pull_request:\n');end=text.index('  workflow_dispatch:',start)
    return (text[:start]+text[end:]).encode()


class ObserverRegression(unittest.TestCase):
    def test_exact_observer_compiler_and_dispatch(self):
        if not shutil.which('javac') or not shutil.which('java'):
            self.skipTest('JDK unavailable; hosted Android compilation remains required')
        original = git(ROOT, 'show', BASE+':'+ACTIVITY, raw=True).decode()
        current = (ROOT/ACTIVITY).read_text()
        def observer(source):
            start = source.index('    private final Runnable diagnosticObserver=')
            end = source.index('    private String selectedGroupId;', start)
            return source[start:end]
        before, after = observer(original), observer(current)
        self.assertEqual(after, before.replace('diagnosticObserver=()->{', 'diagnosticObserver=this::refreshDiagnosticObserver;\n    private void refreshDiagnosticObserver(){').replace('    };\n', '    }\n'))
        harness = '''class ObserverProbe {
 static final int HOME=0, DIAGNOSTICS=1, HEALTH=2, OTHER=3;
 int page=DIAGNOSTICS, partial, full; boolean finishing, destroyed;
 static class Scroll {int y=29; Runnable pending; int getScrollY(){return y;} void post(Runnable r){pending=r;} void scrollTo(int x,int y){this.y=y;}}
 Scroll scroll=new Scroll();
 boolean isFinishing(){return finishing;} boolean isDestroyed(){return destroyed;}
 boolean diagnosticRoute(int route){return route==DIAGNOSTICS||route==HEALTH;}
 void renderDiagnosticRows(){partial++;scroll.y=0;} void render(){full++;scroll.y=0;}
 OBSERVER
 Object diagnosticRows=new Object();
 void check(boolean ok){if(!ok)throw new AssertionError();}
 public static void main(String[] args){ObserverProbe p=new ObserverProbe();
 p.diagnosticObserver.run();p.check(p.partial==1&&p.full==0);p.scroll.pending.run();p.check(p.scroll.y==29);
 p.diagnosticRows=null;p.diagnosticObserver.run();p.check(p.full==1);p.page=HEALTH;p.scroll.y=5;p.scroll.pending.run();p.check(p.scroll.y==5);
 p.diagnosticObserver.run();p.check(p.full==2);p.page=HOME;p.diagnosticObserver.run();p.check(p.full==3);
 p.page=OTHER;p.diagnosticObserver.run();p.check(p.full==3);p.page=DIAGNOSTICS;p.finishing=true;p.diagnosticObserver.run();p.check(p.full==3);
 p.finishing=false;p.destroyed=true;p.diagnosticObserver.run();p.check(p.full==3);}
 }'''
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp)/'ObserverProbe.java'
            file.write_text(harness.replace('OBSERVER', before))
            bad = subprocess.run(['javac', '-d', tmp, str(file)], capture_output=True, text=True, timeout=30, check=False)
            self.assertNotEqual(bad.returncode, 0)
            self.assertIn('illegal forward reference', bad.stderr)
            file.write_text(harness.replace('OBSERVER', after))
            subprocess.run(['javac', '-Xlint:all', '-Werror', '-d', tmp, str(file)], check=True, capture_output=True, timeout=30)
            subprocess.run(['java', '-cp', tmp, 'ObserverProbe'], check=True, capture_output=True, timeout=30)


class PredecessorBuildRegression(unittest.TestCase):
    def test_all_acquisition_workflows_exact_migration(self):
        self.assertFalse((ROOT/'.github/workflows/hooklab-uxm03-acquisition.yml').exists())
        for m in ('02','04','05'):
            path = f'.github/workflows/hooklab-uxm{m}-acquisition.yml'
            with self.subTest(m=m):
                self.assertEqual((ROOT/path).read_bytes(), migrated_workflow(git(ROOT,'show',BASE+':'+path,raw=True),m))
        action = (ROOT/'.github/actions/hooklab-predecessor-build/action.yml').read_text()
        self.assertEqual(action.count('hooklab-predecessor-gradle/caches/modules-2\n'), 2)
        self.assertEqual(action.count('hooklab-predecessor-gradle/wrapper/dists\n'), 2)
        self.assertIn('steps.build.outcome == \'failure\'', action)
        self.assertNotIn('ready.json', action)
        self.assertNotIn('continue-on-error', action)
        self.assertNotIn('secrets.', action)

    def test_hosted_identity_and_derived_worktree(self):
        with patch.dict(os.environ, {'GITHUB_ACTIONS':'false'}):
            with self.assertRaisesRegex(ValueError, 'HOSTED_ONLY'):
                pb.context('m05-predecessor')
            with self.assertRaisesRegex(ValueError, 'unknown predecessor'):
                pb.context('../escape')
        import uxm_m05_legacy as m
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp); work = base/'m05-predecessor'
            expected = m.derive(ROOT)
            git(ROOT,'worktree','add','--detach',str(work),expected['probe_sha'])
            try:
                with patch.dict(os.environ, {'GITHUB_ACTIONS':'true','RUNNER_OS':'Linux','RUNNER_ARCH':'X64', 'RUNNER_TEMP':tmp, 'GITHUB_REPOSITORY':'Mikeyphw/MikeysHookLab', 'SOURCE_SHA':git(ROOT,'rev-parse','HEAD'),'GITHUB_RUN_ID':'42','GITHUB_RUN_ATTEMPT':'2'}):
                    checkout, private, prefix, key = pb.context(work.name)
                    self.assertEqual((checkout, private), (work,base/'hooklab-predecessor-gradle'))
                    self.assertRegex(prefix,r'^hooklab-uxm-predecessor-v1-Linux-X64-jdk21-[0-9a-f]{64}-$')
                    self.assertEqual(key,prefix+'42-2')
                    (work/'settings.gradle').write_text('source drift')
                    with self.assertRaisesRegex(ValueError,'predecessor source drift'):
                        pb.context(work.name)
            finally:
                git(ROOT,'worktree','remove','--force',str(work))

    def test_actual_retry_and_cache_seed_without_gradle(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp);home=base/'home';work=base/'work';private=base/'private';bin_dir=base/'bin'
            modules=home/'.gradle/caches/modules-2/files-2.1';modules.mkdir(parents=True)
            (modules/'seed').write_text('download seed')
            (home/'.gradle/init.gradle').write_text('must not copy')
            (work/'scripts').mkdir(parents=True);bin_dir.mkdir()
            shutil.copyfile(ROOT/'scripts/ci_gradle_retry.sh',work/'scripts/ci_gradle_retry.sh')
            sleep=bin_dir/'sleep';sleep.write_text('#!/bin/sh\nprintf "%s\\n" "$1" >> "$RUNNER_TEMP/delays"\n');sleep.chmod(0o700)
            child=work/'gradlew';child.write_text('''#!/bin/bash
[[ "$GRADLE_USER_HOME" == "$RUNNER_TEMP/private" && ! -e "$GRADLE_USER_HOME/init.gradle" && -f "$GRADLE_USER_HOME/caches/modules-2/files-2.1/seed" ]] || exit 91
[[ "$*" == '--no-daemon --console=plain --max-workers=2 :app:assembleDebug :app:assembleDebugAndroidTest' ]] || exit 92
printf 'attempt\\n' >> "$RUNNER_TEMP/attempts"
if [[ $(wc -l < "$RUNNER_TEMP/attempts") -lt 4 ]]; then
  echo "Could not resolve dependency"
  echo "Could not GET 'https://repo.maven.apache.org/maven2/a/b.pom'. Received status code 429 from server: Too Many Requests"
  exit 17
fi
exit 0
''')
            with patch.dict(os.environ, {'HOME':str(home),'RUNNER_TEMP':tmp,'PATH':str(bin_dir)+os.pathsep+os.environ['PATH']}):
                self.assertEqual(pb.build(work,private),0)
                self.assertEqual((base/'delays').read_text().splitlines(),['20','60','120'])
                self.assertEqual(len((base/'attempts').read_text().splitlines()),4)
                child.write_text('echo "error: illegal forward reference"; exit 19\n')
                self.assertEqual(pb.build(work,private),19)
                self.assertEqual((base/'delays').read_text().splitlines(),['20','60','120'])
            self.assertFalse((private/'init.gradle').exists())


if __name__ == '__main__':
    unittest.main()
