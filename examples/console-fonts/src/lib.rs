//! PT: Programa completo; consulte o guia bilíngue.
//! EN: Complete program; see the bilingual guide.
#![no_std]
#[cfg(not(target_os="decb"))]
compile_error!("This example requires the decb target");
fn run()->core::result::Result<(),u16>{
 #[cfg(target_os="decb")]{
  use coco_console::{CellRenderer,Cell,Position,Style,display::BitmapRenderer};
  use coco_graphics::{*,font::Font};use coco_video::{DisplayConfig,hdb::{HdbDisplay,VideoState,Machine}};
  unsafe extern "C"{static mut __coco_console_framebuffer:u8;}
  let bytes=unsafe{core::slice::from_raw_parts_mut(core::ptr::addr_of_mut!(__coco_console_framebuffer),6144)};
  let display=unsafe{HdbDisplay::claim(Mode::Pmode4,bytes,VideoState::BASIC,Machine::Coco12,DisplayConfig::default())}.map_err(|_|1u16)?;
  let mut glyph=[0x70,0x88,0x88,0xf8,0x88,0x88,0,0];
  let font=Font::from_mut(&mut glyph,b'A',5,8).map_err(|_|2u16)?;
  let mut renderer=BitmapRenderer::<Pmode4,_>::from_video(display,font,51,ColorConflictPolicy::RejectConflict).map_err(|_|3u16)?;
  renderer.draw_cell(Position::new(3,3),Cell::new(b'A',Style::DEFAULT)).map_err(|_|4u16)?;
  renderer.font_mut().unwrap().set_glyph(b'A',&[0xf8,0x88,0x88,0xf8,0x88,0x88,0,0]).map_err(|_|5u16)?;
  renderer.draw_cell(Position::new(10,3),Cell::new(b'A',Style::DEFAULT)).map_err(|_|6u16)?;
  for _ in 0..25000u16{unsafe{let _=core::ptr::read_volatile(0x112 as*const u8);}}
  renderer.close().map_err(|_|7u16)?;
 }
 Ok(())
}

#[unsafe(no_mangle)]
pub extern "C" fn coco_main()->u16{match run(){Ok(())=>0,Err(code)=>code}}
#[panic_handler]
fn panic(_: &core::panic::PanicInfo)->!{loop{core::hint::spin_loop();}}
