//! OS-9 wall-clock and scheduler sleep. No fabricated ROM/DECB clock.
use crate::io::{Error,Result};
/// Native calendar fields: year since 1900, month, day, hour, minute, second.
/// OS-9 installations without a working RTC may supply unset calendar fields.

#[doc = "PT: Operação `calendar`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `calendar`; arguments and return follow the signature under the type contract in the library guide."]
pub fn calendar()->Result<[u8;6]> {
 #[cfg(target_os="os9")] {return crate::os9::time().map_err(|e|Error::Os(e as i16));}
 #[allow(unreachable_code)] Err(Error::Unsupported)
}
/// Scheduler ticks, whose frequency is an OS configuration property. Zero is
/// rejected because OS-9 interprets it as an indefinite wait.

#[doc = "PT: Operação `sleep_ticks`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `sleep_ticks`; arguments and return follow the signature under the type contract in the library guide."]
pub fn sleep_ticks(ticks:u16)->Result<u16> {
 if ticks==0 {return Err(Error::InvalidInput);}
 #[cfg(target_os="os9")] {return crate::os9::sleep_ticks(ticks).ok_or(Error::InvalidInput);}
 #[allow(unreachable_code)] Err(Error::Unsupported)
}
