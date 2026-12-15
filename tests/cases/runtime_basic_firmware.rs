extern crate coco_runtime;
pub fn run(a:u16,b:u16,c:u16)->u32 {
 #[cfg(target_arch="mc6809")] {
  use coco_runtime::{basic::Firmware,critical};use core::ptr::read_volatile as read;
  let mut fw=match unsafe{Firmware::claim()}{Ok(f)=>f,Err(_)=>return 0xbad20001};
  let masks=critical::masks();fw.clear();
  if fw.cursor(16,0).is_ok()||fw.cursor(0,32).is_ok(){return 0xbad20002;}
  if fw.cursor(3,7).is_err(){return 0xbad2000a;}fw.write(b"A0 Z\n");
  for(i,v)in[0x41u8,0x70,0x60,0x5a].iter().enumerate(){if unsafe{read((0x467+i)as*const u8)}!=*v{return 0xba000000|((i as u32)<<16)|((*v as u32)<<8)|unsafe{read((0x467+i)as*const u8)}as u32;}}
  if unsafe{read(0x88 as*const u8)}!=4||unsafe{read(0x89 as*const u8)}!=0x80{return 0xbad20003;}
  if fw.poll_key().is_some(){return 0xbad20004;}
  let before=unsafe{[read(0xff01 as*const u8)&0x3f,read(0xff03 as*const u8)&0x3f,read(0xff23 as*const u8)&0x3f,read(0xff20 as*const u8)]};
  let joys=fw.joysticks();
  if [joys.right_x,joys.right_y,joys.left_x,joys.left_y].iter().any(|v|*v>63)||joys.buttons!=0{return 0xbad20005;}
  let after=unsafe{[read(0xff01 as*const u8)&0x3f,read(0xff03 as*const u8)&0x3f,read(0xff23 as*const u8)&0x3f,read(0xff20 as*const u8)]};
  if before!=after{return 0xbad20006;}
  {let mut audio=fw.audio();if audio.sample(64).is_ok(){return 0xbad20007;}
   for v in[0,1,31,32,63,(a&63)as u8]{if audio.sample(v).is_err(){return 0xbad2000b;}if unsafe{read(0xff20 as*const u8)}>>2!=v{return 0xbad20008;}}
  }
  let after=unsafe{[read(0xff01 as*const u8)&0x3f,read(0xff03 as*const u8)&0x3f,read(0xff23 as*const u8)&0x3f,read(0xff20 as*const u8)]};
  if before!=after||critical::masks()!=masks{return 0xbad20009;}
 }
 ((a as u32)<<16)|b.wrapping_add(c)as u32
}
