"""Source-bound UX-M04 offline predecessor timings; never production or visual admission."""
from __future__ import annotations

import argparse
import base64
import hashlib
import os
import re
import subprocess
import tempfile
from pathlib import Path

import native_smoke as n
import uxm_calibration as c
import uxm_catalog_update_fixture as fixture
import uxm_full_calibration as full
from qualification import git, require, strict_json
from uxm_m01_legacy import performance_proposal
from uxm_m02_legacy import safe_failure_frames

BASE = '1ad243e6fa2da988c00c1e86beb9e9f4b8dc0c69'
TREE = 'b363641c5910e6a07871f94f82a06e93c118c5f3'
FROZEN_ACQUISITION = '84ef9257d9af36374eda57a837eba4dfd2b46e6a'
FROZEN_TREE = 'dd987d71ea65e159a8d98f4b2f47e45f9e2b35fd'
FROZEN_PROBE_SHA256 = '9d80e94ce283df4e3b17722c837bf1fd1ded041a730ac5e971a2861a23653c57'
SOURCE = 'scripts/qa/fixtures/UxmM04RepositoryBaselineTest.java'
TEST = 'app/src/androidTest/java/com/mikeyphw/hooklab/qa/UxmM04RepositoryBaselineTest.java'
VIEWPORT_TEST = 'app/src/androidTest/java/com/mikeyphw/hooklab/qa/UxmPlatformCalibrationTest.java'
VIEWPORT_PIN = '1b7f0d33e4247d1c69ccabb873af84b7e02db2cb302897e3df675ea9041fe395'
VIEWPORT_FRAME = b'phase="FULL_VIEWPORT_FRAME";frame(s);'
VIEWPORT_REPAIR = b'phase="FULL_VIEWPORT_FRAME";UxmM04RepositoryBaselineTest.viewportFrame(s);'
METHOD = 'com.mikeyphw.hooklab.qa.UxmM04RepositoryBaselineTest#predecessorRepositoryPerformance'
SCHEMA = 'hooklab.uxm.m04-legacy-repository.v1'
OUTPUT = 'm04-legacy-repository-performance.json'
OPS = (
    'repository-open', 'search-filter', 'search-clear', 'session-set', 'session-remove',
    'source-review', 'offline-refresh', 'testing-channel', 'stable-cache', 'pin-review',
    'pin-confirm', 'unpin-confirm', 'about-open', 'rollback-review', 'rollback-confirm',
    'rollback-restore', 'publisher-revoke-review', 'selection-review', 'publication-review',
    'safe-mode-review', 'missing-cache', 'invalid-cache',
)
# No latency claims for network-bound, framework-mutating or new successor-only journeys.
UNMEASURED = (
    'public-private-online-access', 'verified-online-batch-install', 'actual-publication-restart',
    'actual-safe-mode-and-revocation', 'new-session-dialog', 'new-updates-only-filter',
)
FIXTURE_FILES = tuple(fixture.FILES)
FILES = ('performance.json', 'binding.json', 'fixture')


