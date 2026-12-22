#![cfg_attr(target_arch = "mc6809", no_std)]

#[cfg(any(test, all(target_arch = "mc6809", not(feature = "scores-io"))))]
mod game;
#[cfg(any(test, all(target_arch = "mc6809", not(feature = "scores-io"))))]
mod lettering;
#[cfg(any(test, all(target_arch = "mc6809", not(feature = "scores-io"))))]
mod formations;
#[cfg(any(test, target_arch = "mc6809"))]
mod scores;

#[cfg(all(target_arch = "mc6809", not(feature = "scores-io")))]
mod coco;
#[cfg(all(target_arch = "mc6809", not(feature = "scores-io")))]
mod screen;

#[cfg(all(feature = "sg24", feature = "pmode4"))]
compile_error!("Select one video mode");
#[cfg(all(target_arch = "mc6809", not(feature = "scores-io")))]
mod blit;
#[cfg(all(target_arch = "mc6809", not(feature = "scores-io")))]
mod effects;
#[cfg(all(target_arch = "mc6809", not(feature = "scores-io")))]
mod audio;
#[cfg(all(target_arch = "mc6809", feature = "scores-io"))]
mod storage;

#[cfg(all(target_arch = "mc6809", feature = "scores-io"))]
#[unsafe(no_mangle)]
pub extern "C" fn coco_main() -> u16 {
    storage::run();
    0
}

#[cfg(all(target_arch = "mc6809", not(feature = "scores-io")))]
#[unsafe(no_mangle)]
pub extern "C" fn orbital_game_main() -> u16 {
    if coco::run().is_ok() { 0 } else { 1 }
}

#[cfg(target_arch = "mc6809")]
#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! {
    loop { core::hint::spin_loop(); }
}
