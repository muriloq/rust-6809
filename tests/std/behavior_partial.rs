#[macro_use]mod support;
use std::io::{self,Read,Write};
struct Source{at:u8,width:u8,interrupted:bool}
impl Read for Source{fn read(&mut self,out:&mut[u8])->io::Result<usize>{if out.is_empty(){return Ok(0);}if !self.interrupted{self.interrupted=true;return Err(io::ErrorKind::Interrupted.into());}let n=out.len().min(self.width as usize).min((31-self.at)as usize);for b in &mut out[..n]{*b=self.at.wrapping_mul(7);self.at+=1;}Ok(n)}}
struct Sink{at:u8,width:u8}
impl Write for Sink{fn write(&mut self,data:&[u8])->io::Result<usize>{let n=data.len().min(self.width as usize);for &b in &data[..n]{assert_eq!(b,self.at.wrapping_mul(7));self.at+=1;}Ok(n)}fn flush(&mut self)->io::Result<()>{Ok(())}}
fn main(){let width=(support::input()&3)+1;let mut source=Source{at:0,width,interrupted:false};let mut sink=Sink{at:0,width:2};assert_eq!(support::must(io::copy(&mut source,&mut sink)),31);assert_eq!(sink.at,31);let mut empty=&b""[..];assert_eq!(empty.read_exact(&mut[0]).err().unwrap().kind(),io::ErrorKind::UnexpectedEof);support::done("behavior_partial");}
