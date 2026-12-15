extern crate coco_runtime;
#[cfg(target_arch="mc6809")]unsafe extern "C"{fn coco_devices_ready();}
pub fn run(a:u16,b:u16,c:u16)->u32 {
 #[cfg(target_arch="mc6809")] {
  use coco_runtime::basic::Firmware;
  let mut fw=unsafe{Firmware::claim().unwrap()};
  let _released=fw.poll_key();unsafe{coco_devices_ready();}
  let mut key=fw.poll_key();for _ in 0..1024{if key.is_some()||c>>8==0{break;}key=fw.poll_key();}if key!=(if c>>8==0{None}else{Some((c>>8)as u8)}){return 0xba500000|key.unwrap_or(0)as u32;}
  let j=fw.joysticks();
  let actual=[j.right_x,j.right_y,j.left_x,j.left_y,j.buttons];let expected=[a as u8,(a>>8)as u8,b as u8,(b>>8)as u8,(c&3)as u8];
  for i in 0..5{if actual[i]!=expected[i]{return 0xba510000|((i as u32)<<8)|actual[i]as u32;}}
 }
 ((a as u32)<<16)|b.wrapping_add(c)as u32
}
