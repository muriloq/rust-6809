use core::ptr::{read_volatile,write_volatile};
use coco_runtime::{basic::Firmware,critical};
use crate::{Input,Key,Result};
/// Firmware keyboard input. This borrows a firmware ownership token so another
/// firmware client cannot read the keyboard concurrently through safe Rust.

#[doc = "PT: Interface pública `FirmwareInput`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `FirmwareInput`; see the module contract and bilingual reference."]
pub struct FirmwareInput<'a> { firmware: &'a mut coco_runtime::basic::Firmware, pending: Option<u8> }
impl<'a> FirmwareInput<'a> {

#[doc = "PT: Constrói o valor; consulte as validações e os efeitos de inicialização no contrato do tipo.\n\nEN: Construct the value; see the type contract for validation and initialization effects."]
pub fn new(firmware: &'a mut coco_runtime::basic::Firmware) -> Self { Self { firmware, pending: None } }
    /// BASIC's poll vector consumes an ASCII key. Retain that key in a
    /// one-byte lookahead so readiness queries never lose it to the caller.

#[doc = "PT: Consulta prontidão; não é teste de EOF e pode ser indisponível no transporte.\n\nEN: Query readiness; this is not an EOF test and may be unsupported by the transport."]
pub fn input_ready(&mut self) -> Result<bool> {
        if self.pending.is_none() { self.pending = self.firmware.poll_key(); }
        Ok(self.pending.is_some())
    }
}
impl Input for FirmwareInput<'_> {
    fn input_ready(&mut self) -> Result<bool> { FirmwareInput::input_ready(self) }
    fn try_read_byte(&mut self) -> Result<Option<u8>> { Ok(self.pending.take().or_else(|| self.firmware.poll_key())) }
    fn idle(&mut self) -> Result<()> {
        // A short bounded pause gives a lone Escape a useful keyboard timeout.
        for _ in 0..256 { unsafe { let _ = read_volatile(0x112 as *const u8); } }
        Ok(())
    }
}


/// A matrix key and its Shift modifier. Shift alone yields no key.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct MatrixKey(u8);

impl MatrixKey {
    pub fn column(self) -> u8 { self.0 & 7 }
    pub fn row(self) -> u8 { self.0 >> 3 & 7 }
    pub fn shifted(self) -> bool { self.0 & 0x40 != 0 }

    /// Return the physical direction. Read `shifted()` for its modifier.
    pub fn arrow(self) -> Option<Key> {
        match self.0 & !0x40 {
            0x1b => Some(Key::Up),
            0x1c => Some(Key::Down),
            0x1d => Some(Key::Left),
            0x1e => Some(Key::Right),
            _ => None,
        }
    }
}

/// Scan held keys alongside Color BASIC's decoded keyboard bytes. Borrowing
/// the firmware token serializes PIA access with other firmware clients.
pub struct MatrixKeyboard<'a> { firmware: &'a mut Firmware }

impl<'a> MatrixKeyboard<'a> {
    pub fn new(firmware: &'a mut Firmware) -> Self { Self { firmware } }

    /// Return the first held non-modifier key in column/row order, plus the
    /// character (if any) from BASIC's keyboard vector. The matrix retains
    /// shifted arrows that the BASIC vector does not encode.
    pub fn poll(&mut self) -> (Option<MatrixKey>, Option<u8>) {
        let decoded = self.firmware.poll_key();
        (matrix_key(), decoded)
    }

    /// Access firmware services between scans.
    pub fn firmware_mut(&mut self) -> &mut Firmware { self.firmware }
}

/// Strobe one low output at a time. Other columns remain high impedance
/// so two keys on the same row cannot connect low and high outputs.
fn matrix_key() -> Option<MatrixKey> {
    critical::with(|_| unsafe {
        let control = 0xff03 as *mut u8;
        let columns = 0xff02 as *mut u8;
        let rows = 0xff00 as *const u8;
        let saved_control = read_volatile(control);
        let data_select = (saved_control & 0x3f) | 4;
        let direction_select = data_select & !4;

        write_volatile(control, data_select);
        let saved_latch = read_volatile(columns);
        write_volatile(control, direction_select);
        let saved_direction = read_volatile(columns);
        write_volatile(columns, 0);
        write_volatile(control, data_select);
        write_volatile(columns, 0);
        write_volatile(control, direction_select);

        let shift_column = read_column(columns, rows, 0x80);
        let shift = shift_column & 0x40;
        let mut key = None;
        for column in 0..8 {
            let pressed = if column == 7 {
                shift_column & !0x40
            } else {
                read_column(columns, rows, 1u8 << column)
            };
            if pressed != 0 {
                key = Some(MatrixKey(column | (pressed.trailing_zeros() as u8) << 3 | shift));
                break;
            }
        }

        write_volatile(columns, 0);
        write_volatile(control, data_select);
        write_volatile(columns, saved_latch);
        write_volatile(control, direction_select);
        write_volatile(columns, saved_direction);
        write_volatile(control, saved_control & 0x3f);
        key
    })
}

unsafe fn read_column(columns: *mut u8, rows: *const u8, output: u8) -> u8 {
    unsafe {
        write_volatile(columns, output);
        // Reads of the control register leave the PIA interrupt flag alone.
        let control = 0xff03 as *const u8;
        let _ = read_volatile(control);
        let _ = read_volatile(control);
        !read_volatile(rows) & 0x7f
    }
}
