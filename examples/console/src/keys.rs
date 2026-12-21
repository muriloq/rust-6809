//! Color BASIC supplies character codes. The matrix adds held-key and Shift state.
use coco_console::{Input, Result};
use coco_runtime::{basic::Firmware, critical};
use core::ptr::{read_volatile, write_volatile};

// Private input bytes outside the Color BASIC character range.
pub(super) const PAGE_LEFT: u8 = 0x80;
pub(super) const PAGE_RIGHT: u8 = 0x81;

const INITIAL_DELAY: u8 = 22;
const REPEAT_DELAY: u8 = 4;

pub(super) struct ConsoleInput<'a> {
    firmware: &'a mut Firmware,
    sync: bool,
    held: Option<(u8, u8)>,
    delay: u8,
}

impl<'a> ConsoleInput<'a> {
    pub(super) fn new(firmware: &'a mut Firmware, sync: bool) -> Self {
        Self { firmware, sync, held: None, delay: 0 }
    }
}

/// Use the configuration left by BASIC's poll: PIA0 rows in, columns out.
/// Bit 6 of the returned key identifies a held Shift modifier.
fn matrix_key() -> Option<u8> {
    critical::with(|_| unsafe {
        let columns = 0xff02 as *mut u8;
        let rows = 0xff00 as *const u8;
        let saved = read_volatile(columns);
        write_volatile(columns, 0x7f);
        let shift = !read_volatile(rows) & 0x40;
        let mut key = None;
        for column in 0..8 {
            write_volatile(columns, !(1u8 << column));
            let mut pressed = !read_volatile(rows) & 0x7f;
            if column == 7 { pressed &= !0x40; }
            if pressed != 0 {
                key = Some(column | (pressed.trailing_zeros() as u8) << 3 | shift);
                break;
            }
        }
        write_volatile(columns, saved);
        key
    })
}

fn arrow(key: u8) -> Option<u8> {
    match key {
        0x1b => Some(94),
        0x1c => Some(10),
        0x1d => Some(8),
        0x1e => Some(9),
        0x5b => Some(b'_'),
        0x5c => Some(b'['),
        0x5d => Some(PAGE_LEFT),
        0x5e => Some(PAGE_RIGHT),
        _ => None,
    }
}

impl Input for ConsoleInput<'_> {
    fn try_read_byte(&mut self) -> Result<Option<u8>> {
        let decoded = self.firmware.poll_key();
        let physical = matrix_key();
        let byte = match (physical, self.held) {
            (Some(key), Some((previous, byte))) if key == previous => {
                if self.delay != 0 { return Ok(None); }
                self.delay = REPEAT_DELAY;
                Some(byte)
            }
            (Some(key), _) => {
                let byte = arrow(key).or(decoded);
                self.held = byte.map(|byte| (key, byte));
                self.delay = INITIAL_DELAY;
                byte
            }
            (None, _) => {
                self.held = None;
                decoded
            }
        };
        if byte.is_some() { click(self.firmware); }
        Ok(byte)
    }

    fn idle(&mut self) -> Result<()> {
        if self.sync { super::wait_frame(true); }
        else { super::wait_for_blank(); }
        if self.delay != 0 { self.delay -= 1; }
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
