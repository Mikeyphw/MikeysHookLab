"""Frozen route-to-reference candidate roster. No equivalence or approval inference."""
ROWS = (('home', 'VIS-024', 201, 'HookLab', False, True), ('hooks', 'VIS-002', 202, 'Hooks', False, True), ('by-app', 'VIS-003', 202, 'Hooks', False, True), ('group-detail', 'VIS-004', 202, 'Group details', True, True), ('hook-detail', 'VIS-005', 202, 'Hook configuration', True, True), ('diagnostics', 'VIS-006', 203, 'Diagnostics', False, True), ('connected-home', 'VIS-001', 201, 'HookLab', False, False), ('settings', 'VIS-015', 201, 'Settings', True, False), ('scope', 'VIS-016', 201, 'Scope & permissions', True, False), ('mcc', 'VIS-017', 0, 'Manual control', True, True), ('about', 'VIS-018', 201, 'About', True, False), ('help', 'VIS-019', 201, 'Help', True, False), ('privacy', 'VIS-020', 201, 'Privacy', True, False), ('light-home', 'VIS-021', 201, 'HookLab', False, False))
MAP={route:case for route,case,_,_,_,_ in ROWS}
NAV={route:menu for route,_,menu,_,_,_ in ROWS}
TITLE={route:title for route,_,_,title,_,_ in ROWS}
DEEP={route for route,_,_,_,deep,_ in ROWS if deep}
DISCONNECTED={route:offline for route,_,_,_,_,offline in ROWS}
THEME={route:('light' if route=='light-home' else 'dark') for route in MAP}

