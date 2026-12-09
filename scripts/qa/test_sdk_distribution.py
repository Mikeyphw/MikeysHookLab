"""Real SDK/JVM consumers and immutable publication controls, no Gradle or remote writes."""
from __future__ import annotations

import copy
import io
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

sys.path.insert(0,str(Path(__file__).resolve().parent))
import sdk_distribution as sdk
import sdk_release as publisher
import module_repository_seed as seed
import test_merlin_pack


def call(*args, **kw):
    return subprocess.run([str(x) for x in args], check=True, timeout=90, capture_output=True, **kw).stdout


class SdkDistributionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp=tempfile.TemporaryDirectory(prefix='hooklab-sdk-test-')
        cls.addClassCleanup(tmp.cleanup)
        cls.work=Path(tmp.name)
        # Native validation happens before commit. Create a separate fixture Git
        # repository from the actual working source inputs, not the parent HEAD.
        cls.host=cls.work/'host'
        cls.host.mkdir()
        call('git','init','-q','-b','main',cls.host)
        call('git','-C',cls.host,'config','user.name','SDK fixture')
        call('git','-C',cls.host,'config','user.email','fixture@example.invalid')
        call('git','-C',cls.host,'remote','add','origin','https://github.com/'+sdk.REPO+'.git')
        paths=[Path(sdk.VERSION_FILE)]
        for prefix in (sdk.SDK_PREFIX,sdk.RUNTIME_PREFIX,sdk.RESOURCES):
            paths.extend(p.relative_to(sdk.ROOT) for p in (sdk.ROOT/prefix).rglob('*') if p.is_file())
        for path in paths:
            target=cls.host/path;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((sdk.ROOT/path).read_bytes())
        call('git','-C',cls.host,'add','.')
        call('git','-C',cls.host,'commit','-qm','SDK source fixture')
        cls.commit=call('git','-C',cls.host,'rev-parse','HEAD').decode().strip()
        cls.tree=call('git','-C',cls.host,'rev-parse','HEAD^{tree}').decode().strip()
        cls.archive=cls.work/'hooklab-sdk-v1.0.0.zip'
        cls.lock_path=cls.work/'sdk-lock.json'
        cls.lock=sdk.build(cls.host,cls.archive,cls.lock_path)
        cls.raw=cls.archive.read_bytes()
        cls.members=sdk.verify_bytes(cls.raw,cls.lock)

    def test_reproducible_binary_contract(self):
        raw,manifest=sdk.build_bytes(self.host,self.commit,self.tree)
        self.assertEqual(raw,self.raw)
        self.assertEqual(sdk.lock_for(raw,manifest),self.lock)
        self.assertEqual(set(self.members),sdk.MEMBERS)
        self.assertEqual(manifest['java_release'],17)
        self.assertEqual(manifest['sdk_version'],1)
        self.assertNotEqual(self.members[sdk.JARS[0]],self.members[sdk.JARS[1]])
        self.assertTrue(all(p.startswith('com/mikeyphw/hooklab/sdk/') for p in sdk.jar_classes(self.members[sdk.JARS[0]],'com/mikeyphw/hooklab/sdk/')))

    def test_binary_only_real_merlin_fixture(self):
        # Use the same standalone source export as SEP01, without importing SDK
        # or runtime source trees into the consumer. Compile/link against JARs.
        with tempfile.TemporaryDirectory(dir=self.work) as tmp:
            base=Path(tmp);consumer=base/'consumer';consumer.mkdir()
            # The exact MFK01A sources are preserved in current host as well as
            # the standalone repository. Export reads the independently pinned
            # source tree and validates its manifest and reviewed hook roster.
            seed_host=base/'seed-host'
            call('git','clone','-q','--no-hardlinks','--no-checkout',sdk.ROOT,seed_host)
            call('git','-C',seed_host,'remote','set-url','origin','https://github.com/'+sdk.REPO+'.git')
            call('git','-C',seed_host,'checkout','--detach','-q',seed.BASE)
            consumer.rmdir();seed.export(seed_host,consumer)
            self.assertFalse((consumer/'sdk').exists());self.assertFalse((consumer/'runtime').exists())
            binary=base/'binary'
            sdk.materialize(self.archive,self.lock_path,binary)
            test_merlin_pack.MerlinPackTests('test_real_entrypoint_and_transaction').run_hook_fixture(consumer,binary)

    def test_wrong_lock_refused(self):
        for key,value in {'archive_sha256':'0'*64,'archive_size':len(self.raw)+1,'source_sha':'0'*40,
                          'source_tree':'0'*40,'sdk_version':2,'api':103,'version':'2.0.0','repository':'foreign/repo'}.items():
            with self.subTest(key=key),self.assertRaises(ValueError):sdk.verify_bytes(self.raw,dict(self.lock,**{key:value}))

    def test_tampered_archive_refused(self):
        with self.assertRaises(ValueError):sdk.verify_bytes(self.raw+b'\0',self.lock)
        data=dict(self.members);data[sdk.JARS[0]]=data[sdk.JARS[0]]+b'x'
        raw=sdk.zip_bytes(data)
        with self.assertRaises(ValueError):sdk.verify_bytes(raw,dict(self.lock,archive_size=len(raw),archive_sha256=sdk.digest(raw)))

    def test_duplicate_traversal_extra_and_missing_refused(self):
        for change in ('extra','missing','traversal','duplicate'):
            with self.subTest(change=change):
                data=dict(self.members)
                if change=='extra':data['extra.txt']=b'x'
                elif change=='missing':data.pop(sdk.JARS[1])
                elif change=='traversal':data['../unsafe']=b'x'
                raw=sdk.zip_bytes(data)
                if change=='duplicate':
                    stream=io.BytesIO(raw)
                    with self.assertWarns(UserWarning),zipfile.ZipFile(stream,'a') as z:z.writestr(sdk.MANIFEST,data[sdk.MANIFEST])
                    raw=stream.getvalue()
                with self.assertRaises(ValueError):sdk.verify_bytes(raw,dict(self.lock,archive_size=len(raw),archive_sha256=sdk.digest(raw)))

    def test_wrong_jar_namespace_refused(self):
        data=dict(self.members);classes=sdk.jar_classes(data[sdk.JARS[0]],'com/mikeyphw/hooklab/sdk/')
        classes['com/mikeyphw/hooklab/runtime/Injected.class']=next(iter(classes.values()))
        data[sdk.JARS[0]]=sdk.zip_bytes(classes)
        manifest=sdk.strict(data[sdk.MANIFEST]);manifest['files'][sdk.JARS[0]]={'sha256':sdk.digest(data[sdk.JARS[0]]),'size':len(data[sdk.JARS[0]])};data[sdk.MANIFEST]=sdk.canonical(manifest)
        raw=sdk.zip_bytes(data)
        with self.assertRaises(ValueError):sdk.verify_bytes(raw,sdk.lock_for(raw,manifest))

    def test_dirty_source_and_version_drift(self):
        file=self.host/sdk.VERSION_FILE;original=file.read_bytes()
        try:
            file.write_bytes(original+b' ')
            with self.assertRaises(ValueError):sdk.inputs(self.host,self.commit,self.tree)
            value=sdk.strict(original);value['inputs_sha256']='0'*64;file.write_bytes(sdk.canonical(value))
            call('git','-C',self.host,'add',sdk.VERSION_FILE);call('git','-C',self.host,'commit','-qm','bad version pin')
            commit=call('git','-C',self.host,'rev-parse','HEAD').decode().strip();tree=call('git','-C',self.host,'rev-parse','HEAD^{tree}').decode().strip()
            with self.assertRaisesRegex(ValueError,'version input pin drift'):sdk.inputs(self.host,commit,tree)
        finally:call('git','-C',self.host,'checkout','--detach','-q',self.commit)

    def test_existing_artifact_untouched(self):
        with self.assertRaises(ValueError):sdk.build(self.host,self.archive,self.lock_path)
        self.assertEqual(self.archive.read_bytes(),self.raw)

    @mock.patch.object(publisher,'verify_ci24',return_value='a'*64)
    def test_immutable_publish_and_replay(self, verify_ci24):
        api=FakeApi(self.commit,self.tree)
        result=publisher.publish(api,self.archive,self.lock_path,100)
        self.assertEqual(result['status'],'SDK_DISTRIBUTION_PUBLISHED_VERIFIED')
        self.assertEqual(api.writes,4)
        self.assertEqual(publisher.publish(api,self.archive,self.lock_path,100),result)
        self.assertEqual(api.writes,4)

    @mock.patch.object(publisher,'verify_ci24',return_value='a'*64)
    def test_resume_existing_draft_after_interrupted_upload(self, verify_ci24):
        api=FakeApi(self.commit,self.tree);api.interrupt_upload=True
        with self.assertRaises(OSError):publisher.publish(api,self.archive,self.lock_path,100)
        self.assertEqual(api.writes,2)
        self.assertTrue(api.rows[0]['draft'])
        api.interrupt_upload=False
        result=publisher.publish(api,self.archive,self.lock_path,100)
        self.assertEqual(result['status'],'SDK_DISTRIBUTION_PUBLISHED_VERIFIED')
        self.assertEqual(api.writes,4)

    def test_wrong_run_and_deferred_ci24_refused_without_writes(self):
        for change in ('event','head_sha','missing-shard','job-attempt','repo','main','run-race'):
            with self.subTest(change=change):
                api=FakeApi(self.commit,self.tree);api.change=change
                with self.assertRaises(ValueError):publisher.publish(api,self.archive,self.lock_path,100)
                self.assertEqual(api.writes,0)

    @mock.patch.object(publisher,'verify_ci24',return_value='a'*64)
    def test_conflicting_version_and_unowned_tag_refused(self, verify_ci24):
        for change in ('unowned-tag','bad-body','bad-asset'):
            with self.subTest(change=change):
                api=FakeApi(self.commit,self.tree)
                if change=='unowned-tag':api.tags['hooklab-sdk-v1.0.0']=self.commit
                else:
                    publisher.publish(api,self.archive,self.lock_path,100)
                    if change=='bad-body':api.rows[0]['body']='unowned release'
                    else:api.contents[10]=b'wrong published bytes'
                before=api.writes
                with self.assertRaises(ValueError):publisher.publish(api,self.archive,self.lock_path,100)
                self.assertEqual(api.writes,before)

    def test_extraction_refuses_existing_and_bad_lock(self):
        with tempfile.TemporaryDirectory(dir=self.work) as tmp:
            base=Path(tmp);out=base/'existing';out.mkdir();marker=out/'keep';marker.write_text('preserved')
            with self.assertRaises(ValueError):sdk.materialize(self.archive,self.lock_path,out)
            self.assertEqual(marker.read_text(),'preserved')
            bad=base/'bad-lock.json';bad.write_bytes(sdk.canonical(dict(self.lock,archive_sha256='0'*64)))
            with self.assertRaises(ValueError):sdk.materialize(self.archive,bad,base/'new')
            self.assertFalse((base/'new').exists())

    def test_ci24_is_verified_before_first_write_and_before_publication(self):
        api=FakeApi(self.commit,self.tree)
        with mock.patch.object(publisher,'verify_ci24',side_effect=ValueError('missing shard evidence')):
            with self.assertRaises(ValueError):publisher.publish(api,self.archive,self.lock_path,100)
        self.assertEqual(api.writes,0)
        with mock.patch.object(publisher,'verify_ci24',side_effect=['a'*64,'b'*64]):
            with self.assertRaises(ValueError):publisher.publish(api,self.archive,self.lock_path,100)
        self.assertTrue(api.rows[0]['draft']);self.assertEqual(api.writes,3)
        with mock.patch.object(publisher,'verify_ci24',return_value='a'*64):publisher.publish(api,self.archive,self.lock_path,100)
        self.assertEqual(api.writes,4)

    def test_ci24_exact_artifact_scope(self):
        api=FakeApi(self.commit,self.tree);ident=publisher.verify_main(api,100,self.commit,self.tree)
        expected={f'hooklab-ci24-100-1-shard-{i}' for i in range(1,25)}|{'hooklab-ci24-100-1-summary','hooklab-dependencies-100-1'}
        inv={name:{'id':i+1,'sha256':'a'*64,'size':1} for i,name in enumerate(sorted(expected))}
        with mock.patch.object(publisher.tr,'artifact_inventory',return_value=inv) as inventory, mock.patch.object(publisher.tr,'verify_payloads') as verify:
            result=publisher.verify_ci24(api,ident,self.host)
        inventory.assert_called_once_with(api,100,1,self.commit,publisher.REPOSITORY_ID,expected)
        verify.assert_called_once_with(self.host,{'repository':sdk.REPO,'source_sha':self.commit,'source_tree':self.tree,'run_id':'100','run_attempt':'1'},['ci24'],api,inv,None)
        self.assertEqual(result,sdk.digest(sdk.canonical(inv)))

    def test_hosted_guard_and_workflow(self):
        with mock.patch.dict(os.environ,{},clear=True),self.assertRaises(ValueError):publisher.hosted_identity()
        wf=(sdk.ROOT/'.github/workflows/sdk-release.yml').read_text()
        self.assertIn('workflow_dispatch:',wf);self.assertNotIn('push:',wf)
        self.assertIn('environment: hooklab-sdk-release',wf)
        self.assertIn('needs: verify',wf);self.assertNotIn('secrets.',wf)
        self.assertNotIn('gradlew',wf)


