#![no_std]
#![doc = include_str!("../README.md")]
//! PT: Drivers e apresentação separados dos algoritmos de desenho.
//! EN: Display ownership and presentation separate from drawing algorithms.
//! PT: O empréstimo da superfície impede fechar o proprietário durante o uso.
//! EN: The surface borrow prevents closing its owner while drawing.
//!
//! ```
//! use coco_video::{MemoryBuffer, Mode, VideoMemory, clear_surface};
//! use coco_graphics::{Pmode4, BinaryColor};
//! let mut bytes = [0; 6144];
//! let mut memory = MemoryBuffer::new(Mode::Pmode4, &mut bytes)?;
//! { let mut surface = clear_surface::<Pmode4>(&mut memory)?;
//!   surface.set_pixel(1, 1, BinaryColor::On)?; }
//! memory.close()?;
//! assert!(memory.memory().is_err());
//! # Ok::<(), coco_video::Error>(())
//! ```
pub use coco_graphics::{Mode,VideoMode};
pub mod display;
#[cfg(all(target_arch="mc6809",not(target_os="os9")))]
pub mod hdb;
#[cfg(all(target_arch="mc6809", target_os="decb"))]
pub mod wobble;
#[cfg(target_os="os9")]
pub mod os9;
pub use display::{ColorSet,DisplayConfig,MemoryBuffer,VideoCapabilities,VideoMemory};
/// PT: Erros de vídeo. EN: Video errors.
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub enum Error{InvalidInput,BufferTooSmall,Unsupported,TimedOut,Closed,Io(coco_runtime::io::Error),Graphics(coco_graphics::Error)}
impl From<coco_runtime::io::Error>for Error{fn from(e:coco_runtime::io::Error)->Self{Self::Io(e)}}
impl From<coco_graphics::Error>for Error{fn from(e:coco_graphics::Error)->Self{Self::Graphics(e)}}
pub type Result<T>=core::result::Result<T,Error>;
/// PT: Empresta uma superfície do modo já selecionado, sem limpar. EN: Borrow the selected mode's surface without clearing.
pub fn surface<M:VideoMode>(video:&mut impl VideoMemory)->Result<coco_graphics::Surface<'_,M>>{
    if video.mode()!=M::MODE{return Err(Error::InvalidInput);}
    Ok(coco_graphics::Surface::from_bytes(video.memory_mut()?)?)
}
/// PT: Inicializa pixels canônicos do modo já selecionado. EN: Initialize canonical pixels of the selected mode.
pub fn clear_surface<M:VideoMode>(video:&mut impl VideoMemory)->Result<coco_graphics::Surface<'_,M>>{
    if video.mode()!=M::MODE{return Err(Error::InvalidInput);}
    Ok(coco_graphics::Surface::new(video.memory_mut()?)?)
}
