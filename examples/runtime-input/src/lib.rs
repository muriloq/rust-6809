//! PT: Programa completo; consulte o guia bilíngue.
//! EN: Complete program; see the bilingual guide.
#![no_std]
use coco_console::{Keyboard,KeyEncoding};
fn run()->core::result::Result<(),u16>{
 #[cfg(target_os="decb")]{
  let mut firmware=unsafe{coco_runtime::basic::Firmware::claim()}.map_err(|_|1u16)?;
  let input=coco_console::platform::FirmwareInput::new(&mut firmware);
  let mut keyboard=Keyboard::with_encoding(input,KeyEncoding::ColorBasic);
  let pending=keyboard.try_read_key().map_err(|_|2u16)?;
  let _key=match pending{Some(key)=>key,None=>keyboard.read_key().map_err(|_|3u16)?};keyboard.close().map_err(|_|4u16)?;
 }
 #[cfg(target_os="os9")]{
  let file=coco_runtime::fs::File::open("/term").map_err(|_|1u16)?;
  let input=unsafe{coco_console::platform::Os9Input::claim(file)}.map_err(|_|2u16)?;
  let mut keyboard=Keyboard::with_encoding(input,KeyEncoding::Os9);
  let pending=keyboard.try_read_key().map_err(|_|3u16)?;
  let _key=match pending{Some(key)=>key,None=>keyboard.read_key().map_err(|_|4u16)?};keyboard.close().map_err(|_|5u16)?;
 }
 Ok(())
}

#[unsafe(no_mangle)]
pub extern "C" fn coco_main()->u16{match run(){Ok(())=>0,Err(code)=>code}}
#[panic_handler]
fn panic(_: &core::panic::PanicInfo)->!{loop{core::hint::spin_loop();}}
