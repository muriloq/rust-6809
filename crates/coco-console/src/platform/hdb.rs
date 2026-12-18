use core::ptr::read_volatile;
use crate::{Input,Result};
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
