//! RS-DOS has no OS pipe facility. Keep the portable API available with an
//! explicit Unsupported result; these endpoint types cannot be constructed.
use crate::io::{self,Read,Write};
#[derive(Clone,Copy,Debug)]enum Unavailable{}
#[derive(Debug)]pub struct PipeReader{unavailable:Unavailable}
#[derive(Debug)]pub struct PipeWriter{unavailable:Unavailable}
pub fn pipe()->io::Result<(PipeReader,PipeWriter)>{Err(io::ErrorKind::Unsupported.into())}
impl PipeReader{pub fn try_clone(&self)->io::Result<Self>{match self.unavailable{}}}
impl PipeWriter{pub fn try_clone(&self)->io::Result<Self>{match self.unavailable{}}}
impl Read for PipeReader{fn read(&mut self,_:&mut[u8])->io::Result<usize>{match self.unavailable{}}}
impl Read for &PipeReader{fn read(&mut self,_:&mut[u8])->io::Result<usize>{match self.unavailable{}}}
impl Write for PipeWriter{fn write(&mut self,_:&[u8])->io::Result<usize>{match self.unavailable{}}fn flush(&mut self)->io::Result<()>{match self.unavailable{}}}
impl Write for &PipeWriter{fn write(&mut self,_:&[u8])->io::Result<usize>{match self.unavailable{}}fn flush(&mut self)->io::Result<()>{match self.unavailable{}}}
impl io::IsTerminal for PipeReader{fn is_terminal(&self)->bool{match self.unavailable{}}}
impl io::IsTerminal for PipeWriter{fn is_terminal(&self)->bool{match self.unavailable{}}}
