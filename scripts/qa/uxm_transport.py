"""Bounded recovery of the exact disposable emulator.

Never replay instrumentation, timing samples or mutations. Only cleanup and
read-only transfer of already-written, checksum-bound evidence can recover.
A reconnect alone is never successful qualification.
"""
from __future__ import annotations

import hashlib
import os
import re
import subprocess
import time

import native_smoke as n

ATTEMPTS = 12
POLL_SECONDS = 1
BOOT_ID = re.compile(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}')


def inventory():
    n.require(os.getenv('GITHUB_ACTIONS') == 'true' and os.getenv('RUNNER_OS') == 'Linux', 'HOSTED_ONLY')
    result = subprocess.run(['adb', 'devices'], capture_output=True, text=True, timeout=5, check=True)
    n.require(not result.stderr.strip(), 'ADB inventory unobservable')
    lines = result.stdout.splitlines()
    n.require(bool(lines) and lines[0] == 'List of devices attached', 'ADB inventory malformed')
    devices = [line.split() for line in lines[1:] if line.strip()]
    n.require(devices in ([], [[n.SERIAL, 'offline']], [[n.SERIAL, 'device']]), 'Unexpected ADB device inventory')
    return devices[0][1] if devices else 'absent'


def _read_boot():
    n.require(n.txt('shell', 'getprop', 'ro.kernel.qemu') == '1' and
              n.txt('shell', 'getprop', 'ro.build.version.sdk') == '36' and
              n.txt('shell', 'getprop', 'sys.boot_completed') == '1', 'Expected booted API36 emulator required')
    boot = n.txt('shell', 'cat', '/proc/sys/kernel/random/boot_id')
    n.require(BOOT_ID.fullmatch(boot) is not None, 'Emulator boot identity unobservable')
    return boot


def boot_identity():
    n.require(inventory() == 'device', 'Emulator transport not ready')
    return _read_boot()


def ensure_same_boot(expected):
    """Return whether transport interruption was observed; refuse identity drift.

    Inventory and identity refusal are not retryable. Only an absent/offline
    exact serial or an ADB transport subprocess failure may be polled.
    """
    n.require(isinstance(expected, str) and BOOT_ID.fullmatch(expected) is not None, 'Invalid original emulator identity')
    interrupted = False
    reconnect_sent = False
    for attempt in range(ATTEMPTS):
        try:
            state = inventory()
            if state == 'device':
                observed = _read_boot()
                n.require(observed == expected, 'Emulator boot identity changed')
                if interrupted:
                    n.guard()
                    n.require(boot_identity() == expected, 'Emulator identity changed during guard')
                    print('UXM_EMULATOR_TRANSPORT_RECOVERED', flush=True)
                return interrupted
            interrupted = True
            if state == 'offline' and not reconnect_sent:
                reconnect_sent = True
                # Target only the recorded emulator. A refused reconnect is not
                # success; the subsequent inventory and boot checks are decisive.
                subprocess.run(['adb', '-s', n.SERIAL, 'reconnect'], capture_output=True, timeout=5, check=False)
        except subprocess.SubprocessError:
            interrupted = True
        if attempt + 1 < ATTEMPTS:
            time.sleep(POLL_SECONDS)
    raise ValueError('Exact emulator transport recovery exhausted')

EVIDENCE_LIMIT = 16 * 1024 * 1024
READ_TRANSPORT_ERRORS = frozenset((
    'adb: error: closed', 'error: closed', 'adb: error: device disconnected',
    'error: device disconnected', 'adb: error: protocol fault (couldn\'t read status): connection reset by peer',
))
EVIDENCE_ATTEMPTS = 2


class EvidenceTransferInterrupted(Exception):
    """An ambiguous or incomplete read, not an instrumentation failure."""


