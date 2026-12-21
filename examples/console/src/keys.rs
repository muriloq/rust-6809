//! The Color BASIC ROM does not return a character for Shift+Down.
use coco_console::{Input, Result, platform::FirmwareInput};
use core::ptr::{read_volatile, write_volatile};

pub(super) struct ConsoleInput<'a> {
    firmware: FirmwareInput<'a>,
    page_down_held: bool,
}
impl<'a> ConsoleInput<'a> {
    pub(super) fn new(firmware: &'a mut coco_runtime::basic::Firmware) -> Self {
        Self { firmware: FirmwareInput::new(firmware), page_down_held: false }
    }
}
impl Input for ConsoleInput<'_> {
    fn try_read_byte(&mut self) -> Result<Option<u8>> {
        if let Some(byte) = self.firmware.try_read_byte()? { return Ok(Some(byte)); }
        let down = coco_runtime::critical::with(|_| unsafe {
            // BASIC's poll has left PIA0 A configured as rows in and B
            // as columns out. Keep the previous keyboard strobe.
            let port = 0xff02 as *mut u8;
            let rows = 0xff00 as *const u8;
            let saved = read_volatile(port);
            write_volatile(port, 0x7f); // Shift: column 7, row 6.
            let shift = read_volatile(rows) & 0x40 == 0;
            let down = if shift {
                write_volatile(port, 0xef); // Down: column 4, row 3.
                read_volatile(rows) & 8 == 0
            } else { false };
            write_volatile(port, saved);
            down
        });
        let pressed = down && !self.page_down_held;
        self.page_down_held = down;
        Ok(pressed.then_some(b'['))
    }
    fn idle(&mut self) -> Result<()> { self.firmware.idle() }
}
