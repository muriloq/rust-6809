//! PT: Contrato de memória e configuração de saída. EN: Memory and output configuration contract.
use crate::{Mode,VideoMode,Error,Result};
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
    /// Borrow bytes for a kernel that preserves canonical pixel encoding.
    ///
    /// # Safety
    /// If the bytes are canonical on entry, every write (including before an
    /// early return) must leave them canonical for the owner's current mode.
    unsafe fn canonical_memory_mut(&mut self)->Result<&mut[u8]>{self.memory_mut()}
    /// Borrow canonical pixels. Owners may retain validation until raw access.
    fn surface<M:VideoMode>(&mut self)->Result<coco_graphics::ValidatedSurface<'_,M>> where Self:Sized{
        if self.mode()!=M::MODE{return Err(Error::InvalidInput);}
        Ok(coco_graphics::ValidatedSurface::from_bytes(self.memory_mut()?)?)
    }
    fn set_color_set(&mut self,_:ColorSet)->Result<()>{Err(Error::Unsupported)}
    fn close(&mut self)->Result<()>{Ok(())}
}
/// PT: Buffer fora da tela; não configura hardware. EN: Off-screen buffer; does not configure hardware.
pub struct MemoryBuffer<'a>{memory:&'a mut[u8],mode:Mode,closed:bool,validated:bool}
impl<'a> MemoryBuffer<'a>{
    pub fn new(mode:Mode,memory:&'a mut[u8])->Result<Self>{if memory.len()<mode.bytes(){return Err(Error::BufferTooSmall);}Ok(Self{memory:&mut memory[..mode.bytes()],mode,closed:false,validated:false})}
}
impl VideoMemory for MemoryBuffer<'_>{
    fn mode(&self)->Mode{self.mode}
    fn memory(&self)->Result<&[u8]>{if self.closed{Err(Error::Closed)}else{Ok(self.memory)}}
    fn memory_mut(&mut self)->Result<&mut[u8]>{self.validated=false;if self.closed{Err(Error::Closed)}else{Ok(self.memory)}}
    unsafe fn canonical_memory_mut(&mut self)->Result<&mut[u8]>{if self.closed{Err(Error::Closed)}else{Ok(self.memory)}}
    fn surface<M:VideoMode>(&mut self)->Result<coco_graphics::ValidatedSurface<'_,M>>{
        if self.closed{return Err(Error::Closed);}if self.mode!=M::MODE{return Err(Error::InvalidInput);}
        if M::KIND<2{return Ok(coco_graphics::ValidatedSurface::from_bytes(self.memory)?);}
        // Exclusive ownership; only memory_mut or Surface::into_raw exposes
        // arbitrary writes, and both invalidate this allocation's flag.
        Ok(unsafe{coco_graphics::ValidatedSurface::from_cached_bytes(self.memory,&mut self.validated)}?)
    }
    fn close(&mut self)->Result<()>{self.closed=true;Ok(())}
}
