pub fn run(a:u16,_:u16,_:u16)->u32{
 #[cfg(target_os="os9")]{
  use coco_runtime::fs::{File,OpenOptions};
  use coco_video::{ColorSet,Mode,VideoMemory,DisplayConfig,os9::{Os9Display,Os9Level}};
  fn open(path:&str)->Option<File>{OpenOptions::new().read(true).write(true).open(path).ok()}
  let(file,level)=match open("/v1"){Some(f)=>(f,Os9Level::Two),None=>match open("/term"){Some(f)=>(f,Os9Level::One),None=>return 1}};
  let mode=match a%10{0=>Mode::Vdg,1=>Mode::Sg12,2=>Mode::Sg24,3=>Mode::Pmode3,4=>Mode::Pmode4,5=>Mode::Pmode0,6=>Mode::Pmode1,7=>Mode::Pmode2,8=>Mode::Sg8,_=>Mode::Sg4};
  let Ok(caps)=Os9Display::probe(&file,level) else{return 9;};
  if !caps.supports_mode(mode)||caps.vsync_present{return 10;}
  let recolor=matches!(mode,Mode::Pmode0|Mode::Pmode1|Mode::Pmode2|Mode::Pmode3|Mode::Pmode4);
  if caps.supports_color_set(mode)!=recolor{return 11;}
  let mut d=match unsafe{Os9Display::open(file,mode,level,DisplayConfig::default())}{Ok(d)=>d,Err(coco_video::Error::Io(coco_runtime::io::Error::Os(e)))=>return 0xdd000000|e as u32,Err(_)=>return 3};
  if matches!(mode, Mode::Pmode0 | Mode::Pmode1 | Mode::Pmode2 | Mode::Pmode3 | Mode::Pmode4) {
   if d.set_color_set(ColorSet::Alternate).is_err() { return 7; }
   if d.set_color_set(ColorSet::Primary).is_err() { return 8; }
  }
  let Ok(memory)=d.memory_mut()else{return 4;};if memory.len()!=mode.bytes(){return 5;}
  let n=memory.len();unsafe{core::ptr::write_volatile(memory.as_mut_ptr(),0xba);core::ptr::write_volatile(memory.as_mut_ptr().add(n-1),0x8f);}
  if d.close().is_err()||d.close().is_err(){return 6;}
 }
 let _=a;0x4f533943
}
