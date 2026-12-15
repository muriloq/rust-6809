extern crate coco_runtime;
#[cfg(target_arch = "mc6809")]
unsafe extern "C" {
    fn coco_combo_irq(); fn coco_combo_firq(); fn coco_combo_register_probe() -> u16;
    fn coco_test_pending_delay(); fn coco_test_stack() -> u16;
    static mut coco_combo_irq_count: u16; static mut coco_combo_firq_count: u16;
}

#[cfg(target_arch = "mc6809")]
fn counters() -> (u16, u16) {
    use core::ptr::read_volatile as read;
    coco_runtime::critical::with(|_| unsafe {
        (read(&raw const coco_combo_irq_count), read(&raw const coco_combo_firq_count))
    })
}

pub fn run(a: u16, b: u16, c: u16) -> u32 {
    let mut memory = [0xa5u8; 68];
    let mut result = ((a as u32) << 16) | b as u32;
    #[cfg(target_arch = "mc6809")]
    let (mut firmware, original, control, masks, stack) = {
        use core::ptr::read_volatile as r;
        let fw = match unsafe { coco_runtime::basic::Firmware::claim() } {
            Ok(fw) => fw, Err(_) => return 0xbad80001,
        };
        (fw, unsafe { [r(0x10d as *const u16), r(0x110 as *const u16)] },
         unsafe { [r(0xff03 as *const u8) & 0x3f, r(0xff23 as *const u8) & 0x3f] },
         coco_runtime::critical::masks(), unsafe { coco_test_stack() })
    };
    for round in 0..(2 + (c & 3)) {
        #[cfg(target_arch = "mc6809")]
        let pair = {
            // Alternate installation and destruction orders with both hooks live.
            let pair = if round & 1 == 0 {
                match unsafe { firmware.vsync(coco_combo_irq) } {
                    Ok(irq) => match unsafe { firmware.cartridge_firq(coco_combo_firq) } {
                        Ok(firq) => (irq, firq), Err(_) => return 0xbad80002,
                    }, Err(_) => return 0xbad80003,
                }
            } else {
                match unsafe { firmware.cartridge_firq(coco_combo_firq) } {
                    Ok(firq) => match unsafe { firmware.vsync(coco_combo_irq) } {
                        Ok(irq) => (firq, irq), Err(_) => return 0xbad80004,
                    }, Err(_) => return 0xbad80005,
                }
            };
            if coco_runtime::critical::masks() != 0 || unsafe { coco_combo_register_probe() } != 0 {
                return 0xbad80006;
            }
            pair
        };
        for i in 2..66 {
            let v = (a as u8).wrapping_add((i as u8).wrapping_mul(17)) ^ (b >> 8) as u8 ^ round as u8;
            unsafe { core::ptr::write_volatile(&raw mut memory[i], v); }
            result = result.rotate_left(3).wrapping_add(v as u32) ^ c as u32;
        }
        #[cfg(target_arch = "mc6809")]
        {
            use coco_runtime::critical;
            let delayed = critical::with(|_| {
                let before = counters();
                critical::with(|_| unsafe { coco_test_pending_delay(); });
                before == counters() && critical::masks() == 0x50 && unsafe {
                    core::ptr::read_volatile(0xff03 as *const u8) & 0x80 != 0 &&
                    core::ptr::read_volatile(0xff23 as *const u8) & 0x80 != 0
                }
            });
            if !delayed { return 0xbad80007; }
            let before = counters();
            for _ in 0..16384 {
                let now = counters();
                if now.0 != before.0 && now.1 != before.1 { break; }
            }
            let now = counters();
            if now.0 == before.0 || now.1 == before.1 { return 0xbad80008; }
            drop(pair.0); drop(pair.1);
            use core::ptr::read_volatile as r;
            if critical::masks() != masks || unsafe { coco_test_stack() } != stack ||
                unsafe { [r(0x10d as *const u16), r(0x110 as *const u16)] } != original ||
                unsafe { [r(0xff03 as *const u8) & 0x3f, r(0xff23 as *const u8) & 0x3f] } != control {
                return 0xbad80009;
            }
        }
        // Volatile loads keep every guard check observable in optimized builds.
        if unsafe { core::ptr::read_volatile(&raw const memory[0]) != 0xa5 ||
            core::ptr::read_volatile(&raw const memory[1]) != 0xa5 ||
            core::ptr::read_volatile(&raw const memory[66]) != 0xa5 ||
            core::ptr::read_volatile(&raw const memory[67]) != 0xa5 } { return 0xbad8000a; }
        for i in 2..66 {
            let expected = (a as u8).wrapping_add((i as u8).wrapping_mul(17)) ^ (b >> 8) as u8 ^ round as u8;
            if unsafe { core::ptr::read_volatile(&raw const memory[i]) } != expected { return 0xbad8000b; }
        }
    }
    result
}
