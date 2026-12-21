//! PT: Entrada e texto nativos, independentes de gráficos. EN: Native input/text without graphics.
#[cfg(all(target_arch="mc6809",not(target_os="os9")))]mod hdb;
#[cfg(all(target_arch="mc6809",not(target_os="os9")))]pub use hdb::{FirmwareInput,MatrixKey,MatrixKeyboard};
#[cfg(target_os="os9")]mod os9;
#[cfg(target_os="os9")]pub use os9::{Os9Input,Os9TextScreen};
#[cfg(target_os="os9")]pub use coco_runtime::device::Os9Level;
