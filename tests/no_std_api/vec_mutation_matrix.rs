extern crate alloc;
extern crate coco_runtime;

use alloc::vec::Vec;

#[cfg(target_arch = "mc6809")]
#[global_allocator]
static HEAP: coco_runtime::arena::GlobalArena<256, 16> =
    unsafe { coco_runtime::arena::GlobalArena::new() };

#[inline(never)]
fn exercise(a: u16, b: u16, c: u16) -> u32 {
    let (a, b, c) = (a as u8, b as u8, c as u8);
    let mut values = Vec::new();
    values.reserve_exact(8);
    for value in [a, b, c, a ^ b, c, a] { values.push(value); }
    values.retain_mut(|value| {
        *value = value.wrapping_add(c & 3);
        (*value ^ b) & 1 == 0
    });
    values.dedup_by_key(|value| *value >> 1);
    let midpoint = values.len() / 2;
    let mut tail = values.split_off(midpoint);
    values.append(&mut tail);
    let removed = if values.is_empty() { 0xff } else { values.swap_remove((a as usize) % values.len()) };
    let result = values.iter().fold(removed as u32, |sum, value| {
        sum.wrapping_mul(33).wrapping_add(*value as u32)
    });
    drop(tail);
    drop(values);
    #[cfg(target_arch = "mc6809")]
    if unsafe { HEAP.used_bytes() } != 0 { return 0xbad4_7004; }
    result
}

pub fn run(a: u16, b: u16, c: u16) -> u32 { exercise(a, b, c) }
