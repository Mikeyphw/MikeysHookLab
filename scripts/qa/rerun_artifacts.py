"""Resolve immutable evidence from the actual successful producer of a rerun.

GitHub includes inherited jobs in the current attempt listing with new job IDs
and attempt numbers. Acquisition timestamps identify the original execution.
No evidence is renamed internally, relabelled, or sourced from a failed job.
"""
from __future__ import annotations

import argparse
import datetime as dt
import io
import os
import re
import shutil
import stat
import sys
import zipfile
from pathlib import Path

import qualification as q
import tree_reuse as t

MAX_LOOKBACK = 12


def run_identity(row, identity, attempt):
    repo = row.get('repository') or {}
    head = row.get('head_repository') or {}
    rid = repo.get('id')
    q.require(t.integer(rid) and repo.get('full_name') == q.REPO and head.get('id') == rid
              and row.get('id') == int(identity['run_id']) and row.get('run_attempt') == attempt
              and row.get('workflow_id') == t.WORKFLOW_ID and row.get('path', '').split('@')[0] == t.WORKFLOW
              and row.get('head_sha') == identity['source_sha'], 'run/source/repository mismatch')
    return rid


def job(api, prefix, identity, attempt, producer):
    listing = api.json(prefix+f'/attempts/{attempt}/jobs?per_page=100')
    matches = [row for row in t.collection(listing, 'jobs') if row.get('name') == producer]
    q.require(len(matches) == 1, 'missing or ambiguous producer '+producer)
    row = matches[0]
    q.require(row.get('status') == 'completed' and row.get('conclusion') == 'success'
              and row.get('head_sha') == identity['source_sha'] and row.get('run_id') == int(identity['run_id'])
              and row.get('run_attempt') == attempt and t.integer(row.get('id')), 'producer not successful '+producer)
    start, end = t.when(row['started_at']), t.when(row['completed_at'])
    q.require(start <= end, 'invalid producer interval')
    return (start, end), row['id']


def acquisition(api, identity, producer):
    current = int(identity['run_attempt'])
    prefix = f'/repos/{q.REPO}/actions/runs/{identity["run_id"]}'
    rid = run_identity(api.json(prefix), identity, current)
    interval, job_id = job(api, prefix, identity, current, producer)
    original = current
    # An inherited job's timestamps (not its copied job id or run_attempt) are
    # stable. A fresh successful acquisition is never replaced by older bytes.
    for prior in range(current-1, max(0, current-1-MAX_LOOKBACK), -1):
        previous = api.json(prefix+f'/attempts/{prior}')
        q.require(run_identity(previous, identity, prior) == rid and previous.get('status') == 'completed', 'prior run identity/status mismatch')
        listing = api.json(prefix+f'/attempts/{prior}/jobs?per_page=100')
        matches = [r for r in t.collection(listing,'jobs') if r.get('name') == producer]
        q.require(len(matches)<=1,'ambiguous historical producer')
        if not matches:break
        r=matches[0]
        q.require(r.get('head_sha')==identity['source_sha'] and r.get('run_id')==int(identity['run_id']) and r.get('run_attempt')==prior and t.integer(r.get('id')),'historical producer identity mismatch')
        if (r.get('started_at') is None or r.get('completed_at') is None or
                (t.when(r['started_at']),t.when(r['completed_at']))!=interval):break
        q.require(r.get('status')=='completed' and r.get('conclusion')=='success','inherited producer not successful')
        original=prior
        job_id=r['id']
    q.require(original==1 or current-original<MAX_LOOKBACK,'producer history exceeds bounded lookup')
    return rid, original, interval, job_id


def inventory(api, identity):
    rows=[];total=None
    for page in range(1,11):
        body=api.json(f'/repos/{q.REPO}/actions/runs/{identity["run_id"]}/artifacts?per_page=100&page={page}')
        batch=body.get('artifacts');count=body.get('total_count')
        q.require(type(count) is int and 0<=count<=1000 and isinstance(batch,list) and len(batch)<=100,'artifact inventory bounds')
        q.require(total is None or total==count,'artifact inventory changed')
        total=count;rows.extend(batch)
        if len(rows)==total:break
        q.require(len(batch)==100 and len(rows)<total,'incomplete artifact page')
    q.require(len(rows)==total and len({x.get('id') for x in rows})==total,'incomplete/duplicate inventory')
    return rows


