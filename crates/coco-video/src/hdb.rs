//! PT: Propriedade exclusiva de SAM/VDG. EN: Exclusive SAM/VDG ownership.
use crate::*;
use core::{marker::PhantomData,ptr::{read_volatile,write_volatile}};
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub enum Machine{Coco12,Coco3Compatibility}
#[derive(Clone,Copy,Debug)]
pub struct VideoState{pub mode:Mode,pub address:u16}
impl VideoState{pub const BASIC:Self=Self{mode:Mode::Vdg,address:0x400};}
pub struct HdbDisplay<'a>{memory:&'a mut[u8],mode:Mode,previous:VideoState,pia:u8,config:DisplayConfig,closed:bool,_local:PhantomData<*mut()>}
impl<'a> HdbDisplay<'a>{
    /// PT: Seleciona memória reservada; não limpa seus bytes. EN: Select reserved memory without clearing it.
    /// # Safety
    /// PT: Posse exclusiva do vídeo; RAM reservada pelo linker, fora de código,
    /// pilhas e áreas BASIC. `previous` deve ser real. CoCo 3 já em compatibilidade.
    /// EN: Own video exclusively; linker-reserved RAM outside code, stacks and
    /// BASIC work areas. `previous` must be accurate. CoCo 3 must already be compatible.
    pub unsafe fn claim(mode:Mode,memory:&'a mut[u8],previous:VideoState,machine:Machine,config:DisplayConfig)->Result<Self>{
        if memory.len()<mode.bytes(){return Err(Error::BufferTooSmall);}
        let address=memory.as_ptr()as usize;
        if address&511!=0||address<0x400||address.checked_add(mode.bytes()).is_none_or(|end|end>0x8000)||previous.address&511!=0{return Err(Error::InvalidInput);}
        if machine==Machine::Coco3Compatibility&&mode.extended_sg(){return Err(Error::Unsupported);}
        let pia=coco_runtime::critical::with(|_|unsafe{read_volatile(0xff22 as*const u8)});
        coco_runtime::critical::with(|_|unsafe{select(mode,address as u16,mode.pia_bits()|config.css());});
        Ok(Self{memory:&mut memory[..mode.bytes()],mode,previous,pia,config,closed:false,_local:PhantomData})
    }
    /// PT: Apresenta uma superfície já desenhada. EN: Present an already-drawn surface.
    /// # Safety
    /// PT: Mesmo contrato de `claim`. EN: Same contract as `claim`.
    pub unsafe fn present<M:VideoMode>(surface:coco_graphics::Surface<'a,M>,previous:VideoState,machine:Machine,config:DisplayConfig)->Result<Self>{
        unsafe{Self::claim(M::MODE,surface.into_raw().into_bytes(),previous,machine,config)}
    }
    /// PT: Seleciona outro buffer e devolve o anterior, sem copiar pixels.
    /// EN: Select another buffer and return the previous one without copying pixels.
    /// # Safety
    /// PT: A nova RAM deve cumprir a reserva e posse exclusiva exigidas por `claim`.
    /// EN: New RAM must satisfy the reservation and exclusive ownership required by `claim`.
    /// Call at VSYNC when a frame boundary is required; this method does not wait.
    pub unsafe fn swap_buffer(&mut self,memory:&'a mut[u8])->Result<&'a mut[u8]>{
        unsafe { self.swap_buffer_with_color_set(memory,self.config.color_set) }
    }
    /// Select a prepared buffer and its palette in one hardware update.
    /// # Safety
    /// Same reservation and exclusive ownership requirements as `swap_buffer`.
    pub unsafe fn swap_buffer_with_color_set(&mut self,memory:&'a mut[u8],set:ColorSet)->Result<&'a mut[u8]>{
        if self.closed{return Err(Error::Closed);}
        if memory.len()<self.mode.bytes(){return Err(Error::BufferTooSmall);}
        let address=memory.as_ptr()as usize;
        if address&511!=0||address<0x400||address.checked_add(self.mode.bytes()).is_none_or(|end|end>0x8000){return Err(Error::InvalidInput);}
        self.config.color_set=set;
        coco_runtime::critical::with(|_|unsafe{select(self.mode,address as u16,self.mode.pia_bits()|self.config.css());});
        Ok(core::mem::replace(&mut self.memory,&mut memory[..self.mode.bytes()]))
    }
}
unsafe fn select(mode:Mode,address:u16,pia:u8){unsafe{
    let old=read_volatile(0xff22 as*const u8);write_volatile(0xff22 as*mut u8,(old&7)|(pia&0xf8));
    for bit in 0..3{write_volatile((0xffc0+bit*2+((mode.sam_bits()as usize>>bit)&1))as*mut u8,0);}
    let base=address>>9;for bit in 0..7{write_volatile((0xffc6+bit*2+((base as usize>>bit)&1))as*mut u8,0);}
}}
impl VideoMemory for HdbDisplay<'_>{
    fn mode(&self)->Mode{self.mode}
    fn memory(&self)->Result<&[u8]>{if self.closed{Err(Error::Closed)}else{Ok(self.memory)}}
    fn memory_mut(&mut self)->Result<&mut[u8]>{if self.closed{Err(Error::Closed)}else{Ok(self.memory)}}
    fn set_color_set(&mut self,set:ColorSet)->Result<()>{
        if self.closed{return Err(Error::Closed);}self.config.color_set=set;
        coco_runtime::critical::with(|_|unsafe{select(self.mode,self.memory.as_ptr()as u16,self.mode.pia_bits()|self.config.css());});Ok(())
    }
    fn close(&mut self)->Result<()>{if !self.closed{coco_runtime::critical::with(|_|unsafe{select(self.previous.mode,self.previous.address,self.pia);});self.closed=true;}Ok(())}
}
impl Drop for HdbDisplay<'_>{fn drop(&mut self){let _=self.close();}}
