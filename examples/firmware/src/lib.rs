#![no_std]
#[cfg(target_os = "os9")]
compile_error!("This example owns BASIC/PIA resources; use kernel services on OS-9");

use core::cell::Cell;
use coco_runtime::{basic::Firmware, critical::{self, Mutex}};

static TICKS: Mutex<Cell<u16>> = Mutex::new(Cell::new(0));

unsafe extern "C" fn tick() {
    critical::with(|cs| {
        let ticks = TICKS.borrow(cs);
        ticks.set(ticks.get().wrapping_add(1));
    });
}

#[unsafe(no_mangle)]
pub extern "C" fn coco_main() -> u16 {
    // This application owns the BASIC console, keyboard and analog mux.
    let mut firmware = match unsafe { Firmware::claim() } {
        Ok(firmware) => firmware,
        Err(_) => return 0xe001,
    };
    critical::with(|cs| TICKS.borrow(cs).set(0));
    // Callback is bounded, allocation-free, and uses the protected tick cell.
    let hook = match unsafe { firmware.vsync(tick) } {
        Ok(hook) => hook,
        Err(_) => return 0xe002,
    };
    let mut observed = 0;
    for _ in 0..4096 {
        observed = critical::with(|cs| TICKS.borrow(cs).get());
        if observed != 0 { break; }
    }
    drop(hook);
    firmware.clear();
    firmware.write(b"RUST BASIC DRIVERS\n");
    let joystick = firmware.joysticks();
    {
        let mut audio = firmware.audio();
        if audio.sample(joystick.right_x).is_err() { return 0xe003; }
    }
    if observed != 0 { 42 } else { 43 }
}

#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! {
    loop { core::hint::spin_loop(); }
}
