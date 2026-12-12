struct Links { word: *mut u16, byte: *const u8, call: extern "C" fn(u16, u16) -> u16 }
unsafe impl Sync for Links {}
static mut WORD: u16 = 0x1234;
static BYTES: [u8; 7] = [0x11, 0x22, 0x33, 0x44, 0x55, 0x66, 0x77];
static LINKS: Links = Links { word: &raw mut WORD, byte: unsafe { BYTES.as_ptr().add(3) }, call: callback };
#[inline(never)]
extern "C" fn callback(x: u16, y: u16) -> u16 { x.rotate_left(3).wrapping_add(y) }
pub fn run(a: u16, b: u16, c: u16) -> u32 {
    unsafe {
        let word = core::ptr::read_volatile(&LINKS.word);
        let byte = core::ptr::read_volatile(&LINKS.byte);
        let call = core::ptr::read_volatile(&LINKS.call);
        let old = core::ptr::read_volatile(word);
        core::ptr::write_volatile(word, old.wrapping_add(a));
        let value = call(core::ptr::read_volatile(word), b) ^ c;
        ((value as u32) << 16) | ((old ^ core::ptr::read_volatile(byte) as u16) as u32)
    }
}
