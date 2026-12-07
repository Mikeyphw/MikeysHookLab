"""Standalone Settings comparison job must provision its own import closure."""
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / '.github/workflows/hooklab-native-ui.yml'


def job(name):
    source = WORKFLOW.read_text(encoding='utf-8')
    return re.split(r'^  [a-zA-Z_][a-zA-Z0-9_-]*:\n',
                    source.split(f'  {name}:\n', 1)[1],
                    maxsplit=1, flags=re.MULTILINE)[0]


def preflight():
    source = job('m01_settings_gate')
    block = source.split("python3 -B - <<'PYTHON'\n", 1)[1].split('          PYTHON\n', 1)[0]
    return '\n'.join(line[10:] for line in block.splitlines())


class SettingsDependencyTests(unittest.TestCase):
    def test_exact_isolated_dependency_order(self):
        source = job('m01_settings_gate')
        install = "python -m pip install 'Pillow==11.3.0' 'numpy==2.3.5'"
        markers = ('Require complete acquisition', 'actions/setup-python@v6', install,
                   'Verify Settings comparison dependency closure',
                   'actions/download-artifact@v8', 'Recompute source-bound comparison',
                   'actions/upload-artifact@v7.0.2')
        positions = [source.index(marker) for marker in markers]
        self.assertEqual(positions, sorted(positions))
        self.assertEqual(source.count(install), 1)
        self.assertIn(install, job('calibration_aggregate'))
        self.assertNotIn('continue-on-error', source)
        self.assertIn('python-version: \'3.12\'', source)
        self.assertIn('hooklab-native-baseline-${{ github.run_attempt }}', source)
        self.assertIn('hooklab-uxm-m01-candidate-performance-${{ github.run_id }}-${{ github.run_attempt }}', source)
        self.assertIn('if-no-files-found: error', source)

    def test_preflight_fails_without_dependencies(self):
        env = dict(os.environ)
        env.pop('PYTHONPATH', None)
        result = subprocess.run([sys.executable, '-I', '-S', '-B', '-'],
                                input=preflight(), text=True, cwd=ROOT,
                                env=env, capture_output=True, timeout=20, check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('PackageNotFoundError', result.stderr)
        self.assertNotIn('M01_SETTINGS_DEPENDENCIES_VERIFIED', result.stdout)

    def test_preflight_imports_actual_comparison_dependency_graph(self):
        # Exercise the unmodified workflow preflight with the installed runtime;
        # mismatched versions must fail, and an exact environment must import
        # the real module graph. Do not impersonate pinned package versions.
        from importlib.metadata import PackageNotFoundError, version
        try:
            exact = version('Pillow') == '11.3.0' and version('numpy') == '2.3.5'
        except PackageNotFoundError:
            exact = False
        result = subprocess.run([sys.executable, '-B', '-'], input=preflight(),
                                text=True, cwd=ROOT, capture_output=True, timeout=30, check=False)
        if exact:
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('M01_SETTINGS_DEPENDENCIES_VERIFIED', result.stdout)
        else:
            self.assertNotEqual(result.returncode, 0)
            self.assertRegex(result.stderr, 'version mismatch|PackageNotFoundError')
            self.assertNotIn('M01_SETTINGS_DEPENDENCIES_VERIFIED', result.stdout)


if __name__ == '__main__':
    unittest.main()
