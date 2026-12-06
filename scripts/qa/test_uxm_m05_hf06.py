"""The UI-03 guard follows the HF05 entry-based icon rendering path."""
import contextlib
import io
import runpy
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
GUARD = ROOT / 'scripts/check_ui03_contract.py'
JAVA = ROOT / 'app/src/main/java/com/mikeyphw/hooklab/ui'


class Hf06IconContractTests(unittest.TestCase):
    def test_current_host_icon_routes_pass(self):
        with contextlib.redirect_stdout(io.StringIO()) as output:
            runpy.run_path(str(GUARD), run_name='__main__')
        self.assertIn('HOOKLAB_UI03_SOURCE_CONTRACT_PASS', output.getvalue())

    def test_broken_sdk_lookup_and_render_routes_refused(self):
        mutations = (
            ('AppIconProvider.java', 'import android.content.pm.PackageManager;', ''),
            ('AppIconProvider.java', 'manager.getApplicationIcon(app)', 'null'),
            ('AppIconProvider.java', 'catch(PackageManager.NameNotFoundException failure)', 'catch(Exception failure)'),
            ('AppIconProvider.java', 'return fallback(pkg,Availability.NOT_INSTALLED);', 'return fallback(pkg,Availability.UNKNOWN);'),
            ('MainActivity.java', 'return hostIcon(icons.load(pkg));', 'return new ImageView(this);'),
            ('MainActivity.java', 'icon.setImageDrawable(entry.drawable);', 'icon.setImageDrawable(null);'),
            ('MainActivity.java', 'ImageView icon=hostIcon(pkg);', 'ImageView icon=new ImageView(this);'),
            ('MainActivity.java', 'ImageView icon=hostIcon(appIcon);', 'ImageView icon=new ImageView(this);'),
            ('MainActivity.java', 'apps.computeIfAbsent(pkg,icons::load)', 'icons.load(pkg)'),
            ('MainActivity.java', 'v->openCatalogApp(pkg),app);', 'v->openCatalogApp(pkg),null);'),
        )
        original_read = Path.read_text
        for filename, before, after in mutations:
            with self.subTest(file=filename, mutation=before):
                target = JAVA / filename
                self.assertIn(before, target.read_text())

                def read(path, *args, before=before, after=after, target=target, **kwargs):
                    value = original_read(path, *args, **kwargs)
                    return value.replace(before, after) if path == target else value

                with (patch.object(Path, 'read_text', read),
                      contextlib.redirect_stdout(io.StringIO()),
                      self.assertRaisesRegex(RuntimeError, 'HOOKLAB_UI03_FAIL=android_package_manager_import_for_host_icon')):
                    runpy.run_path(str(GUARD), run_name='__main__')


if __name__ == '__main__':
    unittest.main()
