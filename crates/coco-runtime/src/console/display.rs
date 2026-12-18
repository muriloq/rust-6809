//! Software rendering independent of hardware ownership. Framebuffer borrows
//! are exclusive; a platform display guard selects the actual video mode.
use super::{font::Font, Cell, Display, Error, Position, Result, Size};
use core::ptr::{read_volatile, write_volatile};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Mode { Vdg, Sg12, Sg24, Pmode3, Pmode4 }
impl Mode {
    pub const fn bytes(self) -> usize { match self { Self::Vdg => 512, Self::Sg12 => 3072, _ => 6144 } }
    pub const fn pixels(self) -> (u16, u16) {
        match self { Self::Vdg | Self::Pmode4 => (256, 192), Self::Sg12 => (64, 96), Self::Sg24 => (64, 192), Self::Pmode3 => (128, 192) }
    }
    pub const fn sam_bits(self) -> u8 { match self { Self::Vdg => 0, Self::Sg12 => 4, _ => 6 } }
    pub const fn pia_bits(self) -> u8 { match self { Self::Pmode3 => 0xe0, Self::Pmode4 => 0xf0, _ => 0 } }
    pub fn supports(self, columns: u16, font: Option<&Font<'_>>) -> bool {
        if matches!(self, Self::Sg12 | Self::Sg24) && !cfg!(feature = "console-sg") { return false; }
        if matches!(self, Self::Pmode3 | Self::Pmode4) && !cfg!(feature = "console-pmode") { return false; }
        if !matches!(columns, 32 | 40 | 51) { return false; }
        match font {
            None => matches!(self, Self::Vdg | Self::Sg12 | Self::Sg24) && columns == 32,
            Some(f) => self != Self::Vdg && columns.checked_mul(f.width() as u16).is_some_and(|n| n <= self.pixels().0) && f.height() as u16 <= self.pixels().1,
        }
    }
}

