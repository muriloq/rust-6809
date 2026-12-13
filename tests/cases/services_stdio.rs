#[cfg(target_os="decb")]
fn read_byte()->Option<u8>{use coco_runtime::io::Read;let mut b=[0];coco_runtime::io::stdin().read_exact(&mut b).ok()?;Some(b[0])}
#[cfg(not(target_os="decb"))]
fn read_byte()->Option<u8>{use std::io::Read;let mut b=[0];std::io::stdin().read_exact(&mut b).ok()?;Some(b[0])}
pub fn run(a:u16,b:u16,_:u16)->u32 {
 if read_byte()!=Some(a as u8){return 2;}
 #[cfg(target_os="decb")]
 {use coco_runtime::io::Write;coco_runtime::println!("OUT={}",a);coco_runtime::eprintln!("ERR={}",b);if coco_runtime::io::stdout().write_all(b"OK\n").is_err(){return 3;}}
 let _=b;1
}