# Fixed resource labels only: no arbitrary text, file paths, or imported content.
BODY={'home': {'scope': {'label': 'Scope & permissions', 'reference_action': 'go', 'reference_argument': 'scope'}, 'browse': {'label': 'Browse hook groups', 'reference_action': 'root', 'reference_argument': 'hooks'}, 'diagnostics': {'label': 'Open diagnostics timeline', 'reference_action': 'root', 'reference_argument': 'diagnostics'}, 'readiness': {'label': 'Configuration readiness', 'reference_action': None, 'reference_argument': None}, 'recent': {'label': 'Latest imported diagnostic evidence', 'reference_action': 'latest', 'reference_argument': None}, 'groups': {'label': 'Groups', 'reference_action': None, 'reference_argument': None}, 'hooks-count': {'label': 'Hooks', 'reference_action': None, 'reference_argument': None}, 'apps-count': {'label': 'Target apps', 'reference_action': None, 'reference_argument': None}}, 'settings': {'theme': {'label': 'Theme', 'reference_action': 'theme', 'reference_argument': None}, 'dynamic': {'label': 'Material You colors', 'reference_action': 'dynamic', 'reference_argument': None}, 'scope': {'label': 'Scope & permissions', 'reference_action': 'go', 'reference_argument': 'scope'}, 'verbose': {'label': 'Verbose LSPosed logging', 'reference_action': 'verbose', 'reference_argument': None}, 'privacy': {'label': 'Privacy', 'reference_action': 'go', 'reference_argument': 'privacy'}, 'about': {'label': 'About', 'reference_action': 'go', 'reference_argument': 'about'}, 'help': {'label': 'Help and documentation', 'reference_action': 'go', 'reference_argument': 'help'}}, 'scope': {'summary': {'label': 'LSPosed target access', 'reference_action': None, 'reference_argument': None}, 'request': {'label': 'Request scope', 'reference_action': None, 'reference_argument': None}, 'remove': {'label': 'Remove scope', 'reference_action': None, 'reference_argument': None}}, 'mcc': {'inspect': {'label': 'Inspect local MCC balance (read-only)', 'reference_action': 'inspect', 'reference_argument': None}, 'confirm': {'label': 'Set local diamonds to 9', 'reference_action': 'mccconfirm', 'reference_argument': None}, 'root-inspect': {'label': 'Inspect root-service environment', 'reference_action': None, 'reference_argument': None}, 'status': {'label': 'Storage and operation status', 'reference_action': None, 'reference_argument': None}}, 'about': {'identity': {'label': 'Installed application identity', 'reference_action': None, 'reference_argument': None}, 'repository': {'label': 'Repository: Mikeyphw/MikeysHookLab', 'reference_action': None, 'reference_argument': None}, 'privacy': {'label': 'Privacy', 'reference_action': None, 'reference_argument': None}, 'help': {'label': 'Help and documentation', 'reference_action': 'go', 'reference_argument': 'help'}}, 'help': {'setup': {'label': 'Getting started', 'reference_action': 'helpitem', 'reference_argument': 'start'}, 'hooks': {'label': 'Browse hook configurations', 'reference_action': None, 'reference_argument': None}, 'logs': {'label': 'Diagnostics and capture', 'reference_action': 'helpitem', 'reference_argument': 'trouble'}, 'diagnostics': {'label': 'Inspect imported diagnostics', 'reference_action': None, 'reference_argument': None}, 'privacy': {'label': 'Privacy', 'reference_action': 'go', 'reference_argument': 'privacy'}, 'manual': {'label': 'MCC manual control', 'reference_action': 'go', 'reference_argument': 'mcc'}}, 'privacy': {'collection': {'label': 'Collection and source limits', 'reference_action': None, 'reference_argument': None}, 'retention': {'label': 'Retention', 'reference_action': None, 'reference_argument': None}, 'copy-export': {'label': 'Copy and export', 'reference_action': None, 'reference_argument': None}, 'framework-logs': {'label': 'Framework logging', 'reference_action': None, 'reference_argument': None}, 'diagnostics': {'label': 'Inspect imported diagnostics', 'reference_action': None, 'reference_argument': None}}, 'connected-home': {'scope': {'label': 'Scope & permissions', 'reference_action': 'go', 'reference_argument': 'scope'}, 'browse': {'label': 'Browse hook groups', 'reference_action': 'root', 'reference_argument': 'hooks'}, 'diagnostics': {'label': 'Open diagnostics timeline', 'reference_action': 'root', 'reference_argument': 'diagnostics'}, 'readiness': {'label': 'Configuration readiness', 'reference_action': None, 'reference_argument': None}, 'recent': {'label': 'Latest imported diagnostic evidence', 'reference_action': 'latest', 'reference_argument': None}, 'groups': {'label': 'Groups', 'reference_action': None, 'reference_argument': None}, 'hooks-count': {'label': 'Hooks', 'reference_action': None, 'reference_argument': None}, 'apps-count': {'label': 'Target apps', 'reference_action': None, 'reference_argument': None}}, 'light-home': {'scope': {'label': 'Scope & permissions', 'reference_action': 'go', 'reference_argument': 'scope'}, 'browse': {'label': 'Browse hook groups', 'reference_action': 'root', 'reference_argument': 'hooks'}, 'diagnostics': {'label': 'Open diagnostics timeline', 'reference_action': 'root', 'reference_argument': 'diagnostics'}, 'readiness': {'label': 'Configuration readiness', 'reference_action': None, 'reference_argument': None}, 'recent': {'label': 'Latest imported diagnostic evidence', 'reference_action': 'latest', 'reference_argument': None}, 'groups': {'label': 'Groups', 'reference_action': None, 'reference_argument': None}, 'hooks-count': {'label': 'Hooks', 'reference_action': None, 'reference_argument': None}, 'apps-count': {'label': 'Target apps', 'reference_action': None, 'reference_argument': None}}}

# Revalidate R02 routes after changing the shared R03 design system.
for route in ("hooks","by-app"):
    BODY[route]={k:{"label":v,"reference_action":None,"reference_argument":None} for k,v in (("groups","Groups"),("by-app","By app"))}
BODY["group-detail"]={k:{"label":v,"reference_action":None,"reference_argument":None} for k,v in (("hooks","Independent hooks"),("scope","Target app scope"),("evidence","Inspect filtered imported evidence"))}
BODY["hook-detail"]={k:{"label":v,"reference_action":None,"reference_argument":None} for k,v in (("identity","Hook identity and evidence"),("preference","Tweak preference"),("health","View hook health and provenance"),("evidence","Inspect filtered imported evidence"))}

