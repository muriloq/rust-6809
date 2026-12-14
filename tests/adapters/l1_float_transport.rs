// Minimal I/O/panic adapter; numerical test body stays platform independent.
#[cfg(target_arch="mc6809")]
#[link(name="coco_std_os9",kind="static",modifiers="-bundle")]
#[link(name="c",kind="static",modifiers="-bundle")]
#[link(name="os9",kind="static",modifiers="-bundle")]
unsafe extern "C"{}
#[cfg(target_arch="mc6809")]
#[panic_handler]fn panic(_: &core::panic::PanicInfo<'_>)->!{failure()}
#[cfg(target_arch="mc6809")]
#[unsafe(export_name="main")]
pub extern "C" fn target_main(_:i16,_:*mut*mut u8)->i16{crate::run();0}

 #[cfg(target_arch="mc6809")]unsafe extern "C"{fn read(fd:i16,p:*mut u8,n:u16)->i16;fn write(fd:i16,p:*const u8,n:u16)->i16;fn _exit(n:i16)->!;}
 #[cfg(target_arch="mc6809")]fn output(fd:i16,mut bytes:&[u8]){while !bytes.is_empty(){let n=unsafe{write(fd,bytes.as_ptr(),bytes.len()as u16)};if n<=0{unsafe{_exit(102)}}bytes=&bytes[n as usize..];}}
 #[cfg(target_arch="mc6809")]pub fn input()->u8{let mut b=[0u8];if unsafe{read(0,b.as_mut_ptr(),1)}!=1{failure()}b[0]}
 #[cfg(not(target_arch="mc6809"))]pub fn input()->u8{use std::io::Read;let mut b=[0];std::io::stdin().read_exact(&mut b).unwrap();b[0]}
 #[cfg(target_arch="mc6809")]pub fn done(_: &str){output(1,b"PASS:float_parse64_l1\n");}
 #[cfg(not(target_arch="mc6809"))]pub fn done(s:&str){println!("PASS:{}",s);}
 #[cfg(target_arch="mc6809")]pub fn failure()->!{output(2,b"PANIC:float_parse64_l1\n");unsafe{_exit(101)}}
 pub fn expect_bits(i:usize,got:u64,want:u64){if got!=want{
  #[cfg(target_arch="mc6809")] {output(2,b"F64!");output(2,&(i as u16).to_be_bytes());output(2,&got.to_be_bytes());output(2,&want.to_be_bytes());failure();}
  #[cfg(not(target_arch="mc6809"))]panic!("vector {}: {:016x} expected {:016x}",i,got,want);
 }}