def resolve(api, identity, template, producer):
    q.require(re.fullmatch(r'[A-Za-z0-9_.{}-]{1,200}',template) and template.count('{attempt}')==1
              and template.replace('{attempt}','').count('{')==0 and template.replace('{attempt}','').count('}')==0,'invalid artifact name template')
    rid, attempt, (start,end), job_id=acquisition(api,identity,producer)
    name=template.replace('{attempt}',str(attempt))
    matches=[x for x in inventory(api,identity) if x.get('name')==name]
    q.require(len(matches)==1,'missing or ambiguous exact artifact '+name)
    row=matches[0];binding=row.get('workflow_run') or {};digest=row.get('digest','')
    q.require(t.integer(row.get('id')) and t.integer(row.get('size_in_bytes')) and row['size_in_bytes']<=t.MAX_ZIP
              and row.get('expired') is False and isinstance(digest,str) and digest.startswith('sha256:') and t.HEX256.fullmatch(digest[7:])
              and binding.get('id')==int(identity['run_id']) and binding.get('head_sha')==identity['source_sha']
              and binding.get('repository_id')==rid and binding.get('head_repository_id')==rid
              and start<=t.when(row['created_at'])<=end and t.when(row['expires_at'])>dt.datetime.now(dt.UTC), 'artifact producer/run/digest admission failed')
    return {'name':name,'attempt':str(attempt),'producer':producer,'job_id':job_id,'id':row['id'],'size':row['size_in_bytes'],'sha256':digest[7:]}


def unpack(raw, out):
    out.mkdir()
    budget=t.MAX_TOTAL; seen=set()
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        for item in archive.infolist():
            parts=item.filename.rstrip('/').split('/')
            kind=stat.S_IFMT(item.external_attr>>16)
            q.require(0<len(parts)<=12 and all(re.fullmatch(r'[A-Za-z0-9_.-]{1,200}',x) and x not in ('.','..') for x in parts)
                      and tuple(parts) not in seen and len(seen)<4096,'unsafe evidence member')
            seen.add(tuple(parts)); dest=out.joinpath(*parts)
            q.require(kind in ((0,stat.S_IFDIR) if item.is_dir() else (0,stat.S_IFREG)), 'unsafe evidence type')
            if item.is_dir():
                q.require(item.file_size==0,'invalid directory member');dest.mkdir(parents=True,exist_ok=True);continue
            q.require(0<=item.file_size<=t.MAX_ZIP and item.file_size<=budget,'expanded evidence bounds')
            budget-=item.file_size;dest.parent.mkdir(parents=True,exist_ok=True)
            with archive.open(item) as src,dest.open('xb') as dst:
                data=src.read(item.file_size+1);q.require(len(data)==item.file_size,'expanded length mismatch');dst.write(data)
        q.require(seen,'empty evidence archive')


def fetch(api,identity,template,producer,out):
    q.require(not out.exists() and not out.is_symlink(),'fresh artifact destination required')
    proof=resolve(api,identity,template,producer)
    raw=t.archive(api,proof)
    # Do not trust extraction paths or executables from an artifact. The
    # normal exact-roster, source and per-file verifiers still run afterwards.
    out.parent.mkdir(parents=True,exist_ok=True)
    try:
        unpack(raw,out)
        q.require(resolve(api,identity,template,producer)==proof,'artifact changed during download')
    except BaseException:
        if out.is_dir() and not out.is_symlink():shutil.rmtree(out)
        raise
    return proof


def same_acquisition_scope(first,second):
    q.require(isinstance(first,dict) and isinstance(second,dict) and set(first)==set(second)
              and {k:v for k,v in first.items() if k!='run_attempt'}=={k:v for k,v in second.items() if k!='run_attempt'},'acquisition source/run drift')
    if first!=second:
        q.require(all(isinstance(x.get('run_attempt'),str) and q.DIGITS.fullmatch(x['run_attempt']) for x in (first,second)),'invalid acquisition attempt')
    return second


def original_identity(identity,attempt):
    q.require(isinstance(attempt,str) and q.DIGITS.fullmatch(attempt) and int(attempt)<=int(identity['run_attempt']),'invalid acquisition attempt')
    return {**identity,'run_attempt':attempt}


