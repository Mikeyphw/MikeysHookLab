"""HookLab JVM consumer for the native Devtool isolated CI24 shard capsule.

The only output is the native producer's unit XML ZIP. No policy, run receipt,
reuse decision, or release claim is authored here. A host invocation refuses
before executing Gradle. The image and source projection require independent
review before the Devtool producer may be enrolled.
"""
from __future__ import annotations

import argparse
import io
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import socket
import stat
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

import ci24

ROOT = Path('/src')
INPUTS = Path('/opt/hooklab-ci24')
ROSTER = 'devtool-ci24-shard-input.json'
MAX_JSON = 2 * 1024 * 1024


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def strict(raw):
    def pairs(rows):
        result = {}
        for k, v in rows:
            require(k not in result, 'duplicate JSON field')
            result[k] = v
        return result
    def invalid(_):
        raise ValueError('nonfinite JSON field')
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=invalid)


def read_json(path):
    require(path.is_file() and not path.is_symlink() and 0 < path.stat().st_size <= MAX_JSON,
            'unsafe capsule input JSON')
    return strict(path.read_bytes())


def reviewed_mounts():
    """Check actual mount and process restrictions, not user-supplied flags."""
    require(sys.platform == 'linux' and os.getuid() == os.getgid() == 65534,
            'HOSTED_ISOLATED_CAPSULE_REQUIRED')
    require(ROOT.is_dir() and INPUTS.is_dir() and ROOT.resolve() == ROOT and INPUTS.resolve() == INPUTS,
            'capsule path mismatch')
    require(all(os.statvfs(p).f_flag & os.ST_RDONLY for p in (Path('/'), ROOT, INPUTS)),
            'capsule requires read-only root and inputs')
    require(not (os.statvfs('/tmp').f_flag & os.ST_RDONLY), 'private writable scratch required')
    mount = Path('/proc/self/mountinfo').read_text().splitlines()
    tmp = [row for row in mount if row.split(' - ', 1)[0].split()[4] == '/tmp']
    require(len(tmp) == 1 and tmp[0].split(' - ', 1)[1].split()[0] == 'tmpfs', 'capsule scratch must be tmpfs')
    require({name for _, name in socket.if_nameindex()} == {'lo'}, 'capsule network must be isolated')
    status = dict(line.split(':', 1) for line in Path('/proc/self/status').read_text().splitlines() if ':' in line)
    require(status.get('CapEff', '').strip() == '0000000000000000' and status.get('NoNewPrivs', '').strip() == '1',
            'capsule capabilities are not isolated')
    require(not any(key.startswith(('HOOKLAB_SIGNING_', 'GH_TOKEN', 'GITHUB_TOKEN')) for key in os.environ),
            'privileged environment refused')


def source_roster(root):
    test_root = root / 'app/src/test'
    require(test_root.is_dir() and not test_root.is_symlink(), 'missing test source root')
    files = []
    for p in test_root.rglob('*'):
        mode = p.lstat().st_mode
        require(stat.S_ISREG(mode) or stat.S_ISDIR(mode), 'unsafe test source input')
        if stat.S_ISREG(mode):
            files.append(p.relative_to(root).as_posix())
    inv = ci24.inventory_files(root, sorted(files))
    return {row['path']: sorted(name + '::' + case for case in row['methods']) for name, row in inv.items()}


def selected_cases(root, raw):
    require(isinstance(raw, dict) and set(raw) == {'fingerprint', 'tests'} and
            isinstance(raw['fingerprint'], str) and ci24.HEX.fullmatch(raw['fingerprint']), 'invalid native roster')
    roster = source_roster(root)
    group = raw['tests']
    require(isinstance(group, dict) and group and set(group) <= set(roster), 'unknown native test units')
    expected = {}
    for path, cases in sorted(group.items()):
        require(isinstance(cases, list) and cases and all(isinstance(c, str) for c in cases) and
                cases == sorted(set(cases)) and set(cases) <= set(roster[path]), 'unknown, duplicate or unordered native tests')
        for case in cases:
            cls, method = case.split('::')
            require(ci24.CLASS.fullmatch(cls) and re.fullmatch(r'[A-Za-z_$][A-Za-z0-9_$]*', method), 'unsafe JVM case identity')
            expected.setdefault(cls, {'methods': []})['methods'].append(method)
    return group, expected


def report_archive(folder, group, expected):
    """Only transform a completely verified real JUnit result, never a test plan."""
    require(folder.is_dir() and not folder.is_symlink(), "invalid JUnit directory")
    for p in folder.glob("TEST-*.xml"):
        require(p.is_file() and not p.is_symlink() and p.stat().st_size <= 8 * 1024**2, "unsafe JUnit file")
        raw = p.read_bytes().upper()
        require(b"<!DOCTYPE" not in raw and b"<!ENTITY" not in raw, "unsafe JUnit XML")
    _, cases = ci24.parse_xml(folder, expected)
    actual = {cls + '::' + method for cls, method in cases}
    require(actual == {case for values in group.values() for case in values}, 'native test coverage differs')
    output = io.BytesIO()
    with ZipFile(output, 'w', compression=ZIP_DEFLATED, compresslevel=9) as archive:
        for n, path in enumerate(sorted(group), 1):
            suite = ET.Element('testsuite', {'tests': str(len(group[path])), 'errors': '0', 'failures': '0', 'skipped': '0'})
            for case in group[path]:
                cls, method = case.split('::')
                ET.SubElement(suite, 'testcase', {'classname': cls, 'name': method})
            item = ZipInfo(f'unit-{n}.xml', (1980, 1, 1, 0, 0, 0))
            item.compress_type = ZIP_DEFLATED
            item.external_attr = 0o100644 << 16
            archive.writestr(item, ET.tostring(suite, encoding='utf-8', xml_declaration=True))
    require(len(output.getvalue()) <= 32 * 1024 * 1024, 'native report archive too large')
    return output.getvalue()


