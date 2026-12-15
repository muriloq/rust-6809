extern crate coco_runtime;
#[cfg(target_arch = "mc6809")]
unsafe extern "C" { fn coco_combo_irq(); fn coco_combo_firq(); fn coco_test_stack() -> u16; }

#[inline(never)]
fn update(mut live: [u16; 4], i: u16) -> [u16; 4] {
    live[0] = live[0].wrapping_add(i).rotate_left(3) ^ live[3];
    live[1] = live[1].wrapping_sub(live[0]).rotate_left(7);
    live[2] ^= live[1].wrapping_add(0x6809);
    live[3] = live[3].wrapping_add(live[2]).rotate_right(5);
    live
}
pub fn run(a: u16, b: u16, c: u16) -> u32 {
    let mut live = [a, b, !a, !b];
    #[cfg(target_arch = "mc6809")]
    let (mut firmware, original, masks, stack) = {
        use core::ptr::read_volatile as r;
        let fw = match unsafe { coco_runtime::basic::Firmware::claim() } {
            Ok(fw) => fw, Err(_) => return 0xbada0001,
        };
        (fw, unsafe { [r(0x10d as *const u16), r(0x110 as *const u16)] },
         coco_runtime::critical::masks(), unsafe { coco_test_stack() })
    };
    for i in 0..(256 + (c & 255)) {
        live = update(live, i);
        #[cfg(target_arch = "mc6809")]
        {
            let irq = match unsafe { firmware.vsync(coco_combo_irq) } { Ok(g) => g, Err(_) => return 0xbada0002 };
            let firq = match unsafe { firmware.cartridge_firq(coco_combo_firq) } { Ok(g) => g, Err(_) => return 0xbada0003 };
            if i & 1 == 0 { drop(irq); drop(firq); } else { drop(firq); drop(irq); }
            use core::ptr::read_volatile as r;
            if coco_runtime::critical::masks() != masks || unsafe { coco_test_stack() } != stack ||
                unsafe { [r(0x10d as *const u16), r(0x110 as *const u16)] } != original {
                return 0xbada0004;
            }
        }
    }
    (((live[0] ^ live[2]) as u32) << 16) | (live[1] ^ live[3]) as u32
}
