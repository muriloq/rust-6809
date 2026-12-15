#[macro_use]mod support;
use std::io::{Read,BufRead,Write,ErrorKind};
fn main(){
 let input=std::io::stdin();let mut shared=&input;
 let mut lock=input.lock();assert_eq!(lock.fill_buf().unwrap()[0],75);
 // Empty exact reads must not touch or re-borrow the pending input state.
 assert!(lock.read_exact(&mut[]).is_ok());
 drop(lock);let mut first=[0u8;2];assert!(shared.read_exact(&mut first).is_ok());assert_eq!(first,[75,42]);
 let mut last=[0u8;2];assert!(std::io::stdin().read_exact(&mut last).is_ok());assert_eq!(last,[13,255]);
 assert_eq!(shared.read_exact(&mut[0]).err().unwrap().kind(),ErrorKind::UnexpectedEof);
 assert!(shared.read_exact(&mut[]).is_ok());
 assert!(std::io::stdout().write_all(b"PASS:stdin_exact_l1\n").is_ok());
}
