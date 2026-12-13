"""Independent arithmetic/algorithm oracles for combination and kernel fixtures.

Expected literals are committed in cases.json. This module audits, not rewrites,
those expectations. Sorting uses Python's sort; sieve uses trial division.
"""
import json
from pathlib import Path

MASK=65535

def signed(x,width=16):
    return x-(1<<width) if x&(1<<(width-1)) else x

def rol(x,n,w=16):
    n%=w
    return ((x<<n)|(x>>(w-n)))&((1<<w)-1)

def truncdiv(x,y):
    return (-1 if (x<0)!=(y<0) else 1)*(abs(x)//abs(y))

def expected(name,a,b,c):
    if name=='abi_many_arguments':
        x=((a&255)+(b<<8)+(a<<16|c))&0xffffffff
        x^=((a^b^c)<<16)|(a^c)
        x=(x+((a&255)<<24|((b>>8)&255)<<16|(c&255)<<8|(b>>8)))&0xffffffff
        x=((x^(c<<16|b))+(c&255)+((a+b)&MASK))&0xffffffff
        words=[a,b,c,a^b,b^c,a^c,(a+c)&MASK,(b-c)&MASK]
        w=0
        for v in words:w^=v
        return x^(w<<8)
    if name=='abi_aggregate_matrix':return ([1,2,3,4,5,7,8,9][c&7]<<16)|0x600d
    if name=='abi_recursion':
        def rec(x,y,d):
            child=(x<<16|y) if d==0 else rec((y+d)&MASK,rol(x,3)^y,d-1)
            return ((rol(child,3,32)+(x<<16|y))&0xffffffff)^d
        return rec(a,b,c&7)
    if name=='abi_indirect_nested':
        def op(i,x,y):return [(x+y)&MASK,rol(x,3)^y,rol((x-y)&MASK,1)][i]
        x,y,z=a,b,a^b^0xa55a
        for i in range(c&15):
            f,g=(x^i)%3,(y^i)%3
            keep=rol((x+z)&MASK,5)
            out=op(f,op(g,x,y),(y+0x101)&MASK)
            x,y,z=y^keep,(out+z)&MASK,rol(z,1)^out
        return x<<16|(y^z)
    if name=='flow_multi_join':
        w,x,y,z=a,b,a^b,(a+b)&MASK
        for i in range(c&15):
            k=(w^i)&3
            if k==0:w,x,y,z=x,y,z,w
            elif k==1:w,x=(w+y)&MASK,x^z
            elif k==2:x,z,y=z,x,rol(y,3)
            else:w,y,z=y,w,(z-x)&MASK
            x=(x+(i^0x101))&MASK;z^=rol(w,1)
        return (w^y)<<16|(x^z)
    if name=='flow_nested_break_continue':
        x,y=a,b
        for i in range(c&15):
            if (i^a)&3==0:continue
            for j in range(8):
                if (j^b)&7==3:break
                if (i+j)&3==1:continue
                x=(x+(i*17^j))&MASK;y=rol(y,1)^x
                if c&0x100 and y&15==7:return x<<16|y
            if x&31==19:break
        return x<<16|y
    if name=='flow_call_between_compare_use':
        flags=[a<b,a==b,a>b,signed(a)<signed(b),a==b,signed(a)>signed(b)]
        return c<<16|sum(int(flag)<<i for i,flag in enumerate(flags))
    if name=='memory_unaligned':return 0
    if name=='arith_checked_matrix':
        k=c%12
        if k<9:
            v=[a+b,a-b,a*b][k%3];bad=not 0<=v<=MASK
            if k<3:return (v&MASK)|(int(bad)<<16)
            if k<6:return min(MASK,max(0,v))
            return 65536 if bad else v
        x,y=signed(a),signed(b)
        return min(32767,max(-32768,[x+y,x-y,x*y][k-9]))&MASK
    if name=='arith_signed_division':
        x,y=signed(a),signed(b)
        if not y or (x==-32768 and y==-1):return 0xffffffff
        q=truncdiv(x,y);r=x-q*y
        return (q&MASK)<<16|(r&MASK)
    if name=='arith_wide_matrix':
        x,y,n,k=a<<16|b,b<<16|a,c&31,(c>>5)&7
        return [(x+y)&0xffffffff,(x-y)&0xffffffff,(x*y)&0xffffffff,
                (x<<n)&0xffffffff,x>>n,(signed(x,32)>>n)&0xffffffff,x//(y|1),x%(y|1)][k]
    if name=='kernel_insertion_sort':
        n=b%17;data=[];state=a
        for i in range(n):
            state=(state*25173+13849)&MASK
            data.append([state,i,n-i,state&3][c&3])
        data=sorted(data)+[0xdead]*(16-n);index=((c>>4)&7)*2
        return data[index]<<16|data[index+1]
    if name=='kernel_sieve':
        limit=32+a%225
        primes=[v for v in range(2,limit) if all(v%d for d in range(2,int(v**0.5)+1))]
        return len(primes)<<16|(sum(primes)^b)
    if name=='kernel_fixed_point':
        positions=[(a+i*257)&MASK for i in range(16)]
        velocities=[signed((b-i*31)&MASK) for i in range(16)]
        for _ in range(c&7):
            positions=[(x+truncdiv(v*((c>>3)&31),256))&MASK for x,v in zip(positions,velocities)]
        index=((c>>8)&7)*2
        return positions[index]<<16|positions[index+1]
    if name=='kernel_bytecode':
        program=[(0,5),(1,3),(2,7),(3,2),(4,0)]
        x,y,z,ip=a,b,a^b,0
        for _ in range(c&63):
            op,arg=program[ip];nxt=(ip+1)%5
            if op==0:x=(x+arg)&MASK
            elif op==1:y^=(x+arg)&MASK
            elif op==2:x=rol(x,arg)
            elif op==3:
                if y&1:nxt=arg%5
            else:z=(z+(x^y)+b)&MASK;nxt=0
            ip=nxt
        return (x^z)<<16|y
    raise ValueError(name)

def audit():
    count=0
    for case in json.loads((Path(__file__).resolve().parents[1]/'cases.json').read_text()):
        if not set(case.get('groups',[]))&{'combinations','kernels'} or case['id']=='kernel_crc16':continue
        for v in case['vectors']:
            value=expected(case['id'],*v['input'])
            assert value==v['expected'],(case['id'],v,value)
            count+=1
    assert expected('kernel_sieve',224,0,0)==54<<16|6081
    return count

if __name__=='__main__':print('PASS',audit(),'combination/kernel literals')
