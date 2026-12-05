"""Regression for the shared reference renderer and uncompromised repeat gate."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

import uxm_f07
import uxm_reference as ref


class ReferenceRasterTests(unittest.TestCase):
    def test_reference_launch_uses_calibrated_software_profile(self):
        required = (
            '--no-sandbox', '--disable-gpu', '--disable-gpu-compositing',
            '--disable-skia-runtime-opts', '--disable-partial-raster',
            '--disable-threaded-animation', '--disable-threaded-scrolling',
            '--run-all-compositor-stages-before-draw',
        )
        self.assertEqual(ref.RASTER_ARGS, required)
        self.assertIs(uxm_f07.RASTER_ARGS, ref.RASTER_ARGS)
        try:
            import playwright.sync_api as api
        except ImportError:
            self.skipTest('Playwright unavailable; hosted reference gate still required')
        driver = MagicMock()
        manager = MagicMock()
        manager.__enter__.return_value = driver
        with tempfile.TemporaryDirectory() as d, patch.object(api, 'sync_playwright', return_value=manager), patch.object(ref.contract, 'validate', return_value={'cases': []}):
            ref.capture(Path(d) / 'capture', executable='local-browser')
        driver.chromium.launch.assert_called_once_with(executable_path='local-browser', headless=True, args=list(required))
        driver.chromium.launch.return_value.close.assert_called_once_with()

    def test_one_color_level_difference_remains_failure(self):
        try:
            from PIL import Image
            import uxm_visual as visual
        except ImportError:
            self.skipTest('Pillow unavailable; hosted pixel gate still required')
        case = 'repository-empty'
        with tempfile.TemporaryDirectory() as d:
            first, second = (Path(d) / part for part in ('first', 'second'))
            original = Image.new('RGB', (16, 16), (25, 27, 30))
            original.putpixel((0, 0), (10, 10, 10))
            for folder in (first, second):
                folder.mkdir()
                (folder / (case + '.json')).write_text(json.dumps({'case': case}))
                original.save(folder / (case + '.png'))
            # Isolate the real exact pixel comparator from unrelated roster
            # checks; both native geometry and pixels are still read from disk.
            with patch.object(visual, 'browser_folder', return_value={case: {}}):
                visual.verify_repeat(first, second, {})
                changed = original.copy()
                changed.putpixel((1, 1), (26, 27, 30))
                changed.save(second / (case + '.png'))
                with self.assertRaisesRegex(ValueError, 'browser repeat pixels differ repository-empty'):
                    visual.verify_repeat(first, second, {})


if __name__ == '__main__':
    unittest.main()
