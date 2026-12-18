//! PT: Programa completo; consulte o guia bilíngue.
//! EN: Complete program; see the bilingual guide.
#![no_std]
use coco_console::{Terminal,CellRenderer,native::NativeVdgRenderer};
fn greet(renderer:impl CellRenderer)->core::result::Result<(),u16>{
 let mut terminal=Terminal::new(renderer).map_err(|_|1u16)?;
 terminal.write_str("CONSOLE NATIVE OK\x1b[2;1HANSI").map_err(|_|2u16)?;
 terminal.set_line_wrap(false).map_err(|_|3u16)?;terminal.set_auto_scroll(false).map_err(|_|4u16)?;
 terminal.close().map_err(|_|5u16)
}
fn run()->core::result::Result<(),u16>{
 #[cfg(target_os="decb")]{return greet(NativeVdgRenderer::new(unsafe{core::slice::from_raw_parts_mut(0x400 as*mut u8,512)}).map_err(|_|1u16)?);}
 #[cfg(target_os="os9")]{
  use coco_console::platform::{Os9TextScreen,Os9Level};
  let level=if cfg!(feature="os9-level2"){Os9Level::Two}else{Os9Level::One};
  let path=if cfg!(feature="os9-level2"){"/v1"}else{"/term"};
  let file=coco_runtime::fs::OpenOptions::new().read(true).write(true).open(path).map_err(|_|1u16)?;
  return greet(NativeVdgRenderer::new(unsafe{Os9TextScreen::claim(file,level)}.map_err(|_|2u16)?).map_err(|_|3u16)?);
 }
 #[allow(unreachable_code)]Ok(())
}

#[unsafe(no_mangle)]
pub extern "C" fn coco_main()->u16{match run(){Ok(())=>0,Err(code)=>code}}
#[panic_handler]
fn panic(_: &core::panic::PanicInfo)->!{loop{core::hint::spin_loop();}}
