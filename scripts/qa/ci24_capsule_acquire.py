"""Acquire a review-only CI24 image and isolated smoke evidence on GitHub Actions.

Never writes an enrollment policy, pushes an image, or grants qualification.
The native Devtool producer remains the sole authority for CI24 receipts.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from zipfile import BadZipFile
import xml.etree.ElementTree as ET

import ci24_capsule as capsule
import dependency_prep as deps

ROOT = Path(__file__).resolve().parents[2]
BASE = 'docker.io/library/python:3.13-trixie'
SCHEMA = 'hooklab.ci24-capsule-candidate.v1'
MAX_FILE = 2 * 1024**3
MAX_TOTAL = 12 * 1024**3
require = capsule.require


def command(*args, timeout=120):
    return subprocess.check_output(args, timeout=timeout)


def git(root, *args):
    return command('git', '-C', str(root), *args)


def identity(root, env):
    require(env.get('GITHUB_ACTIONS') == 'true' and env.get('RUNNER_OS') == 'Linux' and
            env.get('RUNNER_ARCH') == 'X64' and env.get('GITHUB_EVENT_NAME') == 'workflow_dispatch' and
            env.get('GITHUB_REF') == 'refs/heads/main' and env.get('GITHUB_REPOSITORY') == 'Mikeyphw/MikeysHookLab',
            'HOSTED_MAIN_ACQUISITION_ONLY')
    require(env.get('GITHUB_SHA') == env.get('SOURCE_SHA'), 'workflow source mismatch')
    row = deps.tracked_identity(root, env.get('GITHUB_RUN_ID'), env.get('GITHUB_RUN_ATTEMPT'))
    require(not git(root, 'status', '--porcelain', '--untracked-files=normal'), 'dirty source checkout')
    return row


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True) + '\n').encode()


def copy_file(source, target, expected=None):
    st = source.stat()
    require(not source.is_symlink() and stat.S_ISREG(st.st_mode) and st.st_size <= MAX_FILE,
            'unsafe acquisition file')
    target.parent.mkdir(parents=True, exist_ok=True)
    require(not target.exists() and not target.is_symlink(), 'duplicate acquisition path')
    digest = deps.digest(source)
    require(expected is None or digest == expected, 'dependency digest mismatch')
    shutil.copyfile(source, target)
    mode = 0o755 if st.st_mode & 0o111 else 0o644
    target.chmod(mode)
    require(deps.digest(target) == digest and target.stat().st_size == st.st_size, 'acquisition copy mismatch')
    return {'sha256': digest, 'bytes': st.st_size, 'mode': format(mode, '04o')}


def stage_dependencies(state, gradle, payload, receipt, ident, root):
    deps.verify_receipt(receipt, ident, deps.graph_digest(root), 'jvm', deps.resolution_digest(root))
    roots = deps.snapshot_roots(state, gradle)
    require(deps.entries(roots) == receipt['files'], 'prepared dependency inventory drift')
    deps.verify_repository(state, receipt)
    locations = {'modules': 'gradle/caches/modules-2', 'wrapper': 'gradle/wrapper/dists',
                 'repository': 'state/repository', 'locks': 'state/locks'}
    result = {}
    for key, digest in sorted(receipt['files'].items()):
        prefix, _, rel = key.partition('/')
        parts = PurePosixPath(rel).parts
        require(prefix in locations and parts and not rel.startswith('/') and
                '/'.join(parts) == rel and not any(p in ('..', '.') for p in parts), 'unsafe dependency path')
        source = roots[prefix] / rel
        require(source.resolve() == source, 'dependency path escapes verified root')
        destination = locations[prefix] + '/' + rel
        result[destination] = copy_file(source, payload / destination, digest)
    require(deps.entries(deps.snapshot_roots(payload / 'state', payload / 'gradle')) == receipt['files'],
            'staged dependency inventory drift')
    return result


def stage_toolchain(source, target, prefix):
    """Dereference only in-tree file aliases, never external paths or directory links."""
    source = source.resolve(strict=True)
    require(source.is_dir(), 'missing toolchain directory')
    result = {}
    total = 0
    for path in sorted(source.rglob('*')):
        relative = path.relative_to(source).as_posix()
        real = path.resolve(strict=True)
        require(real.is_relative_to(source), 'external toolchain alias')
        if path.is_dir():
            require(not path.is_symlink(), 'directory alias in toolchain')
            continue
        require(real.is_file(), 'nonregular toolchain file')
        require(real.stat().st_size <= MAX_TOTAL - total, 'toolchain acquisition budget exceeded')
        result[prefix + '/' + relative] = copy_file(real, target / relative)
        total += result[prefix + '/' + relative]['bytes']
        require(len(result) <= 30000, 'toolchain acquisition file count exceeded')
    require(result, 'empty toolchain')
    return result


def project_source(root, target):
    target.mkdir()
    result = []
    for row in git(root, 'ls-tree', '-rz', 'HEAD').split(b'\0'):
        if not row:
            continue
        meta, raw = row.split(b'\t', 1)
        mode, kind, oid = meta.decode().split()
        path = raw.decode('utf-8')
        parts = PurePosixPath(path).parts
        require(mode in ('100644', '100755') and kind == 'blob' and parts and
                not path.startswith('/') and '/'.join(parts) == path and
                not any(p in ('.', '..', '.git') for p in parts) and path != capsule.ROSTER,
                'unsupported projected source')
        blob = git(root, 'cat-file', 'blob', oid)
        require(len(blob) <= MAX_FILE and hashlib.sha1(f'blob {len(blob)}\0'.encode() + blob).hexdigest() == oid,
                'projected blob mismatch')
        dest = target / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(blob)
        dest.chmod(int(mode[-3:], 8))
        os.utime(dest, (0, 0))
        result.append(path)
    require(result, 'empty source projection')
    return result


def docker_json(*args):
    return capsule.strict(command('docker', *args))


def image_record(image):
    rows = docker_json('image', 'inspect', image)
    require(isinstance(rows, list) and len(rows) == 1, 'ambiguous image identity')
    row = rows[0]
    require(row.get('Os') == 'linux' and row.get('Architecture') == 'amd64' and
            re.fullmatch(r'sha256:[0-9a-f]{64}', row.get('Id', '')) and
            not row.get('Config', {}).get('Volumes'), 'unsupported OCI image identity')
    return row


def isolated_args(image, source):
    # Identical restrictions to the native reviewed offline CI24 capsule.
    return ['docker', 'run', '--rm', '--pull=never', '--platform', 'linux/amd64',
            '--network', 'none', '--read-only', '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges',
            '--user', '65534:65534', '--tmpfs', '/tmp:rw,nosuid,nodev,mode=1777',
            '--env', 'HOME=/tmp', '--env', 'TZ=UTC', '--env', 'LANG=C', '--env', 'SOURCE_DATE_EPOCH=0',
            '--mount', f'type=bind,source={source},target=/src,readonly', '--workdir', '/src', image,
            'python3', 'scripts/qa/ci24_capsule.py']


def acquire(out):
    ident = identity(ROOT, os.environ)
    runner = Path(os.environ['RUNNER_TEMP']).resolve(strict=True)
    require(out.is_absolute() and out.parent.resolve() == runner and not out.exists() and not out.is_symlink(), 'unsafe review destination')
    state = Path(os.environ['HOOKLAB_DEPENDENCY_STATE']).resolve(strict=True)
    gradle = Path(os.environ['GRADLE_USER_HOME']).resolve(strict=True)
    require(state.parent == gradle.parent == runner and state != gradle, 'dependency state is not private runner input')
    receipt_path = state / 'ready.json'
    receipt = capsule.read_json(receipt_path)
    with tempfile.TemporaryDirectory(prefix='hooklab-candidate-', dir=runner) as tmp:
        scratch = Path(tmp)
        context = scratch / 'context'
        payload = context / 'payload'
        payload.mkdir(parents=True)
        files = stage_dependencies(state, gradle, payload, receipt, ident, ROOT)
        files.update(stage_toolchain(Path(os.environ['JAVA_HOME']), payload / 'jdk', 'jdk'))
        sdk = Path(os.environ['ANDROID_HOME']).resolve(strict=True)
        for name in ('platforms/android-37.0', 'build-tools/36.0.0', 'platform-tools'):
            files.update(stage_toolchain(sdk / name, payload / 'sdk' / name, 'sdk/' + name))
        require(sum(x['bytes'] for x in files.values()) <= MAX_TOTAL, 'candidate exceeds acquisition budget')
        for path in [payload, *payload.rglob('*')]:
            if path.is_dir():
                path.chmod(0o755)
        receipt_hash = deps.digest(receipt_path)
        require(capsule.read_json(receipt_path) == receipt, 'dependency receipt changed during capture')
        require(deps.entries(deps.snapshot_roots(state, gradle)) == receipt['files'], 'dependency bytes changed during capture')
        subprocess.run(['docker', 'pull', '--platform', 'linux/amd64', BASE], check=True, timeout=600)
        base = image_record(BASE)
        digests = [x for x in base.get('RepoDigests', []) if re.fullmatch(r'(?:docker\.io/)?(?:library/)?python@sha256:[0-9a-f]{64}', x)]
        require(len(digests) == 1, 'base image digest unavailable')
        dockerfile = ('FROM ' + digests[0] + '\nCOPY payload/ /opt/hooklab-ci24/\n'
                      'ENV JAVA_HOME=/opt/hooklab-ci24/jdk ANDROID_HOME=/opt/hooklab-ci24/sdk ANDROID_SDK_ROOT=/opt/hooklab-ci24/sdk\n'
                      'ENV PATH=/opt/hooklab-ci24/jdk/bin:$PATH\nUSER 65534:65534\n')
        (context / 'Dockerfile').write_text(dockerfile)
        iidfile = scratch / 'image-id'
        subprocess.run(['docker', 'build', '--platform', 'linux/amd64', '--network=none', '--pull=false', '--no-cache',
                        '--iidfile', str(iidfile), str(context)], check=True, timeout=1800)
        image = iidfile.read_text().strip()
        require(image_record(image)['Id'] == image, 'built image identity mismatch')
        source = scratch / 'source'
        tracked = project_source(ROOT, source)
        roster = capsule.source_roster(source)
        unit = sorted(roster)[0]
        smoke = {unit: roster[unit][:1]}
        fingerprint = hashlib.sha256(encoded({'candidate_smoke': smoke, 'source': ident, 'image_id': image})).hexdigest()
        (source / capsule.ROSTER).write_bytes(encoded({'fingerprint': fingerprint, 'tests': smoke}))
        for p in [source, *source.rglob('*')]:
            if p.is_dir():
                p.chmod(0o755)
            os.utime(p, (0, 0))
        base_args = isolated_args(image, source)
        probes = {}
        for name in ('jdk', 'android-sdk', 'gradle'):
            data = command(*base_args, 'probe', '--name', name, timeout=120)
            require(0 < len(data) <= 65536, 'invalid probe evidence')
            probes[name] = {'sha256': hashlib.sha256(data).hexdigest(), 'stdout': data.decode('utf-8')}
        smoke_result = command(*base_args, 'run', timeout=2400)
        require(0 < len(smoke_result) <= 32 * 1024**2, 'missing isolated smoke evidence')
        capsule.verify_archive(smoke_result, smoke)
        require(identity(ROOT, os.environ) == ident and deps.digest(receipt_path) == receipt_hash, 'acquisition inputs changed')
        evidence = scratch / 'evidence'
        evidence.mkdir()
        (evidence / 'smoke.zip').write_bytes(smoke_result)
        shutil.copyfile(receipt_path, evidence / 'ready.json')
        image_tar = evidence / 'image.tar'
        subprocess.run(['docker', 'save', '--output', str(image_tar), image], check=True, timeout=1200)
        require(0 < image_tar.stat().st_size <= MAX_TOTAL, 'invalid image archive size')
        row = {'schema': SCHEMA, **ident, 'qualification_granted': False, 'admission_required': True,
               'release_qualified': False, 'registry_image': None, 'image_id': image, 'base_digest': digests[0],
               'base_image_id': base['Id'], 'dockerfile_sha256': hashlib.sha256(dockerfile.encode()).hexdigest(),
               'image_archive': {'sha256': deps.digest(image_tar), 'bytes': image_tar.stat().st_size},
               'dependency_receipt_sha256': receipt_hash, 'files': files, 'probes': probes,
               'smoke': {'tests': smoke, 'fingerprint': fingerprint, 'sha256': deps.digest(evidence / 'smoke.zip')},
               'source_projection': tracked, 'scope': 'review-only isolated JVM smoke; no CI24 receipt'}
        (evidence / 'review.json').write_bytes(encoded(row))
        require(not out.exists() and not out.is_symlink(), 'review output appeared during acquisition')
        evidence.rename(out)
    return row


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out', required=True, type=Path)
    args = p.parse_args()
    try:
        row = acquire(args.out)
        print('CI24_CAPSULE_CANDIDATE_ACQUIRED', row['image_id'])
        return 0
    except (ValueError, OSError, KeyError, TypeError, BadZipFile, ET.ParseError, subprocess.SubprocessError) as exc:
        print('CI24_CAPSULE_ACQUISITION_REFUSED', str(exc), file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
