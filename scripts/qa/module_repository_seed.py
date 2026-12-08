"""Export the first independent module repository without changing live HookLab.

The seed is a new development checkout, not a publisher or runtime authority.
Only exact committed sources are exported. The pinned host remains the SDK and
synthetic fixture authority; no signing credentials, APKs or binaries are copied.
"""
from __future__ import annotations

import argparse
import ctypes
import errno
import hashlib
import json
import os
import stat
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HOST = 'Mikeyphw/MikeysHookLab'
DEST = 'Mikeyphw/MikeysHookLabModules'
BASE = '78ecbd20ef235b486e49ad818d53dc1d792caa0f'
TREE = '6ed325462110074b01e36bd42fcf167cdc803bad'
HOST_PREFIXES = ('sdk/src/main/java/', 'runtime/src/main/java/',
                 'runtime/src/main/resources/')
HOST_FILES = ('scripts/qa/sdk_cache.py',)
TEMPLATES = ('.devtool.toml', '.gitignore', '.github/workflows/modules.yml', 'README.md',
             'scripts/qa/module_sources.py', 'tools/check.py')
PACK_FILES = (
    'modules/merlin/src/DetectionTracker.java',
    'modules/merlin/src/Entrypoint.java',
    'modules/merlin/src/MerlinDetectionNotice.java',
    'modules/merlin/evidence/merlin-4030276.json',
    'modules/merlin/evidence/mfk01a-observation-policy.json',
    'scripts/qa/MerlinDetectionChecks.java',
    'scripts/qa/MerlinHookChecks.java',
    'scripts/qa/test_merlin_pack.py',
    'docs/roadmaps/merlin-fieldkit.md',
)
CATALOG = 'runtime/src/main/resources/META-INF/hooklab/pack-catalog.json'
REGISTRY = 'runtime/src/main/resources/META-INF/hooklab/builtin-registry.json'


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def git(root, *args):
    return subprocess.check_output(['git', '-C', str(root), *args], timeout=30)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=True, allow_nan=False)+'\n').encode()


def source_inventory(root, commit):
    rows = {}
    for raw in git(root, 'ls-tree', '-r', '-z', commit).split(b'\0'):
        if not raw:
            continue
        meta, name = raw.split(b'\t', 1)
        mode, kind, blob = meta.decode('ascii').split()
        path = name.decode('utf-8')
        if path in PACK_FILES or path in HOST_FILES or path.startswith(HOST_PREFIXES):
            require(mode == '100644' and kind == 'blob', 'nonregular input: '+path)
            require(path not in rows and not any(p in ('', '.', '..') for p in path.split('/')), 'invalid path')
            data = git(root, 'cat-file', 'blob', blob)
            require(len(data) <= 2*1024*1024, 'oversized input')
            rows[path] = data
    require(set(PACK_FILES) | set(HOST_FILES) <= rows.keys(), 'missing pack or host source')
    require(all(any(p.startswith(prefix) for p in rows) for prefix in HOST_PREFIXES), 'missing host inputs')
    return rows


