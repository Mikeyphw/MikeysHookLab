"""Versioned HookLab SDK producer and standalone consumer verifier.

This archive contains compile-time Java SDK classes, a separately named JVM
qualification fixture and reviewed host metadata. It is never an installable
module, a source of runtime admission authority, or a signing credential.
"""
from __future__ import annotations

import argparse
import hashlib
import ctypes
import errno
import os
import shutil
import io
import json
import re
import stat
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REPO = 'Mikeyphw/MikeysHookLab'
VERSION_FILE = 'sdk/distribution.json'
SDK_PREFIX = 'sdk/src/main/java/'
RUNTIME_PREFIX = 'runtime/src/main/java/'
RESOURCES = 'runtime/src/main/resources/'
POLICY_FILES = ('META-INF/hooklab/builtin-registry.json', 'META-INF/hooklab/pack-catalog.json')
JARS = ('hooklab-sdk.jar', 'hooklab-jvm-testkit.jar')
MANIFEST = 'sdk-manifest.json'
# Compile the Android-dependent ABI against the actual pinned android.jar in
# each Android consumer. Its exact source is part of the versioned SDK, not
# a second host checkout or a runtime class bundled into module DEX.
UI_SOURCE = 'app/src/main/java/com/mikeyphw/hooklab/packs/ModuleUiProvider.java'
UI_MEMBER = 'ui-api/ModuleUiProvider.java'
LEGACY_MEMBERS = {*JARS, MANIFEST, *POLICY_FILES}
MEMBERS = LEGACY_MEMBERS | {UI_MEMBER}
MAX_MEMBER = 8 * 1024 * 1024
MAX_ARCHIVE = 8 * 1024 * 1024
SHA = r'[0-9a-f]{64}'
GIT_SHA = r'[0-9a-f]{40}'
SEMVER = r'(?:0|[1-9][0-9]{0,8})(?:\.(?:0|[1-9][0-9]{0,8})){2}'


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(data):
    return (json.dumps(data, sort_keys=True, separators=(',', ':'), ensure_ascii=True, allow_nan=False) + '\n').encode('ascii')


def strict(raw):
    def pairs(rows):
        result = {}
        for key, value in rows:
            require(key not in result, 'duplicate JSON member')
            result[key] = value
        return result

    def nonfinite(value):
        raise ValueError('invalid JSON number')

    require(len(raw) <= MAX_MEMBER, 'metadata size refused')
    return json.loads(raw.decode('utf-8'), object_pairs_hook=pairs, parse_constant=nonfinite)


def matches(pattern, value):
    return isinstance(value, str) and re.fullmatch(pattern, value) is not None


def has_ui_api(version):
    require(matches(SEMVER,version), 'invalid SDK version')
    return tuple(map(int,version.split('.'))) >= (1,1,0)


def member_inventory(version):
    return MEMBERS if has_ui_api(version) else LEGACY_MEMBERS


def run(*args, cwd=None, timeout=90):
    return subprocess.run([str(a) for a in args], cwd=cwd, check=True, capture_output=True, timeout=timeout).stdout


def git(root, *args):
    return run('git', '-C', root, *args)


