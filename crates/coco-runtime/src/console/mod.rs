//! Allocation-free CoCo terminal, renderers, fonts and keyboard input.
//!
//! [`Terminal`] interprets the same commands whether they arrive as Rust method
//! calls or ANSI escapes. A retained, caller-owned [`Cell`] canvas enables manual
//! horizontal panning. Display and input implementations are replaceable.
mod terminal;
mod input;
pub mod display;
pub mod font;
pub mod platform;
pub use terminal::{Batch, Erase, Terminal};
pub use input::{Input, Key, KeyEncoding, Keyboard, LineEnd, LineRead, NoInput, ReaderInput};

pub type Result<T> = core::result::Result<T, Error>;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Error {
    InvalidInput,
    Unsupported,
    BufferTooSmall,
    Closed,
    UnexpectedEof,
    Io(crate::io::Error),
}
impl From<crate::io::Error> for Error {
    fn from(e: crate::io::Error) -> Self { Self::Io(e) }
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Position { pub column: u16, pub row: u16 }
impl Position {
    pub const fn new(column: u16, row: u16) -> Self { Self { column, row } }
}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Size { pub columns: u16, pub rows: u16 }
impl Size {
    pub const fn new(columns: u16, rows: u16) -> Self { Self { columns, rows } }
    pub fn cells(self) -> Result<usize> {
        if self.columns == 0 || self.rows == 0 { return Err(Error::InvalidInput); }
        (self.columns as usize).checked_mul(self.rows as usize).ok_or(Error::InvalidInput)
    }
}

/// ANSI colors 0..7; bold, underline and inverse occupy the flag byte.
/// Unsupported visual attributes are approximated by individual displays.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Style { colors: u8, flags: u8 }
impl Style {
    pub const DEFAULT: Self = Self { colors: 7, flags: 0 };
    pub const fn new(foreground: u8, background: u8) -> Self {
        Self { colors: (foreground & 7) | ((background & 7) << 4), flags: 0 }
    }
    pub const fn foreground(self) -> u8 { self.colors & 7 }
    pub const fn background(self) -> u8 { self.colors >> 4 }
    pub const fn bold(self) -> bool { self.flags & 1 != 0 }
    pub const fn underline(self) -> bool { self.flags & 2 != 0 }
    pub const fn inverse(self) -> bool { self.flags & 4 != 0 }
    pub fn set_foreground(&mut self, color: u8) { self.colors = (self.colors & 0xf0) | (color & 7); }
    pub fn set_background(&mut self, color: u8) { self.colors = (self.colors & 15) | ((color & 7) << 4); }
    pub fn set_bold(&mut self, enabled: bool) { self.flag(1, enabled); }
    pub fn set_underline(&mut self, enabled: bool) { self.flag(2, enabled); }
    pub fn set_inverse(&mut self, enabled: bool) { self.flag(4, enabled); }
    fn flag(&mut self, bit: u8, enabled: bool) {
        if enabled { self.flags |= bit; } else { self.flags &= !bit; }
    }
}
impl Default for Style { fn default() -> Self { Self::DEFAULT } }

/// Three bytes per retained character, including attributes. No heap required.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Cell { pub glyph: u8, pub style: Style }
impl Cell {
    pub const BLANK: Self = Self { glyph: b' ', style: Style::DEFAULT };
    pub const fn new(glyph: u8, style: Style) -> Self { Self { glyph, style } }
}
impl Default for Cell { fn default() -> Self { Self::BLANK } }

/// Cell renderer. `copy_cells` must have memmove semantics for overlap.
/// Coordinates are always within `size()`. Implementations must not wrap or
/// scroll implicitly when drawing the bottom-right cell.
pub trait Display {
    fn size(&self) -> Size;
    fn draw_cell(&mut self, position: Position, cell: Cell) -> Result<()>;
    fn copy_cells(&mut self, source: Position, size: Size, destination: Position) -> Result<()>;
    fn cursor(&mut self, _position: Option<Position>) -> Result<()> { Ok(()) }
    fn bell(&mut self) -> Result<()> { Ok(()) }
    fn flush(&mut self) -> Result<()> { Ok(()) }
    fn close(&mut self) -> Result<()> { self.cursor(None)?; self.flush() }
}
