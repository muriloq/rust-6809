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

#[lang = "copy"]
pub trait Copy {}
impl Copy for u16 {}
impl Copy for u32 {}

mod case;

#[unsafe(no_mangle)]
pub extern "C" fn rust_entry(a: u16, b: u16, c: u16) -> u32 { case::run(a, b, c) }
