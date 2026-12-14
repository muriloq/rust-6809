// Ordinary std I/O and default std panic reporting; no target-only entry point.
use std::io::{Read,Write};
pub fn input()->u8{let mut b=[0];assert!(std::io::stdin().read_exact(&mut b).is_ok(),"stdin");b[0]}
pub fn done(_: &str){assert!(std::io::stdout().write_all(b"PASS:float_parse64_std_l1\n").is_ok(),"stdout");}
// ASCII keeps every bit intact through the console's LF-to-CR translation.
fn hex(bytes:&[u8]){
 const DIGITS:&[u8;16]=b"0123456789abcdef";
 for &b in bytes{let text=[DIGITS[(b>>4)as usize],DIGITS[(b&15)as usize]];let _=std::io::stderr().write_all(&text);}
}
pub fn expect_bits(i:usize,actual:u64,expected:u64){
 if actual!=expected{
  let _=std::io::stderr().write_all(b"F64!");hex(&(i as u16).to_be_bytes());hex(&actual.to_be_bytes());hex(&expected.to_be_bytes());
  let _=std::io::stderr().write_all(b"\n");panic!("f64 bits");
 }
}
