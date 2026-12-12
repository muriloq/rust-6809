struct SharedPointer(*mut u16);
// The harness runs one invocation in a fresh process and uses no threads.
unsafe impl Sync for SharedPointer {}

static mut VALUE: u16 = 0x1234;
static LINK: SharedPointer = SharedPointer(&raw mut VALUE);

pub fn run(a: u16, _: u16, _: u16) -> u32 {
    unsafe {
        // Keep the pointer initializer in the image observable: rebuilding
        // its address in code would not test OS-9 data-image relocations.
        let pointer = core::ptr::read_volatile(&LINK.0);
        let before = core::ptr::read_volatile(pointer);
        core::ptr::write_volatile(pointer, before.wrapping_add(a));
        ((before as u32) << 16) | core::ptr::read_volatile(pointer) as u32
    }
}