def _evidence_command(*args):
    # Unlike exec-out, shell v2 with no PTY carries the remote command exit
    # status and separates stderr without mangling binary screenshots.
    try:
        result = subprocess.run(['adb', '-s', n.SERIAL, 'shell', '-T', 'run-as', n.PKG, *args],
                                capture_output=True, timeout=30, check=False)
    except subprocess.TimeoutExpired:
        raise EvidenceTransferInterrupted('read timeout') from None
    if result.returncode or result.stderr:
        # A failed binary read may have already emitted a partial stdout.
        # Classify only stderr when present; never treat those bytes as evidence.
        lines = (result.stderr or result.stdout).decode('utf-8', 'replace').splitlines()
        meaningful = [line.strip() for line in lines if line.strip()]
        if result.returncode and meaningful and all(line in n._PRE_DISPATCH or line in READ_TRANSPORT_ERRORS for line in meaningful):
            raise EvidenceTransferInterrupted('ADB transport unavailable')
        raise ValueError('Calibration evidence command failed')
    if not result.stdout:
        raise EvidenceTransferInterrupted('empty ADB response')
    return result.stdout


def read_evidence(path, *, limit=EVIDENCE_LIMIT):
    """Transfer an existing private evidence file; never regenerate it.

    The original guard/boot identity is mandatory. An interrupted read can
    be repeated only on that boot, with the same observed file size and hash.
    Missing, oversized, changed, or corrupt evidence is never admitted.
    """
    n.require(re.fullmatch(r'files/uxm-(?:calibration|native)/[A-Za-z0-9][A-Za-z0-9_.-]{0,150}', path)
              is not None, 'Invalid calibration evidence path')
    n.require(type(limit) is int and 0 < limit <= 32 * 1024 * 1024, 'Invalid calibration evidence limit')
    witness = n._guard_witness
    n.require(witness is not None and witness[0] == 36 and BOOT_ID.fullmatch(witness[1]) is not None,
              'Calibration evidence guard required')
    expected_boot = witness[1]
    anchor = None
    observed_size = None
    for attempt in range(EVIDENCE_ATTEMPTS):
        try:
            size_raw = _evidence_command('stat', '-c', '%s', path).strip()
            n.require(re.fullmatch(rb'[0-9]{1,10}', size_raw) is not None, 'Invalid calibration evidence size response')
            size = int(size_raw)
            n.require(0 < size <= limit, 'Calibration evidence size')
            n.require(observed_size is None or observed_size == size, 'Calibration evidence changed during transfer')
            observed_size = size
            digest_raw = _evidence_command('sha256sum', path).strip()
            match = re.fullmatch(rb'([a-f0-9]{64})[ \t]+\*?' + re.escape(path.encode('ascii')), digest_raw)
            n.require(match is not None, 'Invalid calibration evidence digest response')
            observed = (size, match[1].decode('ascii'))
            n.require(anchor is None or anchor == observed, 'Calibration evidence changed during transfer')
            anchor = observed
            # Bound the read even if the file changes after stat. The digest
            # is over the complete original file, not an accepted prefix.
            data = _evidence_command('head', '-c', str(size + 1), path)
            if len(data) < size:
                raise EvidenceTransferInterrupted('short ADB response')
            n.require(len(data) == size and hashlib.sha256(data).hexdigest() == anchor[1],
                      'Calibration evidence digest mismatch')
            if attempt:
                ensure_same_boot(expected_boot)
                n.require(n._guard_witness == witness, 'Calibration evidence guard changed')
                print('UXM_EVIDENCE_TRANSFER_RECOVERED', path.rsplit('/', 1)[-1], flush=True)
            return data
        except EvidenceTransferInterrupted as failure:
            print('UXM_EVIDENCE_TRANSFER_INTERRUPTED', path.rsplit('/', 1)[-1], str(failure), flush=True)
            if attempt + 1 == EVIDENCE_ATTEMPTS:
                raise ValueError('Calibration evidence transfer exhausted') from None
            ensure_same_boot(expected_boot)
            n.require(n._guard_witness == witness, 'Calibration evidence guard changed')
    raise AssertionError('unreachable evidence transfer state')
