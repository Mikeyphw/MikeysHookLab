"""Source-only new module admission; fixture is never added to the production APK."""
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from check_apk import reviewed_scope
from module_release import release_plan
from module_sources import (
    CATALOG,
    REGISTRY,
    definitions,
    manifest,
    project,
    settings_schema,
)
from test_mod02_pack import fixture_dex
from uxm_m05_candidate import reviewed_pack_modes

ROOT=pathlib.Path(__file__).resolve().parents[2]
class Ext01(unittest.TestCase):
    def test_third_reviewed_module(self):
        with tempfile.TemporaryDirectory() as temp:
            p=pathlib.Path(temp);r=p/'reviewed';resources=r/REGISTRY.parent
            resources.mkdir(parents=True)
            catalog=json.loads((ROOT/CATALOG).read_bytes());registry=json.loads((ROOT/REGISTRY).read_bytes())
            module='fieldtest';hook=module+'.display.control';reader=module+'.display.secondary';package='com.example.fieldtest'
            catalog['packs'][module]={'icon':'ic_pack_fieldtest','builtin_fallback':False,'source':'direct','ui':False,'ui_allowed':False,'test_version':'1.0.0','first_release':'1.0.0','settings':{'3':'1.0.0'},'configuration':{'kind':'fields','hook':hook,'readers':[reader],'target':package,'schema':3,'fields':{'enabled':{'type':'boolean','label':'Enabled','default':True},'interval':{'type':'integer','label':'Interval','default':20,'min':10,'max':50,'step':10},'mode':{'type':'enum','label':'Mode','default':'normal','choices':['normal','quiet']}}}}
            registry['modules'].append({'id':module,'group':'group.fieldtest','title':'Field Test','description':'Third module fixture'})
            registry['hooks'].extend({'id':key,'module':module,'package':package,'min_version':7,'max_version':7,'title':'Control','description':'Test only'} for key in (hook,reader))
            (r/CATALOG).write_text(json.dumps(catalog));(r/REGISTRY).write_text(json.dumps(registry))
            drawable=r/'app/src/main/res/drawable';drawable.mkdir(parents=True)
            with self.assertRaises(ValueError):project(module,r)
            (drawable/'ic_pack_fieldtest.xml').write_text('<vector xmlns:android="http://schemas.android.com/apk/res/android" android:width="24dp" android:height="24dp" android:viewportWidth="24" android:viewportHeight="24"/>')
            self.assertEqual(reviewed_scope(r/REGISTRY),reviewed_scope()+[package])
            self.assertEqual(reviewed_pack_modes(r),{**reviewed_pack_modes(ROOT),hook:'disabled',reader:'disabled'})
            src=r/'modules'/module/'src';src.mkdir(parents=True)
            entry=src/'Entrypoint.java';entry.write_text('''package com.mikeyphw.hooklab.modules.fieldtest;
import com.mikeyphw.hooklab.sdk.HookSdk;
import com.mikeyphw.hooklab.sdk.PackHookApi;
public final class Entrypoint implements HookSdk.Entrypoint {
 public void install(HookSdk.Context c)throws Exception {
  Object value=c.packHost().options("fieldtest","fieldtest.display.control").get("interval");
  c.packHost().framework(PackHookApi.class).hook(Class.forName("Ext01Checks").getDeclaredMethod("main",String[].class)).setId("hooklab.ext.fieldtest.display.control.fixture").setExceptionMode(PackHookApi.ExceptionMode.PROTECTIVE).intercept(chain->value);
 }
}''')
            self.assertEqual(set(project(module,r)),{'Entrypoint.java'});self.assertEqual(settings_schema(module,r),3);md=manifest(module,root=r);self.assertEqual(md['hooks'][0]['package'],package)
            # Release planning must preserve independently versioned prior packs.
            hashes={m:'a'*64 for m in definitions(r)};first=release_plan(hashes,None,r)
            self.assertEqual(set(first),set(hashes))
            old={'modules':[{'manifest':{'module_id':m,'version':v['version']},'input_sha256':v['input_sha256'],'sha256':'b'*64} for m,v in first.items() if m!=module],'revoked':[]}
            self.assertEqual(set(release_plan(hashes,old,r)),{module})
            old['modules'].append({'manifest':{'module_id':module,'version':'1.0.0'},'input_sha256':'a'*64,'sha256':'c'*64})
            self.assertEqual(release_plan(hashes,old,r),{})
            self.assertEqual(release_plan({**hashes,module:'d'*64},old,r),{module:{'version':'1.0.1','input_sha256':'d'*64}})
            config=catalog['packs'][module]['configuration'];config['readers']=['chatgpt.codeblock.termux.handoff'];(r/CATALOG).write_text(json.dumps(catalog))
            with self.assertRaises(ValueError):definitions(r)
            config['readers']=[reader];(r/CATALOG).write_text(json.dumps(catalog))
            text=entry.read_text();entry.write_text(text.replace('import com.mikeyphw.hooklab.sdk.HookSdk;','import io.github.libxposed.api.XposedInterface;'))
            with self.assertRaises(ValueError):project(module,r)
            entry.write_text(text)
            def run(*args,cwd=ROOT):
                result=subprocess.run(list(map(str,args)),cwd=cwd,capture_output=True,text=True,timeout=120,check=False)
                self.assertEqual(result.returncode,0,result.stdout+result.stderr);return result.stdout
            classes=p/'classes';classes.mkdir();sources=sorted(ROOT.glob('sdk/src/main/java/**/*.java'))+sorted(ROOT.glob('runtime/src/main/java/**/*.java'))+[entry,ROOT/'scripts/qa/Ext01Checks.java',ROOT/'scripts/qa/Ext01ManagerChecks.java']+[ROOT/'app/src/main/java/com/mikeyphw/hooklab/packs'/n for n in ('ConfigurationDraftStore.java','ConfigurationSession.java','ConfigurationDiff.java')];run('javac','--release','17','-Xlint:all','-Werror','-d',classes,*sources)
            cli=p/'hooklabctl';run('go','build','-o',cli,'./cmd/hooklabctl',cwd=ROOT/'tools/hooklabctl');pem=p/'key.pem';priv=p/'private.der';pub=p/'public.der';run('openssl','genpkey','-algorithm','RSA','-pkeyopt','rsa_keygen_bits:3072','-out',pem);run('openssl','pkcs8','-topk8','-nocrypt','-in',pem,'-outform','DER','-out',priv);priv.chmod(0o600);run('openssl','pkey','-in',pem,'-pubout','-outform','DER','-out',pub)
            m=p/'manifest.json';provenance=p/'provenance.json';dex=p/'classes.dex';provenance.write_text(json.dumps({'schema':'hooklab.pack.provenance.v1','source_sha':'a'*40,'source_tree':'b'*40,'run_id':1,'run_attempt':1,'settings_schema':3,'channel':'test'}));dex.write_bytes(fixture_dex(('L'+md['entrypoint'].replace('.','/')+';').encode()));m.write_text(json.dumps(md));good=p/'good.hookpack';bad=p/'bad.hookpack';run(cli,'module','pack',m,provenance,dex,priv,good);md['hooks'][0]['package']='com.example.other';m.write_text(json.dumps(md));run(cli,'module','pack',m,provenance,dex,priv,bad)
            output=run('java','-cp',f'{classes}:{resources.parent.parent}', 'Ext01Checks',pub,good,bad,p/'store');self.assertIn('EXT01_THIRD_MODULE_PASS',output);print(output.strip())
            output=run('java','-cp',f'{classes}:{resources.parent.parent}','com.mikeyphw.hooklab.packs.Ext01ManagerChecks',p/'drafts');self.assertIn('EXT01_MANAGER_PASS',output);print(output.strip())
