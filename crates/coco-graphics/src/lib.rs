#![no_std]
#![doc = include_str!("../README.md")]
//! PT: Desenho nativo, sem heap ou serviços de sistema. Veja os guias bilíngues.
//! EN: Native drawing without a heap or operating-system services. See the bilingual guides.
//! PT: Desenho em RAM com cores tipadas. EN: Drawing in RAM with typed colors.
//!
//! ```
//! use coco_graphics::{Surface, Pmode4, BinaryColor, ColorConflictPolicy, Point};
//! let mut bytes = [0; 6144];
//! let mut surface = Surface::<Pmode4>::new(&mut bytes)?;
//! surface.canvas(ColorConflictPolicy::RejectConflict)
//!     .circle(Point::new(128, 96), 24, BinaryColor::On, false)?;
//! assert_eq!(surface.pixel(128, 72)?, BinaryColor::On);
//! # Ok::<(), coco_graphics::Error>(())
//! ```
//!
//! PT: Uma cor SG não pertence ao PMODE. EN: An SG color cannot be used in PMODE.
//!
//! ```compile_fail
//! use coco_graphics::{Surface, Pmode4, SgColor};
//! let mut bytes = [0; 6144];
//! let mut surface = Surface::<Pmode4>::new(&mut bytes).unwrap();
//! surface.set_pixel(0, 0, SgColor::Black).unwrap();
//! ```
pub mod mode;
pub mod surface;
pub mod canvas;
pub mod dynamic;
pub use dynamic::{AnySurface,DynamicColor};
pub mod font;
pub mod packed;
mod kernels;
#[cfg(feature = "embedded-graphics")]
mod embedded;
pub use mode::*;
pub use surface::{Surface, ValidatedSurface, RawSurface, ColorConflictPolicy};
pub use canvas::{Canvas, Point, Rect};

/// PT: Falhas explícitas de desenho. EN: Explicit drawing failures.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Error {
    /// PT: Buffer curto. EN: Buffer is too small.
    BufferTooSmall,
    /// PT: Coordenada ou parâmetro inválido. EN: Invalid coordinate or parameter.
    InvalidInput,
    /// PT: Cor compartilhada incompatível. EN: Incompatible shared color.
    ColorConflict,
    /// PT: Bytes não canônicos. EN: Noncanonical bytes.
    NonCanonical,
    /// PT: Cor incompatível com o modo. EN: Color does not match the mode.
    ColorMismatch,
    /// PT: Operação indisponível, por exemplo fonte somente leitura. EN: Unsupported operation, e.g. a read-only font.
    Unsupported,
}
/// PT: Resultado de desenho. EN: Drawing result.
pub type Result<T> = core::result::Result<T, Error>;

/// PT: Desenho por glifos compilados. EN: Compiled glyph rendering.
pub mod compiled_font;

pub mod sprite;
