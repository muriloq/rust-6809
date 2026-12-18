//! Native transport for one BASIC09 math assertion per executable.
use crate::basic09::{Error, Real};

// Fixed references use two REAL ULPs; exponent/sign and zero are exact.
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

// Read the complete operand from binary stdin so the compiler cannot replace
// the math with a precomputed result. Inputs are normalized five-byte REALs.
pub fn operand() -> Result<Real, ()> {
    let mut data = [0u8; 5];
    #[cfg(target_os = "os9")]
    if unsafe { read(0, data.as_mut_ptr(), 5) } != 5 { return Err(()); }
    #[cfg(not(target_os = "os9"))]
    std::io::Read::read_exact(&mut std::io::stdin(), &mut data).map_err(|_| ())?;
    Ok(Real::from_bytes(data))
}

pub fn run() -> i16 {
    if !crate::check() { return 9; }
    let message = crate::SUCCESS;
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

#[cfg(target_os = "os9")]
#[unsafe(no_mangle)]
pub fn __coco_std_math_panic(_: &core::panic::PanicInfo) -> ! { unsafe { _exit(101) } }