pub struct Framebuffer<'m, 'f> {
    memory: &'m mut [u8],
    mode: Mode,
    font: Option<Font<'f>>,
    size: Size,
    cell_width: u8,
    cell_height: u8,
    cursor: Option<Position>,
}
impl<'m> Framebuffer<'m, 'static> {
    pub fn native(mode: Mode, memory: &'m mut [u8]) -> Result<Self> { Self::create(mode, memory, None, 32) }
}
impl<'m, 'f> Framebuffer<'m, 'f> {
    pub fn bitmap(mode: Mode, memory: &'m mut [u8], font: Font<'f>, columns: u16) -> Result<Self> {
        Self::create(mode, memory, Some(font), columns)
    }
    fn create(mode: Mode, memory: &'m mut [u8], font: Option<Font<'f>>, columns: u16) -> Result<Self> {
        if memory.len() < mode.bytes() { return Err(Error::BufferTooSmall); }
        if !mode.supports(columns, font.as_ref()) { return Err(Error::InvalidInput); }
        let rows = font.as_ref().map_or(16, |f| mode.pixels().1 / f.height() as u16);
        let cell_width = font.as_ref().map_or(8, Font::width);
        let cell_height = font.as_ref().map_or(12, Font::height);
        let memory = &mut memory[..mode.bytes()];
        // Clear margins too: arbitrary font heights and 51-column fonts leave
        // pixels outside the cell grid which Terminal cannot address.
        let blank = if font.is_none() { 0x60 } else if matches!(mode, Mode::Sg12 | Mode::Sg24) { 0x80 } else { 0 };
        for byte in memory.iter_mut() { unsafe { write_volatile(byte, blank); } }
        Ok(Self { memory, mode, font, size: Size::new(columns, rows), cell_width, cell_height, cursor: None })
    }
    pub fn mode(&self) -> Mode { self.mode }
    pub fn font(&self) -> Option<&Font<'f>> { self.font.as_ref() }
    /// Edit glyph bytes. Replacing the font with different cell dimensions
    /// makes draw_cell return InvalidInput; rebuild the renderer to resize.
    /// Cursor cleanup and pixel copies always retain the original cell grid.
    pub fn font_mut(&mut self) -> Option<&mut Font<'f>> { self.font.as_mut() }
    /// Read-only bytes, including a visible software cursor if enabled.
    pub fn memory(&self) -> &[u8] { self.memory }
    pub fn address(&self) -> usize { self.memory.as_ptr() as usize }
    fn read(&self, offset: usize) -> u8 { unsafe { read_volatile(self.memory.as_ptr().add(offset)) } }
    fn write(&mut self, offset: usize, value: u8) { unsafe { write_volatile(self.memory.as_mut_ptr().add(offset), value); } }
    fn native_lines(&self) -> usize {
        if !cfg!(feature = "console-sg") { return 1; }
        match self.mode { Mode::Sg12 => 6, Mode::Sg24 => 12, _ => 1 }
    }
    fn pixel_address(&self, x: u16, y: u16) -> (usize, u8, u8) {
        match self.mode {
            Mode::Pmode4 if cfg!(feature = "console-pmode") => (y as usize * 32 + x as usize / 8, 0x80 >> (x % 8), (7 - x % 8) as u8),
            Mode::Pmode3 if cfg!(feature = "console-pmode") => { let shift = (3 - x % 4) as u8 * 2; (y as usize * 32 + x as usize / 4, 3 << shift, shift) }
            _ if cfg!(feature = "console-sg") => (y as usize * 32 + x as usize / 2, if x % 2 == 0 { 10 } else { 5 }, 0),
            _ => (0, 0, 0),
        }
    }
    fn pixel(&mut self, x: u16, y: u16, on: bool, cell: Cell) {
        let (offset, mask, shift) = self.pixel_address(x, y);
        let old = self.read(offset);
        let fg = if cell.style.inverse() { cell.style.background() } else { cell.style.foreground() };
        let bg = if cell.style.inverse() { cell.style.foreground() } else { cell.style.background() };
        let value = match self.mode {
            // CoCo VDG palettes are fixed: colors are palette indices, modulo 4.
            Mode::Pmode3 if cfg!(feature = "console-pmode") => (old & !mask) | ((if on { fg } else { bg } & 3) << shift),
            Mode::Pmode4 if cfg!(feature = "console-pmode") => if on != cell.style.inverse() { old | mask } else { old & !mask },
            _ if cfg!(feature = "console-sg") => {
                // SG stores one foreground color for each pair of pixels;
                // background is always black. Duplicate both SG4 bit pairs so
                // either VDG half-cell phase yields the selected pixel.
                let bits = if on != cell.style.inverse() { old | mask } else { old & !mask };
                0x80 | ((cell.style.foreground() & 7) << 4) | (bits & 15)
            }
            _ => old,
        };
        self.write(offset, value);
    }
    fn toggle_cursor(&mut self, p: Position) {
        if self.font.is_none() {
            let lines = self.native_lines();
            for scan in 0..lines {
                let offset = (p.row as usize * lines + scan) * 32 + p.column as usize;
                self.write(offset, self.read(offset) ^ 0x40);
            }
        } else {
            if !cfg!(any(feature = "console-pmode", feature = "console-sg")) { return; }
            let width = self.cell_width as u16;
            let y = (p.row + 1) * self.cell_height as u16 - 1;
            for x in p.column * width..(p.column + 1) * width {
                let (offset, mask, _) = self.pixel_address(x, y);
                self.write(offset, self.read(offset) ^ mask);
            }
        }
    }
    fn hide_cursor(&mut self) {
        if let Some(p) = self.cursor.take() { self.toggle_cursor(p); }
    }
    fn valid_rect(&self, p: Position, size: Size) -> bool {
        p.column <= self.size.columns && p.row <= self.size.rows
            && size.columns <= self.size.columns - p.column && size.rows <= self.size.rows - p.row
    }
}
impl Display for Framebuffer<'_, '_> {
    fn size(&self) -> Size { self.size }
    fn draw_cell(&mut self, p: Position, cell: Cell) -> Result<()> {
        if p.column >= self.size.columns || p.row >= self.size.rows { return Err(Error::InvalidInput); }
        // font_mut permits safe mem::replace. A replacement must not enlarge
        // the cell grid beyond the originally validated framebuffer geometry.
        if self.font.as_ref().is_some_and(|f| f.width() != self.cell_width || f.height() != self.cell_height) {
            return Err(Error::InvalidInput);
        }
        self.hide_cursor();
        if self.font.is_none() {
            let code = (cell.glyph.to_ascii_uppercase() & 63) | if cell.style.inverse() { 0 } else { 0x40 };
            let lines = self.native_lines();
            for line in 0..lines { self.write((p.row as usize * lines + line) * 32 + p.column as usize, code); }
        } else {
            if !cfg!(any(feature = "console-pmode", feature = "console-sg")) { return Err(Error::Unsupported); }
            let (width, height) = (self.cell_width as u16, self.cell_height as u16);
            for y in 0..height {
                let bits = self.font.as_ref().unwrap().row(cell.glyph, y as u8);
                for x in 0..width {
                    let on = (bits & (0x80 >> x) != 0) || (cell.style.underline() && y == height - 1)
                        || (cell.style.bold() && x != 0 && bits & (0x80 >> (x - 1)) != 0);
                    self.pixel(p.column * width + x, p.row * height + y, on, cell);
                }
            }
        }
        Ok(())
    }
    fn copy_cells(&mut self, source: Position, size: Size, destination: Position) -> Result<()> {
        if !self.valid_rect(source, size) || !self.valid_rect(destination, size) { return Err(Error::InvalidInput); }
        self.hide_cursor();
        if self.font.is_none() {
            let lines = self.native_lines();
            let rows = size.rows as usize * lines;
            for step in 0..rows {
                let y = if destination.row > source.row { rows - 1 - step } else { step };
                for step_x in 0..size.columns as usize {
                    let x = if destination.column > source.column { size.columns as usize - 1 - step_x } else { step_x };
                    let from = (source.row as usize * lines + y) * 32 + source.column as usize + x;
                    let to = (destination.row as usize * lines + y) * 32 + destination.column as usize + x;
                    self.write(to, self.read(from));
                }
            }
        } else {
            if !cfg!(any(feature = "console-pmode", feature = "console-sg")) { return Err(Error::Unsupported); }
            let (w, h) = (self.cell_width as u16, self.cell_height as u16);
            for step_y in 0..size.rows * h {
                let y = if destination.row > source.row { size.rows * h - 1 - step_y } else { step_y };
                for step_x in 0..size.columns * w {
                    let x = if destination.column > source.column { size.columns * w - 1 - step_x } else { step_x };
                    let (from, mask, shift) = self.pixel_address(source.column * w + x, source.row * h + y);
                    let value = self.read(from);
                    let (to, to_mask, to_shift) = self.pixel_address(destination.column * w + x, destination.row * h + y);
                    let bits = match self.mode {
                        Mode::Pmode3 | Mode::Pmode4 => ((value & mask) >> shift) << to_shift,
                        _ => if value & mask != 0 { to_mask } else { 0 },
                    };
                    let old = self.read(to);
                    let merged = (old & !to_mask) | bits;
                    self.write(to, if matches!(self.mode, Mode::Sg12 | Mode::Sg24) { 0x80 | (value & 0x70) | (merged & 15) } else { merged });
                }
            }
        }
        Ok(())
    }
    fn cursor(&mut self, p: Option<Position>) -> Result<()> {
        if let Some(p) = p { if p.column >= self.size.columns || p.row >= self.size.rows { return Err(Error::InvalidInput); } }
        self.hide_cursor();
        if let Some(p) = p { self.toggle_cursor(p); self.cursor = Some(p); }
        Ok(())
    }
}
impl Drop for Framebuffer<'_, '_> { fn drop(&mut self) { self.hide_cursor(); } }

