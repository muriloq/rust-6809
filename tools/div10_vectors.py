"""Independent integer oracles and bounded fixed-width division corpora."""
import random
MASK=(1<<64)-1

def digit(n):
    q=min(255,((n>>8)*205+(((n&255)*205)>>8))>>3)
    r=n-10*q
    if r<0:q-=1;r+=10
    return q,r

def vectors():
    values={0,1,9,10,11,MASK,1<<63,0xaaaaaaaaaaaaaaaa,0x5555555555555555}
    for bit in range(64):
        for delta in [-1,0,1]:
            n=(1<<bit)+delta
            if 0<=n<=MASK:values.add(n)
    rng=random.Random(680910)
    values.update(rng.getrandbits(64) for _ in range(256))
    cases=[(n,10,n//10) for n in sorted(values)]
    for n in [0,1,0xff,0xffff,0xffffffff,1<<63,MASK]:
        for d in [1,2,3,7,9,11,255,256,65535,0x100000001,1<<63,MASK]:cases.append((n,d,n//d))
    return cases

def render():
    cases=vectors()
    source='// Python integer oracle; all 64 quotient bits are checked.\n#[macro_use]mod support;\n'
    source+='static SMALL:[u8;2560]=['+','.join(str(n//10) for n in range(2560))+'];\n'
    source+='const CASES:&[(u64,u64,u64)]=&[\n'+''.join(f'({n}u64,{d}u64,{q}u64),\n' for n,d,q in cases)+'];\n'
    source+='''#[inline(never)]
fn divide(n:u64,d:u64)->u64{n/d}
fn main(){let offset=(support::input() as usize).wrapping_sub(75);
 for i in 0..2560 {let n=(i+offset)%2560;assert_eq!(divide(n as u64,10),SMALL[n] as u64);}
 for i in 0..CASES.len(){let(n,d,want)=CASES[(i+offset)%CASES.len()];let q=divide(n,d);assert_eq!(q,want);
  if d==10{assert_eq!(support::div10_probe(n),want);}
 }
 support::done("arith_u64_div10");}
'''
    return source
