#[repr(C, align(2))]
struct State {
    first: *mut u16,
    second: *mut u16,
    operation: extern "C" fn(u16) -> u16,
    select: u16,
}

unsafe extern "C" { fn aligned_shuffle(state: *mut State); }

extern "C" fn invert(value: u16) -> u16 { value ^ 0x5a5a }

pub fn run(a: u16, b: u16, c: u16) -> u32 {
    let mut first = a;
    let mut second = b;
    let mut state = State { first: &mut first, second: &mut second, operation: invert, select: c };
    // A separately compiled C call keeps the aligned frame and loaded
    // function pointer observable, including in optimized builds.
    unsafe { aligned_shuffle(&mut state); }
    unsafe { (state.operation)(*state.first) as u32 }
}
