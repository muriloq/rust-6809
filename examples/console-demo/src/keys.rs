//! Input policy for the demo. The library supplies scanning and repeat events.
use coco_console::{Input, Key, KeyEvent, KeyRepeat, Result, platform::{MatrixKey, MatrixKeyboard}};
use coco_runtime::basic::Firmware;
use core::ptr::read_volatile;

// Private input bytes outside the Color BASIC character range.
pub(super) const PAGE_LEFT: u8 = 0x80;
pub(super) const PAGE_RIGHT: u8 = 0x81;
const FOCUS_BYTE: u8 = 12; // CLEAR, also bound to PC Tab in XRoar.

pub(super) struct ConsoleInput<'a> {
    keyboard: MatrixKeyboard<'a>,
    repeat: KeyRepeat<MatrixKey, u8>,
    sync: bool,
}

impl<'a> ConsoleInput<'a> {
    pub(super) fn new(firmware: &'a mut Firmware, sync: bool) -> Self {
        Self { keyboard: MatrixKeyboard::new(firmware), repeat: KeyRepeat::new(22, 4), sync }
    }
}

fn arrow(key: MatrixKey) -> Option<u8> {
    match (key.arrow()?, key.shifted()) {
        (Key::Up, false) => Some(94),
        (Key::Down, false) => Some(10),
        (Key::Left, false) => Some(8),
        (Key::Right, false) => Some(9),
        (Key::Up, true) => Some(b'_'),
        (Key::Down, true) => Some(b'['),
        (Key::Left, true) => Some(PAGE_LEFT),
        (Key::Right, true) => Some(PAGE_RIGHT),
        _ => None,
    }
}

impl Input for ConsoleInput<'_> {
    fn try_read_byte(&mut self) -> Result<Option<u8>> {
        let (physical, decoded) = self.keyboard.poll();
        let event = self.repeat.update(physical, || {
            physical.and_then(arrow).or(decoded).map(|byte| (byte, byte != FOCUS_BYTE))
        });
        if let Some(KeyEvent::Press(byte) | KeyEvent::Repeat(byte)) = event {
            click(self.keyboard.firmware_mut());
            Ok(Some(byte))
        } else {
            Ok(None)
        }
    }

    fn idle(&mut self) -> Result<()> {
        if self.sync {
            super::wait_frame(true);
        } else {
            coco_runtime::critical::with(|_| unsafe { coco_runtime::hardware::wait_for_vsync() });
        }
        self.repeat.tick();
        Ok(())
    }
}

// A short bipolar pulse through the shared DAC. Firmware::audio restores the
// mux, output and direction registers before the next keyboard scan.
#[inline(never)]
#[unsafe(export_name = "coco_viewer_click")]
fn click(firmware: &mut Firmware) {
    let mut audio = firmware.audio();
    for sample in [43, 21] {
        let _ = audio.sample(sample);
        for _ in 0..72 {
            unsafe { let _ = read_volatile(0xff21 as *const u8); }
        }
    }
}
