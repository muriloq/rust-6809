//! PT: Programa completo; consulte o guia bilíngue.
//! EN: Complete program; see the bilingual guide.
#![no_std]
use coco_graphics::{*,font::Font};
static mut PIXELS:[u8;6144]=[0;6144];
fn run()->core::result::Result<(),u16>{
 let bytes=unsafe{&mut *core::ptr::addr_of_mut!(PIXELS)};
 let mut surface=Surface::<Pmode4>::new(bytes).map_err(|_|1u16)?;
 let font=Font::new(&[0x60,0x90,0x90,0xf0,0x90,0x90,0,0],b'A',4,8).map_err(|_|2u16)?;
 let mut canvas=surface.canvas(ColorConflictPolicy::RejectConflict);
 canvas.rect(Rect::new(8,8,64,64),BinaryColor::On).map_err(|_|3u16)?;
 canvas.circle(Point::new(128,96),24,BinaryColor::On,true).map_err(|_|4u16)?;
 canvas.text(Point::new(16,16),"A",&font,BinaryColor::On,None,None).map_err(|_|5u16)?;
 if surface.pixel(128,96).map_err(|_|6u16)?!=BinaryColor::On{return Err(7);}Ok(())
}

#[unsafe(no_mangle)]
pub extern "C" fn coco_main()->u16{match run(){Ok(())=>0,Err(code)=>code}}
#[panic_handler]
fn panic(_: &core::panic::PanicInfo)->!{loop{core::hint::spin_loop();}}
