"""Run production draft and review code on an actual JVM, including process restart."""
import os
import pathlib
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]

class DraftModelTests(unittest.TestCase):
    def test_actual_durable_drafts_and_typed_diff(self):
        sdk = ROOT / 'sdk/src/main/java/com/mikeyphw/hooklab/sdk'
        packs = ROOT / 'app/src/main/java/com/mikeyphw/hooklab/packs'
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            classes = root / 'classes'
            classes.mkdir()
            subprocess.run(['javac', '--release', '17', '-Xlint:all', '-Werror', '-d', str(classes),
                *map(str, sorted(sdk.glob('*.java'))),
                str(packs / 'ConfigurationDraftStore.java'), str(packs / 'ConfigurationDiff.java'), str(packs / 'ConfigurationSession.java'),
                str(ROOT / 'scripts/qa/UxmM03DraftChecks.java')], check=True, timeout=60)
            for phase in ('write', 'verify', 'reconcile', 'session'):
                proc = subprocess.run(['java', '-cp', os.pathsep.join((str(classes),str(ROOT/'runtime/src/main/resources'))), 'com.mikeyphw.hooklab.packs.UxmM03DraftChecks', phase, str(root / 'drafts')], capture_output=True, text=True, timeout=30, check=False)
                self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
                self.assertIn('UXM_M03_DRAFT_PASS phase=' + phase, proc.stdout)
                print(proc.stdout.strip())

if __name__ == '__main__':
    unittest.main()
