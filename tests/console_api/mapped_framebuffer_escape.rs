#![no_std]
use coco_video::{VideoMemory,os9::Os9Display};
// PT: O empréstimo não pode escapar do guard. EN: The borrow cannot escape its guard.
pub fn escape(display:&mut Os9Display)->&'static mut[u8]{display.memory_mut().unwrap()}
