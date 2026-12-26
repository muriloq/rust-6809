//! PT: Propriedade exclusiva de SAM/VDG. EN: Exclusive SAM/VDG ownership.
use crate::*;
use core::{marker::PhantomData,ptr::{read_volatile,write_volatile}};
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub enum Machine{Coco12,Coco3Compatibility}
impl Machine {
    /// Query SAM modes before claiming any display memory.
    pub fn capabilities(self)->VideoCapabilities {
        let mut modes=VideoCapabilities::default();
        for mode in [Mode::Vdg,Mode::Pmode0,Mode::Pmode1,Mode::Pmode2,Mode::Pmode3,Mode::Pmode4,Mode::Sg4,
                     Mode::Sg8,Mode::Sg12,Mode::Sg24] {
            if self==Self::Coco12||!mode.extended_sg(){modes=modes.with_mode(mode,true);}
        }
        modes.vsync_present=true;
        modes
    }
}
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
        let address=page_address(mode,memory)?;
        if previous.address&511!=0{return Err(Error::InvalidInput);}
        if machine==Machine::Coco3Compatibility&&mode.extended_sg(){return Err(Error::Unsupported);}
        let pia=coco_runtime::critical::with(|_|unsafe{read_volatile(0xff22 as*const u8)});
        coco_runtime::critical::with(|_|unsafe{select(mode,address,mode.pia_bits()|config.css());});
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
        let address=page_address(self.mode,memory)?;
        self.config.color_set=set;
        coco_runtime::critical::with(|_|unsafe{select(self.mode,address,self.mode.pia_bits()|self.config.css());});
        Ok(core::mem::replace(&mut self.memory,&mut memory[..self.mode.bytes()]))
    }
}
fn page_address(mode: Mode, memory: &[u8]) -> Result<u16> {
    if memory.len() < mode.bytes() { return Err(Error::BufferTooSmall); }
    let address = memory.as_ptr() as usize;
    if address & 511 != 0 || address < 0x400
        || address.checked_add(mode.bytes()).is_none_or(|end| end > 0x8000)
    { return Err(Error::InvalidInput); }
    Ok(address as u16)
}

/// Own two SAM-addressable video pages. The `VideoMemory` interface exposes
/// the hidden page and queues its color set for the next presentation.
pub struct DoubleBuffer<'a> {
    front: HdbDisplay<'a>,
    back: &'a mut [u8],
    color: ColorSet,
    back_index: usize,
    validated: [bool;2],
}

impl<'a> DoubleBuffer<'a> {
    /// Display the first page. Both pages retain the caller's initial bytes.
    ///
    /// # Safety
    /// Both pages must satisfy `HdbDisplay::claim` and remain exclusively
    /// reserved. The caller must also own the PIA0 B field-sync source.
    pub unsafe fn claim(
        mode: Mode, front: &'a mut [u8], back: &'a mut [u8], previous: VideoState,
        machine: Machine, config: DisplayConfig,
    ) -> Result<Self> {
        page_address(mode, back)?;
        let front = unsafe { HdbDisplay::claim(mode, front, previous, machine, config)? };
        Ok(Self { front, back: &mut back[..mode.bytes()], color: config.color_set, back_index: 1, validated:[false;2] })
    }

    /// Index of the page available for drawing, starting at 1.
    pub fn back_index(&self) -> usize { self.back_index }

    /// Borrow the visible page for reading and the hidden page for drawing.
    /// The pages remain disjoint and cannot be presented while borrowed.
    pub fn pages(&mut self) -> Result<(&[u8], &mut [u8])> {
        if self.front.closed { return Err(Error::Closed); }
        self.validated[self.back_index]=false;
        Ok((&*self.front.memory, &mut *self.back))
    }

    /// Present the hidden page at VSYNC. Timeout leaves both pages and the
    /// queued color unchanged. The previous front page becomes writable.
    pub fn present(&mut self) -> Result<()> {
        if self.front.closed { return Err(Error::Closed); }
        let address = self.back.as_ptr() as u16;
        coco_runtime::critical::with(|_| {
            if !unsafe { coco_runtime::hardware::wait_for_vsync() } { return Err(Error::TimedOut); }
            // The SAM latches the complete address at the rising FS edge.
            // Commit it before updating the PIA or swapping the software state.
            unsafe {
                select_page(address);
                if self.front.config.color_set != self.color {
                    write_video_pins(self.front.mode.pia_bits() | DisplayConfig { color_set: self.color }.css());
                }
            }
            core::mem::swap(&mut self.front.memory, &mut self.back);
            self.front.config.color_set = self.color;
            self.back_index ^= 1;
            Ok(())
        })
    }

