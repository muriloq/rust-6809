//! PT: Quatro fontes na mesma tela PMODE 4 verde, com círculo central R=77.
//! EN: Four fonts on one green PMODE 4 screen, with a centered R=77 circle.
#![no_std]
#[cfg(not(target_os="decb"))]
compile_error!("Use the decb target for Disk BASIC/HDB-DOS");
use core::ptr::addr_of_mut;
use coco_graphics::{mode::Mode,packed::paint_mask_runs};
use coco_runtime::basic::Firmware;
use coco_video::{DisplayConfig,VideoMemory,hdb::{HdbDisplay,VideoState,Machine}};
mod scene{include!(concat!(env!("OUT_DIR"),"/scene.rs"));}
#[repr(C)]
struct PaintJob{destination:*mut u8,destination_len:u16,runs:*const u8,runs_len:u16}
#[unsafe(no_mangle)]
#[inline(never)]
unsafe extern "C" fn circle_demo_draw(job:*const PaintJob)->u16{
 let job=unsafe{&*job};
 let destination=unsafe{core::slice::from_raw_parts_mut(job.destination,job.destination_len as usize)};
 let runs=unsafe{core::slice::from_raw_parts(job.runs,job.runs_len as usize)};
 // PMODE 4 primary CSS: 0=black ink, 1=green background.
 if paint_mask_runs(destination,runs,0,255).is_ok(){0}else{1}
}
fn run()->coco_video::Result<()>{
 let mut firmware=unsafe{Firmware::claim()}.map_err(|_|coco_video::Error::Unsupported)?;
 unsafe extern "C"{static mut __coco_console_framebuffer:u8;}
 let memory=unsafe{core::slice::from_raw_parts_mut(addr_of_mut!(__coco_console_framebuffer),6144)};
 let mut video=unsafe{HdbDisplay::claim(Mode::Pmode4,memory,VideoState::BASIC,Machine::Coco12,DisplayConfig::default())}?;
 let destination=video.memory_mut()?;
 let job=PaintJob{destination:destination.as_mut_ptr(),destination_len:destination.len()as u16,runs:scene::RUNS.as_ptr(),runs_len:scene::RUNS.len()as u16};
 if unsafe{circle_demo_draw(&job)}!=0{return Err(coco_video::Error::InvalidInput);}
 while firmware.poll_key().is_none(){}
 video.close()
}
#[unsafe(no_mangle)]
pub extern "C" fn coco_main()->u16{if run().is_ok(){0}else{1}}
#[panic_handler]
fn panic(_: &core::panic::PanicInfo)->!{loop{core::hint::spin_loop();}}
