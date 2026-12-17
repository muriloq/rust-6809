extern crate coco_runtime;
use api_verifier::btreemap_append_large_case;

#[cfg(target_arch = "mc6809")]
#[global_allocator]
static HEAP: coco_runtime::arena::GlobalArena<4096, 256> =
    unsafe { coco_runtime::arena::GlobalArena::new() };

#[inline(never)]
fn exercise(a: u16, b: u16, salt: u16) -> u32 {
    let result = btreemap_append_large_case(a, b, salt);
    #[cfg(target_arch = "mc6809")]
    if unsafe { HEAP.used_bytes() } != 0 {
        return 0xbad4_7204;
    }
    result
}

pub fn run(a: u16, b: u16, salt: u16) -> u32 {
    exercise(a, b, salt)
}