    /// Release the buffers while leaving the current page selected.
    ///
    /// # Safety
    /// The caller must keep the displayed RAM reserved and intact until
    /// another owner claims the video hardware or selects another page.
    pub unsafe fn leave_displayed(mut self) {
        self.front.closed = true;
    }
}

impl VideoMemory for DoubleBuffer<'_> {
    fn mode(&self) -> Mode { self.front.mode }
    fn capabilities(&self) -> VideoCapabilities {
        let mut caps=VideoCapabilities::default().with_mode(self.mode(),true);
        caps.vsync_present=true;
        caps
    }
    fn memory(&self) -> Result<&[u8]> {
        if self.front.closed { Err(Error::Closed) } else { Ok(self.back) }
    }
    fn memory_mut(&mut self) -> Result<&mut [u8]> {
        self.validated[self.back_index]=false;
        if self.front.closed { Err(Error::Closed) } else { Ok(self.back) }
    }
    fn surface<M:crate::VideoMode>(&mut self)->Result<coco_graphics::ValidatedSurface<'_,M>>{
        if self.front.closed{return Err(Error::Closed);}if self.front.mode!=M::MODE{return Err(Error::InvalidInput);}
        if M::KIND<2{return Ok(coco_graphics::ValidatedSurface::from_bytes(self.back)?);}
        // Flags follow physical page indices across present(). All public raw
        // mutable borrows invalidate the corresponding page before returning.
        Ok(unsafe{coco_graphics::ValidatedSurface::from_cached_bytes(self.back,&mut self.validated[self.back_index])}?)
    }
    unsafe fn canonical_memory_mut(&mut self)->Result<&mut[u8]>{
        if self.front.closed{Err(Error::Closed)}else{Ok(self.back)}
    }
    fn set_color_set(&mut self, set: ColorSet) -> Result<()> {
        if self.front.closed { return Err(Error::Closed); }
        self.color = set;
        Ok(())
    }
    fn close(&mut self) -> Result<()> { self.front.close() }
}

unsafe fn write_video_pins(pia: u8) {
    unsafe {
        let old = read_volatile(0xff22 as *const u8);
        write_volatile(0xff22 as *mut u8, (old & 7) | (pia & 0xf8));
    }
}

// Constant masks and register addresses keep the seven stores inside the
// short interval between the FS edge we poll and the SAM address reload.
unsafe fn select_page(address: u16) {
    let [high, _] = address.to_be_bytes();
    macro_rules! select_bit {
        ($mask:literal, $register:literal) => {
            unsafe {
                if high & $mask == 0 {
                    write_volatile($register as *mut u8, 0);
                } else {
                    write_volatile(($register + 1) as *mut u8, 0);
                }
            }
        };
    }
    select_bit!(0x02, 0xffc6);
    select_bit!(0x04, 0xffc8);
    select_bit!(0x08, 0xffca);
    select_bit!(0x10, 0xffcc);
    select_bit!(0x20, 0xffce);
    select_bit!(0x40, 0xffd0);
    select_bit!(0x80, 0xffd2);
}

unsafe fn select(mode:Mode,address:u16,pia:u8){unsafe{
    write_video_pins(pia);
    for bit in 0..3{write_volatile((0xffc0+bit*2+((mode.sam_bits()as usize>>bit)&1))as*mut u8,0);}
    select_page(address);
}}
impl VideoMemory for HdbDisplay<'_>{
    fn mode(&self)->Mode{self.mode}
    fn capabilities(&self)->VideoCapabilities{VideoCapabilities::default().with_mode(self.mode,true)}
    fn memory(&self)->Result<&[u8]>{if self.closed{Err(Error::Closed)}else{Ok(self.memory)}}
    fn memory_mut(&mut self)->Result<&mut[u8]>{if self.closed{Err(Error::Closed)}else{Ok(self.memory)}}
    fn set_color_set(&mut self,set:ColorSet)->Result<()>{
        if self.closed{return Err(Error::Closed);}self.config.color_set=set;
        coco_runtime::critical::with(|_|unsafe{select(self.mode,self.memory.as_ptr()as u16,self.mode.pia_bits()|self.config.css());});Ok(())
    }
    fn close(&mut self)->Result<()>{if !self.closed{coco_runtime::critical::with(|_|unsafe{select(self.previous.mode,self.previous.address,self.pia);});self.closed=true;}Ok(())}
}
impl Drop for HdbDisplay<'_>{fn drop(&mut self){let _=self.close();}}
