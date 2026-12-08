"""Deterministic, reviewed source projection of existing implementations into independent DEX namespaces.
No Gradle/D8 invocation here. Original built-ins remain a compatibility path until explicit selection.
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
BASE='com.mikeyphw.hooklab'
MIGRATIONS={
 'obtainx':{'sources':('DroidifyHook','NeoStoreAction','NeoStoreHook','ObtainXBridge','ObtainXIds','SourcePolicy'),
            'install':{'neostore.obtainx.manual':'NeoStoreHook','droidify.obtainx.manual':'DroidifyHook'}},
 'chatgpt':{'sources':('AsyncCopyTrace','ChatGptCodeProbe','ChatGptTermuxHandoff','CodeBlockActionMatcher','CodeBlockProbeMatcher','CopyButtonCausalityTracker','TermuxOfferGate'),
            'install':{'chatgpt.codeblock.copy.probe':'ChatGptCodeProbe','chatgpt.codeblock.termux.handoff':'ChatGptTermuxHandoff'}}}
REPLACEMENTS={BASE+'.core.HookContext':BASE+'.sdk.PackHookContext',BASE+'.core.TweakDiagnostics':BASE+'.sdk.PackDiagnostics',
              'io.github.libxposed.api.XposedInterface':BASE+'.sdk.PackHookApi',BASE+'.termux.TermuxCommandPolicy':BASE+'.sdk.PackPreviewContract'}

CATALOG=Path('runtime/src/main/resources/META-INF/hooklab/pack-catalog.json')
REGISTRY=CATALOG.with_name('builtin-registry.json')

def strict(path):
    def pairs(rows):
        out={}
        for key,value in rows:
            if key in out:raise ValueError('duplicate catalog key: '+key)
            out[key]=value
        return out
    if not path.is_file() or path.is_symlink() or path.stat().st_size>65536:raise ValueError('catalog file refused')
    def invalid(value):raise ValueError('non-finite JSON constant: '+value)
    return json.loads(path.read_text(encoding='utf-8'),object_pairs_hook=pairs,parse_constant=invalid)

def definitions(root=ROOT):
    data=strict(root/CATALOG)
    if set(data)!={'schema','packs','retired_generations'} or data['schema']!='hooklab.reviewed.pack.catalog.v1' or not isinstance(data['packs'],dict):raise ValueError('catalog schema')
    packs=data['packs'];registry=strict(root/REGISTRY);known={m['id'] for m in registry['modules']}
    if not packs or len(packs)>32 or not set(packs)<=known:raise ValueError('catalog roster')
    for module,d in packs.items():
        required={'builtin_fallback','source','ui','ui_allowed','test_version','first_release','settings','configuration'}
        if not re.fullmatch('[a-z][a-z0-9_]{0,63}',module) or set(d) not in (required,required|{'icon'}):raise ValueError('catalog definition')
        if 'icon' in d:
            icon=d['icon']
            if not isinstance(icon,str) or not re.fullmatch(r'ic_pack_[a-z][a-z0-9_]{0,47}',icon):raise ValueError('catalog icon name')
            path=root/'app/src/main/res/drawable'/(icon+'.xml')
            if not path.is_file() or path.is_symlink():raise ValueError('reviewed pack icon missing')
        if type(d['builtin_fallback']) is not bool or type(d['ui']) is not bool or type(d['ui_allowed']) is not bool or d['ui'] and not d['ui_allowed']:raise ValueError('catalog flags')
        if d['source']!=('migration' if d['builtin_fallback'] else 'direct'):raise ValueError('catalog source kind')
        if d['source']=='migration' and module not in MIGRATIONS:raise ValueError('unreviewed migration')
        config=d['configuration']
        if config is not None:
            if not isinstance(config,dict) or not {'kind','hook','target','schema','fields'}<=set(config) or set(config)-{'kind','hook','target','schema','fields','readers'}:raise ValueError('catalog configuration shape')
            permitted={h['id'] for h in registry['hooks'] if h['module']==module and h['package']==config['target']}
            readers=config.get('readers',[])
            if not isinstance(readers,list) or any(not isinstance(v,str) for v in readers) or len(readers)>31 or len(set(readers))!=len(readers) or config['hook'] in readers or not ({config['hook']}|set(readers))<=permitted:raise ValueError('catalog configuration reader scope')
            if 'readers' in config and (config['kind']!='fields' or not readers):raise ValueError('catalog configuration readers')
        for v in (d['test_version'],d['first_release']):
            if not re.fullmatch(r'(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})',v):raise ValueError('catalog version')
    return packs

def roster(root=ROOT):
    registry=strict(root/REGISTRY);result={}
    for module,d in definitions(root).items():
        ids={h['id'] for h in registry['hooks'] if h['module']==module}
        if not ids:raise ValueError('empty module roster')
        if d['source']=='migration':
            if ids!=set(MIGRATIONS[module]['install']):raise ValueError('migration hook roster drift')
            result[module]=MIGRATIONS[module]
        else:result[module]={'install':dict.fromkeys(sorted(ids),'Entrypoint')}
    return result

ROSTER=roster()

def ui_modules(root=ROOT):return tuple(sorted(m for m,d in definitions(root).items() if d['ui']))

def direct_sources(module,root):
    source=root/'modules'/module/'src'
    if source.is_symlink() or not source.is_dir():raise ValueError('direct pack source directory refused')
    paths=sorted(source.iterdir());namespace=BASE+'.modules.'+module;output={}
    if not paths or len(paths)>128:raise ValueError('direct pack source inventory')
    for p in paths:
        if not p.is_file() or p.is_symlink() or not re.fullmatch(r'[A-Za-z_$][A-Za-z0-9_$]*\.java',p.name) or p.stat().st_size>512*1024:raise ValueError('direct pack source refused')
        data=p.read_text(encoding='utf-8')
        if re.findall(r'^\s*package\s+([^;]+);',data,re.MULTILINE)!=[namespace]:raise ValueError('direct pack namespace drift')
        for imp in re.findall(r'^\s*import\s+(?:static\s+)?([^;]+);',data,re.MULTILINE):
            if not imp.startswith(('java.','javax.crypto.','android.',BASE+'.sdk.',namespace+'.')):raise ValueError('unreviewed direct pack dependency: '+imp)
        if 'io.github.libxposed' in data or BASE+'.core.' in data:raise ValueError('raw framework/core dependency')
        output[p.name]=data
    if 'Entrypoint.java' not in output:raise ValueError('direct pack entrypoint missing')
    return output

def project(module,root=ROOT):
    reviewed=roster(root)
    if module not in reviewed:raise ValueError('unknown pack module')
    if definitions(root)[module]['source']=='direct':return direct_sources(module,root)
    src=root/'app/src/main/java'/Path(*BASE.split('.'))/module
    actual={p.stem for p in src.glob('*.java')}
    if actual!=set(reviewed[module]['sources']):raise ValueError('review migration source inventory drift: '+module)
    namespace=BASE+'.modules.'+module; output={}
    for name in reviewed[module]['sources']:
        p=src/(name+'.java')
        if not p.is_file() or p.is_symlink():raise ValueError('unsafe migration source')
        s=p.read_text()
        if s.count('package '+BASE+'.'+module+';')!=1:raise ValueError('source namespace drift')
        s=s.replace('package '+BASE+'.'+module+';','package '+namespace+';')
        for old,new in REPLACEMENTS.items():
            if 'import '+old+';' in s:
                s=s.replace('import '+old+';','import '+new+';')
                s=re.sub(r'\b'+re.escape(old.rsplit('.',1)[-1])+r'\b',new.rsplit('.',1)[-1],s)
        s=s.replace('import '+BASE+'.core.VerboseLogs;\n','')
        # Code loaded from a pack may call only the SDK's parent-defined port.
        for imp in re.findall(r'^import ([^;]+);',s,re.MULTILINE):
            if not imp.startswith(('java.','javax.crypto.','android.',BASE+'.sdk.')):raise ValueError('unreviewed pack dependency: '+imp)
        if 'io.github.libxposed' in s or BASE+'.core.' in s:raise ValueError('raw framework/core dependency')
        # Parent-owned eligibility applies also to UI callbacks posted before revocation.
        guards={
          'NeoStoreHook':(('void poll(int token) {','if(!VerboseLogs.active()){stop();return;}'),('void tap(int token,Object shownRoute,SourcePolicy.Snapshot shown) {','if(!VerboseLogs.active())return;')),
          'ObtainXBridge':(('public static Outcome launch(Activity activity, SourcePolicy.Snapshot snapshot, String route) {','if(!VerboseLogs.active())return Outcome.LAUNCH_REFUSED;'),),
          'ChatGptTermuxHandoff':(('private static void openPreview(TermuxOfferGate b){','if(!VerboseLogs.active())return;'),('Object scope=a[0],c=a[1];','if(!VerboseLogs.active())return h.call(h.invoke3,delegate,scope,c,a[2]);')),
        }
        for marker,guard in guards.get(name,()):
            if s.count(marker)!=1:raise ValueError('reviewed callback boundary drift: '+name)
            else:s=s.replace(marker,marker+'\n            '+guard)
        output[name+'.java']=s
    installs='\n'.join('        if(context.settings.enabled("'+hook+'")){selected++; '+klass+'.install(host);}' for hook,klass in sorted(reviewed[module]['install'].items()))
    count=' + '.join('(context.settings.enabled("'+hook+'")?1:0)' for hook in sorted(reviewed[module]['install']))
    output['Entrypoint.java']=f'''package {namespace};
import {BASE}.sdk.HookSdk;
import {BASE}.sdk.PackHookContext;
import {BASE}.sdk.PackHookApi;
/** Independent reviewed migration of the same built-in implementation sources. */
public final class Entrypoint implements HookSdk.Entrypoint {{
    @Override public void install(HookSdk.Context context)throws Exception {{
        if(({count})!=1)throw new IllegalArgumentException("exactly one eligible hook required");
        PackHookContext host=context.packHost();
        VerboseLogs.bind(host.framework(PackHookApi.class));
        context.diagnostics.record(HookSdk.Event.INSTALL_STARTED);
        int selected=0;
{installs}
        if(selected!=1)throw new IllegalArgumentException("hook roster mismatch");
        context.diagnostics.record(HookSdk.Event.INSTALL_COMPLETED);
    }}
}}
'''
    events=sorted(set(re.findall(r'VerboseLogs\.Event\.([A-Z_]+)','\n'.join(output.values()))))
    # Pack-local static bridge points only to the parent-provided logger. No raw preference access.
    output['VerboseLogs.java']=f'''package {namespace};
import {BASE}.sdk.PackHookApi;
final class VerboseLogs {{
    enum Event {{ {','.join(events) if events else 'UNUSED'} }}
    private static volatile PackHookApi api;
    static void bind(PackHookApi value){{api=value;}}
    static void emit(Event event){{PackHookApi p=api;if(p!=null)p.verbose(event.name());}}
    static boolean active(){{PackHookApi p=api;return p!=null&&p.active();}}
}}
'''
    return output

def settings_schema(module,root=ROOT):
    config=definitions(root)[module]['configuration'];return 1 if config is None else config['schema']

def first_releases(root=ROOT):return {m:d['first_release'] for m,d in definitions(root).items()}

def manifest(module,version=None,root=ROOT):
    reviewed=roster(root)
    if version is None:version=definitions(root)[module]['test_version']
    registry=strict(root/REGISTRY)
    rows=[{k:r[k] for k in ('id','package','min_version','max_version')} for r in registry['hooks'] if r['module']==module]
    if {r['id'] for r in rows}!=set(reviewed[module]['install']):raise ValueError('migration manifest roster drift')
    return {'schema':'hooklab.module.manifest.v1','module_id':module,'version':version,'sdk_min':1,'sdk_max':1,'api':102,
            'entrypoint':BASE+'.modules.'+module+'.Entrypoint','hooks':sorted(rows,key=lambda r:r['id'])}

def main():
    p=argparse.ArgumentParser();p.add_argument('module',choices=ROSTER);p.add_argument('--out',type=Path,required=True);p.add_argument('--version');a=p.parse_args()
    try:
        if a.out.exists():raise ValueError('fresh output directory required')
        a.out.mkdir(parents=True);dest=a.out/'src';dest.mkdir()
        for name,data in project(a.module).items():(dest/name).write_text(data)
        (a.out/'manifest.json').write_text(json.dumps(manifest(a.module,a.version),sort_keys=True,separators=(',',':')))
        return 0
    except (ValueError,OSError) as e:print('MODULE_SOURCE_REFUSED',str(e),file=sys.stderr);return 2
if __name__=='__main__':raise SystemExit(main())
