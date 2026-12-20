"""SEP04 host admission boundary fixtures; no fake hosted qualification."""
import base64
import copy
import json
import pathlib
import tempfile
import unittest
import sys
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
import merlin_external as m

class ExternalObtainXTests(unittest.TestCase):
    def setUp(self):
        self.lock_path,self.src,self.evidence,self.manifest=m.module_paths('obtainx')
        self.files={self.src+k:v.encode() for k,v in m.modules.project('obtainx').items()}
        self.mirror={k:m.digest(v) for k,v in self.files.items()}
        self.files[self.evidence+'fixture.json']=b'{}'
        self.files[self.manifest]=(json.dumps(m.modules.manifest('obtainx'),sort_keys=True,indent=2)+'\n').encode()
        sdk=m.load_lock()['receipt']
        self.files[m.SDK_LOCK]=m.sdk.canonical(dict(schema='hooklab.sdk.lock.v1',repository=m.sdk.REPO,
            source_sha=sdk['host_commit'],source_tree=sdk['host_tree'],api=sdk['api'],sdk_version=sdk['sdk_version'],
            version=sdk['sdk_distribution_version'],archive_sha256=sdk['sdk_archive_sha256'],archive_size=234381,
            inputs_sha256='07bdccad8c177a7a9959f91ccfc7d02d48805227a98791b3a17b3529f6a1461a'))
        self.lock={'commit':'a'*40,'tree':'b'*40,'historical_mirror':self.mirror,'files':{k:m.digest(v) for k,v in self.files.items()},
            'receipt':{**sdk,'files':{'manifest.json':m.digest(json.dumps(m.modules.manifest('obtainx'),sort_keys=True,separators=(',',':')).encode()),'classes.dex':m.digest(b'fixture-dex')}}}
        self.tree='/git/trees/'+self.lock['tree']+'?recursive=1'
        self.routes={'':{'id':m.REPO_ID,'full_name':m.REPO,'private':False},
            '/git/commits/'+self.lock['commit']:{'sha':self.lock['commit'],'tree':{'sha':self.lock['tree']}},
            self.tree:{'sha':self.lock['tree'],'truncated':False,'tree':[]}}
        for name,raw in self.files.items():
            blob=m.sha1_blob(raw)
            self.routes[self.tree]['tree'].append(dict(path=name,type='blob',mode='100644',sha=blob,size=len(raw)))
            self.routes['/git/blobs/'+blob]=dict(sha=blob,encoding='base64',size=len(raw),content=base64.b64encode(raw).decode())
    def json(self,route):return self.routes[route]
    def test_committed_lock_and_historical_projection(self):
        lock=m.load_lock(module="obtainx")
        m.verify_mirror(lock,module="obtainx")
        self.assertEqual(lock["receipt"]["source_sha"],lock["commit"])
        self.assertEqual(lock["receipt"]["source_tree"],lock["tree"])
        self.assertNotEqual(lock["historical_mirror"],m.load_lock()["historical_mirror"])

    def test_obtainx_source_identity_and_roster(self):
        self.assertEqual(m.read_sources(self,self.lock,'obtainx'),self.files)
        self.assertEqual(m.validate_inputs(self.files,self.lock,module='obtainx')['version'],'1.0.0')
        with self.assertRaises(ValueError):m.read_sources(self,self.lock,'merlin')
        with self.assertRaises(ValueError):m.module_paths('unreviewed')
    def test_historical_mirror_and_manifest_refusals(self):
        lock=copy.deepcopy(self.lock);lock['historical_mirror'].pop(next(iter(lock['historical_mirror'])))
        with self.assertRaises(ValueError):m.verify_mirror(lock,module='obtainx')
        lock=copy.deepcopy(self.lock);files=self.files.copy()
        files[self.manifest]=m.sdk.canonical(m.modules.manifest('merlin'));lock['files'][self.manifest]=m.digest(files[self.manifest])
        with self.assertRaisesRegex(ValueError,'compatibility mismatch'):m.validate_inputs(files,lock,module='obtainx')
    def test_dex_exact_and_wrong_payload(self):
        with tempfile.TemporaryDirectory() as d:
            f=pathlib.Path(d)/'classes.dex';f.write_bytes(b'fixture-dex')
            lock=copy.deepcopy(self.lock);lock['dex_size']=len(b'fixture-dex')
            m.verify_dex(f,lock,'obtainx')
            f.write_bytes(b'fixture-bad')
            with self.assertRaisesRegex(ValueError,'ObtainX qualified DEX mismatch'):m.verify_dex(f,lock,'obtainx')

if __name__=='__main__':unittest.main()
