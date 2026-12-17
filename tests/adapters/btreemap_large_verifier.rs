#![no_std]
extern crate alloc;
use alloc::collections::BTreeMap;

/// Force repeated leaf and internal-node splits while appending two trees.
/// Every resulting key/value pair and the emptied source are checked.
#[inline(never)]
pub fn btreemap_append_large_case(a: u16, b: u16, salt: u16) -> u32 {
    let mut destination = BTreeMap::<u8, u16>::new();
    let mut source = BTreeMap::<u8, u16>::new();
    for i in 0..64u16 {
        destination.insert((i * 2) as u8, a.wrapping_add(i.wrapping_mul(257)) ^ salt);
        source.insert((i * 2 + 1) as u8, b.wrapping_add(i.wrapping_mul(521)) ^ salt);
    }
    destination.append(&mut source);
    if destination.len() != 128 || !source.is_empty() {
        return 0xbad4_7201;
    }
    let mut digest = 0x811c_9dc5u32;
    for key in 0..128u16 {
        let value = match destination.get(&(key as u8)) {
            Some(value) => *value,
            None => return 0xbad4_7202,
        };
        let expected = if key & 1 == 0 {
            a.wrapping_add((key / 2).wrapping_mul(257)) ^ salt
        } else {
            b.wrapping_add((key / 2).wrapping_mul(521)) ^ salt
        };
        if value != expected {
            return 0xbad4_7203 ^ ((key as u32) << 16) ^ value as u32;
        }
        digest = digest.wrapping_mul(0x0100_0193) ^ ((key as u32) << 16 | value as u32);
    }
    digest
}
