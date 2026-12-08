"""Reference review, deterministic source derivation and fail-closed evidence."""
import copy
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

# Native forward validation imports this module from the repository root.
qa_path=str(Path(__file__).resolve().parent)
if qa_path not in sys.path:sys.path.insert(0,qa_path)
import uxm_calibration as c
import uxm_m01_legacy as old
import uxm_m05_legacy as m
from qualification import git


class LegacyM05Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.out = Path(cls.temp.name)

    def test_exact_test_only_predecessor(self):
        source = m.derive(c.ROOT)
        self.assertEqual(source, m.derive(c.ROOT))
        self.assertEqual(git(c.ROOT, 'rev-parse', source['probe_sha']+'^'), m.BASE)
        self.assertEqual(set(git(c.ROOT, 'diff', '--name-only', m.BASE, source['probe_sha']).splitlines()), {m.TEST, m.VIEWPORT_TEST})
        viewport = git(c.ROOT, 'show', source['probe_sha']+':'+m.VIEWPORT_TEST, raw=True)
        original = git(c.ROOT, 'show', m.BASE+':'+m.VIEWPORT_TEST, raw=True)
        self.assertEqual(viewport.replace(m.VIEWPORT_REPAIR, m.VIEWPORT_FRAME, 1), original)
        self.assertEqual(source['viewport_file_sha256'], __import__('hashlib').sha256(viewport).hexdigest())
        self.assertEqual(git(c.ROOT, 'show', source['probe_sha']+':'+m.TEST, raw=True), (c.ROOT/m.SOURCE).read_bytes())

    def test_hosted_only_and_existing_checkout_refusal(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)/'probe'
            with patch.dict(os.environ, {'GITHUB_ACTIONS': 'false'}):
                with self.assertRaisesRegex(ValueError, 'HOSTED_ONLY'):
                    m.prepare(c.ROOT, out)
                with self.assertRaisesRegex(ValueError, 'HOSTED_ONLY'):
                    m.capture(c.ROOT, out, out)
            self.assertFalse(out.exists())
            out.mkdir()
            with patch.dict(os.environ, {'GITHUB_ACTIONS': 'true', 'RUNNER_OS': 'Linux'}), patch.object(m.n, 'expected_identity', return_value={}), self.assertRaisesRegex(ValueError, 'Existing predecessor checkout refused'):
                m.prepare(c.ROOT, out)

    def test_viewport_failure_keeps_exact_checkpoint(self):
        source = m.derive(c.ROOT)
        checkpoint = {'schema': 'hooklab.uxm.full-calibration-failure.v1',
                      'reason': 'TEST_FAILED', 'source_sha': source['probe_sha'],
                      'cause_checkpoint': {'phase': 'FULL_VIEWPORT_FRAME'}}
        def fail_capture(root, checkout, out, identity, predecessor):
            c.write(out/'failure.json', checkpoint)
            raise ValueError('Full calibration instrumentation TEST_FAILED')
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)/'failed'
            with patch.object(m.n, 'guard'), patch.object(m.n, 'expected_identity', return_value={}), \
                    patch.object(m, 'hosted_source'), patch.object(m, 'capture_impl', side_effect=fail_capture), \
                    self.assertRaisesRegex(ValueError, 'TEST_FAILED'):
                m.capture(c.ROOT, out, out)
            self.assertEqual(c.obj(out/'viewport-failure.json'), checkpoint)
            self.assertEqual(c.obj(out/'failure.json')['status'], 'FAILED_NOT_ADMISSION')
            self.assertFalse((out/'binding.json').exists())

    def test_proposal_no_self_approval_or_source_drift(self):
        original = c.obj(c.ROOT/m.PROPOSAL)
        self.assertEqual(m.proposal(c.ROOT), c.sha(c.ROOT/m.PROPOSAL))
        real_obj = c.obj
        def check(value, reason):
            def read(path):
                return value if path == c.ROOT/m.PROPOSAL else real_obj(path)
            with patch.object(c, 'obj', side_effect=read), self.assertRaisesRegex(ValueError, reason):
                m.proposal(c.ROOT)
        check({**original, 'approval':'APPROVED'}, 'admission/source drift')
        check({**original, 'native_admission':True}, 'admission/source drift')
        check({**original, 'cases':original['cases'][:-1]}, 'roster drift')
        check({**original, 'layout':{**original['layout'], 'touch_min_dp':47}}, 'layout constraints drift')
        check({**original, 'immutable_reference_sha256':'a'*64}, 'frozen reference drift')
        cases = copy.deepcopy(original['cases'])
        cases[0]['source_sha256'] = 'b'*64
        check({**original, 'cases':cases}, 'source binding drift')
        cases = copy.deepcopy(original['cases'])
        for row in cases:
            row['operations'] = [op for op in row['operations'] if op != m.OPS[0]]
        check({**original, 'cases':cases}, 'unbound measured operation')
        cases[0]['operations'].append('invented-operation')
        check({**original, 'cases':cases}, 'operation drift')

    def test_binding_caps_and_refusals(self):
        source = m.derive(c.ROOT)
        frozen = c.obj(c.ROOT/old.FROZEN_REL/'binding.json')
        env = frozen['environment']
        display = copy.deepcopy(frozen['display_before'])
        display['viewport']['source'] = source['probe_sha']
        ident = frozen['acquisition_identity']
        digest = 'a'*64
        row = {'source': source['probe_sha'], 'unit': 'nanoseconds', 'scope': 'legacy-m05-offline-disposable',
               'before_state_sha256': digest, 'after_state_sha256': digest, 'fixture_sha256': m.FIXTURE_SHA,
               'samples': {op: [100_000_000, 150_000_000, 200_000_000] for op in m.OPS},
               'real_activity': True, 'privileged_actions_cancelled': True, 'framework_disconnected': True}
        def bind(value=row, after=display, app=digest):
            c.write(self.out/'performance.json', value)
            return m.binding(self.out, ident, source, env, app, digest, display, after)
        result = bind()
        self.assertEqual(result['prospective_caps_ns'], {op: 250_000_000 for op in m.OPS})
        self.assertEqual(result['unmeasured'], list(m.UNMEASURED))
        self.assertTrue(set(m.OPS).isdisjoint(m.UNMEASURED))
        self.assertFalse(result['admission'])
        self.assertFalse(result['physical_framework_qualified'])
        for key, value in [('source', 'c'*40), ('privileged_actions_cancelled', False), ('real_activity', False),
                           ('framework_disconnected', False), ('after_state_sha256', 'b'*64), ('fixture_sha256', {})]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                bind({**row, key: value})
        for samples in ([0, 1, 2], [True, 1, 2], [1, 2], [1, 2, 120_000_000_001]):
            with self.subTest(samples=samples), self.assertRaisesRegex(ValueError, 'Invalid predecessor samples'):
                bind({**row, 'samples': {**row['samples'], m.OPS[0]:samples}})
        with self.assertRaises(ValueError):
            bind({**row, 'samples': {op: row['samples'][op] for op in m.OPS[1:]}})
        with self.assertRaises(ValueError):
            bind(after={**display, 'size': ['invalid', None]})
        with self.assertRaises(ValueError):
            bind(app='bad')
        result = bind()
        c.write(self.out/'binding.json', result)
        self.assertEqual(m.verify(c.ROOT, self.out, ident), result)
        c.write(self.out/'binding.json', {**result, 'admission': True})
        with self.assertRaisesRegex(ValueError, 'binding drift'):
            m.verify(c.ROOT, self.out, ident)
        c.write(self.out/'binding.json', result)
        failure = self.out/'failure.json'
        try:
            failure.write_text('{}')
            with self.assertRaisesRegex(ValueError, 'roster drift'):
                m.verify(c.ROOT, self.out, ident)
        finally:
            failure.unlink()

    def test_workflow_and_deferred_policy_unchanged(self):
        path = c.ROOT/'.github/workflows/hooklab-uxm05-acquisition.yml'
        text = path.read_text()
        self.assertIn('uxm_m05_legacy.py verify', text)
        self.assertIn('fetch-depth: 0', text)
        self.assertIn('persist-credentials: false', text)
        self.assertNotIn('continue-on-error', text)
        self.assertNotIn('secrets.', text)
        for name in ('android.yml', 'hooklab-ci24.yml', 'hooklab-uxm02-acquisition.yml', 'hooklab-uxm04-acquisition.yml'):
            path = '.github/workflows/'+name
            from test_uxm_m05_hf01 import migrated_workflow
            original=git(c.ROOT, 'show', m.BASE+':'+path, raw=True)
            if name=='android.yml':
                from reviewed_ci_migration import assert_reviewed_workflow
                assert_reviewed_workflow(self,name,original)
            else:self.assertEqual((c.ROOT/path).read_bytes(), migrated_workflow(original,name[11:13]) if name.startswith('hooklab-uxm') else original)
        # Existing production, reference, matrix and deferred landscape tests remain unchanged.
        for prefix in ('app/src/main', 'runtime', 'app/src/androidTest'):
            self.assertEqual(git(c.ROOT, 'diff', '--name-only', m.BASE, '77e8cc7e81b24f466ce080a7fa9d490c13b3b03c', '--', prefix), '')
        for name in ('extensions.json', 'tokens.json'):
            path = 'design/hooklab/03_UXM/'+name
            self.assertEqual((c.ROOT/path).read_bytes(), git(c.ROOT, 'show', m.BASE+':'+path, raw=True))


if __name__ == '__main__':
    unittest.main()
