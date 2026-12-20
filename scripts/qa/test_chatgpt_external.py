"""SEP05 source and dual DEX boundary tests; all remote evidence here is synthetic."""
import base64
import copy
import json
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
import merlin_external as m

class ChatGptExternalTests(unittest.TestCase):
    def setUp(self):
        self.module='chatgpt';self.path,self.src,self.evidence,self.manifest=m.module_paths(self.module)
        self.files={self.src+k:v.encode() for k,v in m.modules.project(self.module).items()}
        for name in m.ui_paths(self.module):self.files[name]=(m.ROOT/name).read_bytes()
        mirror={k:m.digest(v) for k,v in self.files.items()}
        self.files[self.evidence+'fixture.json']=b'{}'
        self.files[self.manifest]=json.dumps(m.modules.manifest(self.module),sort_keys=True,separators=(',',':')).encode()
        sdk={'schema':'hooklab.sdk.lock.v1','repository':m.sdk.REPO,'source_sha':'c'*40,'source_tree':'d'*40,'api':102,'sdk_version':1,'version':'1.1.0','archive_sha256':'e'*64,'archive_size':1,'inputs_sha256':'f'*64}
        self.files[m.SDK_LOCK]=m.sdk.canonical(sdk);runtime=b'fixture-runtime';ui=b'fixture-ui';self.runtime=runtime;self.ui=ui
        self.lock={'schema':'hooklab.chatgpt.external-source.v2','repository':m.REPO,'repository_id':m.REPO_ID,'commit':'a'*40,'tree':'b'*40,'run_id':1,'run_attempt':1,'artifact_id':1,'artifact_sha256':'1'*64,'dex_size':len(runtime),'ui_dex_size':len(ui),'files':{k:m.digest(v) for k,v in self.files.items()},'historical_mirror':mirror,'receipt':{'schema':'hooklab.modules.unsigned-build.v3','status':'UNSIGNED_NOT_INSTALLABLE','source_sha':'a'*40,'source_tree':'b'*40,'host_commit':sdk['source_sha'],'host_tree':sdk['source_tree'],'api':102,'sdk_version':1,'sdk_distribution_version':sdk['version'],'sdk_archive_sha256':sdk['archive_sha256'],'sdk_lock_sha256':m.digest(self.files[m.SDK_LOCK]),'files':{'classes.dex':m.digest(runtime),'manifest.json':m.digest(self.files[self.manifest]),'ui.dex':m.digest(ui),'ui-resources.json':m.digest(self.files[m.ui_paths(self.module)[1]])}}}
        self.tree='/git/trees/'+self.lock['tree']+'?recursive=1'
        self.routes={'':dict(id=m.REPO_ID,full_name=m.REPO,private=False),'/git/commits/'+self.lock['commit']:dict(sha=self.lock['commit'],tree={'sha':self.lock['tree']}),self.tree:dict(sha=self.lock['tree'],truncated=False,tree=[])}
        for name,raw in self.files.items():
            blob=m.sha1_blob(raw);self.routes[self.tree]['tree'].append(dict(path=name,type='blob',mode='100644',sha=blob,size=len(raw)))
            self.routes['/git/blobs/'+blob]=dict(sha=blob,encoding='base64',size=len(raw),content=base64.b64encode(raw).decode())
    def json(self,route):return self.routes[route]
    def test_source_ui_and_receipt(self):
        self.assertEqual(m.read_sources(self,self.lock,'chatgpt'),self.files)
        self.assertEqual(m.validate_inputs(self.files,self.lock,module='chatgpt')['version'],'1.1.0')
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);p=root/self.path;p.parent.mkdir();p.write_bytes(m.sdk.canonical(self.lock))
            self.assertEqual(m.load_lock(root,'chatgpt'),self.lock)
            for key,value in [('ui_dex_size',0),('schema','hooklab.chatgpt.external-source.v1')]:
                bad=dict(self.lock,**{key:value});p.write_bytes(m.sdk.canonical(bad))
                with self.assertRaises(ValueError):m.load_lock(root,'chatgpt')
    def test_unreviewed_ui_file_and_resource_refused(self):
        self.routes[self.tree]['tree'].append(dict(path='modules/chatgpt/ui/Unexpected.java',type='blob'))
        with self.assertRaisesRegex(ValueError,'inventory changed'):m.read_sources(self,self.lock,'chatgpt')
        changed=self.files.copy();name=m.ui_paths('chatgpt')[1];changed[name]=b'{}';lock=copy.deepcopy(self.lock);lock['files'][name]=m.digest(changed[name])
        with self.assertRaisesRegex(ValueError,'UI resource receipt mismatch'):m.validate_inputs(changed,lock,module='chatgpt')
    def test_dual_build_separates_compile_only_abi_and_rejects_drift(self):
        abi=(m.ROOT/m.sdk.UI_SOURCE).read_bytes()
        binary={m.sdk.UI_MEMBER:abi,m.sdk.JARS[0]:b'fixture-sdk'}
        calls=[]
        def fake_run(args,**kwargs):
            calls.append(args)
            if args[0]=='fixture-d8':
                out=Path(args[args.index('--output')+1])
                (out/'classes.dex').write_bytes(self.ui if out.name=='external-ui-dex' else self.runtime)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            with patch.object(m,'load_lock',return_value=self.lock),patch.object(m,'read_reviewed_sources',return_value=self.files),patch.object(m,'sdk_members',return_value=binary),patch.object(m.subprocess,'run',side_effect=fake_run):
                self.assertEqual(m.build(root,'android.jar','fixture-d8',module='chatgpt').read_bytes(),self.runtime)
                self.assertEqual((root/'external-ui-dex/classes.dex').read_bytes(),self.ui)
                d8=[args for args in calls if args[0]=='fixture-d8']
                self.assertEqual(len(d8),2)
                self.assertEqual(d8[0].count('--classpath'),1)
                self.assertEqual(d8[1].count('--classpath'),2)
                self.assertEqual(Path(d8[1][-1]).name,'external-ui.jar')
                self.assertIn(str(root/'external-ui-api.jar'),d8[1])
                self.assertNotIn(str(root/'external-ui-api.jar'),d8[0])
                binary[m.sdk.UI_MEMBER]=b'changed ABI'
                with self.assertRaisesRegex(ValueError,'host UI ABI'):
                    m.build(root,'android.jar','fixture-d8',module='chatgpt')
    def test_exact_runtime_ui_and_resources_refuse_cross_role(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'dex';p.write_bytes(self.runtime);m.verify_dex(p,self.lock,'chatgpt');p.write_bytes(self.ui);m.verify_dex(p,self.lock,'chatgpt','ui')
            with self.assertRaises(ValueError):m.verify_dex(p,self.lock,'chatgpt')
            with self.assertRaises(ValueError):m.verify_dex(p,self.lock,'merlin','ui')
            p.write_bytes(self.files[m.ui_paths('chatgpt')[1]]);m.verify_ui_resources(p,self.lock);p.write_bytes(b'{}')
            with self.assertRaises(ValueError):m.verify_ui_resources(p,self.lock)

if __name__=='__main__':unittest.main()
