"""Explicit per-process footprint ceilings, not whole-machine RAM measurements."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def case_profile(spec,execution_profile):
 profiles=spec.get('memory_profile_by_profile',{})
 if execution_profile in profiles:return profiles[execution_profile]
 return spec.get('memory_profile')

def resolve(name,platform,stack=None,request=None):
 profiles=json.loads((ROOT/'targets/memory-profiles.json').read_text())
 if name and name not in profiles:raise ValueError('unknown memory profile: '+name)
 profile=profiles.get(name,{})
 if profile and platform!=profile['platform']:raise ValueError(name+' requires '+profile['platform']+' sysroot')
 return dict(name=name,supervisor_memory_request_bytes=profile.get('supervisor_memory_request_bytes',4096),stack_bytes=stack if stack is not None else profile.get('stack_bytes',6144),
  memory_request_bytes=request if request is not None else profile.get('memory_request_bytes',8192),
  footprint_limit_bytes=profile.get('footprint_limit_bytes'))
def footprint(raw,limit=None):
 if len(raw)<13 or raw[:2]!=b'\x87\xcd':raise ValueError('invalid OS-9 module header')
 size=int.from_bytes(raw[2:4],'big');data=int.from_bytes(raw[11:13],'big')
 if size!=len(raw):raise ValueError('OS-9 module length mismatch')
 rounded=lambda n:(n+255)&~255
 total=rounded(size)+rounded(data)
 result=dict(module_bytes=size,declared_data_bytes=data,module_pages_bytes=rounded(size),data_pages_bytes=rounded(data),footprint_bytes=total,limit_bytes=limit)
 if limit is not None and total>limit:raise ValueError(f'OS-9 memory profile exceeded: module {size} + declared data {data}, page-rounded {total} > {limit} bytes; reduce dependencies or buffers (kernel and disk buffers need additional RAM)')
 return result
