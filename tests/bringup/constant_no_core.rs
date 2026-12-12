//! Isolated bring-up probe, not a replacement for core or the shared suite.
#![feature(no_core, lang_items)]
#![no_core]
#![crate_type = "lib"]

#[lang = "pointee_sized"]
pub trait PointeeSized {}
#[lang = "meta_sized"]
pub trait MetaSized: PointeeSized {}
#[lang = "sized"]
pub trait Sized: MetaSized {}

#[unsafe(no_mangle)]
pub extern "C" fn rust_entry(_: u16, _: u16, _: u16) -> u32 { 0x6809 }