def provenance_root():
    temp=os.environ.get('RUNNER_TEMP')
    if os.environ.get('GITHUB_ACTIONS')!='true' or not temp:return None
    root=Path(temp).resolve()/'hooklab-acquisition-provenance'
    q.require(not root.is_symlink(),'unsafe provenance directory')
    return root


def provenance_key(root,path):
    return root/(q.sha(os.fsencode(str(path.resolve())))+'.json')


def record_provenance(path,identity,proof):
    root=provenance_root();q.require(root is not None,'hosted provenance required')
    root.mkdir(exist_ok=True)
    q.require(root.is_dir() and not root.is_symlink(),'unsafe provenance directory')
    with provenance_key(root,path).open('xb') as handle:
        handle.write(q.canonical({'path':str(path.resolve()),'identity':identity,'proof':proof})+b'\n')


def provenance_for(path,identity):
    if path is None:return None
    root=provenance_root()
    if root is None or not root.is_dir():return None
    path=Path(path).resolve()
    for parent in (path,*path.parents):
        file=provenance_key(root,parent)
        if not file.exists():continue
        q.require(file.is_file() and not file.is_symlink() and file.stat().st_size<=16384,'unsafe provenance record')
        record=q.strict_json(file.read_bytes())
        # Schema varies by the consumer, but source/tree/repository/run must
        # match the independently resolved acquisition context exactly.
        current=record.get('identity',{})
        q.require(record.get('path')==str(parent) and all(current.get(k)==identity.get(k) for k in ('source_sha','source_tree','repository','run_id','run_attempt')),'foreign artifact provenance')
        proof=record['proof'];original_identity(identity,proof['attempt'])
        q.require(t.HEX256.fullmatch(proof['sha256']) and t.integer(proof['id']) and t.integer(proof.get('job_id')),'invalid artifact provenance digest')
        return proof
    return None


def identity_for(path,identity):
    proof=provenance_for(path,identity)
    return original_identity(identity,proof['attempt']) if proof else identity


def fetch_matrix(api,identity,selected,phase,out):
    from adaptive_matrix import selected_matrix
    from qualification import PRIORITY_CASES
    cases=selected_matrix(selected)
    q.require(phase in ('priority','remaining'),'invalid coordinated phase')
    q.require(phase!='priority' or set(cases)<=PRIORITY_CASES,'invalid priority acquisition roster')
    q.require(not out.exists(),'fresh matrix destination required')
    out.mkdir(parents=True)
    for case in cases:
        producer=('adaptive_priority' if case in PRIORITY_CASES else 'adaptive')+' / Adaptive UI / '+case
        name='hooklab-extended-'+identity['run_id']+'-{attempt}-'+case
        proof=fetch(api,identity,name,producer,out/case)
        record_provenance(out/case,identity,proof)


def bind_combined(out,legacy,workspace,identity):
    """Check the combined archive against its independently downloaded parts.

    Only a byte-identical original subtree receives its producer provenance.
    The recomputed workspace report is verified by the existing raster gate.
    """
    from uxm_workspace_calibration import LEGACY_PARTS, WORKSPACE_PARTS
    q.require({x.name for x in out.iterdir()}==LEGACY_PARTS|WORKSPACE_PARTS|{'workspace-report.json'},'combined roster drift')
    def hashes(path):
        q.require(not path.is_symlink(),'combined evidence symlink')
        if path.is_file():return {'':q.sha(path.read_bytes())}
        q.require(path.is_dir(),'combined evidence missing')
        rows={}
        for item in sorted(path.rglob('*')):
            q.require(not item.is_symlink(),'combined evidence symlink')
            rows[str(item.relative_to(path))]=q.sha(item.read_bytes()) if item.is_file() else None
        return rows
    for original,names in ((legacy,LEGACY_PARTS),(workspace,WORKSPACE_PARTS)):
        proof=provenance_for(original,identity)
        q.require(proof is not None and {x.name for x in original.iterdir()}==names,'original calibration proof missing')
        for name in names:
            q.require(hashes(original/name)==hashes(out/name),'combined calibration bytes differ '+name)
            record_provenance(out/name,identity,proof)


