#![no_std]
use coco_runtime::basic::Firmware;
use coco_console::{Input,platform::FirmwareInput};
pub fn competing(firmware: &mut Firmware) {
    let mut input = FirmwareInput::new(firmware);
    firmware.write(b"competing firmware operation");
    let _ = input.try_read_byte();
}
