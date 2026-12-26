//! Stationary, prerasterized font samples for HDB-DOS on CoCo 1/2.
#![no_std]
#[cfg(not(target_os="decb"))]
compile_error!("Use the decb target with HDB-DOS on a CoCo 1/2");
use core::ptr::{addr_of_mut,read_volatile,write_volatile};
use coco_graphics::{VideoMode,packed::paint_mask_runs};
use coco_runtime::basic::Firmware;
use coco_video::{DisplayConfig,ColorSet,VideoMemory,hdb::{HdbDisplay,VideoState,Machine}};
mod fonts{include!(concat!(env!("OUT_DIR"),"/fonts.rs"));}
#[cfg(feature="pmode0")]type Selected=coco_graphics::Pmode0;
#[cfg(feature="pmode0")]const INDEX:usize=0;
#[cfg(feature="pmode1")]type Selected=coco_graphics::Pmode1;
#[cfg(feature="pmode1")]const INDEX:usize=1;
#[cfg(feature="pmode2")]type Selected=coco_graphics::Pmode2;
#[cfg(feature="pmode2")]const INDEX:usize=2;
#[cfg(feature="pmode3")]type Selected=coco_graphics::Pmode3;
#[cfg(feature="pmode3")]const INDEX:usize=3;
#[cfg(feature="pmode4")]type Selected=coco_graphics::Pmode4;
#[cfg(feature="pmode4")]const INDEX:usize=4;
#[cfg(feature="sg4")]type Selected=coco_graphics::Sg4;
#[cfg(feature="sg4")]const INDEX:usize=5;
#[cfg(feature="sg8")]type Selected=coco_graphics::Sg8;
#[cfg(feature="sg8")]const INDEX:usize=6;
#[cfg(feature="sg12")]type Selected=coco_graphics::Sg12;
#[cfg(feature="sg12")]const INDEX:usize=7;
#[cfg(feature="sg24")]type Selected=coco_graphics::Sg24;
#[cfg(feature="sg24")]const INDEX:usize=8;

#[repr(C)]
struct PaintJob{destination:*mut u8,destination_len:u16,runs:*const u8,runs_len:u16,foreground:u8,background:u8,page:u8,row_colors:*const u8}
// A real operation with a stable observation point for native pixel/timing tests.
#[unsafe(no_mangle)]
#[inline(never)]
unsafe extern "C" fn demo_render_page(job:*const PaintJob)->u16{
 let job=unsafe{&*job};
 let destination=unsafe{core::slice::from_raw_parts_mut(job.destination,job.destination_len as usize)};
 let runs=unsafe{core::slice::from_raw_parts(job.runs,job.runs_len as usize)};
 if paint_mask_runs(destination,runs,job.foreground,job.background).is_err(){return 1;}
 #[cfg(feature="sg24")]
 if !job.row_colors.is_null(){
  unsafe extern "C"{fn coco_gfx_sg24_color_rows(packet:*const u16);}
  // Only the fixed 6144-byte SG24 mode can reach this path. Attributes are
  // generated below in a disjoint 192-byte array, all with SG enabled.
  let packet=[job.destination as u16,job.row_colors as u16];
  unsafe{coco_gfx_sg24_color_rows(packet.as_ptr());}
 }
 0
}
fn random(state:&mut u16)->u8{
 *state=state.wrapping_mul(25173).wrapping_add(13849);(*state>>8)as u8
}
fn run()->coco_video::Result<()>{
 let mut firmware=unsafe{Firmware::claim()}.map_err(|_|coco_video::Error::Unsupported)?;
 unsafe extern "C"{static mut __coco_console_framebuffer:u8;}
 let memory=unsafe{core::slice::from_raw_parts_mut(addr_of_mut!(__coco_console_framebuffer),6144)};
 let mut video=unsafe{HdbDisplay::claim(Selected::MODE,memory,VideoState::BASIC,Machine::Coco12,DisplayConfig::default())}?;
 let mut seed=unsafe{u16::from_be_bytes([read_volatile(0x2702 as*const u8),read_volatile(0x2703 as*const u8)])};
 const COLOR_ROWS:usize=if cfg!(feature="sg24"){192}else{0};
 let mut row_colors=[0u8;COLOR_ROWS];
 let mut page=0;let quit;let mut recolor=true;let mut colors=(255u8,0u8);let mut color_set=false;let mut have_colors=false;
 'pages:loop{
  if recolor{
   loop{
    let r=random(&mut seed);let next=if INDEX>=5{
     let base=0x80|((r&7)<<4);if r&8==0{(base|15,base)}else{(base,base|15)}
    }else if INDEX==1||INDEX==3{
     let fg=r&3;let bg=(fg+1+(random(&mut seed)%3))&3;(fg*85,bg*85)
    }else if r&1==0{(255,0)}else{(0,255)};
    let css=INDEX<5&&r&8!=0;
    if !have_colors||next!=colors||css!=color_set{colors=next;color_set=css;break;}
   }
   if INDEX<5{video.set_color_set(if color_set{ColorSet::Alternate}else{ColorSet::Primary})?;}
   if INDEX==8&&colors.1&15==0{
    for attribute in &mut row_colors{*attribute=0x80|((random(&mut seed)&7)<<4);}
   }
   have_colors=true;recolor=false;
  }
  let row_pointer=if INDEX==8&&colors.1&15==0{row_colors.as_ptr()}else{core::ptr::null()};
  let destination=video.memory_mut()?;let runs=fonts::PAGES[page];
  let job=PaintJob{destination:destination.as_mut_ptr(),destination_len:destination.len()as u16,runs:runs.as_ptr(),runs_len:runs.len()as u16,foreground:colors.0,background:colors.1,page:page as u8,row_colors:row_pointer};
  if unsafe{demo_render_page(&job)}!=0{return Err(coco_video::Error::InvalidInput);}
  loop{
   match firmware.poll_key(){
    Some(3|27)=>{quit=true;break 'pages;}
    Some(b' ')=>{quit=false;break 'pages;}
    Some(13)=>{page+=1;if page==fonts::PAGES.len(){page=0;}break;}
    Some(b'c'|b'C')=>{recolor=true;break;}
    _=>{}
   }
  }
 }
 video.close()?;unsafe{write_volatile(0x2700 as*mut u8,quit as u8);}Ok(())
}
#[unsafe(no_mangle)]
pub extern "C" fn coco_main()->u16{if run().is_ok(){0}else{1}}
#[panic_handler]
fn panic(_: &core::panic::PanicInfo)->!{loop{core::hint::spin_loop();}}
