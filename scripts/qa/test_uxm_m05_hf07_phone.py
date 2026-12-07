"""Phone policy and exact evidence selection regressions, no Android emulator."""
import json
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import adaptive_matrix as matrix
import phone_scope as scope
import qualification
import uxm_full_calibration as full
import uxm_route_calibration as route
import uxm_workspace_calibration as workspace

ROOT = Path(__file__).resolve().parents[2]


class PhonePolicyTests(unittest.TestCase):
    def test_required_profile_exact_and_standalone_extended(self):
        phones = ['api29-compact', 'api29-standard', 'api36-compact', 'api36-360',
                  'api36-390', 'api36-393', 'api36-landscape']
        self.assertEqual(list(scope.PHONE_CASES), phones)
        self.assertEqual(qualification.CASES, scope.PHONE_CASES)
        self.assertEqual(set(scope.ALL_CASES), set(matrix.CASES))
        self.assertEqual(len(scope.ALL_CASES), 10)
        for wide in scope.WIDE_CASES:
            with self.assertRaises(ValueError):
                qualification.split_adaptive_cases(phones + [wide])
        matrix.verify_partition(list(scope.ALL_CASES), list(scope.ALL_CASES), 'full', 'success')
        with self.assertRaises(ValueError):
            matrix.verify_partition(list(scope.ALL_CASES), phones, 'full', 'success')
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for phone in phones:
                (root/phone).mkdir()
            with patch.object(matrix, 'validate', return_value={'performance_summary': {}}):
                self.assertEqual(set(matrix.verify_all(root, {})), set(phones))
                (root/phones[0]).rmdir()
                with self.assertRaises(ValueError):
                    matrix.verify_all(root, {})
                (root/phones[0]).mkdir()
                (root/next(iter(scope.WIDE_CASES))).mkdir()
                with self.assertRaises(ValueError):
                    matrix.verify_all(root, {})

    def test_native_phone_rosters_and_frozen_browser(self):
        self.assertEqual(len(full.CASES), 5)
        self.assertEqual(len(full.NATIVE_CASES), 4)
        self.assertEqual(len(route.cases()), 15)
        self.assertEqual(len(route.native_cases()), 14)
        self.assertEqual(len(workspace.historical_cases()), 36)
        self.assertEqual(len(workspace.cases()), 34)
        self.assertTrue(all(scope.phone_viewport(v['viewport']) for v in workspace.cases().values()))
        self.assertTrue(scope.phone_viewport([844, 390]))
        self.assertFalse(scope.phone_viewport([1100, 840]))
        self.assertTrue(any(v['viewport'][0] > v['viewport'][1] for v in workspace.cases().values()))

    def test_workflow_exact_default_and_manual_rosters(self):
        folder = ROOT/'.github/workflows'
        text = (folder/'hooklab-ui-extended.yml').read_text()
        expressions = [line for line in text.splitlines() if 'inputs.profile ==' in line]
        self.assertEqual(len(expressions), 2)
        for line in expressions:
            arrays = [json.loads(raw) for raw in re.findall(r"'(\[\{.*?\}\])'", line)]
            self.assertEqual(len(arrays), 2)
            self.assertEqual({r['case']: r['api'] for r in arrays[0]}, scope.ALL_CASES)
            self.assertEqual({r['case']: r['api'] for r in arrays[1]}, scope.PHONE_CASES)
        self.assertFalse((folder/"hooklab-uxm03-acquisition.yml").exists())
        for number in (2,4,5):
            text = (folder/f'hooklab-uxm0{number}-acquisition.yml').read_text()
            triggers = text.split('on:\n', 1)[1].split('permissions:', 1)[0]
            self.assertIn('workflow_dispatch:', triggers)
            self.assertNotIn('pull_request:', triggers)

    def test_first_start_does_not_rebuild_restored_page_and_reentry_does(self):
        text = (ROOT/'app/src/main/java/com/mikeyphw/hooklab/ui/MainActivity.java').read_text()
        start = text.split('void onStart()', 1)[1].split('stateStore.start', 1)[0]
        self.assertIn('boolean initial=firstStart;firstStart=false;', start)
        self.assertIn('if(!initial){', start)
        self.assertGreater(start.index('renderCatalogResults()'), start.index('if(!initial)'))
        self.assertIn('addObserver(frameworkObserver)', start)
        self.assertIn('reloadCatalogUpdates()', start)
        save = text.split('private void saveCatalogState', 1)[1].split('private void loadCatalogState', 1)[0]
        self.assertLess(save.index('catalogStates.put(route,saved)'), save.index('if(saved.query.equals'))
        self.assertLess(save.index('if(saved.query.equals'), save.index('appearance.edit()'))
