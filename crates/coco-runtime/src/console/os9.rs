use super::super::{display::{Framebuffer, Mode}, font::Font, Cell, Display, Error, Input, Position, Result, Size};
use crate::fs::File;
use core::marker::PhantomData;

unsafe extern "C" {
    fn coco_console_os9_stat(packet: *mut u8) -> u16;
    fn coco_console_os9_options(packet: *mut u8) -> u16;
    fn coco_console_os9_process(packet: *mut u8) -> u16;
    fn coco_console_os9_unmap(address: u16) -> u16;
    fn coco_console_os9_graphics(packet: *const u8) -> u16;
}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Os9Level { One, Two }

// Level 2's documented process-descriptor DAT image starts at $40. Obtain a
// copy through F$GPrDsc, never by reading hardware or a kernel address.
fn dat_image() -> Result<[u16; 8]> {
    let mut process = [0; 512];
    status(unsafe { coco_console_os9_process(process.as_mut_ptr()) })?;
    let mut image = [0; 8];
    for (i, block) in image.iter_mut().enumerate() { *block = word(&process, 0x40 + i * 2); }
    Ok(image)
}
struct Mappings { before: Option<[u16; 8]>, owned: u8 }
impl Mappings {
    fn new(level: Os9Level) -> Result<Self> {
        Ok(Self { before: if level == Os9Level::Two { Some(dat_image()?) } else { None }, owned: 0 })
    }
    fn record(&mut self) -> Result<()> {
        if let Some(before) = self.before {
            let after = dat_image()?;
            for i in 0..8 {
                // DAT.Free is $333E; allocated entries are physical bank IDs.
                if before[i] == 0x333e && after[i] != before[i] { self.owned |= 1 << i; }
            }
        }
        Ok(())
    }
    fn release(&mut self) -> Result<()> {
        let mut result = Ok(());
        for i in 0..8 {
            if self.owned & (1 << i) != 0 {
                match status(unsafe { coco_console_os9_unmap((i as u16) << 13) }) {
                    Ok(()) => self.owned &= !(1 << i),
                    Err(e) => if result.is_ok() { result = Err(e); },
                }
            }
        }
        result
    }
}
fn status(code: u16) -> Result<()> {
    if code == 0 { Ok(()) } else { Err(Error::Io(crate::io::Error::Os(code as i16))) }
}
fn stat(path: u8, set: bool, code: u8, x: u16, y: u16) -> Result<[u8; 8]> {
    let mut p = [path, set as u8, code, 0, (x >> 8) as u8, x as u8, (y >> 8) as u8, y as u8];
    status(unsafe { coco_console_os9_stat(p.as_mut_ptr()) })?; Ok(p)
}
fn word(p: &[u8], i: usize) -> u16 { u16::from_be_bytes([p[i], p[i + 1]]) }
fn output(path: u8, mut bytes: &[u8]) -> Result<()> {
    while !bytes.is_empty() {
        let n = crate::io::native::write(path as i16, bytes)?;
        if n == 0 { return Err(Error::Io(crate::io::Error::WriteZero)); }
        bytes = &bytes[n..];
    }
    Ok(())
}

/// Own an SCF path and restore its complete option packet before closing it.
struct Session { file: Option<File>, saved: [u8; 34], _local: PhantomData<*mut ()> }
impl Session {
    fn new(file: File, raw_input: bool) -> Result<Self> {
        let mut saved = [0; 34]; saved[0] = file.fd as u8;
        status(unsafe { coco_console_os9_options(saved.as_mut_ptr()) })?;
        if saved[2] != 0 { return Err(Error::Unsupported); } // SCF device type
        let mut this = Self { file: Some(file), saved, _local: PhantomData };
        let mut options = this.saved;
        options[1] = 1;
        // Disable echo, automatic LF and page pause on this path only.
        for index in [4, 5, 7] { options[2 + index] = 0; }
        if raw_input {
            // Preserve NUL bytes and control keys through I$Read. ReadLn editing
            // remains separate; do not repurpose its end-of-record character.
            for index in [1, 15, 16, 17, 24, 25] { options[2 + index] = 0; }
        }
        if let Err(e) = status(unsafe { coco_console_os9_options(options.as_mut_ptr()) }) {
            let _ = this.restore(); return Err(e);
        }
        Ok(this)
    }
    fn path(&self) -> Result<u8> { self.file.as_ref().map(|f| f.fd as u8).ok_or(Error::Closed) }
    fn restore(&mut self) -> Result<()> {
        if self.file.is_some() {
            let mut p = self.saved; p[1] = 1;
            status(unsafe { coco_console_os9_options(p.as_mut_ptr()) })?;
        }
        Ok(())
    }
    fn close(&mut self) -> Result<()> {
        let result = self.restore();
        let closed = if let Some(file) = self.file.take() { file.close().map_err(Error::from) } else { Ok(()) };
        result.and(closed)
    }
}
impl Drop for Session { fn drop(&mut self) { let _ = self.close(); } }

