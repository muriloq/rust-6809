extern crate coco_runtime;
pub fn run(a:u16,b:u16,c:u16)->u32 {
 #[cfg(target_arch="mc6809")] {
  let mut hw=unsafe{coco_runtime::hardware::Hardware::new()};
  if hw.text_at(15,31,b"TOO LONG").is_ok(){return 1;}
  if hw.text_at(16,0,b"X").is_ok(){return 2;}
  let text=[(a>>8) as u8,a as u8,(b>>8) as u8,b as u8];
  hw.text_at(3,7,&text).unwrap();
  for i in 0..4 {if unsafe{core::ptr::read_volatile((0x400+3*32+7+i) as *const u8)}!=text[i]&0x3f{return 3;}}
  fn control(port:u16)->u8{(unsafe{core::ptr::read_volatile(port as *const u8)})&0x3f}
  let pia=(control(0xff01),control(0xff03));
  let rows=hw.keyboard_matrix();if rows.iter().any(|v|*v!=0){return 4;}
  if pia!=(control(0xff01),control(0xff03)){return 7;}
  let sound=(control(0xff21),control(0xff23));
  {
   let mut dac=hw.audio();
   if dac.sample(64).is_ok(){return 8;}
   dac.sample(37).unwrap();
   if unsafe{core::ptr::read_volatile(0xff20 as *const u8)}>>2!=37{return 9;}
  }
  if (pia,sound)!=((control(0xff01),control(0xff03)),(control(0xff21),control(0xff23))){return 10;}
  hw.enable_dac();if hw.dac(64).is_ok(){return 5;}
  for sample in [0,(a&63) as u8,(b&63) as u8,63,32] {hw.dac(sample).unwrap();
   if unsafe{core::ptr::read_volatile(0xff20 as *const u8)}>>2!=sample{return 6;}
  }
  hw.disable_dac();
 }
 (a as u32)<<16|(b^c) as u32
}
