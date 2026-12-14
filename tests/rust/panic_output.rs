mod io {pub use std::io::*;}
#[path="../../runtime/std_decb/panic_output.rs"]mod output;
use std::io::{Write,Error,ErrorKind,Result};
struct Probe{bytes:Vec<u8>,calls:usize,interrupt:bool,zero:bool,fail_after:Option<usize>}
impl Probe{fn new()->Self{Self{bytes:Vec::new(),calls:0,interrupt:false,zero:false,fail_after:None}}}
impl Write for Probe{
 fn write(&mut self,b:&[u8])->Result<usize>{
  self.calls+=1;
  if self.interrupt{self.interrupt=false;return Err(ErrorKind::Interrupted.into());}
  if self.zero{return Ok(0);}
  if self.fail_after==Some(self.bytes.len()){return Err(Error::from(ErrorKind::BrokenPipe));}
  if b.is_empty(){return Ok(0);}self.bytes.push(b[0]);Ok(1)
 }
 fn flush(&mut self)->Result<()>{Ok(())}
}
#[test]fn retries_interrupted_and_short_writes_with_utf8(){
 let mut p=Probe::new();p.interrupt=true;
 output::report_to(&mut p,format_args!("panicked at test.rs:{}:{}:\nvalue {} ☃\n",12,3,75));
 assert_eq!(p.bytes,"panicked at test.rs:12:3:\nvalue 75 ☃\n".as_bytes());assert!(p.calls>p.bytes.len());
}
#[test]fn write_zero_stops_reporting(){let mut p=Probe::new();p.zero=true;output::report_to(&mut p,format_args!("message"));assert_eq!(p.calls,1);assert!(p.bytes.is_empty());}
#[test]fn permanent_error_keeps_partial_output_without_panicking(){let mut p=Probe::new();p.fail_after=Some(3);output::report_to(&mut p,format_args!("message"));assert_eq!(p.bytes,b"mes");assert_eq!(p.calls,4);}
#[test]fn formatting_error_does_not_panic(){
 struct Bad;impl std::fmt::Display for Bad{fn fmt(&self,_:&mut std::fmt::Formatter<'_>)->std::fmt::Result{Err(std::fmt::Error)}}
 let mut p=Probe::new();output::report_to(&mut p,format_args!("{}",Bad));assert_eq!(p.calls,0);
}