def inputs(root, commit, tree):
    require(matches(GIT_SHA, commit) and matches(GIT_SHA, tree), 'exact source identity required')
    require(git(root, 'rev-parse', commit+'^{tree}').decode().strip() == tree, 'source tree mismatch')
    require(git(root, 'rev-parse', 'HEAD').decode().strip() == commit, 'source commit mismatch')
    require(git(root, 'remote', 'get-url', 'origin').decode().strip() in (
        'https://github.com/'+REPO, 'https://github.com/'+REPO+'.git', 'git@github.com:'+REPO+'.git'), 'host origin refused')
    require(not git(root, 'status', '--porcelain', '--untracked-files=all'), 'clean host checkout required')
    result = {}
    for row in git(root, 'ls-tree', '-r', '-z', commit).split(b'\0'):
        if not row:
            continue
        meta, name = row.split(b'\t', 1)
        mode, kind, blob = meta.decode('ascii').split()
        name = name.decode('utf-8')
        if name in (VERSION_FILE, UI_SOURCE) or name.startswith((SDK_PREFIX, RUNTIME_PREFIX, RESOURCES)):
            require((mode, kind) == ('100644', 'blob'), 'nonregular SDK input')
            require(name not in result and not any(p in ('', '.', '..') for p in name.split('/')), 'unsafe SDK input')
            raw = git(root, 'cat-file', 'blob', blob)
            require(0 < len(raw) <= MAX_MEMBER, 'SDK source bounds')
            path = root/name
            require(path.is_file() and not path.is_symlink() and path.resolve() == path.absolute() and path.read_bytes() == raw,
                    'SDK worktree drift')
            result[name] = raw
    require(VERSION_FILE in result and all(RESOURCES+p in result for p in POLICY_FILES), 'missing SDK input')
    require(all(any(n.startswith(p) for n in result) for p in (SDK_PREFIX, RUNTIME_PREFIX)), 'missing Java sources')
    require(all(n.endswith('.java') for n in result if n.startswith((SDK_PREFIX, RUNTIME_PREFIX))), 'unexpected Java source inventory')
    require({n[len(RESOURCES):] for n in result if n.startswith(RESOURCES)} == set(POLICY_FILES), 'unexpected fixture resource inventory')
    version = strict(result[VERSION_FILE])
    require(set(version) == {'schema', 'version', 'sdk_version', 'api', 'inputs_sha256'}
            and version['schema'] == 'hooklab.sdk.distribution-version.v1' and matches(SEMVER, version['version'])
            and type(version['sdk_version']) is int and version['sdk_version'] == 1
            and type(version['api']) is int and version['api'] == 102, 'unsupported SDK distribution version')
    if has_ui_api(version['version']):
        require(UI_SOURCE in result, 'missing host UI ABI source')
    else:
        result.pop(UI_SOURCE,None)
    hashes = {n:digest(raw) for n,raw in result.items() if n != VERSION_FILE}
    require(version['inputs_sha256'] == digest(canonical(hashes)), 'SDK version input pin drift: review and bump distribution version')
    registry = strict(result[RESOURCES+POLICY_FILES[0]])
    require(registry['sdk_min'] <= version['sdk_version'] <= registry['sdk_max'], 'SDK registry version mismatch')
    return result, version, hashes


def zip_bytes(files):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, 'w', compression=zipfile.ZIP_STORED) as z:
        for name, raw in sorted(files.items()):
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = (stat.S_IFREG | 0o644) << 16
            z.writestr(info, raw)
    require(stream.tell() <= MAX_ARCHIVE, 'SDK archive size refused')
    return stream.getvalue()


def members(raw, expected=None, prefix=None):
    require(0 < len(raw) <= MAX_ARCHIVE, 'archive size refused')
    result = {}
    total = 0
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        require(0 < len(z.infolist()) <= 2048, 'archive member count refused')
        for info in z.infolist():
            name = info.filename
            mode = stat.S_IFMT(info.external_attr >> 16)
            require(name not in result and not info.is_dir() and mode in (0, stat.S_IFREG)
                    and info.flag_bits & 1 == 0 and 0 < info.file_size <= MAX_MEMBER, 'archive member refused')
            if expected is not None:
                require(name in expected, 'unexpected archive member')
            else:
                require(prefix is not None and matches(re.escape(prefix)+r'(?:[A-Za-z0-9_$]+/)*[A-Za-z0-9_$]+\.class', name), 'unexpected JAR class')
            total += info.file_size
            require(total <= MAX_ARCHIVE, 'archive expansion refused')
            result[name] = z.read(info)
        if expected is not None:
            require(set(result) == set(expected), 'incomplete archive inventory')
    return result


