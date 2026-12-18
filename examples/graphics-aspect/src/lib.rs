//! PT: Programa completo; consulte o guia bilíngue.
//! EN: Complete program; see the bilingual guide.
#![no_std]
use coco_graphics::*;
static mut PIXELS:[u8;6144]=[0;6144];
fn run()->core::result::Result<(),u16>{
 let mut surface=Surface::<Pmode3>::new(unsafe{&mut *core::ptr::addr_of_mut!(PIXELS)}).map_err(|_|1u16)?;
 let ink=Index2::new(2).unwrap();let mut canvas=surface.canvas(ColorConflictPolicy::RejectConflict);
 canvas.fill_rect(Rect::new(16,16,32,32),ink).map_err(|_|2u16)?;
 canvas.circle(Point::new(128,96),32,ink,false).map_err(|_|3u16)?;
 // PT: 32 unidades lógicas = 16 pixels horizontais e 32 verticais.
 // EN: 32 logical units = 16 horizontal pixels and 32 vertical pixels.
 if surface.pixel(8,16).map_err(|_|4u16)?!=ink||surface.pixel(23,47).map_err(|_|5u16)?!=ink{return Err(6);}Ok(())
}

#[unsafe(no_mangle)]
pub extern "C" fn coco_main()->u16{match run(){Ok(())=>0,Err(code)=>code}}
#[panic_handler]
fn panic(_: &core::panic::PanicInfo)->!{loop{core::hint::spin_loop();}}
