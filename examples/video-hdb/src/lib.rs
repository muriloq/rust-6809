//! PT: Programa completo; consulte o guia bilíngue.
//! EN: Complete program; see the bilingual guide.
#![no_std]
#[cfg(not(target_os="decb"))]
compile_error!("This example requires the decb target");
use coco_graphics::*;
use coco_video::{VideoMemory,DisplayConfig};
fn run()->core::result::Result<(),u16>{
 #[cfg(target_os="decb")]{
  use coco_video::hdb::{HdbDisplay,VideoState,Machine};
  // PT: O launcher --console-buffer reserva a RAM. EN: --console-buffer reserves RAM.
  unsafe extern "C"{static mut __coco_console_framebuffer:u8;}
  let bytes=unsafe{core::slice::from_raw_parts_mut(core::ptr::addr_of_mut!(__coco_console_framebuffer),6144)};
  let mut surface=Surface::<Pmode4>::new(bytes).map_err(|_|1u16)?;
  surface.canvas(ColorConflictPolicy::RejectConflict).circle(Point::new(128,96),48,BinaryColor::On,false).map_err(|_|2u16)?;
  let mut display=unsafe{HdbDisplay::present(surface,VideoState::BASIC,Machine::Coco12,DisplayConfig::default())}.map_err(|_|3u16)?;
  for _ in 0..25000u16{unsafe{let _=core::ptr::read_volatile(0x112 as*const u8);}}
  display.close().map_err(|_|4u16)?;
 }
 Ok(())
}

#[unsafe(no_mangle)]
pub extern "C" fn coco_main()->u16{match run(){Ok(())=>0,Err(code)=>code}}
#[panic_handler]
fn panic(_: &core::panic::PanicInfo)->!{loop{core::hint::spin_loop();}}
