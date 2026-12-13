unsafe extern "C" {fn stress_clobber(p:*mut u8,n:u16,s:u16)->u16;}
pub fn run(a:u16,b:u16,c:u16)->u32 {
 let mut flags=[(a<b) as u8,(a==b) as u8,(a>b) as u8,((a as i16)<(b as i16)) as u8,((a as i16)==(b as i16)) as u8,((a as i16)>(b as i16)) as u8];
 unsafe {
  let p=flags.as_mut_ptr();
  let f0=core::ptr::read_volatile(p)!=0;let f1=core::ptr::read_volatile(p.add(1))!=0;
  let f2=core::ptr::read_volatile(p.add(2))!=0;let f3=core::ptr::read_volatile(p.add(3))!=0;
  let f4=core::ptr::read_volatile(p.add(4))!=0;let f5=core::ptr::read_volatile(p.add(5))!=0;
  let result=stress_clobber(p,6,c);
  ((result as u32)<<16)|(f0 as u32)|((f1 as u32)<<1)|((f2 as u32)<<2)|((f3 as u32)<<3)|((f4 as u32)<<4)|((f5 as u32)<<5)
 }
}
