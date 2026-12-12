#![no_std]
#![crate_type = "lib"]
#![feature(rustc_attrs)]

#[repr(C)]
pub struct Pair { pub first: u8, pub second: u16 }

#[unsafe(no_mangle)]
pub extern "C" fn argument8(value: u8) -> u8 { value.wrapping_add(1) }

#[unsafe(no_mangle)]
pub extern "C" fn aggregate(mut value: Pair) -> Pair {
    value.second = value.second.wrapping_add(value.first as u16);
    value
}

#[unsafe(no_mangle)]
pub extern "C" fn add16(a: u16, b: u16) -> u16 { a.wrapping_add(b) }

#[unsafe(no_mangle)]
pub extern "C" fn address(pointer: *const u8) -> usize { pointer as usize }

// Regression: VaList-style array decay must be a pointer, never byval.
#[repr(C)]
#[rustc_pass_indirectly_in_non_rustic_abis]
pub struct Decayed { pub pointer: *const u8 }

#[unsafe(no_mangle)]
pub extern "C" fn forced_indirect(value: Decayed) -> usize { value.pointer as usize }

#[unsafe(no_mangle)]
pub static INITIAL: u32 = 0x12345678;

#[unsafe(no_mangle)]
pub static C_LAYOUT: [u8; 4] = [
    core::mem::size_of::<core::ffi::c_int>() as u8,
    core::mem::size_of::<core::ffi::c_long>() as u8,
    (core::ffi::c_char::MIN == 0) as u8,
    core::mem::size_of::<*const u8>() as u8,
];
