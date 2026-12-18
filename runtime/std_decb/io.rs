pub use alloc_crate::io::*;
pub use alloc_crate::io::{Read,Write,Result,Error,ErrorKind,Seek,SeekFrom,BufRead};
mod error;
mod stdin_policy;
pub mod prelude {pub use super::{Read,Write,Seek,BufRead};}
use coco_runtime::io as native;
fn convert(e:native::Error)->Error{match e{native::Error::Closed=>ErrorKind::NotConnected.into(),native::Error::Os(n)=>Error::from_raw_os_error(n as _),native::Error::Unsupported=>ErrorKind::Unsupported.into(),native::Error::InvalidInput=>ErrorKind::InvalidInput.into(),native::Error::OutOfMemory=>ErrorKind::OutOfMemory.into(),native::Error::UnexpectedEof=>ErrorKind::UnexpectedEof.into(),native::Error::WriteZero=>ErrorKind::WriteZero.into(),native::Error::TooLarge=>ErrorKind::FileTooLarge.into()}}
pub(crate) fn result<T>(r:native::Result<T>)->Result<T>{r.map_err(convert)}
#[derive(Debug)]pub struct Stdin;
#[derive(Debug)]pub struct Stdout;
#[derive(Debug)]pub struct Stderr;
pub fn stdin()->Stdin{Stdin}pub fn stdout()->Stdout{Stdout}pub fn stderr()->Stderr{Stderr}
// Disk BASIC is single-process and non-reentrant. RefCell enforces exclusive
// access to the pending input byte even when safe code creates multiple handles.
struct Input { byte:[u8;1], pending:bool }
struct InputState(core::cell::RefCell<Input>);
unsafe impl Sync for InputState {}
static INPUT:InputState=InputState(core::cell::RefCell::new(Input{byte:[0],pending:false}));
pub struct StdinLock<'a>{state:core::cell::RefMut<'a,Input>}
impl core::fmt::Debug for StdinLock<'_>{fn fmt(&self,f:&mut core::fmt::Formatter<'_>)->core::fmt::Result{f.write_str("StdinLock")}}
impl BufRead for StdinLock<'_>{
 fn fill_buf(&mut self)->Result<&[u8]>{
  if !self.state.pending{let mut byte=[0];let n=result(native::Read::read(&mut native::stdin(),&mut byte))?;if n==0{return Ok(&[]);}byte[0]=stdin_policy::input_byte(byte[0],byte[0]==13&&terminal(0));self.state.byte=byte;self.state.pending=true;}
  Ok(&self.state.byte)
 }
 fn consume(&mut self,n:usize){if n>0{self.state.pending=false;}}
}
impl Read for StdinLock<'_>{fn read(&mut self,b:&mut[u8])->Result<usize>{if b.is_empty(){return Ok(0);}let src=self.fill_buf()?;if src.is_empty(){return Ok(0);}b[0]=src[0];self.consume(1);Ok(1)}}
impl Stdin{
 pub fn lock(&self)->StdinLock<'static>{StdinLock{state:INPUT.0.borrow_mut()}}
 pub fn read_line(&self,s:&mut String)->Result<usize>{self.lock().read_line(s)}
 pub fn lines(self)->crate::io::Lines<StdinLock<'static>>{self.lock().lines()}
}
impl Read for Stdin{fn read(&mut self,b:&mut[u8])->Result<usize>{self.lock().read(b)}fn read_exact(&mut self,b:&mut[u8])->Result<()>{if b.is_empty(){return Ok(());}self.lock().read_exact(b)}}
impl Read for &Stdin{fn read(&mut self,b:&mut[u8])->Result<usize>{self.lock().read(b)}fn read_exact(&mut self,b:&mut[u8])->Result<()>{if b.is_empty(){return Ok(());}self.lock().read_exact(b)}}
macro_rules! output_stream {($ty:ident,$guard:ident,$factory:ident)=>{
 #[derive(Debug)]pub struct $guard<'a>(core::marker::PhantomData<&'a $ty>);
 impl $ty{pub fn lock(&self)->$guard<'static>{$guard(core::marker::PhantomData)}}
 impl Write for $ty{fn write(&mut self,b:&[u8])->Result<usize>{result(native::Write::write(&mut native::$factory(),b))}fn flush(&mut self)->Result<()>{Ok(())}}
 impl Write for &$ty{fn write(&mut self,b:&[u8])->Result<usize>{$ty.write(b)}fn flush(&mut self)->Result<()>{Ok(())}}
 impl Write for $guard<'_>{fn write(&mut self,b:&[u8])->Result<usize>{$ty.write(b)}fn flush(&mut self)->Result<()>{Ok(())}}
};}
output_stream!(Stdout,StdoutLock,stdout);
output_stream!(Stderr,StderrLock,stderr);
pub trait IsTerminal {fn is_terminal(&self)->bool;}
fn terminal(fd:i16)->bool{
 #[cfg(target_os="os9")] {unsafe extern "C"{fn coco_std_is_terminal(fd:i16)->i16;}unsafe{coco_std_is_terminal(fd)>0}}
 #[cfg(not(target_os="os9"))] {let _=fd;true}
}
impl IsTerminal for Stdin{fn is_terminal(&self)->bool{terminal(0)}}impl IsTerminal for Stdout{fn is_terminal(&self)->bool{terminal(1)}}impl IsTerminal for Stderr{fn is_terminal(&self)->bool{terminal(2)}}
pub fn _print(args:crate::fmt::Arguments<'_>){if stdout().write_fmt(args).is_err(){core::panic!("stdout write failed");}}
pub fn _eprint(args:crate::fmt::Arguments<'_>){if stderr().write_fmt(args).is_err(){core::panic!("stderr write failed");}}

impl IsTerminal for StdinLock<'_>{fn is_terminal(&self)->bool{terminal(0)}}
impl IsTerminal for StdoutLock<'_>{fn is_terminal(&self)->bool{terminal(1)}}
impl IsTerminal for StderrLock<'_>{fn is_terminal(&self)->bool{terminal(2)}}
macro_rules! descriptor {($ty:ty,$n:expr)=>{
 impl crate::os::fd::AsRawFd for $ty{fn as_raw_fd(&self)->crate::os::fd::RawFd{$n}}
 impl crate::os::fd::AsFd for $ty{fn as_fd(&self)->crate::os::fd::BorrowedFd<'_>{unsafe{crate::os::fd::BorrowedFd::borrow_raw($n)}}}
};}
descriptor!(Stdin,0);descriptor!(Stdout,1);descriptor!(Stderr,2);
descriptor!(StdinLock<'_>,0);descriptor!(StdoutLock<'_>,1);descriptor!(StderrLock<'_>,2);
#[path="pipe.rs"]mod pipe;
pub use pipe::{pipe,PipeReader,PipeWriter};