def derive(root, *, frozen=False):
    require(git(root, 'rev-parse', BASE+'^{tree}') == TREE, 'M04 predecessor tree drift')
    git(root, 'merge-base', '--is-ancestor', BASE, 'HEAD')
    require(TEST not in git(root, 'ls-tree', '-r', '--name-only', BASE).splitlines(), 'M04 test path collision')
    if frozen:
        require(git(root, 'rev-parse', FROZEN_ACQUISITION+'^{tree}') == FROZEN_TREE,
                'M04 frozen acquisition tree drift')
        git(root, 'merge-base', '--is-ancestor', FROZEN_ACQUISITION, 'HEAD')
        content = git(root, 'show', FROZEN_ACQUISITION+':'+SOURCE, raw=True)
        require(hashlib.sha256(content).hexdigest() == FROZEN_PROBE_SHA256,
                'M04 frozen probe drift')
    else:
        content = c.read(root/SOURCE)
    require(content.endswith(b'\n'), 'M04 fixture terminator')
    viewport = git(root, 'show', BASE+':'+VIEWPORT_TEST, raw=True)
    require(hashlib.sha256(viewport).hexdigest() == VIEWPORT_PIN and viewport.count(VIEWPORT_FRAME) == 1,
            'M04 original viewport fixture drift')
    replacements = {TEST: content, VIEWPORT_TEST: viewport.replace(VIEWPORT_FRAME, VIEWPORT_REPAIR, 1)}
    with tempfile.TemporaryDirectory() as tmp:
        env = {**os.environ, 'GIT_INDEX_FILE': str(Path(tmp)/'index'), 'GIT_NO_REPLACE_OBJECTS': '1',
               'GIT_CONFIG_NOSYSTEM': '1', 'GIT_AUTHOR_NAME': 'HookLab QA',
               'GIT_AUTHOR_EMAIL': 'qa@hooklab.invalid', 'GIT_COMMITTER_NAME': 'HookLab QA',
               'GIT_COMMITTER_EMAIL': 'qa@hooklab.invalid', 'GIT_AUTHOR_DATE': '2026-12-03T00:00:00Z',
               'GIT_COMMITTER_DATE': '2026-12-03T00:00:00Z'}

        def run(*args, data=None):
            p = subprocess.run(['git', '-C', str(root), *args], input=data, capture_output=True, timeout=60, env=env, check=False)
            require(p.returncode == 0, 'M04 predecessor derivation failed: '+args[0])
            return p.stdout.decode().strip()

        run('read-tree', BASE)
        for path, value in replacements.items():
            blob = run('hash-object', '-w', '--stdin', data=value)
            run('update-index', '--add', '--cacheinfo', '100644', blob, path)
        tree = run('write-tree')
        commit = run('-c', 'commit.gpgsign=false', 'commit-tree', tree, '-p', BASE,
                     data=b'M04 test-only predecessor repository and archive timing probe\n')
    require(set(git(root, 'diff', '--name-only', BASE, commit).splitlines()) == set(replacements) and
            git(root, 'rev-parse', commit+'^') == BASE and
            all(git(root, 'show', commit+':'+path, raw=True) == value for path, value in replacements.items()),
            'M04 production predecessor drift')
    return {'base_sha': BASE, 'base_tree': TREE, 'probe_sha': commit, 'probe_tree': tree,
            'probe_file_sha256': hashlib.sha256(content).hexdigest(),
            'viewport_file_sha256': hashlib.sha256(replacements[VIEWPORT_TEST]).hexdigest()}


def hosted_source(root):
    require(git(root, 'status', '--porcelain') == '', 'M04 acquisition source not clean')
    for path in (SOURCE, 'scripts/qa/uxm_m04_legacy.py', 'scripts/qa/uxm_catalog_update_fixture.py'):
        require((root/path).read_bytes() == git(root, 'show', 'HEAD:'+path, raw=True), 'M04 acquisition fixture drift')


def prepare(root, checkout):
    require(os.getenv('GITHUB_ACTIONS') == 'true' and os.getenv('RUNNER_OS') == 'Linux', 'HOSTED_ONLY')
    n.expected_identity()
    require(not checkout.exists(), 'Existing predecessor checkout refused')
    hosted_source(root)
    source = derive(root)
    git(root, 'worktree', 'add', '--detach', str(checkout), source['probe_sha'])
    require(git(checkout, 'status', '--porcelain') == '' and git(checkout, 'rev-parse', 'HEAD^{tree}') == source['probe_tree'],
            'M04 predecessor checkout drift')


def fixture_hashes(out):
    folder = out/'fixture'
    c.roster(folder, FIXTURE_FILES)
    return {name: c.sha(folder/name) for name in FIXTURE_FILES}


def verify_fixture(root, out):
    """Independently verify real signed fixture archives and index, not a release receipt."""
    folder = out/'fixture'
    hashes = fixture_hashes(out)
    envelope = c.obj(folder/'index.json')
    require(set(envelope) == {'schema', 'payload', 'signature', 'signer_sha256'} and
            envelope['schema'] == 'hooklab.distribution.envelope.v1' and envelope['signer_sha256'] == hashes['publisher.der'],
            'M04 fixture envelope drift')
    payload = base64.b64decode(envelope['payload'], validate=True)
    signature = base64.b64decode(envelope['signature'], validate=True)
    value = strict_json(payload)
    require(set(value) == {'schema', 'repository', 'revision', 'issued_at', 'expires_at', 'modules', 'revoked'} and
            value['schema'] == 'hooklab.distribution.index.v1' and value['repository'] == 'Mikeyphw/MikeysHookLab' and
            value['revision'] == 1 and value['issued_at'] == fixture.NOW-60 and value['expires_at'] == fixture.NOW+3600 and
            value['revoked'] == [] and len(value['modules']) == 1, 'M04 fixture index identity drift')
    row = value['modules'][0]
    sentinel = hashlib.sha256(b'ISOLATED_CATALOG_FIXTURE_NOT_QUALIFIED_NOT_PUBLISHABLE').hexdigest()
    require(row['sha256'] == hashes['candidate.hookpack'] and row['size'] == (folder/'candidate.hookpack').stat().st_size and
            row['qualification_sha256'] == row['input_sha256'] == sentinel, 'M04 fixture candidate or nonqualification sentinel drift')
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp)
        signing = p/'signing'
        signing.write_bytes(b'HOOKLAB-DISTRIBUTION-INDEX-V1\n'+payload)
        sig = p/'sig'
        sig.write_bytes(signature)
        pub = p/'public.pem'
        cli = p/'hooklabctl'

        def run(*args, cwd=root):
            r = subprocess.run(list(map(str, args)), cwd=cwd, capture_output=True, timeout=120, check=False)
            require(r.returncode == 0, 'M04 fixture verification refused: '+str(args[0]))

        run('openssl', 'pkey', '-pubin', '-inform', 'DER', '-in', folder/'publisher.der', '-out', pub)
        run('openssl', 'dgst', '-sha256', '-verify', pub, '-signature', sig, signing)
        run('go', 'build', '-o', cli, './cmd/hooklabctl', cwd=root/'tools/hooklabctl')
        for name in ('installed.hookpack', 'candidate.hookpack'):
            run(cli, 'module', 'verify', folder/name, folder/'publisher.der')
    return hashes