pub struct Os9Input { session: Session }
impl Os9Input {
    /// # Safety
    /// Own this keyboard path exclusively, including other inherited/duplicated
    /// readers. The file must refer to an SCF console, not a regular file/pipe.
    pub unsafe fn claim(file: File) -> Result<Self> { Ok(Self { session: Session::new(file, true)? }) }
    pub fn input_ready(&self) -> Result<bool> {
        crate::os9::input_ready(self.session.path()?).map_err(|e| Error::Io(crate::io::Error::Os(e as i16)))
    }
}
impl Input for Os9Input {
    fn input_ready(&mut self) -> Result<bool> { Os9Input::input_ready(self) }
    fn try_read_byte(&mut self) -> Result<Option<u8>> {
        if !self.input_ready()? { return Ok(None); }
        let mut byte = [0];
        match crate::io::native::read(self.session.path()? as i16, &mut byte) {
            Ok(0) | Err(crate::io::Error::Os(211)) => Err(Error::UnexpectedEof),
            Ok(_) => Ok(Some(byte[0])), Err(e) => Err(e.into()),
        }
    }
    fn idle(&mut self) -> Result<()> {
        self.session.path()?;
        let _ = crate::os9::sleep_ticks(1);
        Ok(())
    }
    fn close(&mut self) -> Result<()> { self.session.close() }
}

