//! PT: Programa completo; consulte o guia bilíngue.
//! EN: Complete program; see the bilingual guide.
#![no_std]
use coco_graphics::*;
static mut PIXELS:[u8;6144]=[0;6144];
fn run()->core::result::Result<(),u16>{
 let mut surface=Surface::<Sg24>::new(unsafe{&mut *core::ptr::addr_of_mut!(PIXELS)}).map_err(|_|1u16)?;
 surface.write_pair(5,20,Ink::Red,true,true).map_err(|_|2u16)?;
 if surface.try_set_pixel(10,20,SgColor::Ink(Ink::Blue))!=Err(Error::ColorConflict){return Err(3);}
 surface.write_pixel(10,20,SgColor::Ink(Ink::Blue),ColorConflictPolicy::PreserveGroupColor).map_err(|_|4u16)?;
 if surface.pixel(10,20).map_err(|_|5u16)?!=SgColor::Ink(Ink::Red){return Err(6);}
 surface.set_pixel_recoloring_pair(10,20,SgColor::Ink(Ink::Blue)).map_err(|_|7u16)?;
 if surface.pixel(11,20).map_err(|_|8u16)?!=SgColor::Ink(Ink::Blue){return Err(9);}Ok(())
}

#[unsafe(no_mangle)]
pub extern "C" fn coco_main()->u16{match run(){Ok(())=>0,Err(code)=>code}}
#[panic_handler]
fn panic(_: &core::panic::PanicInfo)->!{loop{core::hint::spin_loop();}}
