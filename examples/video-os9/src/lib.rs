//! PT: Programa completo; consulte o guia bilíngue.
//! EN: Complete program; see the bilingual guide.
#![no_std]
#[cfg(not(target_os="os9"))]
compile_error!("This example requires the os9 target");
fn run()->core::result::Result<(),u16>{
 #[cfg(target_os="os9")]{
  use coco_graphics::*;use coco_video::{VideoMemory,DisplayConfig,os9::{Os9Display,Os9Level}};
  use coco_runtime::fs::OpenOptions;
  let level=if cfg!(feature="os9-level2"){Os9Level::Two}else{Os9Level::One};
  let device=if cfg!(feature="os9-level2"){"/v1"}else{"/term"};
  let file=OpenOptions::new().read(true).write(true).open(device).map_err(|_|1u16)?;
  let mut display=unsafe{Os9Display::open(file,Mode::Pmode4,level,DisplayConfig::default())}.map_err(|_|2u16)?;
  {let mut surface=coco_video::clear_surface::<Pmode4>(&mut display).map_err(|_|3u16)?;
   surface.canvas(ColorConflictPolicy::RejectConflict).rect(Rect::new(32,32,128,96),BinaryColor::On).map_err(|_|4u16)?;}
  coco_runtime::time::sleep_ticks(30).map_err(|_|5u16)?;display.close().map_err(|_|6u16)?;
 }
 Ok(())
}

#[unsafe(no_mangle)]
pub extern "C" fn coco_main()->u16{match run(){Ok(())=>0,Err(code)=>code}}
#[panic_handler]
fn panic(_: &core::panic::PanicInfo)->!{loop{core::hint::spin_loop();}}
