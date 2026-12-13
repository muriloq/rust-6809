unsafe extern "C" { fn stress_observe(p:*mut u8); }
#[inline(never)]
fn recurse(a:u16,b:u16,depth:u16)->u32 {
 let mut local=[0u8;17];
 for i in 0..17 { local[i]=(a as u8).wrapping_add((i as u8).wrapping_mul(29)) ^ b as u8; }
 unsafe { stress_observe(local.as_mut_ptr()); }
 let child=if depth==0 { ((a as u32)<<16)|b as u32 } else { recurse(b.wrapping_add(depth),a.rotate_left(3)^b,depth-1) };
 unsafe { stress_observe(local.as_mut_ptr()); }
 for i in 0..17 { if local[i] != (a as u8).wrapping_add((i as u8).wrapping_mul(29)) ^ b as u8 {return 0xbadc0000|depth as u32;} }
 child.rotate_left(3).wrapping_add(((a as u32)<<16)|b as u32) ^ depth as u32
}
pub fn run(a:u16,b:u16,c:u16)->u32 {recurse(a,b,c&7)}
