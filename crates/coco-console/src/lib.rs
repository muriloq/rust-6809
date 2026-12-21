#![no_std]
#![doc = include_str!("../README.md")]
//! PT: Terminal sem heap e entrada. EN: Allocation-free CoCo terminal, renderers, fonts and keyboard input.
//!
//! [`Terminal`] interprets the same commands whether they arrive as Rust method
//! calls or ANSI escapes. A retained, caller-owned [`Cell`] canvas enables manual
//! horizontal panning. CellRenderer and input implementations are replaceable.
//! PT: ANSI e métodos compartilham o estado. EN: ANSI and methods share state.
//!
//! ```
//! use coco_console::{Cell, Size, Terminal, display::CellDisplay};
//! let mut screen = [Cell::BLANK; 32];
//! let mut canvas = [Cell::BLANK; 64];
//! let renderer = CellDisplay::new(&mut screen, Size::new(8, 4))?;
//! let mut terminal = Terminal::with_canvas(renderer, 16, &mut canvas)?;
//! terminal.set_line_wrap(false)?;
//! terminal.set_auto_scroll(false)?;
//! terminal.write_str("abc\x1b[B\x1b[3Ddef")?;
//! assert_eq!(terminal.cell(0, 1).unwrap().glyph, b'd');
//! terminal.pan_right(4)?;
//! assert_eq!(terminal.viewport_column(), 4);
//! # Ok::<(), coco_console::Error>(())
//! ```
mod terminal;
mod input;
pub mod display;
#[cfg(feature="video")]
pub use coco_graphics::font;
pub mod native;

#[doc = "PT: Interface pública `platform`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `platform`; see the module contract and bilingual reference."]
pub mod platform;
pub use terminal::{Batch, Erase, Terminal};
pub use input::{Input, Key, KeyEncoding, KeyEvent, KeyRepeat, Keyboard, LineEnd, LineRead, NoInput, ReaderInput};


#[doc = "PT: Interface pública `Result`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `Result`; see the module contract and bilingual reference."]
pub type Result<T> = core::result::Result<T, Error>;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]

#[doc = "PT: Interface pública `Error`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `Error`; see the module contract and bilingual reference."]
pub enum Error {
    InvalidInput,
    Unsupported,
    BufferTooSmall,
    Closed,
    UnexpectedEof,
    Io(coco_runtime::io::Error),
    #[cfg(feature="video")]
    Video(coco_video::Error),
    #[cfg(feature="video")]
    Graphics(coco_graphics::Error),
}
impl From<coco_runtime::io::Error> for Error {
    fn from(e: coco_runtime::io::Error) -> Self { Self::Io(e) }
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]

#[doc = "PT: Interface pública `Position`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `Position`; see the module contract and bilingual reference."]
pub struct Position { pub column: u16, pub row: u16 }
impl Position {

#[doc = "PT: Constrói o valor; consulte as validações e os efeitos de inicialização no contrato do tipo.\n\nEN: Construct the value; see the type contract for validation and initialization effects."]
pub const fn new(column: u16, row: u16) -> Self { Self { column, row } }
}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]

#[doc = "PT: Interface pública `Size`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `Size`; see the module contract and bilingual reference."]
pub struct Size { pub columns: u16, pub rows: u16 }
impl Size {

#[doc = "PT: Constrói o valor; consulte as validações e os efeitos de inicialização no contrato do tipo.\n\nEN: Construct the value; see the type contract for validation and initialization effects."]
pub const fn new(columns: u16, rows: u16) -> Self { Self { columns, rows } }

#[doc = "PT: Operação `cells`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `cells`; arguments and return follow the signature under the type contract in the library guide."]
pub fn cells(self) -> Result<usize> {
        if self.columns == 0 || self.rows == 0 { return Err(Error::InvalidInput); }
        (self.columns as usize).checked_mul(self.rows as usize).ok_or(Error::InvalidInput)
    }
}

