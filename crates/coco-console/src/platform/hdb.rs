use core::ptr::read_volatile;
use coco_runtime::{basic::Firmware,hardware};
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

fn matrix_key() -> Option<MatrixKey> {
    let mut shift_column=0;
    let mut key=None;
    // SAFETY: MatrixKeyboard holds the exclusive firmware token.
    unsafe { hardware::scan_keyboard(|column,pressed| {
        if column==7 {
            shift_column=pressed;
        } else if pressed!=0 {
            key=Some(MatrixKey(column|(pressed.trailing_zeros() as u8)<<3|(shift_column&0x40)));
            return true;
        }
        false
    }); }
    if key.is_none()&&shift_column&0x3f!=0 {
        key=Some(MatrixKey(7|((shift_column&0x3f).trailing_zeros() as u8)<<3|(shift_column&0x40)));
    }
    key
}
