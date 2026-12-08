"""Positive, exact-tree boundary for external runtime-only packs.
Unrecognized content and changes to shared code remain full qualification.
"""
import hashlib
import re

CATALOG = 'runtime/src/main/resources/META-INF/hooklab/pack-catalog.json'
REGISTRY = 'runtime/src/main/resources/META-INF/hooklab/builtin-registry.json'
SCOPE = 'app/src/main/resources/META-INF/xposed/scope.list'
MANIFEST = 'app/src/main/AndroidManifest.xml'
METADATA = {CATALOG, REGISTRY, SCOPE, MANIFEST}
MODULE = r'[a-z][a-z0-9_]{0,63}'
# Preserve the original reviewed fixtures; future pack-owned fixtures live under
# modules/<id>/tests. Do not grant arbitrary scripts/qa Java files this boundary.
LEGACY_PACK_FIXTURES = {
    'scripts/qa/MerlinDetectionChecks.java': 'merlin',
    'scripts/qa/MerlinHookChecks.java': 'merlin',
}
JAVA = r'[A-Za-z_$][A-Za-z0-9_$]*\.java'


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def direct(definition):
    return (definition['source'] == 'direct' and definition['builtin_fallback'] is False
            and definition['ui'] is False and definition['ui_allowed'] is False
            and definition['configuration'] is None and 'icon' not in definition)


def read(root, tree, path):
    from qualification import git
    mode, kind, blob = tree[path]
    if (mode, kind) != ('100644', 'blob'):
        raise ValueError('nonregular pack boundary')
    raw = git(root, 'cat-file', 'blob', blob, raw=True)
    if len(raw) > 1024 * 1024:
        raise ValueError('oversized pack boundary')
    return raw


def additive(old, new):
    """Existing rows and ordering must remain byte-equivalent as JSON values."""
    if len(new) < len(old) or new[:len(old)] != old:
        raise ValueError('nonadditive roster')
    return new[len(old):]


def registration(root, before, after, old, new, old_registry, new_registry):
    """Only additive external-only roster admission; no existing policy edits."""
    old_packs, new_packs = old['packs'], new['packs']
    added = set(new_packs) - set(old_packs)
    if any(new_packs.get(k) != v for k, v in old_packs.items()):
        return set()
    if any(not direct(new_packs[k]) for k in added):
        return set()
    if {k:v for k,v in old.items() if k not in ('packs','retired_generations')} != {k:v for k,v in new.items() if k not in ('packs','retired_generations')}:
        return set()
    if {k:v for k,v in old_registry.items() if k not in ('modules','hooks')} != {k:v for k,v in new_registry.items() if k not in ('modules','hooks')}:
        return set()
    modules = additive(old_registry['modules'], new_registry['modules'])
    hooks = additive(old_registry['hooks'], new_registry['hooks'])
    affected = {h['module'] for h in hooks}
    if ({m['id'] for m in modules} != added or len(modules) != len(added)
            or not affected or not added <= affected
            or any(k not in new_packs or not direct(new_packs[k]) for k in affected)):
        return set()
    if len({h['id'] for h in new_registry['hooks']}) != len(new_registry['hooks']):
        return set()
    old_generation = digest((digest(read(root,before,REGISTRY))+'\n'+digest(read(root,before,CATALOG))+'\n').encode('ascii'))
    retired = dict(old['retired_generations'])
    retired[old_generation] = sorted(h['id'] for h in old_registry['hooks'] if h['module'] in old_packs)
    if retired != new['retired_generations']:
        return set()
    old_hosts = list(dict.fromkeys(h['package'] for h in old_registry['hooks']))
    new_hosts = list(dict.fromkeys(h['package'] for h in new_registry['hooks']))
    added_hosts = additive(old_hosts,new_hosts)
    if any(not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z][A-Za-z0-9_]*)+',host) for host in added_hosts):
        return set()
    # Exact scope and manifest query-only change; permissions, components and
    # unrelated visibility changes cannot be hidden by pack registration.
    def scope(hosts):return ('\n'.join(hosts)+'\n').encode()
    if read(root,before,SCOPE)!=scope(old_hosts) or read(root,after,SCOPE)!=scope(new_hosts):
        return set()
    def query(host):return ('        <package android:name="'+host+'" />\n').encode()
    orig=read(root,before,MANIFEST); expected=orig
    if added_hosts:
        anchor=query(old_hosts[-1]);
        if orig.count(anchor)!=1:return set()
        expected=orig.replace(anchor,anchor+b''.join(query(host) for host in added_hosts))
    if read(root,after,MANIFEST)!=expected:return set()
    return affected


def boundaries(root, before, after, changes):
    from qualification import strict_json
    try:
        old = strict_json(read(root,before,CATALOG)); new = strict_json(read(root,after,CATALOG))
        old_registry = strict_json(read(root,before,REGISTRY)); new_registry = strict_json(read(root,after,REGISTRY))
        if old['schema']!='hooklab.reviewed.pack.catalog.v1' or new['schema']!=old['schema']:
            return {}
        if old_registry['schema']!='hooklab.builtin.registry.v1' or new_registry['schema']!=old_registry['schema']:
            return {}
        metadata_changed = any(before.get(p)!=after.get(p) for p in METADATA)
        added = registration(root,before,after,old,new,old_registry,new_registry) if metadata_changed else set()
        if metadata_changed and not added:
            return {}
        stable = {k for k,v in old['packs'].items() if new['packs'].get(k)==v and direct(v)}
        eligible = stable | added
        result = {}
        for row in changes:
            path = row['path']
            if row['change'] not in ('A','M') or tuple(row['after'][:2])!=('100644','blob') or (row['before'] and tuple(row['before'][:2])!=('100644','blob')):
                continue
            if path in METADATA and added:
                result[path]='registration';continue
            match=re.fullmatch(r'modules/('+MODULE+r')/(?:src/'+JAVA+r'|evidence/[A-Za-z0-9_.-]+\.json|tests/'+JAVA+r')',path)
            if not match:match=re.fullmatch(r'scripts/qa/test_('+MODULE+r')_pack\.py',path)
            module = match[1] if match else LEGACY_PACK_FIXTURES.get(path)
            if module not in eligible:continue
            # A concrete source-test driver and entry point must exist; source
            # contracts and hosted ART then verify the complete reviewed roster.
            required=(f'modules/{module}/src/Entrypoint.java',f'scripts/qa/test_{module}_pack.py')
            if not all(after.get(p,())[:2]==('100644','blob') for p in required):continue
            result[path]='registration' if module in added else 'pack'
        if added and any(after.get(f'modules/{m}/src/Entrypoint.java',())[:2]!=('100644','blob') or after.get(f'scripts/qa/test_{m}_pack.py',())[:2]!=('100644','blob') for m in added):return {}
        return result
    except (KeyError, ValueError, TypeError, IndexError, AttributeError):
        return {}
