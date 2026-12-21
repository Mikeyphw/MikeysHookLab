"""Verify the host-linked MCC presentation against reviewed exact source objects.

This is separate from the signed-pack roster. Only regular source bytes are
admitted; the independent repository's executable build logic is never run.
"""
from __future__ import annotations

import argparse
import base64
import os
import tempfile
from pathlib import Path

import merlin_external as external
import module_sources

ROOT=module_sources.ROOT
LOCK='config/mcc-external-source.json'
SRC='modules/mcc/src/'
PROJECTION='app/src/main/java/com/mikeyphw/hooklab/modules/mcc'
NAMES={'MccDiamondPlacement.java','MccDiamondPresentation.java'}
FILES={SRC+n for n in NAMES}


def load(root=ROOT):
    lock=module_sources.strict(root/LOCK)
    external.require(set(lock)=={'schema','repository','repository_id','commit','tree','files'}
                     and lock['schema']=='hooklab.mcc.presentation-source.v1'
                     and lock['repository']==external.REPO
                     and lock['repository_id']==external.REPO_ID
                     and all(external.hash_ok(lock[k],40) for k in ('commit','tree'))
                     and isinstance(lock['files'],dict) and set(lock['files'])==FILES
                     and all(external.hash_ok(v,64) for v in lock['files'].values()),
                     'MCC presentation source lock invalid')
    return lock


def verify_projection(lock,root=ROOT):
    directory=(root/PROJECTION).absolute()
    external.require(directory.is_dir() and directory.resolve()==directory
                     and {p.name for p in directory.iterdir()}==NAMES,
                     'MCC presentation projection inventory')
    for name in NAMES:
        p=directory/name
        external.require(p.is_file() and not p.is_symlink() and 0<p.stat().st_size<=512*1024
                         and external.digest(p.read_bytes())==lock['files'][SRC+name],
                         'MCC projection source mismatch: '+name)


def verify_objects(api,lock):
    repo=api.json('')
    external.require(repo.get('id')==external.REPO_ID and repo.get('full_name')==external.REPO
                     and repo.get('private') is False,'MCC repository identity')
    commit=api.json('/git/commits/'+lock['commit'])
    external.require(commit.get('sha')==lock['commit'] and commit.get('tree',{}).get('sha')==lock['tree'],
                     'MCC exact commit/tree identity')
    tree=api.json('/git/trees/'+lock['tree']+'?recursive=1')
    external.require(tree.get('sha')==lock['tree'] and tree.get('truncated') is False
                     and isinstance(tree.get('tree'),list),'MCC tree inventory')
    rows={}
    for row in tree['tree']:
        name=row.get('path')
        external.require(isinstance(name,str) and name not in rows,'MCC duplicate tree path')
        rows[name]=row
    external.require({n for n in rows if n.startswith(SRC)}==FILES,'MCC remote source inventory')
    for name in sorted(FILES):
        row=rows[name];blob=row.get('sha')
        external.require(row.get('type')=='blob' and row.get('mode')=='100644'
                         and external.hash_ok(blob,40) and external.positive(row.get('size'))
                         and row['size']<=512*1024,'MCC remote source not regular')
        doc=api.json('/git/blobs/'+blob)
        external.require(doc.get('sha')==blob and doc.get('encoding')=='base64'
                         and doc.get('size')==row['size'] and isinstance(doc.get('content'),str),
                         'MCC source blob metadata')
        raw=base64.b64decode(''.join(doc['content'].splitlines()),validate=True)
        external.require(len(raw)==row['size'] and external.sha1_blob(raw)==blob
                         and external.digest(raw)==lock['files'][name],'MCC source blob mismatch')


def verify_remote(lock):
    repo=external.repository_identity(external.ReadApi(os.getenv('GH_TOKEN')))
    with tempfile.TemporaryDirectory(prefix='hooklab-mcc-objects-') as tmp:
        directory=Path(tmp)
        external.object_git(directory,'init','--bare','--template=')
        external.object_git(directory,'fetch','--depth=1','--no-tags','--no-recurse-submodules',
                            'https://github.com/'+external.REPO+'.git',lock['commit'])
        verify_objects(external.GitObjects(directory,repo,lock),lock)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--remote',action='store_true')
    args=parser.parse_args()
    lock=load()
    verify_projection(lock)
    if args.remote:
        verify_remote(lock)
    print('MCC_PRESENTATION_SOURCE_VERIFIED',lock['commit'],lock['tree'],
          'REMOTE' if args.remote else 'LOCAL_PROJECTION')
