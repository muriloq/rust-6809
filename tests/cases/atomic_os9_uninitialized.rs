pub fn run(a:u16,b:u16,_:u16)->u32{
 #[cfg(target_os="os9")]{use coco_runtime::atomic::{AtomicU16,Ordering};let value=AtomicU16::new(a);value.fetch_add(b,Ordering::SeqCst)as u32}
 #[cfg(not(target_os="os9"))]{let _=(a,b);panic!("OS-9 atomics require exclusive Signals::install before use");}
}
