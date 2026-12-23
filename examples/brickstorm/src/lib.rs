#![cfg_attr(target_os="decb", no_std)]
pub mod engine;
mod motion;
mod stepper;
pub mod audio;
pub mod render;
#[cfg(target_os="decb")]
mod target;
#[cfg(target_os="decb")]
mod clock;
#[cfg(all(target_os="decb",not(test)))]
#[panic_handler]
fn panic(_: &core::panic::PanicInfo)->! { loop {core::hint::spin_loop()} }
