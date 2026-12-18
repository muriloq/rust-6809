//! Minimal transport shared by the three freestanding BASIC09 math tests.
use crate::basic09::{Error, Real};

// Compare all five packed bytes, allowing two REAL ULPs for transcendental math.
// Exponent and sign must agree; zero and domain errors are checked exactly.
pub fn close(actual: Result<Real, Error>, expected: [u8; 5]) -> bool {
    let Ok(actual) = actual else { return false; };
    let bytes = actual.to_bytes();
    if expected == [0; 5] { return bytes == expected; }
    if bytes[0] != expected[0] || bytes[4] & 1 != expected[4] & 1 { return false; }
    let magnitude = u32::from_be_bytes([bytes[1], bytes[2], bytes[3], bytes[4]]) >> 1;
    let reference = u32::from_be_bytes([expected[1], expected[2], expected[3], expected[4]]) >> 1;
    magnitude.abs_diff(reference) <= 2
}

#[cfg(target_os = "os9")]
unsafe extern "C" {
    fn read(path: i16, data: *mut u8, size: u16) -> i16;
    fn write(path: i16, data: *const u8, size: u16) -> i16;
    fn _exit(status: i16) -> !;
}

fn byte() -> Result<u8, ()> {
    let mut data = [0u8];
    #[cfg(target_os = "os9")]
    if unsafe { read(0, data.as_mut_ptr(), 1) } != 1 { return Err(()); }
    #[cfg(not(target_os = "os9"))]
    std::io::Read::read_exact(&mut std::io::stdin(), &mut data).map_err(|_| ())?;
    Ok(data[0])
}

pub fn run() -> i16 {
    let Ok(count) = byte() else { return 2; };
    if count == 0 || count > 16 { return 3; }
    for _ in 0..count {
        let Ok(selector) = byte() else { return 4; };
        if !crate::check(selector) { return 9; }
    }
    let message = b"PASS:basic09_small\r";
    #[cfg(target_os = "os9")]
    if unsafe { write(1, message.as_ptr(), message.len() as u16) } != message.len() as i16 { return 5; }
    #[cfg(not(target_os = "os9"))]
    if std::io::Write::write_all(&mut std::io::stdout(), message).is_err() { return 5; }
    0
}

#[cfg(target_os = "os9")]
#[unsafe(no_mangle)]
pub extern "C" fn main(_: i16, _: *const *const u8) -> i16 { run() }

#[cfg(target_os = "os9")]
#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! { unsafe { _exit(101) } }

// The pinned native math archive delegates its own Rust panics to this symbol.
#[cfg(target_os = "os9")]
#[unsafe(no_mangle)]
pub fn __coco_std_math_panic(_: &core::panic::PanicInfo) -> ! { unsafe { _exit(101) } }
