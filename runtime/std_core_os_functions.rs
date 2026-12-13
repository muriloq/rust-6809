//! Disk BASIC is single-process; standard services are never called from IRQs.
//! Upstream's non-atomic fallback discards the OS adapters. Preserve the same
//! immutable adapter registration using a serialized pointer on this port.
use super::{ErrorKind,OsFunctions,RawOsError};
use crate::fmt;
static mut FUNCTIONS:&'static OsFunctions=OsFunctions::DEFAULT;
#[inline]pub(super) unsafe fn set_functions(f:&'static OsFunctions){unsafe{FUNCTIONS=f;}}
#[inline]pub(super) fn format_os_error(code:RawOsError,fmt:&mut fmt::Formatter<'_>)->fmt::Result{let f=unsafe{FUNCTIONS};(f.format_os_error)(code,fmt)}
#[inline]pub(super) fn decode_error_kind(code:RawOsError)->ErrorKind{let f=unsafe{FUNCTIONS};(f.decode_error_kind)(code)}
#[inline]pub(super) fn is_interrupted(code:RawOsError)->bool{let f=unsafe{FUNCTIONS};(f.is_interrupted)(code)}
