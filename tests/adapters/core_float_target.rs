#![no_std]
#![crate_type="lib"]
extern crate core_panic_adapter;
mod case;
#[unsafe(no_mangle)]
pub extern "C" fn rust_entry(a:u16,b:u16,c:u16)->u32{case::run(a,b,c)}
#[cfg(not(target_os="os9"))]
#[unsafe(no_mangle)]
#[inline(never)]
pub extern "C" fn rust_panic()->!{loop{core::hint::spin_loop();}}