class FakeApi:
    def __init__(self,commit,tree):
        self.commit=commit;self.tree=tree;self.rows=[];self.contents={};self.tags={};self.writes=0
        self.change=None;self.read_count=0;self.interrupt_upload=False
        self.repo={'id':publisher.REPOSITORY_ID,'full_name':sdk.REPO}

    def json(self,path):
        prefix=publisher.PREFIX
        if path==prefix+'/actions/runs/100':
            self.read_count+=1
            run={'id':100,'workflow_id':publisher.tr.WORKFLOW_ID,'head_sha':self.commit,'head_branch':'main','event':'workflow_dispatch','status':'completed','conclusion':'success','path':publisher.tr.WORKFLOW,'run_attempt':1,'repository':self.repo,'head_repository':self.repo}
            if self.change=='event':run['event']='push'
            if self.change=='head_sha':run['head_sha']='0'*40
            if self.change=='repo':run['repository']={'id':99,'full_name':sdk.REPO}
            if self.change=='run-race' and self.read_count>1:run['run_attempt']=2
            return copy.deepcopy(run)
        if path==prefix+'/actions/runs/100/attempts/1/jobs?per_page=100':
            jobs=[{'name':n,'run_id':100,'run_attempt':1,'head_sha':self.commit,'status':'completed','conclusion':'success'} for n in sorted(publisher.REQUIRED)]
            if self.change=='missing-shard':jobs=[j for j in jobs if j['name']!='ci24 / JVM / shard 24/24']
            if self.change=='job-attempt':jobs[0]['run_attempt']=2
            return {'total_count':len(jobs),'jobs':jobs}
        if path==prefix+'/git/ref/heads/main':return {'object':{'sha':'0'*40 if self.change=='main' else self.commit}}
        if path==prefix+'/git/commits/'+self.commit:return {'sha':self.commit,'tree':{'sha':self.tree}}
        raise AssertionError(path)

    def releases(self):return copy.deepcopy(self.rows)

    def tag(self,tag):
        return {'object':{'type':'commit','sha':self.tags[tag],'url':'fixture'}} if tag in self.tags else None

    def mutate(self,path,body,method='POST'):
        self.writes+=1
        if method=='POST':
            assert path==publisher.PREFIX+'/releases'
            row=dict(body,id=1,assets=[]);self.rows.append(row);return copy.deepcopy(row)
        assert path==publisher.PREFIX+'/releases/1' and method=='PATCH'
        self.rows[0].update(body);self.tags[self.rows[0]['tag_name']]=self.commit;return copy.deepcopy(self.rows[0])

    def upload(self,release_id,name,path):
        raw=path.read_bytes();aid=len(self.contents)+10
        self.writes+=1;self.contents[aid]=raw
        row={'id':aid,'name':name,'size':len(raw),'digest':'sha256:'+sdk.digest(raw),'state':'uploaded'}
        self.rows[0]['assets'].append(row)
        if self.interrupt_upload:raise OSError('response lost after upload')
        return copy.deepcopy(row)

    def asset(self,aid,size,sha):
        raw=self.contents[aid];sdk.require(len(raw)==size and sdk.digest(raw)==sha,'asset readback mismatch');return raw


if __name__=='__main__':unittest.main()