def jar_classes(raw, prefix):
    classes = members(raw, prefix=prefix)
    for name, data in classes.items():
        require(len(data) >= 8 and data[:4] == b'\xca\xfe\xba\xbe' and int.from_bytes(data[6:8], 'big') == 61, 'Java 17 class contract refused')
    return classes


def compile_jar(work, sources, prefix, classpath=None):
    src = work/'source'
    dest = work/'classes'
    src.mkdir(parents=True)
    dest.mkdir()
    paths = []
    for name, raw in sorted(sources.items()):
        path = src/name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        paths.append(path)
    args = ['javac', '--release', '17', '-encoding', 'UTF-8', '-g:none', '-proc:none', '-Xlint:all', '-Werror', '-d', dest]
    if classpath is not None:
        args += ['-classpath', classpath]
    run(*args, *paths)
    files = {p.relative_to(dest).as_posix():p.read_bytes() for p in dest.rglob('*.class')}
    raw = zip_bytes(files)
    jar_classes(raw, prefix)
    return raw


def build_bytes(root, commit, tree):
    root = root.resolve()
    source, version, hashes = inputs(root, commit, tree)
    compiler = run('javac', '-version').decode().strip()
    require(matches(r'javac 21(?:\.[0-9]+){0,3}(?:[+\-][A-Za-z0-9.\-]+)?', compiler), 'JDK 21 required')
    with tempfile.TemporaryDirectory(prefix='hooklab-sdk-dist-') as tmp:
        work = Path(tmp)
        sdk = compile_jar(work/'sdk', {n[len(SDK_PREFIX):]:b for n,b in source.items() if n.startswith(SDK_PREFIX)}, 'com/mikeyphw/hooklab/sdk/')
        sdk_path = work/'sdk.jar'
        sdk_path.write_bytes(sdk)
        testkit = compile_jar(work/'testkit', {n[len(RUNTIME_PREFIX):]:b for n,b in source.items() if n.startswith(RUNTIME_PREFIX)}, 'com/mikeyphw/hooklab/runtime/', sdk_path)
    data = {JARS[0]:sdk, JARS[1]:testkit, **{n:source[RESOURCES+n] for n in POLICY_FILES}}
    if has_ui_api(version['version']):
        data[UI_MEMBER] = source[UI_SOURCE]
    manifest = {'schema':'hooklab.sdk.distribution.v1', 'repository':REPO, 'version':version['version'],
                'sdk_version':version['sdk_version'], 'api':version['api'], 'java_release':17, 'compiler':compiler,
                'source_sha':commit, 'source_tree':tree, 'inputs_sha256':version['inputs_sha256'], 'source_files':hashes,
                'files':{n:{'sha256':digest(b),'size':len(b)} for n,b in data.items()}}
    data[MANIFEST] = canonical(manifest)
    require(inputs(root, commit, tree) == (source, version, hashes), 'source changed during compilation')
    raw = zip_bytes(data)
    verify_bytes(raw, lock_for(raw, manifest))
    return raw, manifest


def lock_for(raw, manifest):
    return {'schema':'hooklab.sdk.lock.v1', 'repository':REPO, 'version':manifest['version'], 'sdk_version':manifest['sdk_version'],
            'api':manifest['api'], 'source_sha':manifest['source_sha'], 'source_tree':manifest['source_tree'],
            'inputs_sha256':manifest['inputs_sha256'], 'archive_sha256':digest(raw), 'archive_size':len(raw)}


