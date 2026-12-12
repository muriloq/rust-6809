#[inline(never)] fn sum(x:&[u16])->u32 {let mut s=0; for n in x {s+=*n as u32;} s}
pub fn run(a:u16,b:u16,c:u16)->u32 {let x=[a,b,7];sum(&x[..(c%4) as usize])}
