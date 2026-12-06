"""Run all independent hosted candidate acquisitions; refuse unsafe continuation.

A stage's failure remains a failed campaign even when later evidence is collected.
No repeated timing attempts, threshold changes, or success substitution.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import subprocess
import sys
import tarfile
from pathlib import Path

import native_smoke as n
import uxm_calibration as c
import uxm_full_calibration as full
from qualification import require
from uxm_m01_baseline import apk_pair

SCRIPTS = ('uxm_m01_baseline.py', 'uxm_m02_candidate.py', 'uxm_m03_candidate.py',
           'uxm_m04_candidate.py', 'uxm_m05_candidate.py')
STATE = ('files/hookpacks', 'files/configuration-drafts', 'files/repository-cache',
         'files/uxm-catalog-fixture', 'shared_prefs')


def archive_inventory(raw):
    """Compare private file hashes, not tar order, timestamps or user content."""
    require(0 < len(raw) <= 64 * 1024 * 1024, 'Unbounded campaign state archive')
    result = {}
    with tarfile.open(fileobj=io.BytesIO(raw), mode='r:') as archive:
        for member in archive:
            name = member.name
            require(name not in result and not name.startswith('/') and '..' not in Path(name).parts
                    and (member.isdir() or member.isfile()), 'Unsafe campaign state inventory')
            if member.isfile():
                require(0 <= member.size <= 64 * 1024 * 1024, 'Unbounded state member')
                with archive.extractfile(member) as file:
                    digest = hashlib.sha256(file.read()).hexdigest()
                result[name] = ['file', member.mode, member.size, digest]
            else:
                result[name] = ['directory', member.mode]
    return result


def protected_state():
    """Hosted emulator only; never export contents or private filenames."""
    n.guard()
    app, test = apk_pair()
    n.installed_digest(n.PKG, app)
    n.installed_digest(n.PKG+'.test', test)
    ident=n.expected_identity()
    backup='files/uxm-m03-candidate-saved-'+ident['run_id']+'-'+ident['run_attempt']
    entries = {}
    for path in (*STATE,backup):
        status = subprocess.run(['adb','-s',n.SERIAL,'shell','-T','run-as',n.PKG,'test','-e',path],
                                capture_output=True, check=False, timeout=20)
        require(status.returncode in (0,1) and not status.stdout and not status.stderr,
                'Campaign state path unobservable')
        require(path!=backup or status.returncode==1,'Unresolved M03 draft transaction')
        entries[path] = (archive_inventory(n.raw('exec-out','run-as',n.PKG,'tar','-cf','-',path))
                         if status.returncode==0 else None)
    return {'app_apk_sha256':app,'test_apk_sha256':test,'environment':n.environment(),
            'display_size':list(full.display_size()),'rotation':full.rotation_state(),
            'density':n.txt('shell','wm','density'),'font_scale':n.txt('shell','settings','get','system','font_scale'),
            'state_sha256':hashlib.sha256(c.canonical(entries)).hexdigest()}


def stages(root, mode):
    base=root/('hooklab-uxm-workspace' if mode=='shared' else 'hooklab-uxm-calibration')
    commands=[(f'M0{i}', [script,'capture','--out',str(root/f'hooklab-uxm-m0{i}-candidate-performance')])
              for i,script in enumerate(SCRIPTS,1)]
    native=('WORKSPACE_NATIVE',['uxm_workspace_calibration.py','native','--out',str(base/'workspace-native'),
                                '--browser',str(base/'workspace-browser')])
    performance=('WORKSPACE_PERFORMANCE',['uxm_workspace_calibration.py','performance','--out',str(base/'workspace-performance')])
    return commands+([native,performance] if mode=='shared' else [performance,native])


def run_campaign(root, mode, identity, *, observe=protected_state, execute=None, recover=None):
    if execute is None:
        execute=lambda argv:subprocess.run([sys.executable,'-B','scripts/qa/'+argv[0],*argv[1:]],check=False).returncode
    if recover is None:
        recover=lambda:n.adb('shell','am','force-stop',n.PKG)
    report={'schema':'hooklab.uxm.candidate-campaign.v1','identity':identity,'mode':mode,
            'status':'FAILED_NOT_ADMISSION','stages':[],'admission':False}
    out=root/'hooklab-uxm-candidate-campaign.json'
    require(not out.exists(),'Existing candidate campaign receipt refused')
    blocked=False
    for name,argv in stages(root,mode):
        row={'stage':name,'status':'NOT_RUN_UNSAFE_PREDECESSOR','exit_code':None}
        if not blocked:
            try:
                before=observe()
            except (ValueError,OSError,subprocess.SubprocessError,tarfile.TarError):
                row['status']='PRECHECK_FAILED';blocked=True
            else:
                try:
                    rc=execute(argv)
                    require(type(rc) is int,'Invalid stage exit')
                    row.update(status='CAPTURED_NOT_APPROVAL' if rc==0 else 'FAILED_NOT_ADMISSION',exit_code=rc)
                except (ValueError,OSError,subprocess.SubprocessError):
                    row['status']='EXECUTION_FAILED'
                if row['status']!='CAPTURED_NOT_APPROVAL':
                    try:
                        recover()
                        after=observe()
                        row['continuation_state_verified']=before==after
                    except (ValueError,OSError,subprocess.SubprocessError,tarfile.TarError):
                        row['continuation_state_verified']=False
                    blocked=not row['continuation_state_verified']
        report['stages'].append(row)
        c.write(out,report)
        print('UXM_CANDIDATE_STAGE '+c.canonical(row).decode(),flush=True)
    ok=all(row['status']=='CAPTURED_NOT_APPROVAL' for row in report['stages'])
    if ok:report['status']='CAPTURED_NOT_APPROVAL'
    c.write(out,report)
    return 0 if ok else 1


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,required=True)
    parser.add_argument('--mode',choices=('shared','standalone'),required=True)
    args=parser.parse_args()
    n.guard()
    raise SystemExit(run_campaign(args.root,args.mode,n.expected_identity()))


if __name__=='__main__':main()
