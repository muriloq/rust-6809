//! Platform display ownership and native keyboard/path adapters.

#[cfg(all(target_arch = "mc6809", not(target_os = "os9")))]
#[path = "hdb.rs"]
mod hdb;
#[cfg(all(target_arch = "mc6809", not(target_os = "os9")))]
pub use hdb::{FirmwareInput, HdbDisplay, Machine, VideoState};
#[cfg(target_os = "os9")]
#[path = "os9.rs"]
mod os9;
#[cfg(target_os = "os9")]
pub use os9::{Os9Display, Os9Input, Os9Level};