/// In-memory cell renderer, also useful as an independent terminal test oracle.
pub struct CellDisplay<'a> { cells: &'a mut [Cell], size: Size, cursor: Option<Position> }
impl<'a> CellDisplay<'a> {
    pub fn new(cells: &'a mut [Cell], size: Size) -> Result<Self> {
        let n = size.cells()?;
        if cells.len() < n { return Err(Error::BufferTooSmall); }
        Ok(Self { cells: &mut cells[..n], size, cursor: None })
    }
    pub fn cells(&self) -> &[Cell] { self.cells }
    pub fn cursor_position(&self) -> Option<Position> { self.cursor }
}
impl Display for CellDisplay<'_> {
    fn size(&self) -> Size { self.size }
    fn draw_cell(&mut self, p: Position, cell: Cell) -> Result<()> {
        if p.column >= self.size.columns || p.row >= self.size.rows { return Err(Error::InvalidInput); }
        self.cells[p.row as usize * self.size.columns as usize + p.column as usize] = cell; Ok(())
    }
    fn copy_cells(&mut self, source: Position, size: Size, destination: Position) -> Result<()> {
        for p in [source, destination] {
            if p.column > self.size.columns || p.row > self.size.rows || size.columns > self.size.columns - p.column || size.rows > self.size.rows - p.row { return Err(Error::InvalidInput); }
        }
        for step in 0..size.rows {
            let y = if destination.row > source.row { size.rows - 1 - step } else { step };
            let from = (source.row + y) as usize * self.size.columns as usize + source.column as usize;
            let to = (destination.row + y) as usize * self.size.columns as usize + destination.column as usize;
            self.cells.copy_within(from..from + size.columns as usize, to);
        }
        Ok(())
    }
    fn cursor(&mut self, p: Option<Position>) -> Result<()> { self.cursor = p; Ok(()) }
}
