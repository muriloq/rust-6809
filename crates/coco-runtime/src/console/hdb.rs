use super::super::{display::{Framebuffer, Mode}, Cell, Display, Error, Input, Position, Result, Size};
use core::{marker::PhantomData, ptr::{read_volatile, write_volatile}};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Machine { Coco12, Coco3Compatibility }
/// SAM registers cannot be read back. The caller supplies the actual previous
/// video state so close can restore it. This does not restore old screen bytes.
#[derive(Clone, Copy, Debug)]
pub struct VideoState { pub mode: Mode, pub address: u16 }
impl VideoState { pub const BASIC: Self = Self { mode: Mode::Vdg, address: 0x0400 }; }

pub struct HdbDisplay<'m, 'f> {
    framebuffer: Framebuffer<'m, 'f>,
    previous: VideoState,
    pia: u8,
    closed: bool,
    _local: PhantomData<*mut ()>,
}
impl<'m, 'f> HdbDisplay<'m, 'f> {
    /// # Safety
    /// Own the SAM/VDG display exclusively, including firmware and IRQ users.
    /// `previous` must describe the real SAM video state. BASIC's RAM/ROM must
    /// remain initialized and mapped. The framebuffer must be linker-reserved
    /// writable RAM, 512-byte aligned, outside code, stacks and BASIC disk work
    /// areas. On CoCo 3, the caller must already have selected CoCo 2 compatible
    /// video; this guard does not guess write-only GIME state. SG12/24 require a
    /// CoCo 1/2. Do not call BASIC text output while this display is active.
    pub unsafe fn claim(framebuffer: Framebuffer<'m, 'f>, previous: VideoState, machine: Machine, alternate_colors: bool) -> Result<Self> {
        let address = framebuffer.address();
        let end = address.checked_add(framebuffer.mode().bytes()).ok_or(Error::InvalidInput)?;
        if address & 511 != 0 || end > 0x8000 || address < 0x400 || previous.address & 511 != 0 {
            return Err(Error::InvalidInput);
        }
        if machine == Machine::Coco3Compatibility && matches!(framebuffer.mode(), Mode::Sg12 | Mode::Sg24) { return Err(Error::Unsupported); }
        let pia = crate::critical::with(|_| unsafe { read_volatile(0xff22 as *const u8) });
        crate::critical::with(|_| unsafe {
            select(framebuffer.mode(), address as u16, framebuffer.mode().pia_bits() | if alternate_colors { 8 } else { 0 });
        });
        Ok(Self { framebuffer, previous, pia, closed: false, _local: PhantomData })
    }
    pub fn framebuffer(&self) -> &Framebuffer<'m, 'f> { &self.framebuffer }
    pub fn framebuffer_mut(&mut self) -> &mut Framebuffer<'m, 'f> { &mut self.framebuffer }
    fn active(&self) -> Result<()> { if self.closed { Err(Error::Closed) } else { Ok(()) } }
}
unsafe fn select(mode: Mode, address: u16, pia: u8) { unsafe {
    let current = read_volatile(0xff22 as *const u8);
    write_volatile(0xff22 as *mut u8, (current & 7) | (pia & 0xf8));
    for bit in 0..3 { write_volatile((0xffc0 + bit * 2 + ((mode.sam_bits() as usize >> bit) & 1)) as *mut u8, 0); }
    let base = address >> 9;
    for bit in 0..7 { write_volatile((0xffc6 + bit * 2 + ((base as usize >> bit) & 1)) as *mut u8, 0); }
}}
impl Display for HdbDisplay<'_, '_> {
    fn size(&self) -> Size { self.framebuffer.size() }
    fn draw_cell(&mut self, p: Position, cell: Cell) -> Result<()> { self.active()?; self.framebuffer.draw_cell(p, cell) }
    fn copy_cells(&mut self, p: Position, size: Size, to: Position) -> Result<()> { self.active()?; self.framebuffer.copy_cells(p, size, to) }
    fn cursor(&mut self, p: Option<Position>) -> Result<()> { self.active()?; self.framebuffer.cursor(p) }
    fn close(&mut self) -> Result<()> {
        if !self.closed {
            self.framebuffer.cursor(None)?;
            crate::critical::with(|_| unsafe { select(self.previous.mode, self.previous.address, self.pia); });
            self.closed = true;
        }
        Ok(())
    }
}
impl Drop for HdbDisplay<'_, '_> { fn drop(&mut self) { let _ = self.close(); } }

/// Firmware keyboard input. This borrows a firmware ownership token so another
/// firmware client cannot read the keyboard concurrently through safe Rust.
pub struct FirmwareInput<'a> { firmware: &'a mut crate::basic::Firmware, pending: Option<u8> }
impl<'a> FirmwareInput<'a> {
    pub fn new(firmware: &'a mut crate::basic::Firmware) -> Self { Self { firmware, pending: None } }
    /// BASIC's poll vector consumes an ASCII key. Retain that key in a
    /// one-byte lookahead so readiness queries never lose it to the caller.
    pub fn input_ready(&mut self) -> Result<bool> {
        if self.pending.is_none() { self.pending = self.firmware.poll_key(); }
        Ok(self.pending.is_some())
    }
}
impl Input for FirmwareInput<'_> {
    fn input_ready(&mut self) -> Result<bool> { FirmwareInput::input_ready(self) }
    fn try_read_byte(&mut self) -> Result<Option<u8>> { Ok(self.pending.take().or_else(|| self.firmware.poll_key())) }
    fn idle(&mut self) -> Result<()> {
        // A short bounded pause gives a lone Escape a useful keyboard timeout.
        for _ in 0..256 { unsafe { let _ = read_volatile(0x112 as *const u8); } }
        Ok(())
    }
}
