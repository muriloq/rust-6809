//! PT: Programa completo; consulte o guia bilíngue.
//! EN: Complete program; see the bilingual guide.
#![no_std]
use coco_runtime::{fs::File,io::{Read,Write}};
fn run()->core::result::Result<(),u16>{
 let mut file=File::create("DEMO.TXT").map_err(|_|1u16)?;
 file.write_all(b"COCO RUST").map_err(|_|2u16)?;file.close().map_err(|_|3u16)?;
 let mut file=File::open("DEMO.TXT").map_err(|_|4u16)?;let mut bytes=[0;9];
 file.read_exact(&mut bytes).map_err(|_|5u16)?;file.close().map_err(|_|6u16)?;
 if bytes!=*b"COCO RUST"{return Err(7);}Ok(())
}

#[unsafe(no_mangle)]
pub extern "C" fn coco_main()->u16{match run(){Ok(())=>0,Err(code)=>code}}
#[panic_handler]
fn panic(_: &core::panic::PanicInfo)->!{loop{core::hint::spin_loop();}}
