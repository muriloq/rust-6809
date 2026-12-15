#[cfg(target_os="os9")] extern crate coco_runtime;
use std::io::Read;
fn main(){
 let mut input=[0u8;2];std::io::stdin().read_exact(&mut input).unwrap();
 #[cfg(target_os="os9")] {
  use coco_runtime::{os9::{self,JoystickSide},io::Console,fs::File};
  assert_eq!(os9::input_ready(255),Err(0xc9));
  let console=Console::from_file(File::open("/term").unwrap());
  assert_eq!(console.input_ready(),Ok(false));
  for side in[JoystickSide::Right,JoystickSide::Left]{let joy=console.joystick(side).unwrap();assert!(joy.x<=63&&joy.y<=63&&joy.buttons<=3);}
 }
 let result=u16::from_be_bytes(input).wrapping_add(2);
 assert_eq!(result,1);
 println!("PASS:os9_devices_std {}",result);
}
