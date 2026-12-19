"""Exercise signed advertisements independent of Go or Android tooling."""
import base64
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[2]
HOST='Mikeyphw/MikeysHookLab'
MODULES=HOST+'Modules'


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(',',':')).encode()


class SignedCatalogTests(unittest.TestCase):
    def test_explicit_host_visibility_and_scope(self):
        registry=json.loads((ROOT/'runtime/src/main/resources/META-INF/hooklab/builtin-registry.json').read_text())
        targets={h['package'] for h in registry['hooks']}
        manifest=ET.parse(ROOT/'app/src/main/AndroidManifest.xml').getroot()
        name='{http://schemas.android.com/apk/res/android}name'
        visible={p.attrib[name] for p in manifest.findall('queries/package')}
        self.assertTrue(targets<=visible)
        self.assertNotIn('android.permission.QUERY_ALL_PACKAGES',{p.attrib[name] for p in manifest.findall('uses-permission')})
        self.assertEqual(targets,set((ROOT/'app/src/main/resources/META-INF/xposed/scope.list').read_text().splitlines()))

    def test_signed_catalog_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); classes=root/'classes';classes.mkdir()
            key=root/'key.pem';public=root/'publisher.der'
            def run(*args):
                result=subprocess.run(list(map(str,args)),cwd=ROOT,capture_output=True,timeout=60)
                self.assertEqual(result.returncode,0,result.stderr.decode(errors="replace"))
                return result.stdout
            run('openssl','genpkey','-algorithm','RSA','-pkeyopt','rsa_keygen_bits:3072','-out',key)
            run('openssl','pkey','-in',key,'-pubout','-outform','DER','-out',public)
            registry=json.loads((ROOT/'runtime/src/main/resources/META-INF/hooklab/builtin-registry.json').read_text())
            hooks=[{'id':h['id'],'package':h['package'],'min_version':h['min_version'],'max_version':h['max_version']} for h in registry['hooks'] if h['module']=='chatgpt']
            def entry(module,version,targets,n):
                return {'manifest':{'schema':'hooklab.module.manifest.v1','module_id':module,'version':version,'sdk_min':1,'sdk_max':1,'api':102,'entrypoint':'com.mikeyphw.hooklab.modules.'+module+'.Entrypoint','hooks':targets},
                        'provenance':{'schema':'hooklab.pack.provenance.v1','source_sha':'a'*40,'source_tree':'b'*40,'run_id':1,'run_attempt':1,'settings_schema':2,'channel':'personal'},
                        'tag':'hooklab-module-'+module+'-v'+version,'asset_id':n,'sha256':str(n)*64,'size':100,'qualification_asset_id':n+100,'qualification_sha256':'a'*64,'qualification_size':100,'workflow_id':425729236,'input_sha256':'b'*64,'changelog':'Advertisement only; not qualified'}
            a=entry('chatgpt','1.2.0',hooks,1)
            changed=copy.deepcopy(hooks);changed[0]['package']='com.example.unreviewed'
            b=entry('chatgpt','1.2.1',changed,2)
            c=entry('future','1.0.0',[{'id':'future.hook','package':'com.example.unreviewed','min_version':1,'max_version':2632128}],3)
            def sign(name,repo,revision,rows,revoked):
                payload=canonical({'schema':'hooklab.distribution.index.v1','repository':repo,'revision':revision,'issued_at':1000,'expires_at':2000,'modules':rows,'revoked':revoked})
                message=root/'message';message.write_bytes(b'HOOKLAB-DISTRIBUTION-INDEX-V1\n'+payload)
                signature=run('openssl','dgst','-sha256','-sign',key,message)
                dest=root/name
                dest.write_bytes(canonical({'schema':'hooklab.distribution.envelope.v1','payload':base64.b64encode(payload).decode(),'signature':base64.b64encode(signature).decode(),'signer_sha256':hashlib.sha256(public.read_bytes()).hexdigest()}))
                return dest
            review=sign('review.json',HOST,1,[a,b,c],[a['sha256']])
            old=sign('old.json',HOST,1,[a],[])
            relocated=copy.deepcopy(a);relocated.update(asset_id=201,qualification_asset_id=202)
            moved=sign('moved.json',MODULES,2,[relocated],[])
            successor=sign('successor.json',MODULES,3,[relocated],[a['sha256']])
            sources=sorted(ROOT.glob('sdk/src/main/java/**/*.java'))+sorted(ROOT.glob('runtime/src/main/java/**/*.java'))
            app=ROOT/'app/src/main/java/com/mikeyphw/hooklab'
            sources += [app/x for x in ('packs/distribution/GithubRepository.java','packs/RepositoryPresentation.java','core/TweakSpec.java','core/TweakCompatibility.java','core/HookGroupCatalog.java','ui/FrameworkSnapshot.java','ui/UnifiedCatalog.java','ui/CatalogUpdates.java')]
            sources += [ROOT/'scripts/qa/Mod04DistributionChecks.java']
            run('javac','--release','17','-Xlint:all','-Werror','-d',classes,*sources)
            cp=str(classes)+':'+str(ROOT/'runtime/src/main/resources')
            run('java','-cp',cp,'Mod04DistributionChecks','catalog-review',review,public,HOST)
            run('java','-cp',cp,'Mod04DistributionChecks','catalog-cache',old,public,moved,successor,root/'cache')
