use coco_runtime::atomic::{AtomicU32,Ordering::*};
#[cfg(target_arch="mc6809")]unsafe extern "C"{fn coco_test_restore_masks(mask:u8);}
pub fn run(a:u16,b:u16,_:u16)->u32{
 let x=AtomicU32::new(((a as u32)<<16)|b as u32);
 #[cfg(target_arch="mc6809")]{
 use coco_runtime::critical;
 let original=critical::masks();let mut error=0;
 for mask in [0,16,64,80]{
  unsafe{coco_test_restore_masks(mask)};
  x.fetch_add(1,SeqCst);if critical::masks()!=mask as u8{error=2;break;}
  let ok=critical::with(|_|{let _=x.compare_exchange(x.load(Acquire),7,AcqRel,Acquire);critical::masks()==0x50});
  if !ok||critical::masks()!=mask as u8{error=3;break;}
 }
 unsafe{coco_test_restore_masks(original)};if error!=0{return error;}
 }
 #[cfg(not(target_arch="mc6809"))]{x.fetch_add(1,SeqCst);}
 1
}
