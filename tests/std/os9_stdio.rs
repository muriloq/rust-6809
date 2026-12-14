#[macro_use]mod support;
use std::io::{self,IsTerminal,Write};
fn main(){
 let k=support::input();assert_eq!(k,0x4b);
 assert!(!io::stdin().is_terminal());assert!(!io::stdout().is_terminal());assert!(!io::stderr().is_terminal());
 support::must(io::stdout().write_all(b"BINARY\0\xff"));
 eprintln!("ERR:{}",k);support::done("os9_stdio");
}
