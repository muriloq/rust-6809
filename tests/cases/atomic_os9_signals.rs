pub fn run(a:u16,b:u16,_:u16)->u32{
 #[cfg(target_os="os9")]{
 use coco_runtime::{os9_signals::{Signals,Error,send},atomic::{AtomicU32,Ordering::*}};
 let Ok(mut signals)=(unsafe{Signals::install()})else{return 2;};
 if !matches!(unsafe{Signals::install()},Err(Error::AlreadyInstalled)){return 3;}
 let pid=coco_runtime::os9::process_id()as u8;let count=AtomicU32::new(a as u32);let mut error=0;
 signals.with_exclusion(|s|{
  for code in [128,128,128,255]{if send(pid,code).is_err(){error=4;return;}coco_runtime::os9::sleep_ticks(1);}
  if s.poll()!=Err(Error::SectionActive){error=5;return;}
  s.with_exclusion(|s|{count.fetch_add(b as u32,SeqCst);if s.poll()!=Err(Error::SectionActive){error=6;}});
  if s.poll()!=Err(Error::SectionActive){error=7;}
 });
 if error!=0{return error;}
 let mut codes=[0;2];let mut index=0;
 if signals.dispatch(0,|_|error=8)!=Ok(0){return 8;}
 if signals.dispatch(1,|code|{codes[index]=code;index+=1;count.fetch_add(1,SeqCst);})!=Ok(1){return 9;}
 if signals.dispatch(1,|code|{codes[index]=code;index+=1;count.fetch_add(1,SeqCst);})!=Ok(1){return 10;}
 if codes!=[128,255]||count.load(Acquire)!=a as u32+b as u32+2||signals.poll()!=Ok(None){return 11;}
 // A new occurrence after consumption remains observable.
 if send(pid,128).is_err(){return 12;}coco_runtime::os9::sleep_ticks(1);
 if signals.poll()!=Ok(Some(128))||signals.poll()!=Ok(None){return 13;}
 }
 #[cfg(not(target_os="os9"))]let _=(a,b);
 1
}
