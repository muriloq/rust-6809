#![no_std]

use core::mem::MaybeUninit;

#[repr(C)]
struct Node {
    value: u16,
    next: *const Node,
}

#[unsafe(no_mangle)]
pub extern "C" fn bench_run(seed: u16) -> u16 {
    let mut storage = MaybeUninit::<[Node; 32]>::uninit();
    let nodes = storage.as_mut_ptr().cast::<Node>();
    // Every link stays within the stack array. Traversal starts only after
    // all nodes are initialized, and the array stays at the same address.
    unsafe {
        for i in 0..32 {
            nodes.add(i).write(Node {
                value: seed.wrapping_add((i as u16).wrapping_mul(4051)),
                next: nodes.add((i + 17) & 31),
            });
        }

        let mut node = nodes.add((seed & 31) as usize).cast_const();
        let mut checksum = 0u16;
        for _ in 0u16..64 {
            checksum = checksum.wrapping_mul(3) ^ (*node).value;
            node = (*node).next;
        }
        checksum
    }
}
