//! PT: Contrato de memória e configuração de saída. EN: Memory and output configuration contract.
use crate::{Mode,Error,Result};
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub enum ColorSet{Primary,Alternate}
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub struct DisplayConfig{pub color_set:ColorSet}
impl Default for DisplayConfig{fn default()->Self{Self{color_set:ColorSet::Primary}}}
impl DisplayConfig{pub const fn css(self)->u8{match self.color_set{ColorSet::Primary=>0,ColorSet::Alternate=>8}}}
/// Modes and presentation features available through a video backend.
#[derive(Clone,Copy,Debug,Default,PartialEq,Eq)]
pub struct VideoCapabilities {
    modes: u16,
    color_sets: u16,
    pub vsync_present: bool,
}
impl VideoCapabilities {
    pub const fn supports_mode(self,mode:Mode)->bool { self.modes&(1<<(mode as u8))!=0 }
    pub const fn supports_color_set(self,mode:Mode)->bool { self.color_sets&(1<<(mode as u8))!=0 }

    /// Add a supported mode and indicate whether the backend can change CSS.
    pub const fn with_mode(mut self,mode:Mode,color_set:bool)->Self {
        let bit=1<<(mode as u8);
        self.modes|=bit;
        if color_set { self.color_sets|=bit; } else { self.color_sets&=!bit; }
        self
    }
}

/// PT: Memória sempre emprestada do proprietário; não retorna superfície com vida estática.
/// EN: Memory is always borrowed from its owner; no owned static-lifetime surface escapes.
pub trait VideoMemory{
    fn mode(&self)->Mode;
    fn capabilities(&self)->VideoCapabilities {
        VideoCapabilities::default().with_mode(self.mode(),false)
    }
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
