"""Host-safe checks for the review-only CI24 capsule (never invokes Gradle)."""
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import ci24
import ci24_capsule as c
import ci24_capsule_acquire as a

ROOT = Path(__file__).resolve().parents[2]


class CapsuleTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.tmp = Path(self.temp.name)
        self.roster = c.source_roster(ROOT)
        self.path = sorted(self.roster)[0]
        self.group = {self.path: self.roster[self.path][:1]}
        self.raw = {'fingerprint': 'a' * 64, 'tests': self.group}
        self.cls, self.method = self.group[self.path][0].split('::')
        self.expected = {self.cls: {'methods': [self.method]}}

    def test_roster_matches_legacy_inventory(self):
        actual = {v['path']: sorted(k+'::'+m for m in v['methods']) for k,v in ci24.inventory(ROOT).items()}
        self.assertEqual(self.roster, actual)
        self.assertEqual(c.selected_cases(ROOT, self.raw), (self.group, self.expected))

    def test_invalid_native_roster(self):
        for raw in ({}, {'fingerprint':'b'*63, 'tests':self.group},
                    {'fingerprint':'a'*64,'tests':{'missing': self.group[self.path]}},
                    {'fingerprint':'a'*64,'tests':{self.path:self.group[self.path]*2}},
                    {'fingerprint':'a'*64,'tests':{self.path:['bad::method']}},
                    {**self.raw, 'qualification':'PASS'}):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                c.selected_cases(ROOT, raw)

    def test_strict_json(self):
        for raw in ('{"x":1,"x":2}', '{"x":NaN}', '{"x":Infinity}'):
            with self.assertRaises(ValueError):
                c.strict(raw)

    def junit(self, xml=None):
        (self.tmp/'TEST-case.xml').write_text(xml or f'<testsuite tests="1" errors="0" failures="0" skipped="0"><testcase classname="{self.cls}" name="{self.method}"/></testsuite>')

    def test_archive_is_deterministic_and_matches_native_shape(self):
        self.junit()
        result = c.report_archive(self.tmp, self.group, self.expected)
        self.assertEqual(result, c.report_archive(self.tmp, self.group, self.expected))
        c.verify_archive(result, self.group)
        with ZipFile(io.BytesIO(result)) as z:
            self.assertEqual(z.namelist(), ['unit-1.xml'])

    def test_report_rejects_missing_skipped_failed_or_extra(self):
        with self.assertRaises(ValueError):
            c.report_archive(self.tmp, self.group, self.expected)
        for counters, body in [('skipped="1"', ''), ('failures="1"', ''), ('', '<failure/>'), ('', '<skipped/>')]:
            self.junit(f'<testsuite tests="1" {counters}><testcase classname="{self.cls}" name="{self.method}">{body}</testcase></testsuite>')
            with self.assertRaises(ValueError):
                c.report_archive(self.tmp, self.group, self.expected)
        self.junit('<testsuite tests="1"><testcase classname="other.Class" name="extra"/></testsuite>')
        with self.assertRaises(ValueError):
            c.report_archive(self.tmp, self.group, self.expected)

    def test_report_rejects_symlink_and_dtd(self):
        self.junit('<!DOCTYPE testsuite><testsuite tests="0"/>')
        with self.assertRaises(ValueError):
            c.report_archive(self.tmp, self.group, self.expected)
        (self.tmp/'TEST-case.xml').unlink()
        (self.tmp/'actual').write_text('not a report')
        (self.tmp/'TEST-case.xml').symlink_to('actual')
        with self.assertRaises(ValueError):
            c.report_archive(self.tmp, self.group, self.expected)

    def test_archive_refuses_extra_or_unexpected_roster(self):
        self.junit()
        raw = c.report_archive(self.tmp, self.group, self.expected)
        with self.assertRaises(ValueError):
            c.verify_archive(raw, {self.path:['wrong.Class::test']})
        b = io.BytesIO(raw)
        with ZipFile(b,'a') as z:
            z.writestr('receipt.json', '{}')
        with self.assertRaises(ValueError):
            c.verify_archive(b.getvalue(), self.group)

    def test_host_run_refuses_before_gradle(self):
        with patch.object(c.os,'getuid',return_value=1000), patch.object(c.subprocess,'run') as run:
            with self.assertRaisesRegex(ValueError, 'HOSTED_ISOLATED_CAPSULE_REQUIRED'):
                c.run()
            run.assert_not_called()
        with patch.object(a.subprocess,'run') as run, patch.dict(os.environ,{},clear=True):
            with self.assertRaisesRegex(ValueError,'HOSTED_MAIN_ACQUISITION_ONLY'):
                a.acquire(self.tmp/'candidate')
            run.assert_not_called()

    def test_copy_requires_fresh_regular_and_exact_digest(self):
        f = self.tmp/'input'; f.write_bytes(b'abc'); f.chmod(0o755)
        out = self.tmp/'out'
        row = a.copy_file(f,out,hashlib.sha256(b'abc').hexdigest())
        self.assertEqual(row['mode'],'0755')
        with self.assertRaises(ValueError):
            a.copy_file(f,out)
        with self.assertRaises(ValueError):
            a.copy_file(f,self.tmp/'bad','f'*64)
        (self.tmp/'link').symlink_to(f)
        with self.assertRaises(ValueError):
            a.copy_file(self.tmp/'link',self.tmp/'bad')

    def test_toolchain_external_alias_refused(self):
        source = self.tmp/'jdk'; source.mkdir()
        (source/'a').write_bytes(b'abc')
        (source/'alias').symlink_to('a')
        result = a.stage_toolchain(source,self.tmp/'copy','jdk')
        self.assertEqual(result['jdk/a'],result['jdk/alias'])
        (source/'escape').symlink_to('/etc/passwd')
        with self.assertRaisesRegex(ValueError,'external toolchain alias'):
            a.stage_toolchain(source,self.tmp/'copy2','jdk')

    def test_isolated_docker_boundary(self):
        args = a.isolated_args('sha256:'+'a'*64, self.tmp/'source')
        for flag in ('--network','--read-only','--cap-drop','--security-opt','--user','--tmpfs','--pull=never'):
            self.assertIn(flag,args)
        self.assertIn('none',args)
        self.assertIn('65534:65534',args)
        self.assertFalse(any('TOKEN' in x for x in args))

    def test_workflow_is_manual_readonly_and_no_enrollment(self):
        text = (ROOT/'.github/workflows/hooklab-ci24-input-review.yml').read_text()
        self.assertIn('workflow_dispatch:',text)
        self.assertNotIn('pull_request:',text)
        self.assertNotIn('packages: write',text)
        self.assertNotIn('secrets.',text)
        self.assertIn('profile: jvm',text)
        self.assertIn('ci24_capsule_acquire.py',text)
        self.assertEqual(len(__import__('re').findall(r'uses: [^\n]+@[a-f0-9]{40}\n',text)),4)


if __name__ == '__main__':
    unittest.main()
