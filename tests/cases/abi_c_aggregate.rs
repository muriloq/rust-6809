#[repr(C)]
pub struct Pair { tag: u8, value: u16 }

#[unsafe(no_mangle)]
pub extern "C" fn rust_aggregate(mut pair: Pair) -> Pair {
    pair.value = pair.value.wrapping_add(pair.tag as u16);
    pair
}

unsafe extern "C" { fn c_aggregate(a: u16, b: u16) -> u32; }

pub fn run(a: u16, b: u16, _: u16) -> u32 {
    unsafe { c_aggregate(a, b) }
}
