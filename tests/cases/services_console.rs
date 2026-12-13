use coco_runtime::io::{Console,Write};
pub fn run(a:u16,_:u16,_:u16)->u32 {
 #[cfg(all(target_arch="mc6809",not(target_os="os9")))]
 {
  let mut c=unsafe{Console::new()};
  if c.write_all(b"SVC!").is_err(){return 2;}
  let mut found=false;
  for i in 0..509 {unsafe{let p=(0x400+i) as *const u8;if core::ptr::read_volatile(p)&63==19 && core::ptr::read_volatile(p.add(1))&63==22 && core::ptr::read_volatile(p.add(2))&63==3 && core::ptr::read_volatile(p.add(3))&63==33{found=true;}}}
  if !found{return 3;}
  // Full screen plus scroll exercises wrapping and LF on the ROM console.
  #[cfg(target_os="none")]
  {for _ in 0..16 {if c.write_all(b"\n").is_err(){return 4;}}if c.write_all(&[b'A'+(a%26) as u8]).is_err(){return 5;}unsafe {if core::ptr::read_volatile(0x5e0 as *const u8)!=1+(a%26) as u8 {return 6;}}}
 }
 #[cfg(target_os="os9")]
 {
  use coco_runtime::{fs::{File,remove_file},io::Read};
  let Ok(file)=File::create("/dd/console") else{return 7;};
  {let mut c=Console::from_file(file);if core::fmt::write(&mut c,format_args!("SVC{}\n",a)).is_err(){return 8;}}
  let Ok(mut f)=File::open("/dd/console") else{return 9;};
  let mut buf=[0;16];let Ok(n)=f.read(&mut buf) else{return 10;};
  if n<5||buf[0]!=b'S'||buf[1]!=b'V'||buf[2]!=b'C'||buf[n-1]!=13{return 11;}
  let mut value=0u16;for &b in &buf[3..n-1] {if b<b'0'||b>b'9'{return 12;}value=value*10+(b-b'0') as u16;}
  if value!=a||f.close().is_err()||remove_file("/dd/console").is_err(){return 13;}
 }
 let _=a;1
}
