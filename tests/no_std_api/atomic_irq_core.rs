use core::sync::atomic::{AtomicU16, Ordering};
extern crate coco_runtime;

static MAIN_AND_IRQ: AtomicU16 = AtomicU16::new(0);
static TICKS: AtomicU16 = AtomicU16::new(0);
static WORK: AtomicU16 = AtomicU16::new(0);

unsafe extern "C" fn tick() {
    MAIN_AND_IRQ.fetch_add(1, Ordering::SeqCst);
    TICKS.fetch_add(1, Ordering::SeqCst);
}

pub fn run(a: u16, b: u16, c: u16) -> u32 {
    MAIN_AND_IRQ.store(0, Ordering::SeqCst);
    TICKS.store(0, Ordering::SeqCst);
    WORK.store(0, Ordering::SeqCst);

    #[cfg(target_arch = "mc6809")]
    let (mut firmware, original_masks) = match unsafe {
        coco_runtime::basic::Firmware::claim()
    } {
        Ok(firmware) => (firmware, coco_runtime::critical::masks()),
        Err(_) => return 2,
    };
    #[cfg(target_arch = "mc6809")]
    let hook = match unsafe { firmware.vsync(tick) } {
        Ok(hook) => hook,
        Err(_) => return 3,
    };

    let mut main_calls = 0u16;
    let mut expected_work = 0u16;
    let limit = 4096u16.wrapping_add(c & 255);
    while TICKS.load(Ordering::Acquire) < 3 && main_calls < limit {
        // Runtime operands keep the caller's work observable while the IRQ
        // callback updates the same atomic counter.
        let value = a.wrapping_add(main_calls).rotate_left((b & 15) as u32) ^ b;
        expected_work ^= value;
        WORK.fetch_xor(value, Ordering::SeqCst);
        MAIN_AND_IRQ.fetch_add(1, Ordering::SeqCst);
        main_calls = main_calls.wrapping_add(1);
        #[cfg(not(target_arch = "mc6809"))]
        if main_calls & 31 == 0 {
            unsafe { tick() };
        }
    }

    #[cfg(target_arch = "mc6809")]
    {
        drop(hook);
        if coco_runtime::critical::masks() != original_masks {
            return 4;
        }
    }
    let ticks = TICKS.load(Ordering::SeqCst);
    if ticks < 3 || WORK.load(Ordering::SeqCst) != expected_work ||
        MAIN_AND_IRQ.load(Ordering::SeqCst) != main_calls.wrapping_add(ticks) {
        return 5;
    }
    1
}