/// OS-managed, process-mapped VDG framebuffer. Uses SS.AlfaS/SS.DStat on both
/// levels, including the driver's MMU mapping on Level 2. No user-mode hardware
/// access and no guessed physical addresses. Fonts are rendered by Framebuffer.
pub struct Os9Display<'f> {
    framebuffer: Option<Framebuffer<'static, 'f>>,
    session: Session,
    graphics: bool,
    driver_cursor: Position,
    mappings: Mappings,
}
impl Os9Display<'static> {
    /// # Safety
    /// Own this VDG console and its screen memory exclusively. No other process,
    /// signal handler or path may draw or change modes until close. Enter from
    /// the native alpha display, with no pre-existing graphics allocation. A
    /// window/serial console that lacks the VDG mapping services is unsupported.
    /// `level` must match the running kernel so mapped blocks can be released.
    pub unsafe fn native(file: File, mode: Mode, level: Os9Level) -> Result<Self> {
        unsafe { Self::claim(file, mode, None, 32, false, level) }
    }
}
impl<'f> Os9Display<'f> {
    /// # Safety
    /// Same ownership and initial-mode requirements as `native`. The driver,
    /// not the application, allocates and maps display memory. SG12/24 requires
    /// the optional Level 1 companion and a CoCo 1/2; ordinary PMODE 3/4 works
    /// with existing CoVDG/VTIO drivers supporting SS.DStat.
    pub unsafe fn bitmap(file: File, mode: Mode, font: Font<'f>, columns: u16, alternate_colors: bool, level: Os9Level) -> Result<Self> {
        unsafe { Self::claim(file, mode, Some(font), columns, alternate_colors, level) }
    }
    unsafe fn claim(file: File, mode: Mode, font: Option<Font<'f>>, columns: u16, alternate_colors: bool, level: Os9Level) -> Result<Self> {
        if !mode.supports(columns, font.as_ref()) { return Err(Error::InvalidInput); }
        if level == Os9Level::Two && matches!(mode, Mode::Sg12 | Mode::Sg24) { return Err(Error::Unsupported); }
        let session = Session::new(file, false)?;
        let path = session.path()?;
        let mappings = Mappings::new(level)?;
        let mut this = Self { framebuffer: None, session, graphics: false, driver_cursor: Position::new(0, 0), mappings };
        if level == Os9Level::Two { output(path, &[27, 0x21])?; }
        // Reject terminals whose screen mapping contract is not VDG compatible.
        let alpha = stat(path, false, 0x1c, 0, 0); // SS.AlfaS
        this.mappings.record()?;
        let alpha = alpha?;
        let cursor = stat(path, false, 0x25, 0, 0)?; // SS.Cursr
        this.driver_cursor = Position::new(word(&cursor, 4).saturating_sub(32).min(31), word(&cursor, 6).saturating_sub(32).min(15));
        if matches!(mode, Mode::Sg12 | Mode::Sg24) {
            let probe = stat(path, false, 0xcc, 0, 0)?;
            if word(&probe, 4) != 0x4354 || word(&probe, 6) != 1 { return Err(Error::Unsupported); }
        }
        output(path, &[5, 32])?; // hide the driver's cursor before direct rendering
        let address = if mode == Mode::Vdg { word(&alpha, 4) } else {
            // Native VDG graphics mode: format 0=PMODE4, 1=PMODE3.
            this.graphics = true; // cleanup even if allocation/mapping fails
            let request = [path, if mode == Mode::Pmode3 { 1 } else { 0 }, if alternate_colors { 4 } else { 0 }];
            status(unsafe { coco_console_os9_graphics(request.as_ptr()) })?;
            let graphics = stat(path, false, 0x12, 0, 0);
            this.mappings.record()?;
            let graphics = graphics?;
            if matches!(mode, Mode::Sg12 | Mode::Sg24) { stat(path, true, 0xcc, mode.sam_bits() as u16, 0)?; }
            word(&graphics, 4)
        };
        let len = mode.bytes();
        if address == 0 || (address as usize).checked_add(len).is_none() { return Err(Error::InvalidInput); }
        let memory = unsafe { core::slice::from_raw_parts_mut(address as *mut u8, len) };
        this.framebuffer = Some(match font {
            Some(f) => Framebuffer::bitmap(mode, memory, f, columns)?,
            None => Framebuffer::native(mode, memory)?,
        });
        Ok(this)
    }
    pub fn framebuffer(&self) -> Result<&Framebuffer<'static, 'f>> { self.framebuffer.as_ref().ok_or(Error::Closed) }
    /// Edit the caller-owned font without exposing an owned mapped framebuffer
    /// which could otherwise be moved out of this guard with mem::replace.
    pub fn font_mut(&mut self) -> Result<Option<&mut Font<'f>>> {
        Ok(self.framebuffer.as_mut().ok_or(Error::Closed)?.font_mut())
    }
    fn framebuffer_mut(&mut self) -> Result<&mut Framebuffer<'static, 'f>> { self.framebuffer.as_mut().ok_or(Error::Closed) }
}
impl Display for Os9Display<'_> {
    fn size(&self) -> Size { self.framebuffer.as_ref().map_or(Size::new(0, 0), |f| f.size()) }
    fn draw_cell(&mut self, p: Position, cell: Cell) -> Result<()> { self.framebuffer_mut()?.draw_cell(p, cell) }
    fn copy_cells(&mut self, p: Position, size: Size, to: Position) -> Result<()> { self.framebuffer_mut()?.copy_cells(p, size, to) }
    fn cursor(&mut self, p: Option<Position>) -> Result<()> { self.framebuffer_mut()?.cursor(p) }
    fn bell(&mut self) -> Result<()> { output(self.session.path()?, &[7]) }
    fn close(&mut self) -> Result<()> {
        let path = match self.session.path() { Ok(path) => path, Err(Error::Closed) => return self.mappings.release(), Err(e) => return Err(e) };
        let mut result = Ok(());
        fn remember(first: &mut Result<()>, next: Result<()>) {
            if first.is_ok() { *first = next; }
        }
        let mut framebuffer = self.framebuffer.take();
        if let Some(fb) = framebuffer.as_mut() { remember(&mut result, fb.cursor(None)); }
        if self.graphics {
            // Stop borrowing the screen before the driver releases it. Continue
            // all cleanup even when a partly initialized driver reports error.
            drop(framebuffer);
            self.graphics = false;
            remember(&mut result, output(path, &[18]));
        } else if let Some(fb) = framebuffer {
            // The driver's saved character predates direct drawing. Move away,
            // repair the overwritten byte, then resynchronize its saved glyph.
            let old = self.driver_cursor;
            let offset = old.row as usize * 32 + old.column as usize;
            let address = fb.address();
            let byte = unsafe { core::ptr::read_volatile((address + offset) as *const u8) };
            let temporary = if old == Position::new(0, 0) { Position::new(1, 0) } else { Position::new(0, 0) };
            remember(&mut result, output(path, &[2, temporary.column as u8 + 32, temporary.row as u8 + 32]));
            unsafe { core::ptr::write_volatile((address + offset) as *mut u8, byte); }
            remember(&mut result, output(path, &[2, old.column as u8 + 32, old.row as u8 + 32]));
            drop(fb);
        }
        remember(&mut result, output(path, &[5, 33]));
        remember(&mut result, self.mappings.release());
        remember(&mut result, self.session.close());
        result
    }
}
impl Drop for Os9Display<'_> {
    fn drop(&mut self) { let _ = self.close(); }
}
