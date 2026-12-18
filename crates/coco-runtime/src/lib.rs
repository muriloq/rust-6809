#![no_std]
pub mod wide;
pub mod fp09;
pub mod arena;
#[cfg(target_os="os9")]
pub mod os9;
#[cfg(all(target_arch="mc6809",not(target_os="os9")))]
pub mod hardware;
#[cfg(all(target_arch="mc6809",not(target_os="os9")))]
pub mod critical;
#[cfg(all(target_arch="mc6809",not(target_os="os9")))]
pub mod basic;
#[cfg(all(target_arch="mc6809",not(target_os="os9")))]
pub mod interrupts;
pub mod io;
pub mod console;
pub mod fs;
#[doc(hidden)]pub mod platform;
#[cfg(target_os="os9")]pub mod env;
pub mod time;

#[cfg(feature="alloc")]
extern crate alloc;
#[cfg(feature="alloc")]
pub mod collections;
pub mod process;

#[cfg(any(target_os="os9",target_os="decb"))]
#[link(name="coco_platform",kind="static")]unsafe extern "C"{}

#[cfg(all(feature="atomics",target_arch="mc6809",not(any(target_os="decb",target_os="os9"))))]
compile_error!("CoCo software atomics require HDB-DOS/DECB or the OS-9 private-process signal provider; ROM is outside current scope");
#[cfg(feature="atomics")]pub mod atomic;
#[cfg(feature="arc")]pub mod sync;

#[cfg(all(feature="atomics",target_os="os9"))]pub mod os9_signals;