def binding(out, identity, source, env, app, test, before, after):
    n.validate_environment(env)
    require(before == after and set(before) == {'size', 'rotation_state', 'viewport'} and
            full.valid_rotation_state(before['rotation_state']), 'M04 display restoration drift')
    v = before['viewport']
    require(set(v) == {'source', 'hardware_accelerated', 'density', 'screen_px', 'insets_px', 'rotation'} and
            v['source'] == source['probe_sha'] and v['hardware_accelerated'] is True and v['density'] == 2 and
            v['rotation'] == 0 and v['screen_px'] == [env['width_px'], env['height_px']] and
            full.natural_size(v['screen_px'], v['rotation']) == (before['size'][1] or before['size'][0]), 'M04 viewport drift')
    require(all(re.fullmatch('[0-9a-f]{64}', h) for h in (app, test)), 'M04 APK digest drift')
    row = c.obj(out/'performance.json')
    flags = ('real_activity', 'appearance_unchanged', 'distribution_choices_unchanged', 'credential_cleared_on_stop', 'framework_disconnected')
    require(set(row) == {'source', 'unit', 'scope', 'before_state_sha256', 'after_state_sha256', 'fixture_sha256', 'samples', *flags} and
            row['source'] == source['probe_sha'] and row['unit'] == 'nanoseconds' and row['scope'] == 'legacy-m04-offline-disposable' and
            all(row[k] is True for k in flags) and re.fullmatch('[0-9a-f]{64}', row['before_state_sha256']) and
            row['before_state_sha256'] == row['after_state_sha256'] and set(row['samples']) == set(OPS), 'M04 measurement/state drift')
    hashes = fixture_hashes(out)
    require(row['fixture_sha256'] == hashes, 'M04 staged fixture bytes drift')
    caps = {op: performance_proposal(row['samples'][op]) for op in OPS}
    return {'schema': SCHEMA, 'acquisition_identity': identity, 'predecessor': source, 'environment': env,
            'app_apk_sha256': app, 'test_apk_sha256': test, 'display_before': before, 'display_after': after,
            'performance_sha256': c.sha(out/'performance.json'), 'fixture_sha256': hashes, 'samples': row['samples'],
            'prospective_caps_ns': caps, 'unmeasured': list(UNMEASURED), 'admission': False, 'physical_framework_qualified': False}


def capture(root, checkout, out):
    n.guard()
    identity = n.expected_identity()
    hosted_source(root)
    source = derive(root)
    out.mkdir(parents=True, exist_ok=False)
    try:
        capture_impl(root, checkout, out, identity, source)
    except (ValueError, OSError, subprocess.SubprocessError) as failure:
        if (out/'failure.json').is_file():
            # The shared calibration helper writes structured, source-bound evidence.
            # Retain it rather than replacing the only copy with a generic error.
            (out/'failure.json').replace(out/'viewport-failure.json')
        c.write(out/'failure.json', {'schema': 'hooklab.uxm.m04-legacy-failure.v1', 'identity': identity,
                                     'predecessor': source, 'status': 'FAILED_NOT_ADMISSION', 'error_type': type(failure).__name__})
        raise