def verify_bytes(raw, lock):
    require(set(lock) == {'schema','repository','version','sdk_version','api','source_sha','source_tree','inputs_sha256','archive_sha256','archive_size'}
            and lock['schema'] == 'hooklab.sdk.lock.v1' and lock['repository'] == REPO
            and matches(SEMVER,lock['version']) and type(lock['sdk_version']) is int and lock['sdk_version'] == 1
            and type(lock['api']) is int and lock['api'] == 102
            and matches(GIT_SHA,lock['source_sha']) and matches(GIT_SHA,lock['source_tree'])
            and matches(SHA,lock['inputs_sha256']) and matches(SHA,lock['archive_sha256'])
            and type(lock['archive_size']) is int and 0 < lock['archive_size'] <= MAX_ARCHIVE, 'invalid independent SDK lock')
    require(len(raw) == lock['archive_size'] and digest(raw) == lock['archive_sha256'], 'SDK archive digest mismatch')
    data = members(raw, member_inventory(lock['version']))
    manifest = strict(data[MANIFEST])
    require(set(manifest) == {'schema','repository','version','sdk_version','api','java_release','compiler','source_sha','source_tree','inputs_sha256','source_files','files'}
            and manifest['schema'] == 'hooklab.sdk.distribution.v1' and manifest['repository'] == REPO and manifest['java_release'] == 17
            and type(manifest['sdk_version']) is int and type(manifest['api']) is int
            and matches(r'javac 21(?:\.[0-9]+){0,3}(?:[+\-][A-Za-z0-9.\-]+)?',manifest['compiler']), 'SDK manifest contract')
    require(lock_for(raw, manifest) == lock, 'SDK source/compatibility lock mismatch')
    files = manifest['source_files']
    require(isinstance(files,dict) and 0 < len(files) <= 1024 and all(matches(SHA,v) for v in files.values())
            and digest(canonical(files)) == lock['inputs_sha256']
            and all(matches(r'(?:sdk|runtime)/src/main/java/(?:[A-Za-z0-9_$]+/)*[A-Za-z0-9_$]+\.java', n) or n in {RESOURCES+p for p in POLICY_FILES} or (has_ui_api(lock['version']) and n==UI_SOURCE) for n in files), 'SDK input inventory mismatch')
    require(manifest['files'] == {n:{'sha256':digest(b),'size':len(b)} for n,b in data.items() if n != MANIFEST}, 'SDK member digest mismatch')
    sdk = jar_classes(data[JARS[0]], 'com/mikeyphw/hooklab/sdk/')
    testkit = jar_classes(data[JARS[1]], 'com/mikeyphw/hooklab/runtime/')
    require('com/mikeyphw/hooklab/sdk/HookSdk.class' in sdk and 'com/mikeyphw/hooklab/sdk/PackHookApi.class' in sdk
            and 'com/mikeyphw/hooklab/runtime/pack/PackHookTransaction.class' in testkit, 'missing SDK binary contract')
    for name in POLICY_FILES:
        require(files.get(RESOURCES+name) == digest(data[name]), 'reviewed policy digest mismatch')
    if has_ui_api(lock['version']):
        require(files.get(UI_SOURCE)==digest(data[UI_MEMBER]), 'UI ABI source digest mismatch')
    registry = strict(data[POLICY_FILES[0]])
    require(registry['sdk_min'] <= lock['sdk_version'] <= registry['sdk_max'], 'SDK compatibility mismatch')
    return data


def read_regular(path):
    require(path.is_file() and not path.is_symlink() and path.stat().st_size <= MAX_ARCHIVE, 'SDK input file refused')
    return path.read_bytes()


def create_file(path, raw):
    # Exclusive creation, never overwrite a reviewed distribution or lock.
    with path.open('xb') as stream:
        stream.write(raw)
        stream.flush()
    require(path.read_bytes() == raw, 'distribution readback mismatch')


