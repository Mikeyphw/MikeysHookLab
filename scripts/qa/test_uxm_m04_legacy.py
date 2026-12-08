"""Signed fixture verification, exact derivation and fail-closed evidence."""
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
import uxm_m04_legacy as m
from qualification import git


class LegacyM04Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.out = Path(cls.temp.name)
        m.fixture.generate(cls.out/'fixture')
        cls.hashes = m.verify_fixture(c.ROOT, cls.out)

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

    def test_real_fixture_signatures_and_negative_controls(self):
        self.assertEqual(set(self.hashes), set(m.FIXTURE_FILES))
        p = self.out/'fixture'/'candidate.hookpack'
        raw = p.read_bytes()
        try:
            p.write_bytes(raw[:-1]+bytes([raw[-1]^1]))
            with self.assertRaises(ValueError):
                m.verify_fixture(c.ROOT, self.out)
        finally:
            p.write_bytes(raw)
        p = self.out/'fixture'/'index.json'
        raw = p.read_bytes()
        try:
            envelope = c.obj(p)
            sig = envelope['signature']
            envelope['signature'] = ('B' if sig[0]=='A' else 'A')+sig[1:]
            c.write(p, envelope)
            with self.assertRaisesRegex(ValueError, 'fixture verification refused'):
                m.verify_fixture(c.ROOT, self.out)
        finally:
            p.write_bytes(raw)
        extra = self.out/'fixture'/'private.der'
        try:
            extra.write_bytes(b'forbidden')
            with self.assertRaisesRegex(ValueError, 'roster drift'):
                m.verify_fixture(c.ROOT, self.out)
        finally:
            extra.unlink()
        self.assertEqual(m.fixture_hashes(self.out), self.hashes)

    def test_binding_caps_and_refusals(self):
        source = m.derive(c.ROOT)
        frozen = c.obj(c.ROOT/old.FROZEN_REL/'binding.json')
        env = frozen['environment']
        display = copy.deepcopy(frozen['display_before'])
        display['viewport']['source'] = source['probe_sha']
        ident = frozen['acquisition_identity']
        digest = 'a'*64
        row = {'source': source['probe_sha'], 'unit': 'nanoseconds', 'scope': 'legacy-m04-offline-disposable',
               'before_state_sha256': digest, 'after_state_sha256': digest, 'fixture_sha256': self.hashes,
               'samples': {op: [100_000_000, 150_000_000, 200_000_000] for op in m.OPS},
               'real_activity': True, 'appearance_unchanged': True, 'distribution_choices_unchanged': True,
               'credential_cleared_on_stop': True, 'framework_disconnected': True}
        def bind(value=row, after=display, app=digest):
            c.write(self.out/'performance.json', value)
            return m.binding(self.out, ident, source, env, app, digest, display, after)
        result = bind()
        self.assertEqual(result['prospective_caps_ns'], {op: 250_000_000 for op in m.OPS})
        self.assertEqual(result['unmeasured'], list(m.UNMEASURED))
        self.assertTrue(set(m.OPS).isdisjoint(m.UNMEASURED))
        self.assertFalse(result['admission'])
        self.assertFalse(result['physical_framework_qualified'])
        for key, value in [('source', 'c'*40), ('credential_cleared_on_stop', False), ('appearance_unchanged', False),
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
        path = c.ROOT/'.github/workflows/hooklab-uxm04-acquisition.yml'
        text = path.read_text()
        self.assertIn('uxm_m04_legacy.py verify', text)
        self.assertIn('fetch-depth: 0', text)
        self.assertIn('persist-credentials: false', text)
        self.assertNotIn('continue-on-error', text)
        self.assertNotIn('secrets.', text)
        for name in ('android.yml', 'hooklab-ci24.yml', 'hooklab-uxm02-acquisition.yml'):
            path = '.github/workflows/'+name
            from test_uxm_m05_hf01 import migrated_workflow
            original=git(c.ROOT, 'show', m.BASE+':'+path, raw=True)
            if name=='android.yml':
                from reviewed_ci_migration import assert_reviewed_workflow
                assert_reviewed_workflow(self,name,original)
            else:self.assertEqual((c.ROOT/path).read_bytes(), migrated_workflow(original,name[11:13]) if name.startswith('hooklab-uxm') else original)
        # The acquisition must remain an immutable test-only historical change.
        acquired = '84ef9257d9af36374eda57a837eba4dfd2b46e6a'
        self.assertEqual(git(c.ROOT, 'rev-parse', acquired+'^{tree}'), 'dd987d71ea65e159a8d98f4b2f47e45f9e2b35fd')
        git(c.ROOT, 'merge-base', '--is-ancestor', acquired, 'HEAD')
        self.assertEqual(git(c.ROOT, 'diff', '--name-only', m.BASE, acquired, '--', 'app/src/main', 'runtime', 'app/src/androidTest'), '')
        # Deferred landscape acceptance must remain intact in the current tree.
        from test_uxm_m05_hf02 import assert_geometry_only_extension
        assert_geometry_only_extension(self, c.ROOT, acquired)


if __name__ == '__main__':
    unittest.main()
