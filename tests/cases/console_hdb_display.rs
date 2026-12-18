pub fn run(a:u16,_:u16,_:u16)->u32{
 #[cfg(all(target_arch="mc6809",target_os="decb"))]{
  use coco_video::{Mode,VideoMemory,DisplayConfig,ColorSet,hdb::{HdbDisplay,VideoState,Machine}};
  let mode=match a%10{0=>Mode::Vdg,1=>Mode::Sg12,2=>Mode::Sg24,3=>Mode::Pmode3,4=>Mode::Pmode4,5=>Mode::Pmode0,6=>Mode::Pmode1,7=>Mode::Pmode2,8=>Mode::Sg8,_=>Mode::Sg4};
  let previous=unsafe{core::ptr::read_volatile(0xff22 as*const u8)};
  let address=if matches!(mode,Mode::Vdg|Mode::Sg4){0x400}else{0xe00};
  let memory=unsafe{core::slice::from_raw_parts_mut(address as*mut u8,mode.bytes())};
  let Ok(mut video)=(unsafe{HdbDisplay::claim(mode,memory,VideoState::BASIC,Machine::Coco12,DisplayConfig::default())})else{return 1;};
  if unsafe{core::ptr::read_volatile(0xff22 as*const u8)}&0xf8!=mode.pia_bits(){return 2;}
  let memory=video.memory_mut().unwrap();unsafe{core::ptr::write_volatile(memory.as_mut_ptr(),0xba);}
  if video.set_color_set(ColorSet::Alternate).is_err(){return 3;}
  if unsafe{core::ptr::read_volatile(0xff22 as*const u8)}&8==0{return 4;}
  if video.close().is_err()||video.close().is_err(){return 5;}
  if unsafe{core::ptr::read_volatile(0xff22 as*const u8)}&0xf8!=previous&0xf8{return 6;}
 }
 let _=a;0x48444243
}
