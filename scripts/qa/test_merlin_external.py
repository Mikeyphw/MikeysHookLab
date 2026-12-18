"""SEP03 provider-bound source and compiler input regression tests."""
import base64
import copy
import json
import pathlib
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
                 patch.object(m,'read_sources',return_value=self.files),patch.object(m,'sdk_bytes',return_value=b'compile-only SDK'), \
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

    def test_public_api_does_not_follow_redirects_or_take_arbitrary_routes(self):
        api=m.ReadApi()
        with self.assertRaises(ValueError):api.json('/actions/secrets')
        self.assertIsNone(m.NoRedirect().redirect_request(None,None,302,None,None,'https://example.com'))
        with self.assertRaises(ValueError):m.PublicReleaseRedirect().redirect_request(None,None,302,None,None,'https://example.com')

if __name__=='__main__':unittest.main()
