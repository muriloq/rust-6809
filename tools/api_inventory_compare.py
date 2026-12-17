"""Namespace-aware public API compatibility checks between compiler inventories."""
import hashlib,json,re

def normalize_metadata(text):
    # DefIndex/CrateNum and private impl sequence are compiler bookkeeping.
    # Keep DefPath, type spelling, region binder indices and all constraints.
    return re.sub(r'\{impl#\d+\}', '{impl}', re.sub(r'DefId\(\d+:\d+ ~ ', 'DefId(', text))

def fingerprint(rows,namespace):
    grouped={}
    for row in rows:
        if row.get('hidden')or not row['path'].startswith('std::'):continue
        key=row['path']+'|'+namespace(row['kind'])
        grouped.setdefault(key,set()).add((row['kind'],normalize_metadata(row.get('signature','')),normalize_metadata(row.get('constraints',''))))
    return {key:hashlib.sha256(json.dumps(sorted(values),separators=(',',':')).encode()).hexdigest()for key,values in sorted(grouped.items())}

def compare(old,new):
    return dict(removed=sorted(old.keys()-new.keys()),added=sorted(new.keys()-old.keys()),
                changed=sorted(k for k in old.keys()&new.keys()if old[k]!=new[k]))

def normalize_source_signature(text):
    # Syntax comparison only. Never infer semantic compatibility from spelling.
    return ''.join(text.split())

def eval_cfg(expr,cfg):
    """Three-valued evaluation of rustc-parsed cfg metadata, never Rust text."""
    if 'atom'in expr:
        name=expr['atom'];value=expr['value']
        if name.startswith('target_')or name in ('unix','windows','test','doc','docsrs'):
            return (name,value)in cfg
        return None # library features and custom std build flags remain unknown
    values=[eval_cfg(v,cfg)for v in expr['args']]
    if expr['op']=='not':return not values[0]if len(values)==1 and values[0]is not None else None
    if expr['op']=='all':return False if False in values else None if None in values else True
    if expr['op']=='any':return True if True in values else None if None in values else False
    return None
