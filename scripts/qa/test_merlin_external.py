"""SEP03 provider-bound source and compiler input regression tests."""
import base64
import copy
import json
import pathlib
import os
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
import merlin_external as m

class ExternalMerlinTests(unittest.TestCase):
    def setUp(self):
        self.lock=m.load_lock()
        self.files={k:(m.ROOT/k).read_bytes() for k in self.lock['files'] if k.startswith((m.SRC,m.EVIDENCE))}
        self.files[m.MANIFEST]=(json.dumps(m.modules.manifest('merlin'),indent=2,sort_keys=True)+'\n').encode()
        r=self.lock['receipt']
        self.files[m.SDK_LOCK]=m.sdk.canonical(dict(schema='hooklab.sdk.lock.v1',repository=m.sdk.REPO,
            source_sha=r['host_commit'],source_tree=r['host_tree'],api=r['api'],sdk_version=r['sdk_version'],
            version=r['sdk_distribution_version'],archive_sha256=r['sdk_archive_sha256'],archive_size=234381,
            inputs_sha256='07bdccad8c177a7a9959f91ccfc7d02d48805227a98791b3a17b3529f6a1461a'))
        self.tree='/git/trees/'+self.lock['tree']+'?recursive=1'
        self.commit='/git/commits/'+self.lock['commit']
        self.routes={'':dict(id=m.REPO_ID,full_name=m.REPO,private=False),
            self.commit:dict(sha=self.lock['commit'],tree={'sha':self.lock['tree']}),
            self.tree:dict(sha=self.lock['tree'],truncated=False,tree=[])}
        for name,raw in self.files.items():
            blob=m.sha1_blob(raw)
            self.routes[self.tree]['tree'].append(dict(path=name,type='blob',mode='100644',sha=blob,size=len(raw)))
            self.routes['/git/blobs/'+blob]=dict(sha=blob,encoding='base64',size=len(raw),content=base64.b64encode(raw).decode())
        self.calls=[]

    def json(self,route):
        self.calls.append(route)
        return self.routes[route]

    def test_exact_reviewed_sources(self):
        self.assertEqual(m.read_sources(self,self.lock),self.files)
        self.assertEqual(m.validate_inputs(self.files,self.lock)['version'],'1.0.0')
        self.assertEqual(set(self.calls),set(self.routes))
        self.assertEqual(len(self.calls),len(self.routes))

    def test_repository_and_tree_refusals(self):
        for route,key,value in (('', 'private',True),('', 'id',0),(self.commit,'tree',{'sha':'0'*40}),
                                (self.tree,'truncated',True),(self.tree,'sha','0'*40)):
            with self.subTest(route=route,key=key):
                old=self.routes[route][key];self.routes[route][key]=value
                try:
                    with self.assertRaises(ValueError):m.read_sources(self,self.lock)
                finally:self.routes[route][key]=old

    def test_source_inventory_and_blob_refusals(self):
        rows=self.routes[self.tree]['tree'];row=rows[0];old=copy.deepcopy(row)
        for key,value in (('mode','120000'),('size',0),('type','commit'),('sha','bad')):
            with self.subTest(key=key):
                row[key]=value
                try:
                    with self.assertRaises(ValueError):m.read_sources(self,self.lock)
                finally:row.update(old)
        rows.append(dict(path=m.SRC+'Unexpected.java',type='blob'))
        with self.assertRaises(ValueError):m.read_sources(self,self.lock)
        rows.pop();rows.append(row.copy())
        with self.assertRaises(ValueError):m.read_sources(self,self.lock)
        rows.pop()
        blob=self.routes['/git/blobs/'+row['sha']]
        blob['content']=base64.b64encode(b'x'*row['size']).decode()
        with self.assertRaisesRegex(ValueError,'blob bytes'):m.read_sources(self,self.lock)

    def test_manifest_and_sdk_identity_refusals(self):
        for key,field,value in ((m.MANIFEST,'module_id','unknown'),(m.SDK_LOCK,'source_sha','0'*40)):
            with self.subTest(key=key):
                lock=copy.deepcopy(self.lock);files=self.files.copy()
                data=json.loads(files[key]);data[field]=value;files[key]=m.sdk.canonical(data);lock['files'][key]=m.digest(files[key])
                with self.assertRaises(ValueError):m.validate_inputs(files,lock)

    def test_compiler_route_and_payload_rejection(self):
        qualified=b'fixture-only-dex'
        lock=copy.deepcopy(self.lock);lock['dex_size']=len(qualified);lock['receipt']['files']['classes.dex']=m.digest(qualified)
        calls=[]
        def fake_run(args,**kw):
            calls.append(args)
            if args[0]=='d8':(pathlib.Path(args[args.index('--output')+1])/'classes.dex').write_bytes(qualified)
        with tempfile.TemporaryDirectory() as directory, patch.object(m,'load_lock',return_value=lock), \
                 patch.object(m,'read_reviewed_sources',return_value=self.files),patch.object(m,'sdk_bytes',return_value=b'compile-only SDK'), \
                 patch.object(m.subprocess,'run',side_effect=fake_run):
            home=pathlib.Path(directory);dex=m.build(home,'android.jar','d8')
            m.verify_dex(dex,lock)
            self.assertEqual([x[0] for x in calls],['javac','jar','d8'])
            self.assertIn('-proc:none',calls[0])
            self.assertIn(str(home/'external-sdk.jar'),calls[2])
            self.assertNotIn(str(home/'external-sdk.jar'),calls[1])
            self.assertTrue(all(str(home/'external-source') in p for p in calls[0] if p.endswith('.java')))
            dex.write_bytes(b'z'*len(qualified))
            with self.assertRaisesRegex(ValueError,'qualified DEX mismatch'):m.verify_dex(dex,lock)

    def test_real_git_objects_keep_exact_tree_inventory_and_blob_validation(self):
        repo=self.routes['']
        with tempfile.TemporaryDirectory() as temp:
            root=pathlib.Path(temp)
            def git(*args):
                return subprocess.check_output(['git','-C',str(root),*args],stderr=subprocess.DEVNULL).decode().strip()
            git('init','-q')
            for path,raw in self.files.items():
                dst=root/path;dst.parent.mkdir(parents=True,exist_ok=True);dst.write_bytes(raw)
            def commit():
                git('add','-A');git('-c','user.name=Fixture','-c','user.email=fixture@example.invalid','commit','-qm','fixture')
                head=git('rev-parse','HEAD');(root/'.git/FETCH_HEAD').write_text(head+'\n')
                return dict(self.lock,commit=head,tree=git('rev-parse','HEAD^{tree}'))
            lock=commit()
            self.assertEqual(m.read_sources(m.GitObjects(root,repo,lock),lock),self.files)
            self.assertEqual(m.validate_inputs(self.files,self.lock)['version'],'1.0.0')
            with self.assertRaisesRegex(ValueError,'commit/tree'):
                m.GitObjects(root,repo,dict(lock,tree='0'*40))
            changed=dict(lock,files=dict(lock['files']));changed['files'][m.MANIFEST]='0'*64
            with self.assertRaisesRegex(ValueError,'blob bytes'):
                m.read_sources(m.GitObjects(root,repo,lock),changed)
            extra=root/m.SRC/'Unexpected.java';extra.write_text('not admitted')
            changed=commit()
            with self.assertRaisesRegex(ValueError,'inventory changed'):
                m.read_sources(m.GitObjects(root,repo,changed),changed)
            extra.unlink()
            target=root/m.MANIFEST;target.unlink();target.symlink_to(root/m.SDK_LOCK)
            changed=commit()
            with self.assertRaisesRegex(ValueError,'nonregular'):
                m.read_sources(m.GitObjects(root,repo,changed),changed)

    def test_transport_uses_only_exact_https_git_objects_and_no_credentials(self):
        # Mock only transport; actual local Git-object traversal tested above.
        called=[]
        def fake(directory,*args,**kwargs):
            called.append(args);return b''
        with patch.object(m,'object_git',side_effect=fake),patch.object(m,'GitObjects',return_value=self),patch.dict(os.environ,{'HOOKLAB_MODULES_READ_TOKEN':'not-in-child','GH_TOKEN':'not-in-child','GIT_CONFIG_COUNT':'1','GIT_CONFIG_KEY_0':'http.extraHeader','GIT_CONFIG_VALUE_0':'untrusted'}):
            self.assertEqual(m.read_reviewed_sources(self.lock,'merlin',self.routes['']),self.files)
            self.assertEqual(called,[('init','--bare','--template='),('fetch','--depth=1','--no-tags','--no-recurse-submodules','https://github.com/'+m.REPO+'.git',self.lock['commit'])])
            env=m.git_environment()
            for key in ('HOOKLAB_MODULES_READ_TOKEN','GH_TOKEN','GIT_CONFIG_KEY_0','GIT_CONFIG_VALUE_0'):self.assertNotIn(key,env)
            self.assertEqual(env['GIT_CONFIG_COUNT'],'0')
            self.assertEqual(env['GIT_ALLOW_PROTOCOL'],'https')
            with self.assertRaisesRegex(ValueError,'repository identity'):
                m.read_reviewed_sources(self.lock,'merlin',dict(self.routes[''],id=0))
            with self.assertRaisesRegex(ValueError,'commit/tree identity'):
                m.read_reviewed_sources(dict(self.lock,commit='main'),'merlin',self.routes[''])

    def test_identity_only_auth_and_failure_before_compiler(self):
        from mod02_hosted_packs import build
        class Response:
            status=200
            def __enter__(self):return self
            def __exit__(self,*args):pass
            def read(self,*args):return json.dumps(self.routes['']).encode()
        response=Response();response.routes=self.routes
        api=m.ReadApi('fixture-token')
        with patch.object(api.opener,'open',return_value=response) as send:
            self.assertEqual(m.repository_identity(api),self.routes[''])
            request=send.call_args.args[0]
            self.assertEqual(request.get_header('Authorization'),'Bearer fixture-token')
            with self.assertRaisesRegex(ValueError,'credential permitted'):
                api.json(self.commit)
            self.assertEqual(send.call_count,1)
        with patch.dict(os.environ,{'HOOKLAB_MODULES_READ_TOKEN':'fixture-token'}),patch('mod02_hosted_packs.identity',return_value={}),patch.object(m,'ReadApi') as read,patch.object(m,'repository_identity',side_effect=ValueError('identity refused')),patch('mod02_hosted_packs.run') as compiler:
            with self.assertRaisesRegex(ValueError,'identity refused'):build(None,None,None)
            read.assert_called_once_with('fixture-token')
            self.assertNotIn('HOOKLAB_MODULES_READ_TOKEN',os.environ)
            compiler.assert_not_called()

    def test_scoped_token_denial_allows_one_strict_public_identity_request(self):
        api=m.ReadApi('fixture-token')
        with patch.object(api,'json',side_effect=m.ModulesHttpError(403)) as auth,patch.object(m,'ReadApi') as fallback:
            fallback.return_value.json.return_value=self.routes['']
            self.assertEqual(m.repository_identity(api),self.routes[''])
            auth.assert_called_once_with('')
            fallback.assert_called_once_with()
            fallback.return_value.json.assert_called_once_with('')
            fallback.return_value.json.return_value=dict(self.routes[''],id=0)
            with self.assertRaisesRegex(ValueError,'repository identity'):m.repository_identity(api)
        with patch.object(api,'json',return_value=dict(self.routes[''],id=0)),patch.object(m,'ReadApi') as fallback:
            with self.assertRaisesRegex(ValueError,'repository identity'):m.repository_identity(api)
            fallback.assert_not_called()

    def test_public_api_does_not_follow_redirects_or_take_arbitrary_routes(self):
        api=m.ReadApi()
        with self.assertRaises(ValueError):api.json('/actions/secrets')
        self.assertIsNone(m.NoRedirect().redirect_request(None,None,302,None,None,'https://example.com'))
        with self.assertRaises(ValueError):m.PublicReleaseRedirect().redirect_request(None,None,302,None,None,'https://example.com')

if __name__=='__main__':unittest.main()
