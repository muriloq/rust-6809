#[inline(never)]
#[unsafe(export_name="kernel_run")]
pub extern "C" fn run(a:u16,b:u16,c:u16)->u32 {
 let mut positions=[0u16;16];let mut velocities=[0i16;16];
 for i in 0..16 {positions[i]=a.wrapping_add((i as u16).wrapping_mul(257));velocities[i]=b.wrapping_sub((i as u16).wrapping_mul(31)) as i16;}
 let dt=((c>>3)&31) as i32;
 for _ in 0..(c&7) {for i in 0..16 {let delta=(velocities[i] as i32*dt)/256;positions[i]=positions[i].wrapping_add(delta as u16);}}
 let index=(((c>>8)&7)*2) as usize;
 ((positions[index] as u32)<<16)|positions[index+1] as u32
}
