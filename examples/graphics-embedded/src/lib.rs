//! PT: Programa completo; consulte o guia bilíngue.
//! EN: Complete program; see the bilingual guide.
#![no_std]
use coco_graphics::*;
use embedded_graphics_core::{draw_target::DrawTarget,geometry::{Point as EgPoint,Size},primitives::Rectangle,Pixel};
static mut PIXELS:[u8;6144]=[0;6144];
fn run()->core::result::Result<(),u16>{
 let mut surface=Surface::<Sg24>::new(unsafe{&mut *core::ptr::addr_of_mut!(PIXELS)}).map_err(|_|1u16)?;
 let mut canvas=surface.canvas(ColorConflictPolicy::RecolorGroup);
 canvas.fill_solid(&Rectangle::new(EgPoint::new(16,16),Size::new(64,64)),SgColor::Ink(Ink::Red)).map_err(|_|2u16)?;
 canvas.draw_iter([Pixel(EgPoint::new(128,96),SgColor::Ink(Ink::Blue))]).map_err(|_|3u16)?;
 if surface.pixel(4,16).map_err(|_|4u16)?!=SgColor::Ink(Ink::Red){return Err(5);}Ok(())
}

#[unsafe(no_mangle)]
pub extern "C" fn coco_main()->u16{match run(){Ok(())=>0,Err(code)=>code}}
#[panic_handler]
fn panic(_: &core::panic::PanicInfo)->!{loop{core::hint::spin_loop();}}
