"""Allowlisted candidate instrumentation terminal diagnostics (no raw text exported)."""
from __future__ import annotations

import re

import native_smoke as n


def terminal_details(output, test_id, phases, classes):
    phase_rows, errors, frames = [], [], []
    if isinstance(output, bytes):
        output = output.decode('utf-8', 'replace')
    # Bind the fallback to a failed status bundle for the exact requested
    # instrumentation method, not arbitrary text in process stdout.
    requested_class, requested_test = test_id.split('#', 1)
    current_class = current_test = None
    stack = []
    in_stack = False
    failed = []
    for raw in (output or '').splitlines():
        line = raw.strip()
        if line.startswith('INSTRUMENTATION_STATUS: class='):
            current_class = line.split('=', 1)[1]
            in_stack = False
        elif line.startswith('INSTRUMENTATION_STATUS: test='):
            current_test = line.split('=', 1)[1]
            in_stack = False
        elif line.startswith('INSTRUMENTATION_STATUS: stack='):
            in_stack = True
            stack.append(line.split('=', 1)[1].strip())
        elif line.startswith('INSTRUMENTATION_STATUS_CODE:'):
            if line in ('INSTRUMENTATION_STATUS_CODE: -1', 'INSTRUMENTATION_STATUS_CODE: -2') and (current_class, current_test) == (requested_class, requested_test):
                failed.extend(stack)
            current_class = current_test = None
            stack = []
            in_stack = False
        elif line.startswith('INSTRUMENTATION_'):
            in_stack = False
        elif in_stack:
            stack.append(line)
    for line in failed:
        line = line.strip()
        line = line.removeprefix('Caused by: ')
        phase = re.fullmatch(r'java\.lang\.AssertionError: CALIBRATION_PHASE_([A-Z0-9_]{1,64})', line)
        if phase and phase[1] in phases and phase[1] not in phase_rows:
            phase_rows.append(phase[1])
        name = line.split(':', 1)[0]
        if (n.FAILURE_CAUSE_CLASS.fullmatch(name) or name in ('java.io.IOException', 'android.os.RemoteException', 'android.os.DeadObjectException', 'org.junit.ComparisonFailure')) and name not in errors and len(errors)<8:
            errors.append(name)
        if line.startswith('at '):
            frame = line[3:]
            if n.FAILURE_CAUSE_FRAME.fullmatch(frame) and any(frame.startswith((prefix+'.',prefix+'$')) for prefix in classes) and frame not in frames and len(frames)<32:
                frames.append(frame)
    return {'phases': phase_rows, 'exception_classes': errors, 'source_frames': frames}