/// ANSI colors 0..7; bold, underline and inverse occupy the flag byte.
/// Unsupported visual attributes are approximated by individual displays.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]

#[doc = "PT: Interface pública `Style`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `Style`; see the module contract and bilingual reference."]
pub struct Style { colors: u8, flags: u8 }
impl Style {

#[doc = "PT: Interface pública `DEFAULT`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `DEFAULT`; see the module contract and bilingual reference."]
pub const DEFAULT: Self = Self { colors: 7, flags: 0 };

#[doc = "PT: Constrói o valor; consulte as validações e os efeitos de inicialização no contrato do tipo.\n\nEN: Construct the value; see the type contract for validation and initialization effects."]
pub const fn new(foreground: u8, background: u8) -> Self {
        Self { colors: (foreground & 7) | ((background & 7) << 4), flags: 0 }
    }

#[doc = "PT: Operação `foreground`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `foreground`; arguments and return follow the signature under the type contract in the library guide."]
pub const fn foreground(self) -> u8 { self.colors & 7 }

#[doc = "PT: Operação `background`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `background`; arguments and return follow the signature under the type contract in the library guide."]
pub const fn background(self) -> u8 { self.colors >> 4 }

#[doc = "PT: Operação `bold`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `bold`; arguments and return follow the signature under the type contract in the library guide."]
pub const fn bold(self) -> bool { self.flags & 1 != 0 }

#[doc = "PT: Operação `underline`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `underline`; arguments and return follow the signature under the type contract in the library guide."]
pub const fn underline(self) -> bool { self.flags & 2 != 0 }

#[doc = "PT: Operação `inverse`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `inverse`; arguments and return follow the signature under the type contract in the library guide."]
pub const fn inverse(self) -> bool { self.flags & 4 != 0 }

#[doc = "PT: Operação `set_foreground`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `set_foreground`; arguments and return follow the signature under the type contract in the library guide."]
pub fn set_foreground(&mut self, color: u8) { self.colors = (self.colors & 0xf0) | (color & 7); }

#[doc = "PT: Operação `set_background`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `set_background`; arguments and return follow the signature under the type contract in the library guide."]
pub fn set_background(&mut self, color: u8) { self.colors = (self.colors & 15) | ((color & 7) << 4); }

#[doc = "PT: Operação `set_bold`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `set_bold`; arguments and return follow the signature under the type contract in the library guide."]
pub const fn set_bold(&mut self, enabled: bool) { self.flag(1, enabled); }

#[doc = "PT: Operação `set_underline`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `set_underline`; arguments and return follow the signature under the type contract in the library guide."]
pub const fn set_underline(&mut self, enabled: bool) { self.flag(2, enabled); if enabled{self.flag(8,false);} }
    /// PT: Sublinhado tracejado, independente do contínuo. EN: Dashed underline, distinct from solid underline.
    pub const fn dashed_underline(self)->bool{self.flags&8!=0}
    /// PT: Ativa tracejado e desativa o contínuo. EN: Enable dashed and disable solid underline.
    pub const fn set_dashed_underline(&mut self,enabled:bool){self.flag(8,enabled);if enabled{self.flag(2,false);}}

#[doc = "PT: Operação `set_inverse`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `set_inverse`; arguments and return follow the signature under the type contract in the library guide."]
pub const fn set_inverse(&mut self, enabled: bool) { self.flag(4, enabled); }
    const fn flag(&mut self, bit: u8, enabled: bool) {
        if enabled { self.flags |= bit; } else { self.flags &= !bit; }
    }
}
impl Default for Style { fn default() -> Self { Self::DEFAULT } }

/// Three bytes per retained character, including attributes. No heap required.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]

