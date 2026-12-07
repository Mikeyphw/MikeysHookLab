"""Hosted-only pinned predecessor build; cache downloads, never qualification."""
import argparse
import importlib
import os
import re
import subprocess
import sys
from pathlib import Path

import dependency_prep as deps

ROOT = Path(__file__).resolve().parents[2]


def context(name):
    deps.require(name in {'m02-predecessor', 'm03-predecessor', 'm04-predecessor', 'm05-predecessor'}, 'unknown predecessor')
    deps.require(os.getenv('GITHUB_ACTIONS') == 'true' and os.getenv('RUNNER_OS') == 'Linux', 'HOSTED_ONLY')
    identity = deps.tracked_identity(ROOT, os.getenv('GITHUB_RUN_ID'), os.getenv('GITHUB_RUN_ATTEMPT'))
    temp = Path(os.environ['RUNNER_TEMP'])
    checkout = temp / name
    private = temp / 'hooklab-predecessor-gradle'
    deps.require(temp.is_dir() and not temp.is_symlink() and checkout.is_dir() and not checkout.is_symlink() and not private.is_symlink(), 'unsafe predecessor paths')
    legacy = importlib.import_module('uxm_m' + name[1:3] + '_legacy')
    expected = legacy.derive(ROOT)
    def git(*args):
        return subprocess.check_output(['git', '-C', str(checkout), *args], text=True, timeout=30).strip()
    deps.require(git('rev-parse', 'HEAD') == expected['probe_sha'] and git('rev-parse', 'HEAD^{tree}') == expected['probe_tree'] and not git('status', '--porcelain'), 'predecessor source drift')
    resolution = deps.resolution_digest(checkout)
    arch = os.environ['RUNNER_ARCH']
    deps.require(arch == 'X64' and re.fullmatch('[a-f0-9]{64}', resolution), 'unsupported resolver identity')
    prefix = f'hooklab-uxm-predecessor-v1-Linux-{arch}-jdk21-{resolution}-'
    key = prefix + identity['run_id'] + '-' + identity['run_attempt']
    return checkout, private, prefix, key


def build(checkout, private, output=None):
    # Only modules and wrapper bytes enter the private cache. Do not restore
    # project outputs, Gradle init scripts, lock receipts or credentials.
    deps.seed_standard_gradle(Path.home() / '.gradle', private)
    if output is not None:
        with output.open('a') as out:
            out.write('seed_validated=true\n')
    env = dict(os.environ, GRADLE_USER_HOME=str(private), HOOKLAB_CI_RETRY_PROFILE='native')
    env.pop('HOOKLAB_VERIFIED_MAVEN', None)
    env.pop('HOOKLAB_DEPENDENCY_STATE', None)
    argv = ['bash', 'scripts/ci_gradle_retry.sh', 'bash', 'gradlew', '--no-daemon', '--console=plain', '--max-workers=2', ':app:assembleDebug', ':app:assembleDebugAndroidTest']
    return subprocess.run(argv, cwd=checkout, env=env, check=False).returncode


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('key', 'build', 'cache-check'))
    parser.add_argument('checkout')
    args = parser.parse_args()
    try:
        if args.mode == 'cache-check':
            deps.require(os.getenv('GITHUB_ACTIONS') == 'true' and os.getenv('RUNNER_OS') == 'Linux', 'HOSTED_ONLY')
            private = Path(args.checkout)
            deps.require(private == Path(os.environ['RUNNER_TEMP']) / 'hooklab-predecessor-gradle' and not private.is_symlink(), 'unsafe cache path')
            # Never save an unvalidated cache after a failed or successful build.
            for rel in ('caches/modules-2', 'wrapper/dists'):
                path = private / rel
                if path.exists() or path.is_symlink():
                    deps.require(not path.parent.is_symlink(), 'unsafe cache parent')
                    deps.entries({rel: path})
            return 0
        checkout, private, prefix, key = context(args.checkout)
        if args.mode == 'key':
            with Path(os.environ['GITHUB_OUTPUT']).open('a') as out:
                out.write(f'cache_prefix={prefix}\ncache_key={key}\n')
            return 0
        return build(checkout, private, Path(os.environ['GITHUB_OUTPUT']))
    except (ValueError, OSError, KeyError, subprocess.SubprocessError) as error:
        print('PREDECESSOR_BUILD_REFUSED:', error, file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
