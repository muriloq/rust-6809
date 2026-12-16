extern crate alloc;
extern crate coco_runtime;

use alloc::collections::BTreeSet;

#[cfg(target_arch = "mc6809")]
#[global_allocator]
static HEAP: coco_runtime::arena::GlobalArena<704, 32> =
    unsafe { coco_runtime::arena::GlobalArena::new() };

#[inline(never)]
fn exercise(a: u16, b: u16, c: u16) -> u32 {
    let mut left = BTreeSet::new();
    let mut right = BTreeSet::new();
    for i in 0..12u16 {
        left.insert((a.wrapping_add(i * 3) & 63) as u8);
        right.insert((b.wrapping_add(i * 5) & 63) as u8);
    }
    let difference = left.symmetric_difference(&right).fold(0u32, |sum, value| {
        sum.wrapping_mul(33).wrapping_add(*value as u32)
    });
    let result = difference ^ ((left.len() as u32) << 24)
        ^ ((right.len() as u32) << 16) ^ c as u32;
    drop(right);
    drop(left);
    #[cfg(target_arch = "mc6809")]
    if unsafe { HEAP.used_bytes() } != 0 { return 0xbad4_7007; }
    result
}

pub fn run(a: u16, b: u16, c: u16) -> u32 { exercise(a, b, c) }
