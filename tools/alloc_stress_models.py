"""Independent logical oracles for bounded allocator/collection workloads."""
MASK=65535
INPUTS=[[0,0,0],[255,1,1],[65535,1,7],[32768,32767,2],[43690,21845,6],[65535,65535,65535]]
def digest(values):
 result=0
 for value in values:result=(result*33+value)&0xffffffff
 return result
def oom_vec(a,b,c):return digest([((a+i)&MASK)^b for i in range(8)]+[c])
def oom_string(a,b,c):return digest([65+(a&15),195,169,206,187,97+(b&15),48+c%10])
def oom_deque(a,b,c):return digest([((a+i)&MASK)^b for i in range(3,8)]+[(c+i)&MASK for i in range(3)])^(b<<16)^a
MODELS=dict(alloc_oom_vec=oom_vec,alloc_oom_string=oom_string,alloc_oom_deque=oom_deque)

def case_spec(name,source,inputs=INPUTS):
 return dict(id=name,source=source,targets=['host','decb','os9'],requires=['runtime_library','alloc'],
  compact_lto=True,optimized_panic_adapter=True,native_adapter_opt='z',runtime_optimizations={'decb':'z','os9':'z'},
  rust_verifier='tests/adapters/alloc_verifier.rs',verifier_runtime=True,
  native_probes=['tests/adapters/alloc_resource.c','tests/adapters/std_resource.S'],
  native_link_args=['-Wl,--wrap=rust_entry'],
  vectors=[dict(input=v,expected=MODELS[name](*v))for v in inputs])
def exhaust(a,b,c):return digest([((a+i)&255)^((b+j)&255)for i in range(8)for j in range(64)])^c
def fragmentation(a,b,c):return digest([(step*3+(r&7))%8^r for r in range(128+(c&3)*64)for step in range(8)])^a^(b<<16)
def churn(a,b,c):return digest([((((a+r+i)&MASK)^b)+c)&MASK ^ (65+((((a+r+i)&MASK)^b)&15))for r in range(256+(c&3)*32)for i in range(4)])
MODELS.update(alloc_oom_exhaust=exhaust,alloc_fragmentation=fragmentation,alloc_churn=churn)
