//! PT: Contrato de memória e configuração de saída. EN: Memory and output configuration contract.
use crate::{Mode,Error,Result};
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub enum ColorSet{Primary,Alternate}
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub struct DisplayConfig{pub color_set:ColorSet}
impl Default for DisplayConfig{fn default()->Self{Self{color_set:ColorSet::Primary}}}
impl DisplayConfig{pub const fn css(self)->u8{match self.color_set{ColorSet::Primary=>0,ColorSet::Alternate=>8}}}
/// PT: Memória sempre emprestada do proprietário; não retorna superfície com vida estática.
/// EN: Memory is always borrowed from its owner; no owned static-lifetime surface escapes.
pub trait VideoMemory{
    fn mode(&self)->Mode;
    fn memory(&self)->Result<&[u8]>;
    fn memory_mut(&mut self)->Result<&mut[u8]>;
    fn set_color_set(&mut self,_:ColorSet)->Result<()>{Err(Error::Unsupported)}
    fn close(&mut self)->Result<()>{Ok(())}
}
/// PT: Buffer fora da tela; não configura hardware. EN: Off-screen buffer; does not configure hardware.
pub struct MemoryBuffer<'a>{memory:&'a mut[u8],mode:Mode,closed:bool}
impl<'a> MemoryBuffer<'a>{
    pub fn new(mode:Mode,memory:&'a mut[u8])->Result<Self>{if memory.len()<mode.bytes(){return Err(Error::BufferTooSmall);}Ok(Self{memory:&mut memory[..mode.bytes()],mode,closed:false})}
}
impl VideoMemory for MemoryBuffer<'_>{
    fn mode(&self)->Mode{self.mode}
    fn memory(&self)->Result<&[u8]>{if self.closed{Err(Error::Closed)}else{Ok(self.memory)}}
    fn memory_mut(&mut self)->Result<&mut[u8]>{if self.closed{Err(Error::Closed)}else{Ok(self.memory)}}
    fn close(&mut self)->Result<()>{self.closed=true;Ok(())}
}
