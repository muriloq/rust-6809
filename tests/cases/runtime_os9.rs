extern crate coco_runtime;
pub fn run(a:u16,b:u16,_:u16)->u32 {
 #[cfg(target_os="os9")] {
  use coco_runtime::os9;
  let pid=os9::process_id();if pid==0||pid>255{return 1;}
  let before=match os9::time(){Ok(t)=>t,Err(e)=>return 0x20000|e as u32};
  if before[5]>59{return 6;}
  if os9::sleep_ticks(0).is_some(){return 2;}
  if os9::sleep_ticks(64+(a&1))!=Some(0){return 3;}
  if os9::process_id()!=pid{return 4;}
  let t=match os9::time(){Ok(t)=>t,Err(e)=>return 0x10000|e as u32};
  if t[1]>12||t[2]>31||t[3]>23||t[4]>59||t[5]>59{return 5;}
  let elapsed=(t[5] as u16+60-before[5] as u16)%60;
  if elapsed<1||elapsed>3{return 7;}
 }
 (a as u32)<<16|b as u32
}
