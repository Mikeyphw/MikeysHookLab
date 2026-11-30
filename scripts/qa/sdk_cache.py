"""Optional runner-scoped immutable SDK package cache; never qualification evidence.

Resolve current SDK Manager revisions, verify every cached file and package identity
before activation. Never cache AVDs, licenses, Gradle outputs or test results.
A cache miss, unavailable catalogue or corrupt snapshot uses SDK Manager normally.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import tempfile
import xml.etree.ElementTree as ET

PACKAGES = {
    'build': ('platforms;android-37.0', 'build-tools;36.0.0'),
    'api29': ('system-images;android-29;google_apis;x86_64',),
    'api36': ('system-images;android-36;google_apis;x86_64',),
}
REQUIRED = {
    'platforms;android-37.0': ('android.jar',),
    'build-tools;36.0.0': ('aapt', 'apksigner', 'd8'),
    **{p[0]: ('system.img', 'source.properties') for g,p in PACKAGES.items() if g.startswith('api')},
}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024*1024), b''):
            h.update(block)
    return h.hexdigest()


def revision(value):
    value = value.strip()
    require(re.fullmatch(r'[0-9]+(?:\.[0-9]+){0,2}', value), 'unsupported SDK revision')
    bits = [int(v) for v in value.split('.')]
    return '.'.join(map(str, (bits + [0, 0])[:3]))


def resolve_catalogue(text, packages):
    """Installed, available and update tables have different column semantics."""
    sections = {'installed packages:': {}, 'available packages:': {}, 'available updates:': {}}
    current = None
    for line in text.splitlines():
        heading = line.strip().lower()
        if heading in sections:
            current = heading
            continue
        if current is None or '|' not in line:
            continue
        cols = [c.strip() for c in line.split('|')]
        if cols[0] not in packages:
            continue
        require(len(cols) >= (3 if current == 'available updates:' else 2), 'truncated SDK catalogue')
        version = revision(cols[2] if current == 'available updates:' else cols[1])
        require(cols[0] not in sections[current], 'duplicate SDK catalogue entry')
        sections[current][cols[0]] = version
    versions = {**sections['installed packages:'], **sections['available packages:'], **sections['available updates:']}
    require(set(versions) == set(packages), 'incomplete SDK catalogue')
    return versions


def manager(root, *args, capture=False):
    return subprocess.run(['sdkmanager', '--sdk_root='+str(root), *args], check=True,
                          text=True, stdout=subprocess.PIPE if capture else None, timeout=1200 if not capture else 120).stdout


def package_path(root, package):
    return root.joinpath(*package.split(';'))


def package_identity(path, package, expected):
    require(path.is_dir() and not path.is_symlink(), 'SDK package missing or unsafe')
    xml = path/'package.xml'
    require(xml.is_file() and not xml.is_symlink() and xml.stat().st_size <= 1024*1024, 'missing SDK metadata')
    element = ET.parse(xml).getroot()
    for node in element.iter():
        node.tag = node.tag.split('}')[-1]
    local = element.findall('.//localPackage')
    require(len(local) == 1 and local[0].get('path') == package, 'SDK package path mismatch')
    rev = local[0].find('revision')
    require(rev is not None and rev.find('preview') is None, 'unsupported SDK package revision')
    actual = revision('.'.join(rev.findtext(k,'0') for k in ('major','minor','micro')))
    require(actual == expected, 'SDK package revision mismatch')
    for name in REQUIRED[package]:
        file = path/name
        require(file.is_file() and not file.is_symlink() and file.stat().st_size > 0, 'SDK package payload incomplete')


def inventory(root):
    """Exact paths, regular single-linked bytes and Unix permissions."""
    result = {}
    require(root.is_dir() and not root.is_symlink(), 'unsafe cache root')
    for parent, directories, files in os.walk(root, followlinks=False):
        for name in sorted(directories+files):
            path = Path(parent)/name
            meta = path.lstat()
            rel = path.relative_to(root).as_posix()
            mode = stat.S_IMODE(meta.st_mode)
            require(not mode & 0o7000, 'unsafe SDK permissions')
            if stat.S_ISDIR(meta.st_mode):
                result[rel] = ['dir', mode]
            else:
                require(stat.S_ISREG(meta.st_mode) and meta.st_nlink == 1, 'unsafe SDK cache member')
                result[rel] = ['file', mode, meta.st_size, digest(path)]
    require(result, 'empty SDK inventory')
    return result


def strict_json(path):
    def unique(pairs):
        result = {}
        for key,value in pairs:
            require(key not in result, 'duplicate SDK manifest key')
            result[key] = value
        return result
    require(path.is_file() and not path.is_symlink() and path.stat().st_size <= 16*1024*1024, 'unsafe SDK manifest')
    return json.loads(path.read_text(), object_pairs_hook=unique)


def verify(snapshot, versions):
    require(snapshot.is_dir() and not snapshot.is_symlink(), 'SDK snapshot missing')
    require({p.name for p in snapshot.iterdir()} == {'packages','manifest.json'}, 'SDK snapshot roster mismatch')
    manifest = strict_json(snapshot/'manifest.json')
    require(set(manifest) == {'schema','versions','inventory'} and manifest['schema'] == 1 and manifest['versions'] == versions, 'SDK snapshot identity mismatch')
    actual = inventory(snapshot/'packages')
    require(actual == manifest['inventory'], 'SDK cache integrity mismatch')
    allowed = set()
    for package, version in versions.items():
        path = package_path(snapshot/'packages',package)
        package_identity(path, package, version)
        allowed.update(p.relative_to(snapshot/'packages').as_posix() for p in (path,*path.parents) if p != snapshot/'packages' and snapshot/'packages' in p.parents)
    require(all(any(k == a or k.startswith(a+'/') for a in [p.replace(';','/') for p in versions]) or k in allowed for k in actual), 'unexpected SDK cache path')


def safe_parents(root, path):
    require(root.is_dir() and not root.is_symlink(), 'unsafe SDK root')
    for parent in path.parents:
        if parent == root:
            break
        require(not parent.is_symlink() and (not parent.exists() or parent.is_dir()), 'unsafe SDK parent')


def activate(root, snapshot, versions):
    verify(snapshot, versions)
    # Stage on the same filesystem. Refuse unsafe existing paths and keep an
    # exact rollback copy until all installed packages have been verified.
    for package in versions:
        path = package_path(root, package)
        safe_parents(root, path)
        require(not path.is_symlink() and (not path.exists() or path.is_dir()), 'unsafe installed SDK package')
    transaction = Path(tempfile.mkdtemp(prefix='.hooklab-sdk-', dir=root))
    moved = []
    try:
        shutil.copytree(snapshot/'packages', transaction/'new')
        require(inventory(transaction/'new') == strict_json(snapshot/'manifest.json')['inventory'], 'SDK stage drift')
        for package in versions:
            path = package_path(root, package)
            backup = package_path(transaction/'old',package)
            backup.parent.mkdir(parents=True,exist_ok=True)
            path.parent.mkdir(parents=True,exist_ok=True)
            old = path.exists()
            if old:
                path.rename(backup)
            moved.append((path,backup,old,False))
            package_path(transaction/'new',package).rename(path)
            moved[-1] = (path,backup,old,True)
        for package, version in versions.items():
            package_identity(package_path(root,package),package,version)
    except Exception:
        try:
            for path,backup,old,installed in reversed(moved):
                if installed:
                    shutil.rmtree(path)
                if old:
                    backup.rename(path)
        except Exception as rollback:
            raise RuntimeError('SDK_CACHE_ROLLBACK_FAILED: '+str(transaction)) from rollback
        shutil.rmtree(transaction)
        raise
    shutil.rmtree(transaction)


def save(root,snapshot,versions):
    if snapshot.exists():
        require(snapshot.is_dir() and not snapshot.is_symlink(),'unsafe snapshot path')
        shutil.rmtree(snapshot)
    snapshot.mkdir(parents=True)
    for package,version in versions.items():
        path = package_path(root,package)
        package_identity(path,package,version)
        # Refuse source links before copying, rather than copying through them.
        inventory(path)
        shutil.copytree(path,package_path(snapshot/'packages',package))
    data = {'schema':1,'versions':versions,'inventory':inventory(snapshot/'packages')}
    (snapshot/'manifest.json').write_text(json.dumps(data,sort_keys=True,separators=(',',':'))+'\n')
    verify(snapshot,versions)


def output(key,value):
    with open(os.environ['GITHUB_OUTPUT'],'a') as stream:
        stream.write(f'{key}={value}\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation',choices=('key','prepare'))
    parser.add_argument('--group',required=True,choices=PACKAGES)
    args = parser.parse_args()
    root = Path(os.environ['ANDROID_HOME']).resolve(strict=True)
    scratch = Path(os.environ['RUNNER_TEMP'])/('hooklab-sdk-'+args.group)
    state = scratch.with_suffix('.json')
    packages = PACKAGES[args.group]
    if args.operation == 'key':
        try:
            versions = resolve_catalogue(manager(root,'--list',capture=True),packages)
            tools = manager(root,'--version',capture=True).strip()
            require(re.fullmatch(r'[0-9]+(?:\.[0-9]+){0,3}',tools),'unknown SDK manager version')
            # A runner already carrying these exact official packages needs no
            # cache download or large inventory copy. SDK Manager still runs.
            try:
                for package,version in versions.items():
                    package_identity(package_path(root,package),package,version)
            except (ValueError,OSError,ET.ParseError):
                pass
            else:
                print('SDK packages already present; avoid cache transfer')
                state.unlink(missing_ok=True)
                output('key','')
                return
            keydata = dict(versions=versions,tools=tools,verifier=digest(Path(__file__)))
            key = hashlib.sha256(json.dumps(keydata,sort_keys=True).encode()).hexdigest()
            state.write_text(json.dumps(versions,sort_keys=True))
            output('key',f'hooklab-sdk-v1-{os.environ["RUNNER_OS"]}-{os.environ["RUNNER_ARCH"]}-{args.group}-{key}')
        except (ValueError,OSError,subprocess.SubprocessError) as error:
            print('SDK catalogue unavailable; uncached installation:',type(error).__name__)
            state.unlink(missing_ok=True)
            output('key','')
        return
    output('save','false')
    versions = strict_json(state) if state.is_file() else None
    if versions is not None:
        require(set(versions)==set(packages) and all(revision(v)==v for v in versions.values()),'SDK catalogue state mismatch')
    if versions is not None and scratch.exists():
        try:
            activate(root,scratch,versions)
            print('SDK cache verified and activated')
            return
        except (ValueError,OSError,ET.ParseError) as error:
            print('SDK cache rejected; fresh SDK Manager install:',type(error).__name__)
    manager(root,*packages)
    if versions is not None:
        try:
            save(root,scratch,versions)
            output('save','true')
        except (ValueError,OSError,ET.ParseError) as error:
            print('SDK install succeeded; snapshot unavailable:',type(error).__name__)


if __name__ == '__main__':
    main()
