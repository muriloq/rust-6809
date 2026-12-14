// Preserve the equality oracle without linking Debug implementations for every
// compared type into a 22 KiB application region. Both operands are evaluated
// once and borrowed, exactly as in std's assert_eq macro.
macro_rules! assert_eq {($left:expr,$right:expr $(,)?)=>{{match (&$left,&$right){(left,right)=>assert!(*left==*right,"equality check failed")}}};}
use std::io::Read;
pub fn input()->u8{let mut b=[0];assert!(std::io::stdin().read_exact(&mut b).is_ok());b[0]}
#[track_caller]
pub fn must<T,E:std::fmt::Display>(r:Result<T,E>)->T{match r{Ok(v)=>v,Err(e)=>panic!("unexpected I/O error: {}",e)}}
pub fn done(id:&str){println!("PASS:{}",id);}
// Platform expectations stay in this adapter; test bodies use the same std APIs.
#[cfg(target_arch="mc6809")]pub fn root()->&'static str{"/"}
#[cfg(not(target_arch="mc6809"))]pub fn root()->&'static str{"."}
#[cfg(target_arch="mc6809")]pub fn canonical_alias()->&'static str{"new.bin"}
#[cfg(not(target_arch="mc6809"))]pub fn canonical_alias()->&'static str{"NEW.BIN"}
#[cfg(target_arch="mc6809")]pub fn canonical_expected()->std::path::PathBuf{std::path::PathBuf::from("0:/NEW.BIN")}
#[cfg(not(target_arch="mc6809"))]pub fn canonical_expected()->std::path::PathBuf{std::env::current_dir().unwrap().join("NEW.BIN")}
pub fn flat_volume_error()->Option<std::io::ErrorKind>{if cfg!(target_arch="mc6809"){Some(std::io::ErrorKind::Unsupported)}else{None}}
pub fn rejects_self_copy()->bool{cfg!(target_arch="mc6809")}
pub fn backtrace_expected()->std::backtrace::BacktraceStatus{if cfg!(target_arch="mc6809"){std::backtrace::BacktraceStatus::Unsupported}else{std::backtrace::BacktraceStatus::Disabled}}
#[cfg(not(target_arch="mc6809"))]mod host_oom{
 use std::alloc::{GlobalAlloc,Layout,System};use std::sync::atomic::{AtomicBool,Ordering};
 pub static ARMED:AtomicBool=AtomicBool::new(false);
 pub struct Inject;
 unsafe impl GlobalAlloc for Inject{
  unsafe fn alloc(&self,l:Layout)->*mut u8{if ARMED.load(Ordering::Relaxed)&&l.size()==30000{std::ptr::null_mut()}else{unsafe{System.alloc(l)}}}
  unsafe fn dealloc(&self,p:*mut u8,l:Layout){unsafe{System.dealloc(p,l)}}
 }
 #[global_allocator]static HEAP:Inject=Inject;
}
pub fn arm_oom(){#[cfg(not(target_arch="mc6809"))]host_oom::ARMED.store(true,std::sync::atomic::Ordering::Relaxed);}
// Host malloc is unbounded for these small probes; the target uses a 512-byte arena.
pub fn bounded_heap()->bool{cfg!(target_arch="mc6809")}
pub fn volume_path(unit:u8)->String{if cfg!(target_arch="mc6809"){format!("VOL{}.BIN:{}",unit,unit)}else{format!("VOL{}.BIN",unit)}}
#[cfg(target_arch="mc6809")]pub fn drive_limit_probe(unit:u8){assert_eq!(std::fs::File::open(format!("LIMIT.BIN:{}",unit)).err().unwrap().kind(),std::io::ErrorKind::InvalidInput);}
#[cfg(not(target_arch="mc6809"))]pub fn drive_limit_probe(unit:u8){assert_eq!(unit,4);}

#[cfg(target_arch="mc6809")]pub fn path_prefix_probe(){
 assert!(must(std::path::absolute("0:/FILE")).is_absolute());
 assert_eq!(must(std::path::absolute("0:")),std::path::PathBuf::from("0:/"));
 assert_eq!(std::path::absolute("0:FILE").err().unwrap().kind(),std::io::ErrorKind::Unsupported);
}
#[cfg(not(target_arch="mc6809"))]pub fn path_prefix_probe(){assert!(must(std::path::absolute("0:FILE")).is_absolute());}
#[cfg(target_arch="mc6809")]pub fn pipe_probe(){assert_eq!(std::io::pipe().err().unwrap().kind(),std::io::ErrorKind::Unsupported);}
#[cfg(not(target_arch="mc6809"))]pub fn pipe_probe(){use std::io::{Read,Write};let(mut r,mut w)=must(std::io::pipe());must(w.write_all(b"pipe"));drop(w);let mut out=Vec::new();must(r.read_to_end(&mut out));assert_eq!(out,b"pipe");}
#[cfg(target_arch="mc6809")]
pub fn div10_probe(n:u64)->u64{
 unsafe extern "C"{fn coco_div10_probe(n:*const u64,out:*mut u8)->u16;}
 let mut bytes=[0xa5u8;10];bytes[9]=0x5a;
 assert_eq!(unsafe{coco_div10_probe(&n,bytes.as_mut_ptr().add(1))},0);
 assert_eq!(bytes[0],0xa5);assert_eq!(bytes[9],0x5a);
 u64::from_be_bytes(bytes[1..9].try_into().unwrap())
}
#[cfg(not(target_arch="mc6809"))]
pub fn div10_probe(n:u64)->u64{n/10}
#[cfg(target_arch="mc6809")]
pub fn opaque_stack(p:*mut u8){unsafe extern "C"{fn coco_stack_opaque(p:*mut u8);}unsafe{coco_stack_opaque(p);}}
#[cfg(not(target_arch="mc6809"))]
pub fn opaque_stack(p:*mut u8){std::hint::black_box(p);}