def verify_archive(raw, group):
    with ZipFile(io.BytesIO(raw)) as archive:
        require(archive.namelist() == [f'unit-{n}.xml' for n in range(1, len(group)+1)], 'unexpected unit archive')
        for n, path in enumerate(sorted(group), 1):
            expected = group[path]
            info = archive.getinfo(f'unit-{n}.xml')
            require(info.file_size <= 8 * 1024**2, 'oversized unit XML')
            data = archive.read(info)
            require(b'<!DOCTYPE' not in data.upper() and b'<!ENTITY' not in data.upper(), 'unsafe unit XML')
            suite = ET.fromstring(data)
            require(suite.tag == 'testsuite' and suite.attrib == {'tests': str(len(expected)), 'errors': '0', 'failures': '0', 'skipped': '0'}, 'unit result mismatch')
            require(all(c.tag == 'testcase' and not len(c) and set(c.attrib) == {'classname','name'} for c in suite), 'invalid unit cases')
            require([c.get('classname')+'::'+c.get('name') for c in suite] == expected, 'unit roster mismatch')


def copy_tree(source, destination):
    require(source.is_dir() and not source.is_symlink() and not destination.exists(), 'unsafe capsule copy root')
    for path in source.rglob('*'):
        mode = path.lstat().st_mode
        require(stat.S_ISREG(mode) or stat.S_ISDIR(mode), 'nonregular capsule copy input')
    shutil.copytree(source, destination, copy_function=shutil.copy2)
    # Docker image is immutable. The isolated scratch copy must be writable.
    for path in [destination, *destination.rglob('*')]:
        mode = path.stat().st_mode
        path.chmod(stat.S_IMODE(mode) | (0o700 if path.is_dir() else 0o600))


def run():
    reviewed_mounts()
    group, expected = selected_cases(ROOT, read_json(ROOT / ROSTER))
    with tempfile.TemporaryDirectory(prefix='hooklab-ci24-', dir='/tmp') as tmp:
        scratch = Path(tmp)
        project = scratch / 'project'
        copy_tree(ROOT, project)
        gradle = scratch / 'gradle'
        state = scratch / 'state'
        copy_tree(INPUTS / 'gradle', gradle)
        copy_tree(INPUTS / 'state', state)
        # The native producer runs on GitHub Actions but does not forward
        # GITHUB_* variables into its sandbox. This local child flag is scoped
        # to the checked isolated hosted container, not the developer host.
        env = {'PATH': '/opt/hooklab-ci24/jdk/bin:/usr/local/bin:/usr/bin:/bin',
               'HOME': str(scratch), 'JAVA_HOME': str(INPUTS / 'jdk'),
               'ANDROID_HOME': str(INPUTS / 'sdk'), 'ANDROID_SDK_ROOT': str(INPUTS / 'sdk'),
               'GRADLE_USER_HOME': str(gradle), 'HOOKLAB_DEPENDENCY_STATE': str(state),
               'GITHUB_ACTIONS': 'true', 'TZ': 'UTC', 'LANG': 'C', 'SOURCE_DATE_EPOCH': '0'}
        reports = project / 'app/build/test-results/testDebugUnitTest'
        require(not reports.exists(), 'preexisting test outputs refused')
        cmd = ['bash', 'gradlew', '--offline', '--no-daemon', '--no-build-cache', '--rerun-tasks',
               '--console=plain', '--max-workers=2', '--init-script', 'gradle/ci/locks.gradle', ':app:testDebugUnitTest']
        for cls, row in sorted(expected.items()):
            for case in sorted(row['methods']):
                cmd += ['--tests', cls + '.' + case]
        subprocess.run(cmd, cwd=project, env=env, check=True, timeout=1800, stdout=sys.stderr, stderr=sys.stderr)
        return report_archive(reports, group, expected)


def probe(name):
    reviewed_mounts()
    # Exact measured bytes, including Java version and SDK package metadata.
    if name == 'jdk':
        return subprocess.check_output([str(INPUTS / 'jdk/bin/java'), '-version'], stderr=subprocess.STDOUT, timeout=30)
    if name == 'android-sdk':
        return b'\n'.join((INPUTS / 'sdk' / p / 'source.properties').read_bytes() for p in ('platforms/android-37.0', 'build-tools/36.0.0'))
    if name == 'gradle':
        jars = sorted((INPUTS / 'gradle/wrapper/dists').glob('**/lib/gradle-core-*.jar'))
        require(len(jars) == 1 and jars[0].is_file() and not jars[0].is_symlink(), 'ambiguous installed Gradle version')
        return (ROOT / 'gradle/wrapper/gradle-wrapper.properties').read_bytes() + b'\n' + jars[0].name.encode() + b'\n' + hashlib.sha256(jars[0].read_bytes()).hexdigest().encode() + b'\n'
    raise ValueError('unknown probe')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('operation', choices=('run', 'probe'))
    p.add_argument('--name', choices=('jdk', 'gradle', 'android-sdk'))
    args = p.parse_args()
    try:
        require((args.operation == 'probe') == bool(args.name), 'probe name required only for probe')
        sys.stdout.buffer.write(run() if args.operation == 'run' else probe(args.name))
        return 0
    except (ValueError, OSError, TypeError, KeyError, subprocess.SubprocessError, ET.ParseError) as exc:
        print('CI24_CAPSULE_REFUSED', str(exc), file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