def prepare(root, source, expected_tree):
    require(source == BASE and expected_tree == TREE, 'initial export source is not the reviewed MFK01A merge')
    origin = git(root, 'remote', 'get-url', 'origin').decode().strip()
    require(origin in ('https://github.com/'+HOST+'.git', 'https://github.com/'+HOST, 'git@github.com:'+HOST+'.git'), 'canonical host origin required')
    require(git(root, 'rev-parse', source+'^{commit}').decode().strip() == source, 'source commit mismatch')
    require(git(root, 'rev-parse', source+'^{tree}').decode().strip() == expected_tree, 'source tree mismatch')
    require(git(root, 'merge-base', '--is-ancestor', source, 'HEAD') == b'', 'reviewed source not in checkout history')
    rows = source_inventory(root, source)
    # A standalone seed may not silently introduce a broader roster or policy.
    definition = json.loads(rows[CATALOG])['packs']['merlin']
    require(definition['source'] == 'direct' and definition['builtin_fallback'] is False
            and definition['ui'] is False and definition['ui_allowed'] is False
            and definition['configuration'] is None, 'unexpected pack policy')
    registry = json.loads(rows[REGISTRY])
    hooks = [{k: h[k] for k in ('id', 'package', 'min_version', 'max_version')}
             for h in registry['hooks'] if h['module'] == 'merlin']
    require(hooks == [{'id': 'merlin.soundid.new_species', 'package': 'com.labs.merlinbirdid.app',
                       'min_version': 4030276, 'max_version': 4030276}], 'unexpected hook roster')
    manifest = {'schema': 'hooklab.module.manifest.v1', 'module_id': 'merlin',
                'version': definition['test_version'], 'sdk_min': registry['sdk_min'],
                'sdk_max': registry['sdk_max'], 'api': 102,
                'entrypoint': 'com.mikeyphw.hooklab.modules.merlin.Entrypoint', 'hooks': hooks}
    lock = {'schema': 'hooklab.modules.host-lock.v1', 'repository': HOST, 'commit': source, 'tree': expected_tree,
            'sdk_version': 1, 'api': 102, 'host_files': {p: digest(v) for p,v in sorted(rows.items()) if p in HOST_FILES or p.startswith(HOST_PREFIXES)},
            'seed_files': {p: digest(rows[p]) for p in PACK_FILES}}
    output = {p: rows[p] for p in PACK_FILES}
    # The original fixture remains byte-for-byte preserved in the host history;
    # in the seed, only the dependency root is redirected to the pinned checkout.
    test_path = 'scripts/qa/test_merlin_pack.py'
    test = output[test_path].decode()
    replacements = {'from module_sources import ROOT, manifest, project': 'from module_sources import ROOT, HOST_ROOT, manifest, project',
                    "ROOT.glob('sdk/src/main/java/**/*.java')": "HOST_ROOT.glob('sdk/src/main/java/**/*.java')",
                    "ROOT.glob('runtime/src/main/java/**/*.java')": "HOST_ROOT.glob('runtime/src/main/java/**/*.java')",
                    "ROOT/'runtime/src/main/resources'": "HOST_ROOT/'runtime/src/main/resources'"}
    for old,new in replacements.items():
        require(test.count(old) == 1, 'fixture dependency boundary drift')
        test = test.replace(old,new)
    output[test_path] = test.encode()
    output['modules/merlin/manifest.json'] = canonical(manifest)
    output['host-lock.json'] = canonical(lock)
    # Templates are owned by this exporter and independently tested. No dynamic
    # executable templates, credential lookup or remote mutation during export.
    templates = Path(__file__).with_name('module_repository_templates')
    for name in TEMPLATES:
        p = templates / ('gitignore.txt' if name == '.gitignore' else name)
        require(p.is_file() and not p.is_symlink() and p.resolve() == p.absolute(), 'nonregular template')
        require(name not in output, 'template collision')
        output[name] = p.read_bytes().replace(b'@@HOST_COMMIT@@', source.encode())
    return output


def publish_new(stage, out):
    """Atomic no-clobber directory publication on Linux/Android.

    Do not replace even an empty existing destination or fall back to a
    check-then-rename race. Filesystems/libc without RENAME_NOREPLACE refuse.
    """
    libc = ctypes.CDLL(None, use_errno=True)
    rename = getattr(libc, 'renameat2', None)
    if rename is None:
        raise OSError(errno.ENOSYS, 'atomic no-clobber rename unavailable')
    rename.argtypes = (ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint)
    rename.restype = ctypes.c_int
    if rename(-100, os.fsencode(stage), -100, os.fsencode(out), 1) != 0:
        code = ctypes.get_errno()
        raise OSError(code, os.strerror(code), str(out))


def seed_inventory(root):
    result = {}
    for p in root.rglob('*'):
        mode = p.lstat().st_mode
        require(stat.S_ISREG(mode) or stat.S_ISDIR(mode), 'nonregular seed output')
        if stat.S_ISREG(mode):
            result[p.relative_to(root).as_posix()] = digest(p.read_bytes())
    return result


def export(root, out, source=BASE, expected_tree=TREE):
    out = out.absolute()
    require(not out.exists() and not out.is_symlink(), 'fresh destination required')
    require(out.parent.is_dir() and out.parent.resolve() == out.parent, 'real existing destination parent required')
    require(not out.is_relative_to(root.resolve()), 'destination must be outside HookLab')
    data = prepare(root, source, expected_tree)
    stage = Path(tempfile.mkdtemp(prefix='.hooklab-modules-seed-', dir=out.parent))
    try:
        for name, raw in sorted(data.items()):
            path = stage / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
        expected = {p:digest(v) for p,v in data.items()}
        require(seed_inventory(stage) == expected, 'seed stage readback mismatch')
        publish_new(stage, out)
        require(seed_inventory(out) == expected, 'seed publication readback mismatch')
        return {'repository': DEST, 'source_commit': source, 'source_tree': expected_tree,
                'files': len(data), 'seed_sha256': digest(canonical({p:digest(v) for p,v in sorted(data.items())})),
                'status': 'SEED_EXPORTED_NOT_PUBLISHED'}
    finally:
        if stage.exists():
            shutil.rmtree(stage)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(export(ROOT,args.out),sort_keys=True))
        return 0
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        print('MODULE_SEED_REFUSED: '+str(exc), file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
