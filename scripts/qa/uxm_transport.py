"""Bounded recovery of the exact disposable emulator, only for cleanup.

Never retry an acquisition, reconnect another device, restart a guest, or accept
partial evidence. A successful reconnect does not turn an interrupted stage into
success. Callers still verify their original state and preserve the primary error.
"""
from __future__ import annotations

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
