"""Isolated signed catalog-only fixture. Never published or activated.

The synthetic DEX and metadata exercise the actual signature and archive
readers; no qualification receipt is generated or claimed. The ephemeral
publisher is discarded before any bytes are staged on the disposable emulator.
"""
from __future__ import annotations
import base64, hashlib, subprocess, tempfile
from pathlib import Path
from qualification import canonical, REPO, require
from module_sources import manifest, settings_schema
from test_mod02_pack import fixture_dex
ROOT=Path(__file__).resolve().parents[2]
FILES=('publisher.der','installed.hookpack','candidate.hookpack','index.json')
NOW=1_800_000_000

def digest(data):return hashlib.sha256(data).hexdigest()

def generate(out):
    require(not out.exists(),'fresh fixture output required')
    with tempfile.TemporaryDirectory() as directory:
        p=Path(directory); key=p/'key.pem'; private=p/'private.der'; public=p/'publisher.der'; cli=p/'hooklabctl'
        def run(*args,cwd=ROOT):
            return subprocess.run(list(map(str,args)),cwd=cwd,check=True,capture_output=True,timeout=120).stdout
        run('openssl','genpkey','-algorithm','RSA','-pkeyopt','rsa_keygen_bits:3072','-out',key)
        run('openssl','pkcs8','-topk8','-nocrypt','-in',key,'-outform','DER','-out',private)
        run('openssl','pkey','-in',key,'-pubout','-outform','DER','-out',public)
        run('go','build','-o',cli,'./cmd/hooklabctl',cwd=ROOT/'tools/hooklabctl')
        def pack(version,name):
            m=manifest('chatgpt',version); provenance={'schema':'hooklab.pack.provenance.v1','source_sha':'a'*40,'source_tree':'b'*40,'run_id':1,'run_attempt':1,'settings_schema':settings_schema('chatgpt'),'channel':'personal'}
            mf=p/'manifest.json'; pf=p/'provenance.json'; dex=p/'classes.dex'; dst=p/name
            mf.write_bytes(canonical(m));pf.write_bytes(canonical(provenance));dex.write_bytes(fixture_dex(('L'+m['entrypoint'].replace('.','/')+';').encode()))
            run(cli,'module','pack',mf,pf,dex,private,dst);run(cli,'module','verify',dst,public)
            return m,provenance,dst.read_bytes()
        pack('1.1.0','installed.hookpack');m,pr,b=pack('1.2.0','candidate.hookpack')
        # This is a deliberately nonqualifying release-metadata fixture. It is
        # read-only: the qualification digest names an explicit refusal sentinel,
        # not a fabricated PASS receipt. No download transport is installed.
        refusal=b'ISOLATED_CATALOG_FIXTURE_NOT_QUALIFIED_NOT_PUBLISHABLE'
        row={'manifest':m,'provenance':pr,'tag':'hooklab-module-chatgpt-v1.2.0','asset_id':1,'sha256':digest(b),'size':len(b),'qualification_asset_id':2,'qualification_sha256':digest(refusal),'qualification_size':len(refusal),'workflow_id':1,'input_sha256':digest(refusal),'changelog':'Isolated synthetic catalog fixture; not a release'}
        payload=canonical({'schema':'hooklab.distribution.index.v1','repository':REPO,'revision':1,'issued_at':NOW-60,'expires_at':NOW+3600,'modules':[row],'revoked':[]})
        signing=p/'signing';signing.write_bytes(b'HOOKLAB-DISTRIBUTION-INDEX-V1\n'+payload)
        signature=run('openssl','dgst','-sha256','-sign',key,signing)
        env={'schema':'hooklab.distribution.envelope.v1','payload':base64.b64encode(payload).decode(),'signature':base64.b64encode(signature).decode(),'signer_sha256':digest(public.read_bytes())}
        (p/'index.json').write_bytes(canonical(env));out.mkdir()
        for name in FILES:(out/name).write_bytes((p/name).read_bytes())
    require({x.name for x in out.iterdir()}==set(FILES),'fixture inventory drift')


def stage(out):
    import native_smoke as n
    n.guard();generate(out)
    base='files/uxm-catalog-fixture'
    n.adb('shell','run-as',n.PKG,'mkdir','-p',base)
    for name in FILES:
        raw=(out/name).read_bytes()
        subprocess.run(['adb','-s',n.SERIAL,'shell','-T','run-as',n.PKG,'sh','-c',"'cat > "+base+'/'+name+"'"],input=raw,check=True,timeout=30)
        require(n.raw('exec-out','run-as',n.PKG,'cat',base+'/'+name)==raw,'fixture staging byte drift')
