"""Publish only a reviewed compile/test SDK distribution, never a module or APK.

An explicit protected main workflow is the sole publication route. Existing
versions are immutable: a matching publication is read back, not replaced.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
import zipfile
from xml.etree.ElementTree import ParseError
from pathlib import Path

import module_release as release
import sdk_distribution as sdk
import tree_reuse as tr

ROOT = sdk.ROOT
REPO = sdk.REPO
REPOSITORY_ID = 1466229536
PREFIX = '/repos/'+REPO
REQUIRED = {'HookLab / impact plan','HookLab / source contracts','Android build, unit tests and lint',
            'HookLab / targeted qualification','HookLab / Go qualification','HookLab / terminal contract',
            'ci24 / Summarize all 24 shards (fail closed)'} | {f'ci24 / JVM / shard {i}/24' for i in range(1,25)}


class Api(release.Api):
    def tag(self, tag):
        sdk.require(sdk.matches(r'hooklab-sdk-v'+sdk.SEMVER,tag),'SDK tag refused')
        try:
            return self.json(PREFIX+'/git/ref/tags/'+tag)
        except tr.ProviderError as exc:
            if exc.code == 404:
                return None
            raise


def verify_main(api, run_id, commit, tree):
    """Full explicit main qualification, not a green deferred CI24 parent."""
    sdk.require(type(run_id) is int and run_id > 0 and sdk.matches(sdk.GIT_SHA,commit) and sdk.matches(sdk.GIT_SHA,tree),'exact qualification identity')
    endpoint = PREFIX+f'/actions/runs/{run_id}'
    run = api.json(endpoint)
    attempt = run.get('run_attempt')
    expected = {'id':run_id,'workflow_id':tr.WORKFLOW_ID,'head_sha':commit,'head_branch':'main','event':'workflow_dispatch','status':'completed','conclusion':'success'}
    sdk.require(all(run.get(k)==v for k,v in expected.items()) and tr.integer(attempt)
                and run.get('path','').split('@',1)[0]==tr.WORKFLOW, 'full exact main CI run required')
    for key in ('repository','head_repository'):
        repo = run.get(key) or {}
        sdk.require(repo.get('full_name')==REPO and repo.get('id')==REPOSITORY_ID, 'qualification repository mismatch')
    sdk.require(api.json(PREFIX+'/git/ref/heads/main')['object']['sha']==commit, 'main advanced')
    obj = api.json(PREFIX+'/git/commits/'+commit)
    sdk.require(obj.get('sha')==commit and obj.get('tree',{}).get('sha')==tree, 'qualification tree mismatch')
    listing=api.json(endpoint+f'/attempts/{attempt}/jobs?per_page=100')
    jobs={}
    for job in tr.collection(listing,'jobs'):
        name=job.get('name')
        sdk.require(isinstance(name,str) and name not in jobs and job.get('run_id')==run_id
                    and job.get('run_attempt')==attempt and job.get('head_sha')==commit
                    and job.get('status')=='completed' and job.get('conclusion') in ('success','skipped'), 'qualification job identity/result refused')
        jobs[name]=job['conclusion']
    sdk.require(all(jobs.get(name)=='success' for name in REQUIRED),'missing SDK prerequisite or CI24 shard')
    sdk.require(api.json(endpoint)==run, 'qualification run changed during verification')
    sdk.require(api.json(PREFIX+'/git/ref/heads/main')['object']['sha']==commit,'main changed during qualification')
    return {'run_id':run_id,'run_attempt':attempt,'source_sha':commit,'source_tree':tree}


def verify_ci24(api, ident, root):
    """Independently verify every shard receipt and XML digest, not job labels."""
    rid,attempt=ident['run_id'],ident['run_attempt']
    suffix=f'{rid}-{attempt}'
    producers={f'hooklab-ci24-{suffix}-shard-{i}':f'ci24 / JVM / shard {i}/24' for i in range(1,25)}
    producers.update({f'hooklab-ci24-{suffix}-summary':'ci24 / Summarize all 24 shards (fail closed)',
                      f'hooklab-dependencies-{suffix}':'Android build, unit tests and lint'})
    job_path=PREFIX+f'/actions/runs/{rid}/attempts/{attempt}/jobs?per_page=100'
    listing=api.json(job_path)
    inv=tr.artifact_inventory(api,rid,attempt,ident['source_sha'],REPOSITORY_ID,set(producers),producers,listing)
    expected={'repository':REPO,'source_sha':ident['source_sha'],'source_tree':ident['source_tree'],
              'run_id':str(rid),'run_attempt':str(attempt)}
    tr.verify_payloads(root,expected,['ci24'],api,inv,None)
    sdk.require(api.json(job_path)==listing and
                tr.artifact_inventory(api,rid,attempt,ident['source_sha'],REPOSITORY_ID,set(producers),producers,listing)==inv
                and verify_main(api,rid,ident['source_sha'],ident['source_tree'])==ident,
                'qualification evidence changed during SDK verification')
    return sdk.digest(sdk.canonical(inv))


def publish(api, archive, lock_path, run_id, root=ROOT):
    raw=sdk.read_regular(archive)
    lock=sdk.strict(sdk.read_regular(lock_path))
    sdk.verify_bytes(raw,lock)
    source=lock['source_sha']
    tree=lock['source_tree']
    sdk.require(archive.name=='hooklab-sdk-v'+lock['version']+'.zip' and lock_path.name=='sdk-lock.json', 'release filename mismatch')
    tag='hooklab-sdk-v'+lock['version']
    ident=verify_main(api,run_id,source,tree)
    ci24_digest=verify_ci24(api,ident,root)
    body=f'Compile/test SDK only. Source {source}, tree {tree}. SDK input SHA-256 {lock["inputs_sha256"]}. Archive SHA-256 {lock["archive_sha256"]}. Not an installable pack or runtime policy authority.'
    releases=api.releases()
    r=release.ensure_draft(api,releases,tag,source,body)
    names={archive.name,lock_path.name}
    sdk.require({a['name'] for a in r['assets']} <= names and len({a['name'] for a in r['assets']})==len(r['assets']), 'unexpected existing release assets')
    for path in (archive,lock_path):
        release.ensure_asset(api,r,path.name,path)
    sdk.require(verify_main(api,run_id,source,tree)==ident and verify_ci24(api,ident,root)==ci24_digest, 'qualification changed before SDK publication')
    release.publish(api,r,tag,source,names)
    # Fresh independent provider readback, even after an idempotent replay.
    fresh=[row for row in api.releases() if row['tag_name']==tag]
    sdk.require(len(fresh)==1 and fresh[0]['id']==r['id'] and fresh[0]['draft'] is False
                and fresh[0]['prerelease'] is False and fresh[0]['target_commitish']==source
                and fresh[0]['body']==body and {a['name'] for a in fresh[0]['assets']}==names, 'published release readback mismatch')
    for path in (archive,lock_path):
        release.ensure_asset(api,fresh[0],path.name,path)
    return {'schema':'hooklab.sdk.release.v1','status':'SDK_DISTRIBUTION_PUBLISHED_VERIFIED',
            'tag':tag,'release_id':r['id'],'lock':lock,'qualification':ident,'ci24_inventory_sha256':ci24_digest}


def hosted_identity():
    sdk.require(os.getenv('GITHUB_ACTIONS')=='true' and os.getenv('RUNNER_OS')=='Linux'
                and os.getenv('GITHUB_REPOSITORY')==REPO and os.getenv('GITHUB_REF')=='refs/heads/main'
                and os.getenv('GITHUB_EVENT_NAME')=='workflow_dispatch', 'explicit main SDK workflow required')
    source=sdk.git(ROOT,'rev-parse','HEAD').decode().strip()
    tree=sdk.git(ROOT,'rev-parse','HEAD^{tree}').decode().strip()
    sdk.require(source==os.getenv('GITHUB_SHA'), 'hosted source mismatch')
    return source,tree


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('verify','publish'))
    parser.add_argument('--run',required=True,type=int)
    args=parser.parse_args()
    try:
        source,tree=hosted_identity()
        api=Api(os.environ['GH_TOKEN'])
        ident=verify_main(api,args.run,source,tree)
        if args.action=='verify':verify_ci24(api,ident,ROOT)
        # Both read-only verification and the protected publication stage build
        # and verify independently from the same immutable checkout.
        with tempfile.TemporaryDirectory(prefix='hooklab-sdk-release-') as tmp:
            work=Path(tmp)
            version=sdk.strict((ROOT/sdk.VERSION_FILE).read_bytes())['version']
            archive=work/('hooklab-sdk-v'+version+'.zip')
            lock_path=work/'sdk-lock.json'
            lock=sdk.build(ROOT,archive,lock_path)
            if args.action=='verify':
                print(sdk.canonical({'status':'SDK_RELEASE_INPUTS_VERIFIED_NOT_PUBLISHED','lock':lock}).decode(),end='')
            else:
                sdk.require(os.getenv('HOOKLAB_SDK_PUBLICATION_APPROVED')=='true','protected SDK publication job required')
                print(sdk.canonical(publish(api,archive,lock_path,args.run)).decode(),end='')
        return 0
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError, zipfile.BadZipFile, ParseError):
        print('SDK_RELEASE_REFUSED (no credential or provider response logged)',file=sys.stderr)
        return 2


if __name__=='__main__':
    raise SystemExit(main())
