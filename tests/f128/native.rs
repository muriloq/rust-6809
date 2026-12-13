#![feature(f128)]
#![cfg_attr(target_arch="mc6809",no_std)]
#![crate_type="lib"]
mod operations;

// Entry/byte transport is isolated from the shared arithmetic bodies.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn quad_operation(z:*mut u8,a:*const u8,b:*const u8,mode:u8)->u8 {
 if mode!=0 {return 0x80;}
 #[cfg(target_endian="big")]
 unsafe {
  let x=core::ptr::read_unaligned(a.cast::<f128>());
  let y=core::ptr::read_unaligned(b.cast::<f128>());
  core::ptr::write_unaligned(z.cast::<f128>(),operations::operation(x,y));
  return 0;
 }
 #[cfg(target_endian="little")]
 {
 let mut ab=[0u8;16];let mut bb=[0u8;16];let mut zb=[0u8;16];
 for i in 0..16 {
  let index=if cfg!(target_endian="big") {i} else {15-i};
  unsafe {ab[index]=a.add(i).read();bb[index]=b.add(i).read();}
 }
 unsafe {
  let x=core::ptr::read_unaligned(ab.as_ptr().cast::<f128>());
  let y=core::ptr::read_unaligned(bb.as_ptr().cast::<f128>());
  let result=operations::operation(x,y);
  core::ptr::write_unaligned(zb.as_mut_ptr().cast::<f128>(),result);
  for i in 0..16 {
   let index=if cfg!(target_endian="big") {i} else {15-i};
   z.add(i).write(zb[index]);
  }
 }
 0
 }
}

#[cfg(target_arch="mc6809")]
#[panic_handler]
fn panic(_: &core::panic::PanicInfo)->! {
 quad_panic()
}
#[cfg(target_arch="mc6809")]
#[unsafe(no_mangle)]
pub extern "C" fn quad_panic()->! {
 unsafe {core::ptr::write_volatile(0x3e00 as *mut u16,0xdead);}
 loop {core::hint::spin_loop();}
}
