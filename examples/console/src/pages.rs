//! Two reserved SAM pages. Render into the hidden page and flip during FS.
use coco_video::{ColorSet, DisplayConfig, Error, Mode, Result, VideoMemory};
use coco_video::hdb::{HdbDisplay, Machine, VideoState};
use core::ptr::{read_volatile, write_volatile};

pub(super) fn wait_for_blank() -> bool {
    // This 64 KiB menu runs with IRQ/FIRQ masked. Select the falling FS
    // edge so the new SAM base is ready before the rising-edge reload.
    unsafe {
        let control = read_volatile(0xff03 as *const u8);
        write_volatile(0xff03 as *mut u8, (control & 0x3c) | 4);
        let _ = read_volatile(0xff02 as *const u8);
        let mut edge = false;
        for _ in 0..8192u16 {
            if read_volatile(0xff03 as *const u8) & 0x80 != 0 {
                edge = true;
                break;
            }
        }
        let _ = read_volatile(0xff02 as *const u8);
        write_volatile(0xff03 as *mut u8, control);
        edge
    }
}

pub(super) struct Pages {
    front: HdbDisplay<'static>,
    back: Option<&'static mut [u8]>,
    color: ColorSet,
    index: usize,
}
impl Pages {
    /// The menu must own SAM/PIA and both linker-reserved video pages.
    pub(super) unsafe fn claim(mode: Mode) -> Result<Self> {
        let front = unsafe { core::slice::from_raw_parts_mut(0x0e00 as *mut u8, mode.bytes()) };
        let back = unsafe { core::slice::from_raw_parts_mut(0x2600 as *mut u8, mode.bytes()) };
        // Start with a blank page; the first glyph paint happens on its peer.
        front.fill(if mode == Mode::Vdg { 0x60 } else if mode.extended_sg() { 0x80 } else { 0 });
        let front = unsafe {
            HdbDisplay::claim(mode, front, VideoState::BASIC, Machine::Coco12, DisplayConfig::default())?
        };
        Ok(Self { front, back: Some(back), color: ColorSet::Primary, index: 0 })
    }

    pub(super) fn index(&self) -> usize { self.index }

    pub(super) fn present(&mut self) -> Result<()> {
        if !wait_for_blank() { return Err(Error::Unsupported); }
        let back = self.back.take().ok_or(Error::Closed)?;
        // SAFETY: Both pages belong exclusively to this guard until close.
        self.back = Some(unsafe { self.front.swap_buffer_with_color_set(back, self.color)? });
        self.index ^= 1;
        Ok(())
    }
}
impl VideoMemory for Pages {
    fn mode(&self) -> Mode { self.front.mode() }
    fn memory(&self) -> Result<&[u8]> { self.back.as_deref().ok_or(Error::Closed) }
    fn memory_mut(&mut self) -> Result<&mut [u8]> { self.back.as_deref_mut().ok_or(Error::Closed) }
    fn set_color_set(&mut self, set: ColorSet) -> Result<()> { self.color = set; Ok(()) }
    fn close(&mut self) -> Result<()> { self.back = None; self.front.close() }
}

impl coco_console::native::TextMemory for Pages {
    fn bytes(&self) -> coco_console::Result<&[u8]> { Ok(self.memory()?) }
    fn bytes_mut(&mut self) -> coco_console::Result<&mut [u8]> { Ok(self.memory_mut()?) }
    fn close(&mut self) -> coco_console::Result<()> { Ok(VideoMemory::close(self)?) }
}
