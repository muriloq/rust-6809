extern crate coco_runtime;
use api_verifier::btreeset_pop_extremes_case;

#[cfg(target_arch = "mc6809")]
#[global_allocator]
static HEAP: coco_runtime::arena::GlobalArena<256, 32> =
    unsafe { coco_runtime::arena::GlobalArena::new() };

#[inline(never)]
fn exercise(a: u16, b: u16, c: u16) -> u32 {
    let result = btreeset_pop_extremes_case(a, b, c);
    #[cfg(target_arch = "mc6809")]
    if unsafe { HEAP.used_bytes() } != 0 { return 0xbad4_7015; }
    result
}

pub fn run(a: u16, b: u16, c: u16) -> u32 { exercise(a, b, c) }
