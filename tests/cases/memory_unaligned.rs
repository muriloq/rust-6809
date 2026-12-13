unsafe extern "C" {fn stress_observe(p:*mut u8);}
#[repr(C)] struct Buffer {before:[u8;8],data:[u8;24],after:[u8;8]}
pub fn run(a:u16,b:u16,c:u16)->u32 {
 let mut buf=Buffer{before:[0xa5;8],data:[0;24],after:[0x5a;8]};
 for i in 0..24 {buf.data[i]=(i as u8).wrapping_mul(37)^c as u8;}
 let word=((a as u32)<<16)|b as u32;
 unsafe {
  let p=buf.data.as_mut_ptr();
  core::ptr::write_unaligned(p.add(1).cast::<u16>(),a);
  core::ptr::write_unaligned(p.add(7).cast::<u32>(),word);
  stress_observe(p);
  if core::ptr::read_unaligned(p.add(1).cast::<u16>())!=a || core::ptr::read_unaligned(p.add(7).cast::<u32>())!=word {return 1;}
  for i in 0..24 {
   let expected=if i>=1&&i<3 {a.to_ne_bytes()[i-1]} else if i>=7&&i<11 {word.to_ne_bytes()[i-7]} else {(i as u8).wrapping_mul(37)^c as u8};
   if core::ptr::read_volatile(p.add(i))!=expected {return (i+2) as u32;}
  }
 }
 if buf.before!=[0xa5;8] || buf.after!=[0x5a;8] {return 0xffff;}
 0
}
