extern crate alloc;
extern crate coco_runtime;

use alloc::collections::BTreeSet;

#[cfg(target_arch = "mc6809")]
#[global_allocator]
static HEAP: coco_runtime::arena::GlobalArena<384, 32> =
    unsafe { coco_runtime::arena::GlobalArena::new() };

#[inline(never)]
fn exercise(a: u16, b: u16, c: u16) -> u32 {
    let mut set = BTreeSet::new();
    for i in 0..12u16 { set.insert((a.wrapping_add(i * 3) & 63) as u8); }
    let low = (c & 63) as u8;
    let high = ((low as u16 + (b & 15)).min(64)) as u8;
    let (digest, count) = set.range(low..high).fold((0u32, 0u32), |(sum, count), value| {
        (sum.wrapping_mul(33).wrapping_add(*value as u32), count + 1)
    });
    let result = digest ^ ((count << 24) | ((set.len() as u32) << 16)) ^ c as u32;
    drop(set);
    #[cfg(target_arch = "mc6809")]
    if unsafe { HEAP.used_bytes() } != 0 { return 0xbad4_7010; }
    result
}

pub fn run(a: u16, b: u16, c: u16) -> u32 { exercise(a, b, c) }
