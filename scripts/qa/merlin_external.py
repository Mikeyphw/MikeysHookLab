"""External module input admission. Only reviewed source blobs are fetched.

The host owns signatures, ART, manager admission and publication. The public
module repository owns source. No foreign build script is executed or secret
passed to compiler children. Historical host source is a checked mirror only.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import subprocess
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import module_sources as modules
import sdk_distribution as sdk

ROOT=modules.ROOT
LOCK='config/merlin-external-source.json'
REPO='Mikeyphw/MikeysHookLabModules'
REPO_ID=1489065096
SRC='modules/merlin/src/'
EVIDENCE='modules/merlin/evidence/'
MANIFEST='modules/merlin/manifest.json'
SDK_LOCK='sdk-lock.json'
EXTERNAL_MODULES=('merlin','obtainx','chatgpt')
SUPPORTED_EXTERNAL=EXTERNAL_MODULES

def ui_paths(module):
    return ('modules/chatgpt/ui/Provider.java','modules/chatgpt/ui/resources.json') if module=='chatgpt' else ()

def payload_names(module):
    return {'classes.dex','manifest.json','ui.dex','ui-resources.json'} if module=='chatgpt' else {'classes.dex','manifest.json'}

def module_paths(module):
    if module not in SUPPORTED_EXTERNAL:raise ValueError('unreviewed external module')
    prefix='modules/'+module+'/'
    return 'config/'+module+'-external-source.json',prefix+'src/',prefix+'evidence/',prefix+'manifest.json'


def require(ok,reason):
    if not ok:raise ValueError(reason)


def digest(raw):return hashlib.sha256(raw).hexdigest()
def sha1_blob(raw):return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
def hash_ok(v,n):return isinstance(v,str) and re.fullmatch('[a-f0-9]{'+str(n)+'}',v) is not None
def positive(v):return type(v) is int and v>0


def load_lock(root=ROOT,module='merlin'):
    path,src,evidence,manifest=module_paths(module)
    lock=modules.strict(root/path)
    extra={'ui_dex_size'} if module=='chatgpt' else set()
    require(set(lock)=={'schema','repository','repository_id','commit','tree','run_id','run_attempt','artifact_id',
                        'artifact_sha256','dex_size','files','historical_mirror','receipt'}|extra and lock['schema']=='hooklab.'+module+'.external-source.'+('v2' if extra else 'v1')
            and lock['repository']==REPO and lock['repository_id']==REPO_ID
            and all(hash_ok(lock[k],40) for k in ('commit','tree'))
            and all(positive(lock[k]) for k in ('run_id','run_attempt','artifact_id','dex_size'))
            and lock['dex_size']<=8*1024*1024 and hash_ok(lock['artifact_sha256'],64),'external module lock identity')
    if extra:require(positive(lock['ui_dex_size']) and lock['ui_dex_size']<=1024*1024,'external UI DEX size')
    files=lock['files'];r=lock['receipt']
    require(isinstance(files,dict) and ({manifest,SDK_LOCK}|set(ui_paths(module)))<=set(files) and
            all(hash_ok(v,64) and (k in (manifest,SDK_LOCK,*ui_paths(module)) or
                re.fullmatch(re.escape(src)+r'[A-Za-z_$][A-Za-z0-9_$]*\.java',k) or
                re.fullmatch(re.escape(evidence)+r'[A-Za-z0-9_.-]+\.json',k)) for k,v in files.items())
            and any(k.startswith(src) for k in files) and any(k.startswith(evidence) for k in files)
            and len(files)<=256,'external module source roster')
    mirror=lock['historical_mirror']
    require(isinstance(mirror,dict) and bool(mirror) and all(hash_ok(v,64) and (k.startswith((src,evidence)) or k in ui_paths(module)) for k,v in mirror.items()),'historical module mirror identity')
    require(set(r)=={'schema','status','api','sdk_version','sdk_distribution_version','sdk_archive_sha256','sdk_lock_sha256',
                    'host_commit','host_tree','source_sha','source_tree','files'}
            and r['schema']==('hooklab.modules.unsigned-build.v3' if extra else 'hooklab.modules.unsigned-build.v2') and r['status']=='UNSIGNED_NOT_INSTALLABLE'
            and type(r['api']) is int and r['api']==102 and type(r['sdk_version']) is int and r['sdk_version']==1
            and sdk.matches(sdk.SEMVER,r['sdk_distribution_version']) and r['source_sha']==lock['commit']
            and r['source_tree']==lock['tree'] and all(hash_ok(r[k],40) for k in ('host_commit','host_tree'))
            and all(hash_ok(r[k],64) for k in ('sdk_archive_sha256','sdk_lock_sha256'))
            and r['sdk_lock_sha256']==files[SDK_LOCK] and set(r['files'])==payload_names(module)
            and all(hash_ok(v,64) for v in r['files'].values()),'external module unsigned receipt')
    if extra:require(sdk.has_ui_api(r['sdk_distribution_version']) and r['files']['ui-resources.json']==files[ui_paths(module)[1]],'external UI receipt mismatch')
    return lock


def verify_mirror(lock,root=ROOT,module='merlin'):
    # Retain and audit the historical implementation; never compile it in this route.
    _,src,evidence,_=module_paths(module)
    source=modules.project(module,root)
    actual={src+k:digest(v.encode()) for k,v in source.items()}
    if module=='merlin':
        directory=root/evidence
        require(directory.is_dir() and not directory.is_symlink(),'Merlin historical evidence directory')
        for p in directory.iterdir():
            require(p.is_file() and not p.is_symlink(),'Merlin historical evidence input')
            actual[evidence+p.name]=digest(p.read_bytes())
    for name in ui_paths(module):
        p=root/name;require(p.is_file() and not p.is_symlink() and p.resolve()==p.absolute(),'historical UI mirror refused')
        actual[name]=digest(p.read_bytes())
    require(actual==lock['historical_mirror'],'historical mirror differs from reviewed baseline')


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None


class PublicReleaseRedirect(urllib.request.HTTPRedirectHandler):
    max_redirections=3
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        u=urllib.parse.urlsplit(newurl)
        require(u.scheme=='https' and u.hostname in ('github.com','release-assets.githubusercontent.com','objects.githubusercontent.com')
                and u.port in (None,443) and not u.username and not u.password and not u.fragment,'SDK redirect refused')
        return super().redirect_request(req,fp,code,msg,headers,newurl)


class ModulesHttpError(ValueError):
    def __init__(self,status):
        self.status=status
        super().__init__('Modules API HTTP '+str(status))


class ReadApi:
    def __init__(self,token=None):
        self.opener=urllib.request.build_opener(NoRedirect())
        self.token=token

    def json(self,route):
        require(re.fullmatch(r'(?:|/git/commits/[a-f0-9]{40}|/git/trees/[a-f0-9]{40}\?recursive=1|/git/blobs/[a-f0-9]{40})',route) is not None,
                'external source API route refused')
        request=urllib.request.Request('https://api.github.com/repos/'+REPO+route,headers={
            'Accept':'application/vnd.github+json','X-GitHub-Api-Version':'2022-11-28','User-Agent':'HookLab-Merlin-source'})
        if self.token:
            require(route=='','credential permitted only for public repository identity')
            request.add_header('Authorization','Bearer '+self.token)
        try:
            with self.opener.open(request,timeout=30) as response:
                raw=response.read(2*1024*1024+1)
                require(response.status==200 and len(raw)<=2*1024*1024,'Modules API response refused')
        except urllib.error.HTTPError as exc:
            code=exc.code;exc.close()
            raise ModulesHttpError(code) from None
        except (OSError,urllib.error.URLError):
            raise ValueError('Modules API transport refused') from None
        return sdk.strict(raw)


def repository_identity(api):
    try:repo=api.json('')
    except ModulesHttpError as exc:
        # A repository-scoped workflow token may not be authorized for a
        # different public repository. Permit one credential-free identity
        # request, never a different repository or an identity-check bypass.
        if not getattr(api,'token',None) or exc.status not in (401,403,404):raise
        print('MODULES_IDENTITY_AUTH_UNAVAILABLE; retrying public identity once',flush=True)
        repo=ReadApi().json('')
    require(repo.get('id')==REPO_ID and repo.get('full_name')==REPO and repo.get('private') is False,'external repository identity')
    return repo


def git_environment(directory=None):
    # No inherited Git credential helpers, config injection, checkout filters,
    # secret-bearing workflow env or redirect to a different repository origin.
    env={k:os.environ[k] for k in ('PATH','LANG','LC_ALL','HTTPS_PROXY','HTTP_PROXY','NO_PROXY','https_proxy','http_proxy','no_proxy','SSL_CERT_FILE','SSL_CERT_DIR','GIT_SSL_CAINFO') if k in os.environ}
    if directory is not None:env['HOME']=str(directory)
    env.update(GIT_CONFIG_NOSYSTEM='1',GIT_CONFIG_GLOBAL=os.devnull,GIT_CONFIG_COUNT='0',
               GIT_TERMINAL_PROMPT='0',GIT_ASKPASS='/bin/false',GIT_NO_REPLACE_OBJECTS='1',
               GIT_ALLOW_PROTOCOL='https',GIT_LFS_SKIP_SMUDGE='1')
    return env


def object_git(directory,*args,limit=2*1024*1024):
    command=['git','-C',str(directory),'-c','http.followRedirects=false','-c','credential.helper=',
             '-c','fetch.fsckObjects=true','-c','transfer.fsckObjects=true','-c','core.hooksPath='+os.devnull,*args]
    try:
        result=subprocess.run(command,env=git_environment(directory),stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL,timeout=90,check=True)
    except (OSError,subprocess.SubprocessError):
        raise ValueError('external Git object acquisition refused: '+args[0]) from None
    require(len(result.stdout)<=limit,'external Git object response too large')
    return result.stdout


class GitObjects:
    """Read only exact commit/tree/blob objects from an isolated Git database."""
    def __init__(self,directory,repo,lock):
        self.directory=directory;self.repo=repo;self.lock=lock
        self.commit=object_git(directory,'rev-parse','--verify','FETCH_HEAD^{commit}',limit=128).decode('ascii').strip()
        self.tree=object_git(directory,'rev-parse','--verify',self.commit+'^{tree}',limit=128).decode('ascii').strip()
        require(self.commit==lock['commit'] and self.tree==lock['tree'],'external commit/tree mismatch')

    def json(self,route):
        if route=='':return self.repo
        if route=='/git/commits/'+self.commit:return {'sha':self.commit,'tree':{'sha':self.tree}}
        if route=='/git/trees/'+self.tree+'?recursive=1':
            raw=object_git(self.directory,'ls-tree','-r','-l','-z','--full-tree',self.tree)
            require(not raw or raw.endswith(b'\0'),'external Git tree framing')
            rows=[]
            for line in raw.split(b'\0')[:-1]:
                header,path=line.split(b'\t',1)
                mode,kind,blob,size=header.decode('ascii').split()
                rows.append(dict(path=path.decode('utf-8'),mode=mode,type=kind,sha=blob,size=int(size) if size!='-' else 0))
            return {'sha':self.tree,'truncated':False,'tree':rows}
        match=re.fullmatch(r'/git/blobs/([a-f0-9]{40})',route)
        require(match is not None,'external Git object route refused')
        blob=match.group(1)
        kind=object_git(self.directory,'cat-file','-t',blob,limit=32)
        size=int(object_git(self.directory,'cat-file','-s',blob,limit=32))
        require(kind==b'blob\n' and 0<size<=512*1024,'external nonregular or oversized file')
        raw=object_git(self.directory,'cat-file','blob',blob,limit=size)
        return {'sha':blob,'encoding':'base64','size':size,'content':base64.b64encode(raw).decode('ascii')}


def read_reviewed_sources(lock,module,repo=None):
    # One repository identity query for the complete host build, then one
    # shallow exact-commit fetch per module. Never fetch a moving branch or
    # execute/checkout any remote files. Blob SHA-1 and reviewed SHA-256 checks
    # remain in read_sources, shared with the original REST fixture tests.
    if repo is None:repo=repository_identity(ReadApi())
    require(repo.get('id')==REPO_ID and repo.get('full_name')==REPO and repo.get('private') is False,'external repository identity')
    require(hash_ok(lock['commit'],40) and hash_ok(lock['tree'],40),'external commit/tree identity')
    with tempfile.TemporaryDirectory(prefix='hooklab-modules-objects-') as temp:
        directory=Path(temp)
        object_git(directory,'init','--bare','--template=')
        object_git(directory,'fetch','--depth=1','--no-tags','--no-recurse-submodules','https://github.com/'+REPO+'.git',lock['commit'])
        return read_sources(GitObjects(directory,repo,lock),lock,module)


def read_sources(api,lock,module='merlin'):
    _,src,evidence,manifest=module_paths(module)
    repo=api.json('')
    require(repo.get('id')==REPO_ID and repo.get('full_name')==REPO and repo.get('private') is False,'external repository identity')
    commit=api.json('/git/commits/'+lock['commit'])
    require(commit.get('sha')==lock['commit'] and commit.get('tree',{}).get('sha')==lock['tree'],'external commit/tree mismatch')
    tree=api.json('/git/trees/'+lock['tree']+'?recursive=1')
    require(tree.get('sha')==lock['tree'] and tree.get('truncated') is False and isinstance(tree.get('tree'),list),'external tree inventory')
    rows={}
    for row in tree['tree']:
        name=row.get('path')
        require(isinstance(name,str) and name not in rows,'external tree path uniqueness')
        rows[name]=row
    selected={n for n,r in rows.items() if (n.startswith((src,evidence)) and r.get('type')!='tree') or n in (manifest,SDK_LOCK) or (module=='chatgpt' and n.startswith('modules/chatgpt/ui/') and r.get('type')!='tree')}
    require(selected==set(lock['files']),'external reviewed file inventory changed')
    result={}
    for name,expected in sorted(lock['files'].items()):
        row=rows[name];blob=row.get('sha')
        require(row.get('type')=='blob' and row.get('mode')=='100644' and hash_ok(blob,40)
                and positive(row.get('size')) and row['size']<=512*1024,'external nonregular or oversized file')
        doc=api.json('/git/blobs/'+blob)
        require(doc.get('sha')==blob and doc.get('encoding')=='base64' and doc.get('size')==row['size'] and isinstance(doc.get('content'),str),
                'external blob metadata mismatch')
        raw=base64.b64decode(''.join(doc['content'].splitlines()),validate=True)
        require(len(raw)==row['size'] and sha1_blob(raw)==blob and digest(raw)==expected,'external blob bytes mismatch')
        result[name]=raw
    return result


def validate_inputs(files,lock,root=ROOT,module='merlin'):
    _,_,_,manifest_path=module_paths(module)
    verify_mirror(lock,root,module)
    require({k:digest(v) for k,v in files.items()}==lock['files'],'external source digest mismatch')
    manifest=sdk.strict(files[manifest_path])
    require(manifest==modules.manifest(module,root=root),'external module manifest or compatibility mismatch')
    require(digest(json.dumps(manifest,sort_keys=True,separators=(',',':')).encode())==lock['receipt']['files']['manifest.json'],
            'qualified module manifest bytes mismatch')
    reviewed=sdk.strict(files[SDK_LOCK]);r=lock['receipt']
    require(files[SDK_LOCK]==sdk.canonical(reviewed) and reviewed['repository']==sdk.REPO
            and reviewed['source_sha']==r['host_commit'] and reviewed['source_tree']==r['host_tree']
            and reviewed['archive_sha256']==r['sdk_archive_sha256'] and reviewed['version']==r['sdk_distribution_version']
            and reviewed['sdk_version']==r['sdk_version'] and reviewed['api']==r['api'],'external SDK lock mismatch')
    if module=='chatgpt':
        require(sdk.has_ui_api(reviewed['version']) and digest(files[ui_paths(module)[1]])==r['files']['ui-resources.json'],'external UI resource receipt mismatch')
        provider=files[ui_paths(module)[0]].decode('utf-8');require(re.findall(r'^\s*package\s+([^;]+);',provider,re.MULTILINE)==['com.mikeyphw.hooklab.moduleui.chatgpt'],'external UI namespace mismatch')
        require(all(i.startswith(('java.','android.','com.mikeyphw.hooklab.sdk.','com.mikeyphw.hooklab.moduleui.chatgpt.')) or i=='com.mikeyphw.hooklab.packs.ModuleUiProvider' for i in re.findall(r'^\s*import\s+(?:static\s+)?([^;]+);',provider,re.MULTILINE)),'external UI dependency refused')
    return reviewed


def sdk_members(lock):
    require(sdk.matches(sdk.SEMVER,lock.get('version')) and positive(lock.get('archive_size'))
            and lock['archive_size']<=sdk.MAX_ARCHIVE,'SDK acquisition identity')
    url='https://github.com/'+sdk.REPO+'/releases/download/hooklab-sdk-v'+lock['version']+'/hooklab-sdk-v'+lock['version']+'.zip'
    try:
        with urllib.request.build_opener(PublicReleaseRedirect()).open(url,timeout=30) as response:
            require(response.status==200,'SDK release response refused')
            raw=response.read(lock['archive_size']+1)
    except (OSError,urllib.error.URLError):
        raise ValueError('public SDK acquisition failed') from None
    return sdk.verify_bytes(raw,lock)

def sdk_bytes(lock):
    return sdk_members(lock)[sdk.JARS[0]]


def verify_dex(path,lock=None,module='merlin',role='runtime'):
    lock=load_lock(module=module) if lock is None else lock
    require(role=='runtime' or role=='ui' and module=='chatgpt','unreviewed external DEX role')
    size='dex_size' if role=='runtime' else 'ui_dex_size'; name='classes.dex' if role=='runtime' else 'ui.dex'
    require(path.is_file() and not path.is_symlink() and path.stat().st_size==lock[size]
            and digest(path.read_bytes())==lock['receipt']['files'][name],'external '+{'merlin':'Merlin','obtainx':'ObtainX','chatgpt':'ChatGPT'}[module]+' qualified DEX mismatch')

def verify_ui_resources(path,lock):
    require(path.is_file() and not path.is_symlink() and digest(path.read_bytes())==lock['receipt']['files']['ui-resources.json'],'external ChatGPT qualified UI resources mismatch')


def build(home,android,d8,root=ROOT,module='merlin',repo=None):
    """Reproduce the already qualified external DEX; no host source fallback."""
    _,source_prefix,_,_=module_paths(module)
    lock=load_lock(root,module)
    files=read_reviewed_sources(lock,module,repo)
    reviewed=validate_inputs(files,lock,root,module)
    binary=sdk_members(reviewed) if module=='chatgpt' else None
    if binary is not None:require(binary[sdk.UI_MEMBER]==(root/sdk.UI_SOURCE).read_bytes(),'host UI ABI differs from reviewed SDK')
    jar=home/'external-sdk.jar';jar.write_bytes(binary[sdk.JARS[0]] if binary is not None else sdk_bytes(reviewed))
    external_root=home/'external-source';src=external_root/source_prefix;src.mkdir(parents=True);classes=home/'external-classes';classes.mkdir();out=home/'external-dex';out.mkdir()
    sources=[]
    for name,raw in sorted(files.items()):
        if name.startswith(source_prefix):
            p=src/Path(name).name;p.write_bytes(raw);sources.append(p)
    require(set(modules.direct_sources(module,external_root))=={p.name for p in sources},'external Java boundary mismatch')
    def run(*args):
        subprocess.run([str(x) for x in args],check=True,timeout=180)
    run('javac','--release','17','-encoding','UTF-8','-proc:none','-sourcepath','','-classpath',
        os.pathsep.join(map(str,(android,jar))),'-d',classes,*sources)
    payload=home/'external-payload.jar';run('jar','--create','--file',payload,'-C',classes,'.')
    run(d8,'--release','--min-api','29','--lib',android,'--classpath',jar,'--output',out,payload)
    require({p.name for p in out.iterdir()}=={'classes.dex'},'external module DEX inventory')
    path=out/'classes.dex';verify_dex(path,lock,module)
    if module=='chatgpt':
        ui=external_root/'modules/chatgpt/ui';ui.mkdir(parents=True)
        for name in ui_paths(module):(ui/Path(name).name).write_bytes(files[name])
        abi=home/'ModuleUiProvider.java';abi.write_bytes(binary[sdk.UI_MEMBER]);api=home/'external-ui-api';api.mkdir();api_jar=home/'external-ui-api.jar';ui_classes=home/'external-ui-classes';ui_classes.mkdir();ui_jar=home/'external-ui.jar';ui_dex=home/'external-ui-dex';ui_dex.mkdir()
        run('javac','--release','17','-encoding','UTF-8','-proc:none','-sourcepath','','-classpath',os.pathsep.join(map(str,(android,jar))),'-d',api,abi)
        run('jar','--create','--file',api_jar,'-C',api,'.')
        run('javac','--release','17','-encoding','UTF-8','-proc:none','-sourcepath','','-classpath',os.pathsep.join(map(str,(android,jar,api_jar))),'-d',ui_classes,ui/'Provider.java')
        run('jar','--create','--file',ui_jar,'-C',ui_classes,'.')
        run(d8,'--release','--min-api','29','--lib',android,'--classpath',jar,'--classpath',api_jar,'--output',ui_dex,ui_jar)
        require({p.name for p in ui_dex.iterdir()}=={'classes.dex'},'external UI DEX inventory')
        verify_dex(ui_dex/'classes.dex',lock,module,'ui');verify_ui_resources(ui/'resources.json',lock)
    require(load_lock(root,module)==lock,'external source lock changed')
    print({'merlin':'SEP03_EXTERNAL_MERLIN','obtainx':'SEP04_EXTERNAL_OBTAINX','chatgpt':'SEP05_EXTERNAL_CHATGPT'}[module]+'_DEX_VERIFIED sha256='+lock['receipt']['files']['classes.dex'],flush=True)
    return path
