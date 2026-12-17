pub fn run(a:u16,b:u16,_:u16)->u32{
 #[cfg(target_os="os9")]{
 use coco_runtime::{os9_signals::{Signals,Error},atomic::{AtomicU32,Ordering::*},process::os9::ProcessManager};
 unsafe extern "C"{fn coco_os9_signal_probe()->u16;}
 let Ok(mut signals)=(unsafe{Signals::install()})else{return 2;};let pid=coco_runtime::os9::process_id();
 let mut params=*b"sender 000\r";let(mut n,mut pos)=(pid,10usize);while n!=0{pos-=1;params[pos]=b'0'+(n%10)as u8;n/=10;}
 // Compact the decimal PID without allocating or formatting.
 let mut args=[0u8;11];args[..7].copy_from_slice(b"sender ");let len=11-pos;args[7..7+len].copy_from_slice(&params[pos..11]);
 let count=AtomicU32::new(((a as u32)<<16)|b as u32);let mut manager=unsafe{ProcessManager::claim()};let mut error=0;
 signals.with_exclusion(|s|{
  if manager.spawn(c"regression",&args[..7+len],0).is_err(){error=3;return;}
  let probe=unsafe{coco_os9_signal_probe()};if probe!=0{error=0x100+probe as u32;}
  // Blocking while exclusion is active must not stop scheduling the sender.
  let mut exited=false;for _ in 0..32{match manager.wait(){Ok(status)=>{if status.code!=37{error=4;}exited=true;break;},Err(_)=>{coco_runtime::os9::sleep_ticks(1);}}}
  if !exited{error=5;}if s.poll()!=Err(Error::SectionActive){error=6;}
 });
 if error!=0{return error;}
 if signals.dispatch(1,|code|{if code!=130{error=7;}count.fetch_add(1,SeqCst);})!=Ok(1)||error!=0{return 7;}
 if count.load(Acquire)!=(((a as u32)<<16)|b as u32).wrapping_add(1)||signals.poll()!=Ok(None){return 8;}
 }
 #[cfg(not(target_os="os9"))]let _=(a,b);
 1
}
