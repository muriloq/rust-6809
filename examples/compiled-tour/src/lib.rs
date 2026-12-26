//! Stationary all-mode compiled-font tour; colors change only on C.
#![no_std]
use core::ptr::{addr_of_mut,read_volatile,write_volatile};
use coco_graphics::{VideoMode,compiled_font::{GlyphPacket,GlyphRoutine}};
use coco_runtime::basic::Firmware;
use coco_video::{DisplayConfig,ColorSet,VideoMemory,hdb::{HdbDisplay,VideoState,Machine}};
#[cfg(feature="pmode0")]type Selected=coco_graphics::Pmode0;
#[cfg(feature="pmode1")]type Selected=coco_graphics::Pmode1;
#[cfg(feature="pmode2")]type Selected=coco_graphics::Pmode2;
#[cfg(feature="pmode3")]type Selected=coco_graphics::Pmode3;
#[cfg(feature="pmode4")]type Selected=coco_graphics::Pmode4;
#[cfg(feature="sg4")]type Selected=coco_graphics::Sg4;
#[cfg(feature="sg8")]type Selected=coco_graphics::Sg8;
#[cfg(feature="sg12")]type Selected=coco_graphics::Sg12;
#[cfg(feature="sg24")]type Selected=coco_graphics::Sg24;
pub struct DrawOp{routine:GlyphRoutine,offset:u16}
mod plans{include!(concat!(env!("OUT_DIR"),"/plans.rs"));}
#[repr(C)]
struct Frame{destination:*mut u8,length:u16,operations:*const DrawOp,count:u16,foreground:u8,background:u8,page:u8,tick:u8}
#[unsafe(no_mangle)]
#[inline(never)]
unsafe extern "C" fn fast_render_frame(frame:*const Frame){
 let frame=unsafe{&*frame};let operations=unsafe{core::slice::from_raw_parts(frame.operations,frame.count as usize)};
 let mut packet=GlyphPacket{destination:frame.destination,foreground:frame.foreground,background:frame.background};
 for op in operations{packet.destination=unsafe{frame.destination.add(op.offset as usize)};unsafe{(op.routine)(&packet)};}
}
fn run()->coco_video::Result<()>{
 let mut firmware=unsafe{Firmware::claim()}.map_err(|_|coco_video::Error::Unsupported)?;
 unsafe extern "C"{static mut __coco_console_framebuffer:u8;}
 let memory=unsafe{core::slice::from_raw_parts_mut(addr_of_mut!(__coco_console_framebuffer),6144)};
 let mut video=unsafe{HdbDisplay::claim(Selected::MODE,memory,VideoState::BASIC,Machine::Coco12,DisplayConfig::default())}?;
 let mut page=0;let mut tick=unsafe{read_volatile(0x2702 as*const u8)};let mut clear=true;let quit:u8;
 'pages:loop{
  let (fg,bg)=if Selected::KIND>=2{let base=0x80|((tick&7)<<4);if tick&8==0{(base|15,base)}else{(base,base|15)}}
   else if Selected::KIND==1{let fg=tick&3;let bg=(fg+1+((tick>>2)%3))&3;(fg*85,bg*85)}
   else if tick&1==0{(255,0)}else{(0,255)};
  if Selected::KIND<2{video.set_color_set(if tick&2==0{ColorSet::Primary}else{ColorSet::Alternate})?;}
  let memory=video.memory_mut()?;
  if clear{let _=coco_graphics::Surface::<Selected>::new(memory)?;clear=false;}
  let operations=plans::PAGES[page];let frame=Frame{destination:memory.as_mut_ptr(),length:memory.len()as u16,operations:operations.as_ptr(),count:operations.len()as u16,foreground:fg,background:bg,page:page as u8,tick};
  unsafe{fast_render_frame(&frame)};
  loop{match firmware.poll_key(){
   Some(3|27)=>{quit=1;break 'pages;},
   Some(b' ')=>{quit=0;break 'pages;},
   Some(13)=>{page+=1;if page==plans::PAGES.len(){quit=2;break 'pages;}clear=true;break;},
   Some(b'c'|b'C')=>{tick=tick.wrapping_add(1);break;},_=>{}
  }}
 }

 video.close()?;unsafe{write_volatile(0x2700 as*mut u8,quit);write_volatile(0x2702 as*mut u8,tick);}Ok(())
}
#[unsafe(no_mangle)]
pub extern "C" fn coco_main()->u16{if run().is_ok(){0}else{1}}
#[panic_handler]
fn panic(_: &core::panic::PanicInfo)->!{loop{core::hint::spin_loop();}}
