//! PT: Renderizadores de células. EN: Cell renderers.
use crate::{Cell,CellRenderer,ConsoleCapabilities,Error,Position,Result,Size};
#[cfg(feature="video")]mod bitmap;
#[cfg(feature="video")]mod glyphs;
#[cfg(feature="video")]pub use glyphs::NativeGlyphRenderer;
#[cfg(feature="video")]pub use bitmap::{Framebuffer,TextRenderer,AnsiPalette};
#[cfg(feature="bitmap")]mod typed;
#[cfg(feature="bitmap")]pub use typed::BitmapRenderer;
#[cfg(feature="video")]pub use coco_graphics::Mode;
/// In-memory cell renderer, also useful as an independent terminal test oracle.

#[doc = "PT: Interface pública `CellDisplay`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `CellDisplay`; see the module contract and bilingual reference."]
pub struct CellDisplay<'a> { cells: &'a mut [Cell], size: Size, cursor: Option<Position> }
impl<'a> CellDisplay<'a> {

#[doc = "PT: Constrói o valor; consulte as validações e os efeitos de inicialização no contrato do tipo.\n\nEN: Construct the value; see the type contract for validation and initialization effects."]
pub fn new(cells: &'a mut [Cell], size: Size) -> Result<Self> {
        let n = size.cells()?;
        if cells.len() < n { return Err(Error::BufferTooSmall); }
        Ok(Self { cells: &mut cells[..n], size, cursor: None })
    }

#[doc = "PT: Operação `cells`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `cells`; arguments and return follow the signature under the type contract in the library guide."]
pub fn cells(&self) -> &[Cell] { self.cells }

#[doc = "PT: Operação `cursor_position`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `cursor_position`; arguments and return follow the signature under the type contract in the library guide."]
pub fn cursor_position(&self) -> Option<Position> { self.cursor }
}
impl CellRenderer for CellDisplay<'_> {
    fn capabilities(&self) -> ConsoleCapabilities {
        // A cell buffer preserves the original glyph and all style flags.
        ConsoleCapabilities { lowercase: true, bold: true, underline: true, dashed_underline: true, inverse: true }
    }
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

#[cfg(feature="video")]
fn text_capabilities(font: Option<&coco_graphics::font::Font<'_>>) -> ConsoleCapabilities {
    if let Some(font) = font {
        // These renderers draw a short stroke per cell for a dashed underline.
        ConsoleCapabilities {
            lowercase: font.supports_lowercase(),
            bold: font.supports_bold(),
            underline: true,
            dashed_underline: font.ink_width() < font.width(),
            inverse: true,
        }
    } else {
        ConsoleCapabilities::NATIVE_GLYPHS
    }
}

#[cfg(feature="video")]
#[inline]
pub(crate) fn styled_row(font:&coco_graphics::font::Font<'_>,glyph:u8,row:u8,style:crate::Style)->u8{
    if row>=font.ink_height(){return 0;}
    if row==font.ink_height()-1{
        if style.underline(){return 255u8<<(8-font.width());}
        if style.dashed_underline(){return 255u8<<(8-font.ink_width());}
    }
    let mut bits=font.row(glyph,row);
    if style.bold()&&font.supports_bold(){bits|=bits>>1;}
    bits & (255u8 << (8-font.ink_width()))
}

#[cfg(feature="bitmap")]
mod raster;
#[cfg(feature="bitmap")]
pub use raster::{RasterRenderer,WindowGeometry};
