"""Read-only transfer regressions for completed native evidence."""
import hashlib
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import native_smoke as n
import uxm_full_calibration as full
import uxm_native as native
import uxm_transport as t

BOOT = 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa'
PATH = 'files/uxm-calibration/full.png'
DATA = b'\x89PNG\r\n\x1a\n\x00\xffbinary\r\n'
HASH = hashlib.sha256(DATA).hexdigest()


def response(data=b'', stderr=b'', rc=0):
    return subprocess.CompletedProcess([], rc, data, stderr)


def metadata(path=PATH, data=DATA):
    return [response(str(len(data)).encode()+b'\n'),
            response(hashlib.sha256(data).hexdigest().encode()+b'  '+path.encode()+b'\n')]


class EvidenceTransferTests(unittest.TestCase):
    def setUp(self):
        self.guard = patch.object(n, '_guard_witness', (36, BOOT))
        self.guard.start()
        self.addCleanup(self.guard.stop)
        self.recovery = patch.object(t, 'ensure_same_boot', return_value=True)
        self.recover = self.recovery.start()
        self.addCleanup(self.recovery.stop)

    def test_shell_protocol_preserves_exact_binary_and_bounds_read(self):
        with patch.object(t.subprocess, 'run', side_effect=metadata()+[response(DATA)]) as run:
            self.assertEqual(full.pull('full.png'), DATA)
        prefix = ['adb', '-s', n.SERIAL, 'shell', '-T', 'run-as', n.PKG]
        self.assertEqual([c.args[0] for c in run.call_args_list],
                         [prefix+['stat','-c','%s',PATH], prefix+['sha256sum',PATH],
                          prefix+['head','-c',str(len(DATA)+1),PATH]])
        self.assertTrue(all(c.kwargs == {'capture_output': True,'timeout':30,'check':False}
                            for c in run.call_args_list))
        self.recover.assert_not_called()

    def test_empty_success_short_read_and_explicit_disconnect_recover_same_bytes(self):
        for failure in (response(), response(DATA[:4]), response(stderr=b'adb: device offline\n', rc=1),
                        response(DATA[:5], stderr=b'error: closed\n', rc=1),
                        subprocess.TimeoutExpired(['adb'],30)):
            with self.subTest(failure=failure), patch.object(t.subprocess, 'run',
                    side_effect=metadata()+[failure]+metadata()+[response(DATA)]) as run:
                self.recover.reset_mock()
                self.assertEqual(full.pull('full.png'), DATA)
                self.assertEqual(self.recover.call_count, 2)
                self.assertTrue(all(c.args==(BOOT,) for c in self.recover.call_args_list))
                self.assertEqual(run.call_count, 6)
                self.assertNotIn('am', [item for c in run.call_args_list for item in c.args[0]])

    def test_changed_file_or_boot_is_never_admitted(self):
        with patch.object(t.subprocess,'run',side_effect=metadata()+[response()]+metadata(data=b'other')), self.assertRaisesRegex(ValueError,'changed during transfer'):
            full.pull('full.png')
        with patch.object(t.subprocess,'run',side_effect=metadata()+[response()]) as run, patch.object(t,'ensure_same_boot',side_effect=ValueError('Emulator boot identity changed')), self.assertRaisesRegex(ValueError,'boot identity changed'):
            full.pull('full.png')
        self.assertEqual(run.call_count,3)

    def test_bad_metadata_corruption_and_remote_error_fail_closed(self):
        cases = [
            ([response(b'0\n')], 'evidence size'),
            ([response(str(t.EVIDENCE_LIMIT+1).encode())], 'evidence size'),
            ([response(b'not a size')], 'size response'),
            ([metadata()[0],response((HASH+'  wrong.png\n').encode())], 'digest response'),
            (metadata()+[response(b'X'+DATA[1:])], 'digest mismatch'),
            (metadata()+[response(DATA+b'X')], 'digest mismatch'),
            (metadata()+[response(DATA,stderr=b'Permission denied',rc=1)], 'command failed'),
            ([response(stderr=b'No such file or directory',rc=1)], 'command failed'),
        ]
        for responses, error in cases:
            with self.subTest(error=error), patch.object(t.subprocess,'run',side_effect=responses), self.assertRaisesRegex(ValueError,error):
                full.pull('full.png')
        self.recover.assert_not_called()

    def test_exhaustion_does_not_write_partial_journey_evidence(self):
        path = 'files/uxm-native/case.png'
        with tempfile.TemporaryDirectory() as tmp:
            dest=Path(tmp)/'case.png'
            with patch.object(t.subprocess,'run',side_effect=(metadata(path)+[response()])*2), self.assertRaisesRegex(ValueError,'transfer exhausted'):
                native.pull('case.png',dest)
            self.assertFalse(dest.exists())

    def test_guard_and_path_required_before_transfer(self):
        with patch.object(t.subprocess,'run') as run:
            for path in ('files/uxm-calibration/../wrong','files/uxm-calibration/a;id','files/other/full.png'):
                with self.assertRaisesRegex(ValueError,'Invalid calibration evidence path'):
                    t.read_evidence(path)
            with patch.object(n,'_guard_witness',None), self.assertRaisesRegex(ValueError,'guard required'):
                t.read_evidence(PATH)
            run.assert_not_called()


if __name__ == '__main__':
    unittest.main()
