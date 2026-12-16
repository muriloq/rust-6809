extern crate alloc;
use alloc::{boxed::Box,vec::Vec};
use core::cell::RefCell;
#[cfg(target_arch="mc6809")]
#[global_allocator]
static HEAP:coco_runtime::arena::GlobalArena<1024,64>=unsafe{coco_runtime::arena::GlobalArena::new()};
#[repr(align(16))]struct Frame([u16;144]);
// Platform adapter: the observable callback body below is identical on host.
fn dispatch(mut callback:impl FnMut(u8))->bool{
 #[cfg(target_os="os9")]{
  use coco_runtime::os9_signals::{Signals,Error,send};
  let Ok(mut signals)=(unsafe{Signals::install()})else{return false;};
  let pid=coco_runtime::os9::process_id()as u8;let mut ok=true;
  signals.with_exclusion(|s|{for code in [128,129]{if send(pid,code).is_err(){ok=false;}coco_runtime::os9::sleep_ticks(1);}
   if s.dispatch(2,|_|ok=false)!=Err(Error::SectionActive){ok=false;}
  });
  ok&&signals.dispatch(2,&mut callback)==Ok(2)&&signals.poll()==Ok(None)
 }
 #[cfg(not(target_os="os9"))]{for code in [128,129]{callback(code);}true}
}
#[inline(never)]fn exercise(a:u16,b:u16,c:u16)->u32{
 let mut frame=Frame([0;144]);unsafe{core::ptr::write_volatile(frame.0.as_mut_ptr(),c);}
 let mut values=Vec::new();if values.try_reserve_exact(4).is_err(){return 0xbad30001;}
 values.extend_from_slice(&[a,b,a^b,c]);let state=RefCell::new(Box::new(values));
 let mut count=0u16;
 if !dispatch(|code|{let mut values=state.borrow_mut();let index=(code&3)as usize;
  let other=values[(index+1)&3];values[index]=values[index].wrapping_add(other).wrapping_add(c);count+=1;
 }){return 0xbad30002;}
 let values=state.borrow();let result=((values[0]as u32)<<16)|values[1]as u32;
 if count!=2||unsafe{core::ptr::read_volatile(frame.0.as_ptr())}!=c{return 0xbad30003;}
 result^((values[2]as u32)<<1)^values[3]as u32
}
pub fn run(a:u16,b:u16,c:u16)->u32{let result=exercise(a,b,c);
 #[cfg(target_arch="mc6809")]if unsafe{HEAP.used_bytes()}!=0{return 0xbad30004;}
 result
}
