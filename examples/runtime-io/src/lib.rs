//! PT: Programa completo; consulte o guia bilíngue.
//! EN: Complete program; see the bilingual guide.
#![no_std]
use coco_runtime::io::{Write,stdout};
fn run()->core::result::Result<(),u16>{stdout().write_all(b"RUNTIME IO OK\n").map_err(|_|1u16)}

#[unsafe(no_mangle)]
pub extern "C" fn coco_main()->u16{match run(){Ok(())=>0,Err(code)=>code}}
#[panic_handler]
fn panic(_: &core::panic::PanicInfo)->!{loop{core::hint::spin_loop();}}
