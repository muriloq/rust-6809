extern crate coco_runtime;
#[cfg(target_arch = "mc6809")]
unsafe extern "C" {
    fn coco_combo_irq(); fn coco_test_pending_delay(); fn coco_test_stack() -> u16;
    fn coco_test_restore_masks(masks: u8);
    static mut coco_combo_irq_count: u16;
}
#[cfg(target_arch = "mc6809")]
struct Control(u8);
#[cfg(target_arch = "mc6809")]
impl Drop for Control {
    fn drop(&mut self) { coco_runtime::critical::with(|_| unsafe {
        let ctrl = core::ptr::read_volatile(0xff03 as *const u8);
        core::ptr::write_volatile(0xff03 as *mut u8, (ctrl & !1) | (self.0 & 1));
    }); }
}
pub fn run(a: u16, b: u16, c: u16) -> u32 {
    let mut memory = [0x5au8; 36];
    let mut result = ((a as u32) << 16) | b as u32;
    #[cfg(target_arch = "mc6809")]
    let (mut fw, _fixture, masks, stack) = {
        use coco_runtime::critical;
        let fw = match unsafe { coco_runtime::basic::Firmware::claim() } {
            Ok(fw) => fw, Err(_) => return 0xbad90001,
        };
        let ctrl = critical::with(|_| unsafe {
            let ctrl = core::ptr::read_volatile(0xff03 as *const u8);
            core::ptr::write_volatile(0xff03 as *mut u8, ctrl & !1); ctrl
        });
        (fw, Control(ctrl), critical::masks(), unsafe { coco_test_stack() })
    };
    for round in 0..(4 + (c & 3)) {
        #[cfg(target_arch = "mc6809")]
        {
            use coco_runtime::critical;
            let hook = match unsafe { fw.vsync(coco_combo_irq) } { Ok(g) => g, Err(_) => return 0xbad90002 };
            let control = critical::with(|_| unsafe {
                [core::ptr::read_volatile(0xff01 as *const u8) & 0x3f,
                 core::ptr::read_volatile(0xff03 as *const u8) & 0x3f,
                 core::ptr::read_volatile(0xff23 as *const u8) & 0x3f]
            });
            let joy = fw.joysticks();
            if joy.right_x > 63 || joy.left_y > 63 { return 0xbad90003; }
            let mut audio = fw.audio();
            if audio.sample(((a ^ b ^ round) & 63) as u8).is_err() { return 0xbad90004; }
            let before = critical::with(|_| unsafe { core::ptr::read_volatile(&raw const coco_combo_irq_count) });
            critical::with(|_| unsafe { coco_test_pending_delay(); });
            let after = critical::with(|_| unsafe { core::ptr::read_volatile(&raw const coco_combo_irq_count) });
            if before == after { return 0xbad90005; }
            // Drop inside an enclosing critical section while Audio still owns
            // the mux. Audio::drop must not re-enable the now-stopped IRQ hook.
            let active_masks = critical::masks();
            let masked = critical::with(|_| { drop(hook); critical::masks() });
            if masked != 0x50 || critical::masks() != active_masks { return 0xbad90006; }
            drop(audio);
            if unsafe { core::ptr::read_volatile(0xff03 as *const u8) } & 1 != 0 { return 0xbad90007; }
            unsafe { coco_test_restore_masks(masks); }
            let restored = critical::with(|_| unsafe {
                [core::ptr::read_volatile(0xff01 as *const u8) & 0x3f,
                 core::ptr::read_volatile(0xff03 as *const u8) & 0x3f,
                 core::ptr::read_volatile(0xff23 as *const u8) & 0x3f]
            });
            if restored != [control[0], control[1] & !1, control[2]] || unsafe { coco_test_stack() } != stack {
                return 0xbad90008;
            }
        }
        for i in 2..34 {
            let value = (b as u8).wrapping_sub((i as u8).wrapping_mul(13)) ^ a as u8 ^ round as u8;
            unsafe { core::ptr::write_volatile(&raw mut memory[i], value); }
            result = result.rotate_left(7) ^ value as u32 ^ c as u32;
        }
        // Volatile loads keep every guard check observable in optimized builds.
        if unsafe { core::ptr::read_volatile(&raw const memory[0]) != 0x5a ||
            core::ptr::read_volatile(&raw const memory[1]) != 0x5a ||
            core::ptr::read_volatile(&raw const memory[34]) != 0x5a ||
            core::ptr::read_volatile(&raw const memory[35]) != 0x5a } { return 0xbad90009; }
        for i in 2..34 {
            let expected = (b as u8).wrapping_sub((i as u8).wrapping_mul(13)) ^ a as u8 ^ round as u8;
            if unsafe { core::ptr::read_volatile(&raw const memory[i]) } != expected { return 0xbad9000a; }
        }
    }
    result
}