# Report only fixed diagnostic codes, never provider exceptions, URLs, or token data.
_FAILURE_CODES = {
    'run/source/repository mismatch': 'RUN_IDENTITY',
    'prior run identity/status mismatch': 'PRIOR_RUN_IDENTITY',
    'historical producer identity mismatch': 'HISTORICAL_JOB_IDENTITY',
    'inherited producer not successful': 'HISTORICAL_JOB_FAILED',
    'ambiguous historical producer': 'AMBIGUOUS_HISTORY',
    'producer history exceeds bounded lookup': 'LOOKBACK',
    'invalid producer interval': 'JOB_INTERVAL',
    'artifact inventory bounds': 'INVENTORY_BOUNDS',
    'artifact inventory changed': 'INVENTORY_CHANGED',
    'incomplete artifact page': 'INVENTORY_PAGE',
    'incomplete/duplicate inventory': 'INVENTORY_INCOMPLETE',
    'artifact producer/run/digest admission failed': 'ARTIFACT_BINDING',
    'artifact changed during download': 'ARTIFACT_CHANGED',
    'artifact digest mismatch': 'ARCHIVE_DIGEST',
    'artifact length mismatch': 'ARCHIVE_LENGTH',
    'artifact download refused': 'ARCHIVE_HTTP',
    'unsafe download redirect': 'ARCHIVE_REDIRECT',
    'unrecognized artifact storage': 'ARCHIVE_STORAGE',
    'unsafe evidence member': 'ARCHIVE_MEMBER',
    'unsafe evidence type': 'ARCHIVE_TYPE',
    'expanded evidence bounds': 'ARCHIVE_BOUNDS',
    'expanded length mismatch': 'ARCHIVE_EXPANSION',
    'duplicate JSON key': 'PROVIDER_JSON_DUPLICATE',
    'non-finite JSON constant': 'PROVIDER_JSON_NONFINITE',
    'fresh artifact destination required': 'DESTINATION',
    'source drift': 'CHECKOUT_SOURCE',
}

def failure_code(exc):
    if not isinstance(exc, ValueError):
        return 'OTHER'
    reason = str(exc)
    for prefix, code in (
        ('missing or ambiguous producer ', 'PRODUCER_ROSTER'),
        ('producer not successful ', 'PRODUCER_STATUS'),
        ('missing or ambiguous exact artifact ', 'ARTIFACT_ROSTER'),
        ('incomplete API inventory: ', 'PROVIDER_INVENTORY'),
    ):
        if reason.startswith(prefix):
            return code
    return _FAILURE_CODES.get(reason, 'OTHER')


def main():
    import native_smoke as n
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--name');p.add_argument('--producer');p.add_argument('--matrix');p.add_argument('--phase');p.add_argument('--legacy',type=Path);p.add_argument('--workspace',type=Path);p.add_argument('--out',type=Path,required=True);p.add_argument('--github-output',type=Path)
    a=p.parse_args()
    try:
        q.require(os.environ.get('GITHUB_ACTIONS')=='true','hosted evidence only')
        identity=n.expected_identity()
        if a.legacy is not None or a.workspace is not None:
            q.require(a.legacy is not None and a.workspace is not None and a.name is None and a.producer is None and a.matrix is None and a.phase is None and a.github_output is None,'ambiguous combined request')
            bind_combined(a.out,a.legacy,a.workspace,identity);return 0
        api=t.Api(os.environ['GH_TOKEN'])
        if a.matrix is not None:
            q.require(a.name is None and a.producer is None and a.github_output is None,'ambiguous matrix request')
            fetch_matrix(api,identity,a.matrix,a.phase,a.out);return 0
        q.require(a.name is not None and a.producer is not None and a.phase is None,'missing artifact request')
        proof=fetch(api,identity,a.name,a.producer,a.out)
        record_provenance(a.out,identity,proof)
        if a.github_output:
            with a.github_output.open('a') as f:f.write('attempt='+proof['attempt']+'\n')
        print('VERIFIED_ARTIFACT '+proof['name']+' job_id='+str(proof['job_id'])+' attempt='+proof['attempt']+' sha256='+proof['sha256'],flush=True)
        return 0
    except (ValueError, OSError, KeyError, TypeError, zipfile.BadZipFile, RuntimeError) as exc:
        # Avoid leaking signed URLs and bearer tokens from provider exceptions.
        print('RERUN_ARTIFACT_REFUSED '+type(exc).__name__+' '+failure_code(exc),file=sys.stderr);return 2


if __name__=='__main__':raise SystemExit(main())

