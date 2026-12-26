//! Draw individual characters with generated ASM, including after key input.
#![no_std]
use core::ptr::addr_of_mut;
use coco_graphics::{ColorConflictPolicy,compiled_font::CompiledFont};
use coco_runtime::basic::Firmware;
use coco_video::{DisplayConfig,ColorSet,VideoMemory,hdb::{HdbDisplay,VideoState,Machine}};
mod micro{include!(concat!(env!("OUT_DIR"),"/micro/font.rs"));}
mod tiny{include!(concat!(env!("OUT_DIR"),"/tiny/font.rs"));}
mod large{include!(concat!(env!("OUT_DIR"),"/large/font.rs"));}
fn run()->coco_video::Result<()>{
 let mut firmware=unsafe{Firmware::claim()}.map_err(|_|coco_video::Error::Unsupported)?;
 unsafe extern "C"{static mut __coco_console_framebuffer:u8;}
 let memory=unsafe{core::slice::from_raw_parts_mut(addr_of_mut!(__coco_console_framebuffer),6144)};
 let mut display=unsafe{HdbDisplay::claim(coco_graphics::Mode::Pmode4,memory,VideoState::BASIC,Machine::Coco12,DisplayConfig::default())}?;
 display.set_color_set(ColorSet::Primary)?;
 let mut inverted=false;
 loop{
  let (fg,bg)=if inverted{(255,0)}else{(0,255)};
  let memory=display.memory_mut()?;memory.fill(bg);
  for (font,y,text)in [(&micro::FONT,60,&b"HELLO CRUSTACEOS!"[..]),(&tiny::FONT,92,&b"Hello Crust\xe1ceos!"[..]),(&large::FONT,124,&b"Hello Crust\xe1ceos!"[..])]{
   draw_line(font,memory,y,text,fg,bg).map_err(|_|coco_video::Error::InvalidInput)?;
  }
  loop{match firmware.poll_key(){Some(3|27)=>{display.close()?;return Ok(());},Some(b'c'|b'C')=>{inverted=!inverted;break;},_=>{}}}
 }
}
fn draw_line(font:&CompiledFont,memory:&mut[u8],y:u16,text:&[u8],fg:u8,bg:u8)->coco_graphics::Result<()>{
 for (i,&code)in text.iter().enumerate(){font.draw(memory,64+i as u16*8,y,code,fg,bg,ColorConflictPolicy::RecolorGroup)?;}Ok(())
}
#[unsafe(no_mangle)]
pub extern "C" fn coco_main()->u16{if run().is_ok(){0}else{1}}
#[panic_handler]
fn panic(_: &core::panic::PanicInfo)->!{loop{core::hint::spin_loop();}}
