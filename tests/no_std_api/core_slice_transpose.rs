extern crate alloc;
extern crate coco_runtime;

use alloc::vec::Vec;

#[cfg(target_arch = "mc6809")]
#[global_allocator]
static HEAP: coco_runtime::arena::GlobalArena<96, 16> =
    unsafe { coco_runtime::arena::GlobalArena::new() };

#[inline(never)]
fn exercise(a: u16, b: u16, c: u16) -> u32 {
    let base = a & 0x0fff;
    let mut values = Vec::new();
    if values.try_reserve_exact(12).is_err() {
        return 0xbad4_6005;
    }
    for index in 0..12 {
        values.push(base + (index as u16) * 5);
    }

    let slice = values.as_slice();
    let target_index = ((c >> 2) % slice.len() as u16) as usize;
    let key = slice[target_index];
    let insertion = slice.partition_point(|value| *value < key);
    let search = slice.binary_search_by_key(&key, |value| *value);
    if insertion != target_index || search != Ok(target_index) {
        return 0xbad4_6001;
    }

    // The stride is five, so base + 1 is a valid absent-key probe.
    if slice.binary_search(&base.wrapping_add(1)).is_ok() {
        return 0xbad4_6002;
    }

    let prefix = match slice[..insertion]
        .iter()
        .copied()
        .try_fold(0u32, |sum, value| Some(sum + value as u32))
    {
        Some(sum) => sum,
        None => return 0xbad4_6003,
    };

    let stopped: Result<u32, u16> = slice.iter().enumerate().try_fold(
        0u32,
        |sum, (index, value)| {
            if index == target_index {
                Err(*value)
            } else {
                Ok(sum + *value as u32)
            }
        },
    );
    if stopped != Err(key) {
        return 0xbad4_6004;
    }

    let option_result: Option<Result<u16, u16>> = match c & 3 {
        0 => None,
        1 => Some(Ok(key)),
        2 => Some(Err(key)),
        _ => Some(Ok(key ^ b)),
    };
    let option_transpose = match option_result.transpose() {
        Ok(None) => 0,
        Ok(Some(value)) => 0x1_0000 | value as u32,
        Err(error) => 0x2_0000 | error as u32,
    };

    let result_option: Result<Option<u16>, u16> = if c & 0x10 != 0 {
        Err(key ^ b)
    } else if c & 0x20 != 0 {
        Ok(None)
    } else {
        Ok(Some(key))
    };
    let result_transpose = match result_option.transpose() {
        None => 0,
        Some(Ok(value)) => 0x3_0000 | value as u32,
        Some(Err(error)) => 0x4_0000 | error as u32,
    };

    let digest = (target_index as u32)
        .wrapping_mul(33)
        .wrapping_add(prefix)
        .rotate_left(5)
        ^ (((key as u32) << 16) | target_index as u32);
    let digest = digest
        .wrapping_mul(33)
        .wrapping_add(option_transpose)
        .rotate_left(7)
        ^ result_transpose;
    drop(values);
    #[cfg(target_arch = "mc6809")]
    if unsafe { HEAP.used_bytes() } != 0 {
        return 0xbad4_6006;
    }
    digest
}

pub fn run(a: u16, b: u16, c: u16) -> u32 {
    exercise(a, b, c)
}