def capture_impl(root, checkout, out, identity, source):
    require(git(checkout, 'rev-parse', 'HEAD') == source['probe_sha'] and git(checkout, 'status', '--porcelain') == '',
            'M04 predecessor build source drift')
    require(not any(os.environ.get(k) for k in ('HOOKLAB_SIGNING_KEYSTORE_PATH', 'HOOKLAB_SIGNING_STORE_PASSWORD',
                                               'HOOKLAB_SIGNING_KEY_ALIAS', 'HOOKLAB_SIGNING_KEY_PASSWORD')), 'Release credentials refused')
    renderer = n.configure_renderer()
    for pkg in n.OWNED_PACKAGES:
        p = subprocess.run(['adb', '-s', n.SERIAL, 'shell', 'pm', 'path', pkg], capture_output=True, text=True, timeout=20, check=False)
        require(p.returncode in (0, 1) and not p.stdout.strip() and not p.stderr.strip(), 'Preexisting emulator package refused')
    hashes = []
    for pkg, pattern in ((n.PKG, 'app/build/outputs/apk/debug/*.apk'), (n.PKG+'.test', 'app/build/outputs/apk/androidTest/debug/*.apk')):
        paths = list(checkout.glob(pattern))
        require(len(paths) == 1, 'M04 predecessor APK roster drift')
        apk = paths[0]
        h = n.digest(apk)
        n.install_apk(apk)
        n.installed_digest(pkg, h)
        hashes.append(h)
    app, test = hashes
    n.adb('shell', 'wm', 'size', '780x1688')
    n.adb('shell', 'wm', 'density', '320')
    n.adb('shell', 'settings', 'put', 'system', 'font_scale', '1.0')
    n.adb('shell', 'cmd', 'uimode', 'night', 'yes')
    for name in ('window_animation_scale', 'transition_animation_scale', 'animator_duration_scale'):
        n.adb('shell', 'settings', 'put', 'global', name, '0')
    env = n.environment()
    require(all(env[k] == v for k, v in renderer.items()), 'M04 predecessor renderer drift')
    probe = {**identity, 'source_sha': source['probe_sha'], 'source_tree': source['probe_tree']}
    before = full.display_snapshot(out, probe, app, test)
    fixture.stage(out/'fixture')
    verify_fixture(root, out)
    n.adb('shell', 'run-as', n.PKG, 'rm', '-f', full.BASE+OUTPUT)
    n.clear_failure_checkpoint()
    p = subprocess.run(['adb', '-s', n.SERIAL, 'shell', 'am', 'instrument', '-w', '-r', '-e', 'class', METHOD,
                        n.PKG+'.test/androidx.test.runner.AndroidJUnitRunner'], capture_output=True, text=True, timeout=900, check=False)
    try:
        require(p.returncode == 0, 'M04 instrumentation transport failed')
        n.parse_instrumentation(p.stdout, METHOD)
    except ValueError:
        phases = set(re.findall(r'CALIBRATION_PHASE_([A-Z0-9_]{1,64})', p.stdout))
        allowed = {'SETUP'} | {'MEASURE_'+op.upper().replace('-', '_') for op in OPS}
        c.write(out/'instrumentation-failure.json', {'identity': identity, 'predecessor': source, 'method': METHOD,
                 'returncode': p.returncode, 'phases': sorted(phases & allowed),
                 'source_frames': safe_failure_frames(p.stdout, 'UxmM04RepositoryBaselineTest'),
                 'status': 'FAILED_NOT_ADMISSION'})
        raise
    (out/'performance.json').write_bytes(full.pull(OUTPUT))
    after = full.display_snapshot(out, probe, app, test)
    n.installed_digest(n.PKG, app)
    n.installed_digest(n.PKG+'.test', test)
    c.write(out/'binding.json', binding(out, identity, source, env, app, test, before, after))


def verify(root, out, identity, *, frozen=False):
    if frozen:
        require(identity.get('source_sha') == FROZEN_ACQUISITION and identity.get('source_tree') == FROZEN_TREE,
                'M04 frozen identity drift')
    c.roster(out, FILES)
    verify_fixture(root, out)
    b = c.obj(out/'binding.json')
    require(b == binding(out, identity, derive(root, frozen=frozen), b['environment'], b['app_apk_sha256'], b['test_apk_sha256'],
                         b['display_before'], b['display_after']), 'M04 binding drift')
    return b


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('prepare', 'capture', 'verify'))
    parser.add_argument('--checkout', type=Path)
    parser.add_argument('--out', type=Path)
    a = parser.parse_args()
    if a.mode == 'prepare':
        require(a.checkout is not None, 'Checkout required')
        prepare(c.ROOT, a.checkout)
    elif a.mode == 'capture':
        require(a.checkout is not None and a.out is not None, 'Checkout and output required')
        capture(c.ROOT, a.checkout, a.out)
    else:
        require(a.out is not None, 'Evidence directory required')
        hosted_source(c.ROOT)
        verify(c.ROOT, a.out, n.expected_identity())
        print('M04_PREDECESSOR_MEASUREMENTS_REHASHED_NOT_ADMISSION', flush=True)


if __name__ == '__main__':
    main()
