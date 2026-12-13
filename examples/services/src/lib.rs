#![no_std]
use coco_runtime::io::Console;
#[unsafe(no_mangle)]
pub extern "C" fn coco_main()->u16 {
 let mut console=unsafe{Console::new()};
 if core::fmt::write(&mut console,format_args!("COCO SERVICES {}\n",6809u16)).is_err(){return 1;}
 #[cfg(target_os="os9")]
 {
  use coco_runtime::{fs::File,io::Write};
  let Ok(mut file)=File::create("/dd/rust-log") else{return 2;};
  if file.write_all(b"Rust OS-9 file I/O\r").is_err() || file.close().is_err(){return 3;}
 }
 0
}
#[panic_handler]
fn panic(_: &core::panic::PanicInfo)->! {loop{}}
