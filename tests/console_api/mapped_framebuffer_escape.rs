#![no_std]
use coco_runtime::console::platform::Os9Display;
// A mutable reference to Framebuffer<'static, _> would let safe mem::replace
// move mapped kernel memory out of its guard and use it after close.
pub fn escape(display: &mut Os9Display<'_>) {
    let _mapped_framebuffer = display.framebuffer_mut();
}