# UX-M01 successor: frozen ROWS/MAP/NAV/TITLE/BODY are historical browser inputs.
# Preserve every old capture name while independently checking the actual native
# destinations. Do not assert equivalence between redesigned and legacy routes.
M01_SCHEMA='hooklab.uxm.m01-navigation.v1'
M01_LABELS={'home':'Home','modules':'Modules','apps':'Apps','settings':'Settings'}
M01_NAV={**NAV,'by-app':204,'group-detail':0,'hook-detail':204,'diagnostics':201,
         **{name:205 for name in ('settings','scope','about','help','privacy')}}
M01_TITLE={**TITLE,'hooks':'Modules','by-app':'Apps','group-detail':'ObtainX Integration'}
M01_DEEP=(DEEP-{'settings'})|{'diagnostics'}
M01_BODY={**BODY,'hooks':{k:{'label':v,'reference_action':None,'reference_argument':None} for k,v in (
    ('installed','Installed'),('enabled','Enabled'),('attention','Needs attention'),('updates','Updates'),('browse','Browse'))},
    'by-app':{'heading':{'label':'Apps','reference_action':None,'reference_argument':None}}}

# Keep historical navigation evidence verifiable. The new source has distinct tab labels.
M02_SCHEMA='hooklab.uxm.m02-navigation.v1'
M05_SCHEMA='hooklab.uxm.m05-navigation.v1'
M02_BODY={**M01_BODY,'group-detail':{k:{'label':v,'reference_action':None,'reference_argument':None} for k,v in (
    ('hooks','Independent hooks'),('scope','Apps'),('evidence','Activity'))},
    'hook-detail':{**M01_BODY['hook-detail'],'preference':{'label':'Activation','reference_action':None,'reference_argument':None}}}

def _source_bytes(source,root=None):
    import re
    import subprocess
    from pathlib import Path
    if not isinstance(source,str) or re.fullmatch('[0-9a-f]{40}',source) is None:
        raise ValueError('invalid native source identity')
    root=Path(root) if root else Path(__file__).resolve().parents[2]
    # Read the exact committed source, not mutable checkout contents or a reported flag.
    p=subprocess.run(['git','-C',str(root),'show',source+':scripts/qa/visual_routes.py'],check=False,capture_output=True,timeout=20)
    if p.returncode:
        raise ValueError('source-bound navigation schema unavailable')
    return p.stdout

def successor_source(source,root=None):
    return b"M01_SCHEMA='hooklab.uxm.m01-navigation.v1'" in _source_bytes(source,root)

def native_policy(g,route,require_source=False,root=None):
    schema=g.get('navigation_schema')
    if schema not in (None,M01_SCHEMA,M02_SCHEMA,M05_SCHEMA):raise ValueError('unknown native navigation schema')
    new=schema in (M01_SCHEMA,M02_SCHEMA,M05_SCHEMA)
    if require_source and successor_source(g['build_source'],root)!=new:
        raise ValueError('source-bound navigation schema drift')
    if require_source and new:
        source=_source_bytes(g['build_source'],root)
        expected=M05_SCHEMA if b"M05_SCHEMA='hooklab.uxm.m05-navigation.v1'" in source else M02_SCHEMA if b"M02_SCHEMA='hooklab.uxm.m02-navigation.v1'" in source else M01_SCHEMA
        if schema!=expected:raise ValueError('source-bound workspace schema drift')
    body=M02_BODY if schema in (M02_SCHEMA,M05_SCHEMA) else M01_BODY
    return (M01_NAV[route],M01_TITLE[route],route in M01_DEEP,M01_LABELS,body.get(route,{})) if new else (NAV[route],TITLE[route],route in DEEP,{'home':'Home','hooks':'Hooks','diagnostics':'Diagnostics'},BODY.get(route,{}))
