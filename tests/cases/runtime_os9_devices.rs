extern crate coco_runtime;
pub fn run(a:u16,b:u16,c:u16)->u32 {
 #[cfg(target_os="os9")] {
  use coco_runtime::os9::{self,JoystickSide};
  // RBF acknowledges SS.Ready without implementing an EOF/readiness check.
  // The API preserves the kernel carry-bit result; it does not invent EOF.
  if os9::input_ready(0)!=Ok(true){return 0xbad60001;}
  let console=coco_runtime::io::Console::from_file(coco_runtime::fs::File::open("/term").unwrap());
  if console.input_ready()!=Ok(false){return 0xbad60005;}
  if os9::input_ready(255)!=Err(0xc9){return 0xbad60002;}
  if os9::joystick(255,JoystickSide::Right)!=Err(0xc9){return 0xbad60003;}
  for side in[JoystickSide::Right,JoystickSide::Left]{
   match console.joystick(side){
    Ok(j)=>{if j.buttons>3||j.x>63||j.y>63{return 0xbad60100|j.buttons as u32;}},
    Err(e)=>return 0xbad60200|match e{coco_runtime::io::Error::Os(e)=>e as u32,_=>255}
   }
  }
  if os9::sleep_ticks(1)!=Some(0){return 0xbad60004;}
 }
 (a as u32)<<16|b.wrapping_add(c)as u32
}