def build(root, out, lock_path):
    root = root.resolve()
    require(out.resolve() == out.absolute() and lock_path.resolve() == lock_path.absolute()
            and not out.exists() and not lock_path.exists() and out != lock_path
            and not out.is_relative_to(root) and not lock_path.is_relative_to(root), 'fresh external output required')
    commit = git(root,'rev-parse','HEAD').decode().strip()
    tree = git(root,'rev-parse','HEAD^{tree}').decode().strip()
    raw, manifest = build_bytes(root, commit, tree)
    second, second_manifest = build_bytes(root, commit, tree)
    require(raw == second and manifest == second_manifest, 'nonreproducible SDK build')
    lock = lock_for(raw,manifest)
    require(out.name == 'hooklab-sdk-v'+lock['version']+'.zip', 'versioned artifact filename required')
    create_file(out,raw)
    try:
        create_file(lock_path,canonical(lock))
    except BaseException:
        # Archive is already verified; never delete a conflicting lock.
        if out.is_file() and not out.is_symlink() and out.read_bytes() == raw:
            out.unlink()
        raise
    verify_bytes(read_regular(out),strict(read_regular(lock_path)))
    return lock


def materialize(archive, lock_path, out):
    """Verify complete bytes, then publish a fresh binary dependency directory."""
    raw = read_regular(archive)
    lock = strict(read_regular(lock_path))
    data = verify_bytes(raw, lock)
    out = out.absolute()
    require(not out.exists() and not out.is_symlink() and out.parent.is_dir()
            and out.parent.resolve() == out.parent, 'fresh SDK dependency destination required')
    stage = Path(tempfile.mkdtemp(prefix='.hooklab-sdk-',dir=out.parent))
    try:
        for name, value in data.items():
            path = stage/name
            path.parent.mkdir(parents=True,exist_ok=True)
            create_file(path,value)
        create_file(stage/'sdk-lock.json',canonical(lock))
        # Linux/Android atomic no-clobber publication. Refuse if the platform
        # lacks renameat2; never use a check-then-replace race.
        rename = getattr(ctypes.CDLL(None,use_errno=True),'renameat2',None)
        if rename is None:
            raise OSError(errno.ENOSYS,'atomic no-clobber publication unavailable')
        rename.argtypes = (ctypes.c_int,ctypes.c_char_p,ctypes.c_int,ctypes.c_char_p,ctypes.c_uint)
        rename.restype = ctypes.c_int
        if rename(-100,os.fsencode(stage),-100,os.fsencode(out),1) != 0:
            code=ctypes.get_errno()
            raise OSError(code,os.strerror(code))
        expected={**data,'sdk-lock.json':canonical(lock)}
        actual={p.relative_to(out).as_posix():p.read_bytes() for p in out.rglob('*') if p.is_file() and not p.is_symlink()}
        require(actual==expected,'SDK extraction readback mismatch')
        return lock
    finally:
        if stage.exists():shutil.rmtree(stage)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action',required=True)
    producer = sub.add_parser('build')
    producer.add_argument('--out',type=Path,required=True)
    producer.add_argument('--lock',type=Path,required=True)
    consumer = sub.add_parser('verify')
    consumer.add_argument('--archive',type=Path,required=True)
    consumer.add_argument('--lock',type=Path,required=True)
    extract = sub.add_parser('materialize')
    extract.add_argument('--archive',type=Path,required=True)
    extract.add_argument('--lock',type=Path,required=True)
    extract.add_argument('--out',type=Path,required=True)
    args = parser.parse_args()
    try:
        if args.action == 'build':
            print(canonical(build(ROOT,args.out.absolute(),args.lock.absolute())).decode(),end='')
        elif args.action == 'materialize':
            materialize(args.archive,args.lock,args.out)
            print('HOOKLAB_SDK_DEPENDENCY_VERIFIED_NOT_INSTALLABLE')
        else:
            verify_bytes(read_regular(args.archive),strict(read_regular(args.lock)))
            print('HOOKLAB_SDK_ARCHIVE_VERIFIED_NOT_INSTALLABLE')
        return 0
    except (OSError, ValueError, KeyError, TypeError, zipfile.BadZipFile, subprocess.SubprocessError) as exc:
        print('SDK_DISTRIBUTION_REFUSED: '+str(exc),file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
