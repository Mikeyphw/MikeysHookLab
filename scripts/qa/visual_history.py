"""Read-only exact-tree replay of the complete hosted visual/timing partition.

Only the trusted prior Git checkout executes. Artifact bytes remain data and
retain their original source, run and attempt. Candidate evidence is not visual
approval, device qualification, or a new performance measurement.
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

import qualification as q

NATIVE = 'visual / Real Activity native visual candidate gate'
WORKSPACE = 'visual / Workspace calibration on isolated API36 emulator'
COMBINED = 'visual / Exact visual calibration partition aggregate'
SETTINGS = 'visual / Exact predecessor and candidate Settings timing comparison'
ANDROID = 'Android build, unit tests and lint'
TIMING = ('uxm_m01_baseline.py', 'uxm_m02_candidate.py', 'uxm_m03_candidate.py',
          'uxm_m04_candidate.py', 'uxm_m05_candidate.py')
REPORTS = {
    'uxm-receipt.json': ('uxm-evidence', 'report/receipt.json'),
    'uxm-calibration-receipt.json': ('uxm-calibration', 'report.json'),
    'uxm-full-calibration-receipt.json': ('uxm-calibration', 'full-report.json'),
    'uxm-route-calibration-receipt.json': ('uxm-calibration', 'route-report.json'),
    'uxm-workspace-calibration-receipt.json': ('uxm-calibration', 'workspace-report.json'),
}
LEGACY_PARTS = frozenset(('browser','native','report.json','f07-browser','full-browser',
                          'full-native','full-report.json','route-layouts','route-browser',
                          'route-native','route-report.json'))
WORKSPACE_PARTS = frozenset(('workspace-browser','workspace-native','workspace-performance'))
STAGES = ('M01','M02','M03','M04','M05','WORKSPACE_NATIVE','WORKSPACE_PERFORMANCE')


def producers(plan):
    q.require(plan.get('visual_partition')=='workspace-v1','unsupported historical visual partition')
    suffix=f"{plan['run_id']}-{plan['run_attempt']}"
    rows={f'hooklab-{stem}-{suffix}':job for stem,job in {
        'native-reference':NATIVE,'visual-candidate':NATIVE,'uxm-evidence':NATIVE,
        'mod03-visual':NATIVE,'uxm-calibration-legacy':NATIVE,
        'uxm-calibration-workspace':WORKSPACE,'uxm-candidate-campaign':WORKSPACE,
        'uxm-calibration':COMBINED,'m01-settings-comparison':SETTINGS,
        'matrix-apks':ANDROID,
    }.items()}
    rows[f"hooklab-native-baseline-{plan['run_attempt']}"]=NATIVE
    rows.update({f'hooklab-uxm-m{i:02}-candidate-performance-{suffix}':WORKSPACE for i in range(1,6)})
    return rows


def read(path):
    return q.strict_json(path.read_bytes())


def file_map(path):
    """The caller already extracted a bounded regular-file-only archive."""
    q.require(not path.is_symlink(),'unsafe visual evidence')
    if path.is_file():return {'':q.sha(path.read_bytes())}
    q.require(path.is_dir(),'missing visual evidence partition')
    result={}
    for p in sorted(path.rglob('*')):
        q.require(not p.is_symlink(),'unsafe visual partition member')
        result[p.relative_to(path).as_posix()]=q.sha(p.read_bytes()) if p.is_file() else None
    return result


def same_parts(legacy, workspace, combined):
    q.require({p.name for p in legacy.iterdir()}==LEGACY_PARTS
              and {p.name for p in workspace.iterdir()}==WORKSPACE_PARTS
              and {p.name for p in combined.iterdir()}==LEGACY_PARTS|WORKSPACE_PARTS|{'workspace-report.json'},
              'visual calibration partition roster drift')
    for original, names in ((legacy,LEGACY_PARTS),(workspace,WORKSPACE_PARTS)):
        for name in sorted(names):
            q.require(file_map(original/name)==file_map(combined/name),'visual calibration partition bytes drift')


def identity(plan):
    return {'schema':'hooklab.native.smoke.v1',**{k:plan[k] for k in ('source_sha','source_tree','run_id','run_attempt','repository')},
            'hosted_emulator_only':True,'physical_device_qualified':False,
            'release_qualified':False,'visual_approved':False}


def verify_bindings(plan, dest, evidence):
    import adaptive_matrix as adaptive
    suffix=f"{plan['run_id']}-{plan['run_attempt']}"
    def folder(stem):return dest/f'hooklab-{stem}-{suffix}'
    native=dest/f"hooklab-native-baseline-{plan['run_attempt']}"
    ident=identity(plan)
    build=adaptive.shared_apks(folder('matrix-apks'),ident)
    baseline=read(native/'receipt.json')
    q.require(all(baseline.get(k)==v for k,v in ident.items())
              and baseline.get('app_apk_sha256')==build['apks']['app']['sha256']
              and baseline.get('android_test_apk_sha256')==build['apks']['test']['sha256'],
              'visual baseline shared APK binding drift')
    same_parts(folder('uxm-calibration-legacy'),folder('uxm-calibration-workspace'),folder('uxm-calibration'))
    reference=folder('native-reference')
    q.require({p.name for p in reference.iterdir()}=={'first','second','reference-binding.json'}
              and file_map(reference/'first')==file_map(reference/'second'),'visual browser repeat bytes drift')
    for name,(stem,relative) in REPORTS.items():
        q.require(name in evidence and read(folder(stem)/relative)==evidence[name],
                  'visual independent aggregate receipt drift')
    campaign=folder('uxm-candidate-campaign')
    q.require({p.name for p in campaign.iterdir()}=={'hooklab-uxm-candidate-campaign.json'},'timing campaign roster drift')
    q.require(read(campaign/'hooklab-uxm-candidate-campaign.json')=={
        'schema':'hooklab.uxm.candidate-campaign.v2','identity':ident,'mode':'shared','status':'CAPTURED_NOT_APPROVAL',
        'stages':[{'stage':stage,'status':'CAPTURED_NOT_APPROVAL','exit_code':0,'continuation_state_verified':True} for stage in STAGES],
        'admission':False},'timing campaign receipt drift')
    timing=folder('m01-settings-comparison')
    q.require({p.name for p in timing.iterdir()}=={'m01-settings-comparison.json'},'Settings comparison roster drift')


@contextmanager
def prior_checkout(root, plan, target):
    source=plan['source_sha'];tree=plan['source_tree']
    q.require(q.HEX.fullmatch(source) and q.HEX.fullmatch(tree)
              and q.git(root,'rev-parse',source+'^{tree}')==tree
              and q.git(root,'rev-parse','HEAD^{tree}')==tree,'visual historical checkout tree drift')
    q.git(root,'-c','core.hooksPath=/dev/null','worktree','add','--detach',str(target),source)
    try:
        q.require(q.git(target,'rev-parse','HEAD')==source and q.git(target,'rev-parse','HEAD^{tree}')==tree
                  and q.git(target,'status','--porcelain','--untracked-files=no')=='','visual historical checkout drift')
        yield target
        q.require(q.git(target,'status','--porcelain','--untracked-files=no')=='','visual verifier modified source')
    finally:
        q.git(root,'-c','core.hooksPath=/dev/null','worktree','remove',str(target))


def commands(plan, dest, output):
    suffix=f"{plan['run_id']}-{plan['run_attempt']}"
    def folder(stem):return dest/f'hooklab-{stem}-{suffix}'
    native=dest/f"hooklab-native-baseline-{plan['run_attempt']}"
    uxm=folder('uxm-evidence');cal=folder('uxm-calibration')
    yield ('LEGACY_VISUAL','visual.py','verify','--reference',folder('native-reference')/'first','--native',native,'--out',folder('visual-candidate'))
    yield ('UXM_VISUAL','uxm_visual.py','verify','--first',uxm/'browser/first','--second',uxm/'browser/second','--native',native,'--module',folder('mod03-visual'),'--uxm',uxm/'native','--out',uxm/'report')
    yield ('CALIBRATION','uxm_calibration.py','verify','--browser',cal/'browser','--native',cal/'native','--baseline',native,'--report',cal/'report.json')
    yield ('F07','uxm_f07.py','verify','--out',cal/'f07-browser')
    yield ('FULL_CALIBRATION','uxm_full_calibration.py','verify','--browser',cal/'full-browser','--native',cal/'full-native','--baseline',native,'--out',cal/'full-report.json')
    yield ('ROUTE_CALIBRATION','uxm_route_calibration.py','verify','--layouts',cal/'route-layouts','--reference',cal/'f07-browser','--browser',cal/'route-browser','--native',cal/'route-native','--baseline',native,'--out',cal/'route-report.json')
    yield ('WORKSPACE','uxm_workspace_calibration.py','verify','--browser',cal/'workspace-browser','--native',cal/'workspace-native','--baseline',native,'--performance',cal/'workspace-performance','--out',cal/'workspace-report.json')
    for i,script in enumerate(TIMING,1):
        yield (f'M{i:02}_TIMING',script,'verify','--out',folder(f'uxm-m{i:02}-candidate-performance'),'--baseline',native)
    yield ('SETTINGS','uxm_m01_legacy.py','compare','--out','design/hooklab/03_UXM/calibration/m01-legacy-settings','--candidate',folder('uxm-m01-candidate-performance'),'--baseline',native,'--receipt',output)


def verify(root, plan, dest, evidence):
    verify_bindings(plan,dest,evidence)
    # Pin the same image math as the original runner. A missing dependency
    # causes fresh execution, not a weakened verifier or unverified skip.
    from importlib.metadata import version
    q.require(version('Pillow')=='11.3.0' and version('numpy')=='2.3.5','visual verifier dependency drift')
    with tempfile.TemporaryDirectory(prefix='hooklab-visual-replay-') as work:
        work=Path(work);output=work/'settings.json';scratch=work/'runner';scratch.mkdir()
        env={k:os.environ[k] for k in ('PATH','HOME','LANG','LC_ALL','SYSTEMROOT','TMPDIR') if k in os.environ}
        # No workflow token, artifact credentials or acquisition provenance
        # are available to the subprocess; original identity is explicit.
        env.update(SOURCE_SHA=plan['source_sha'],GITHUB_REPOSITORY=plan['repository'],
                   GITHUB_RUN_ID=plan['run_id'],GITHUB_RUN_ATTEMPT=plan['run_attempt'],
                   RUNNER_TEMP=str(scratch),GIT_NO_REPLACE_OBJECTS='1',GIT_CONFIG_NOSYSTEM='1',
                   GIT_TERMINAL_PROMPT='0',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
        deadline=time.monotonic()+360
        with prior_checkout(root,plan,work/'source') as checkout:
            for stage,script,*args in commands(plan,dest,output):
                timeout=min(120,deadline-time.monotonic())
                q.require(timeout>0,'VISUAL_REPLAY_TIMEOUT')
                try:
                    result=subprocess.run([sys.executable,'-B',str(checkout/'scripts/qa'/script),*map(str,args)],
                                          cwd=checkout,env=env,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
                                          stderr=subprocess.DEVNULL,timeout=timeout,check=False)
                except subprocess.TimeoutExpired:raise ValueError('VISUAL_REPLAY_TIMEOUT') from None
                q.require(result.returncode==0,'VISUAL_REPLAY_'+stage)
            original=dest/f"hooklab-m01-settings-comparison-{plan['run_id']}-{plan['run_attempt']}"/'m01-settings-comparison.json'
            q.require(read(output)==read(original),'Settings comparison recomputation drift')
            # Some original verifiers regenerate reports in the extracted
            # scratch directory. Compare the regenerated results, not merely
            # the archived reports inspected before replay.
            for name,(stem,relative) in REPORTS.items():
                folder=dest/f"hooklab-{stem}-{plan['run_id']}-{plan['run_attempt']}"
                q.require(read(folder/relative)==evidence[name],
                          'visual recomputed aggregate receipt drift')
    print('HISTORICAL_VISUAL_AND_TIMING_REPLAY_PASS',flush=True)