#[doc = "PT: Interface pública `Cell`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `Cell`; see the module contract and bilingual reference."]
pub struct Cell { pub glyph: u8, pub style: Style }
impl Cell {

#[doc = "PT: Interface pública `BLANK`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `BLANK`; see the module contract and bilingual reference."]
pub const BLANK: Self = Self { glyph: b' ', style: Style::DEFAULT };

#[doc = "PT: Constrói o valor; consulte as validações e os efeitos de inicialização no contrato do tipo.\n\nEN: Construct the value; see the type contract for validation and initialization effects."]
pub const fn new(glyph: u8, style: Style) -> Self { Self { glyph, style } }
}
impl Default for Cell { fn default() -> Self { Self::BLANK } }

/// PT: Atributos efetivos da combinação de modo, renderizador e fonte.
/// EN: Effective attributes of the selected mode, renderer and font.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
#[non_exhaustive]
pub struct ConsoleCapabilities {
    /// The configured font distinguishes lowercase from uppercase.
    pub lowercase: bool,
    pub bold: bool,
    pub underline: bool,
    /// The renderer can leave gaps distinct from a solid underline.
    pub dashed_underline: bool,
    pub inverse: bool,
}
impl ConsoleCapabilities {
    /// No capabilities advertised by the renderer.
    pub const NONE: Self = Self {
        lowercase: false,
        bold: false,
        underline: false,
        dashed_underline: false,
        inverse: false,
    };

    /// The byte-oriented VDG glyph path can invert its hardware glyphs.
    pub(crate) const NATIVE_GLYPHS: Self = Self { inverse: true, ..Self::NONE };
}

/// Cell renderer. `copy_cells` must have memmove semantics for overlap.
/// Coordinates are always within `size()`. Implementations must not wrap or
/// scroll implicitly when drawing the bottom-right cell.

#[doc = "PT: Interface pública `CellRenderer`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `CellRenderer`; see the module contract and bilingual reference."]
pub trait CellRenderer {
    fn size(&self) -> Size;
    /// PT: Consulta o renderizador atual. Implementações externas podem anunciar seus atributos.
    /// EN: Query the current renderer. External implementations can advertise their attributes.
    fn capabilities(&self) -> ConsoleCapabilities { ConsoleCapabilities::NONE }
    fn draw_cell(&mut self, position: Position, cell: Cell) -> Result<()>;
    /// PT: Preenche a grade visível; backends podem acelerar células uniformes.
    /// EN: Fill the visible grid; backends may accelerate uniform cells.
    fn fill(&mut self, cell: Cell) -> Result<()> {
        let size=self.size();
        for row in 0..size.rows { for column in 0..size.columns {
            self.draw_cell(Position::new(column,row),cell)?;
        }}
        Ok(())
    }
    fn copy_cells(&mut self, source: Position, size: Size, destination: Position) -> Result<()>;
    fn cursor(&mut self, _position: Option<Position>) -> Result<()> { Ok(()) }
    fn bell(&mut self) -> Result<()> { Ok(()) }
    fn flush(&mut self) -> Result<()> { Ok(()) }
    fn close(&mut self) -> Result<()> { self.cursor(None)?; self.flush() }
}

#[cfg(feature="video")]
impl From<coco_video::Error> for Error {fn from(e:coco_video::Error)->Self{match e{coco_video::Error::InvalidInput=>Self::InvalidInput,coco_video::Error::BufferTooSmall=>Self::BufferTooSmall,coco_video::Error::Closed=>Self::Closed,coco_video::Error::Unsupported=>Self::Unsupported,_=>Self::Video(e)}}}
#[cfg(feature="video")]
impl From<coco_graphics::Error> for Error {fn from(e:coco_graphics::Error)->Self{match e{coco_graphics::Error::InvalidInput=>Self::InvalidInput,coco_graphics::Error::BufferTooSmall=>Self::BufferTooSmall,coco_graphics::Error::Unsupported=>Self::Unsupported,_=>Self::Graphics(e)}}}

/// PT: Documentos retidos sem cópia. EN: Retained documents without copying.
pub mod document;
#[cfg(all(target_arch="mc6809", target_os="decb"))]
pub mod pmode4_40;
