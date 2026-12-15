#[cfg(target_os = "os9")]
extern crate coco_runtime;

#[cfg(target_os = "os9")]
unsafe extern "C" { fn coco_test_input_phase(phase: u16); }

#[cfg(target_os = "os9")]
fn exercise(keys: [u8; 3]) -> Result<(), u32> {
    use coco_runtime::{fs::File, io::{Console, Read}, os9};
    let mut terminal = Console::from_file(File::open("/term").map_err(|_| 0xbad70001u32)?);
    if terminal.input_ready() != Ok(false) { return Err(0xbad70002); }
    fn pause(mut ticks: u16) -> bool {
        // F$Sleep can wake early and return the unslept ticks. Finish the
        // interval rather than mistaking a legitimate wakeup for an I/O error.
        for _ in 0..16 {
            match os9::sleep_ticks(ticks) {
                Some(0) => return true,
                Some(left) if left <= ticks => ticks = left,
                _ => return false,
            }
        }
        false
    }
    fn ready(terminal: &Console) -> Result<(), u32> {
        for _ in 0..120 {
            match terminal.input_ready() {
                Ok(true) => return Ok(()),
                Ok(false) => { if !pause(1) { return Err(0xba750100); } }
                Err(_) => return Err(0xba750200),
            }
        }
        Err(0xbad70100)
    }
    for i in 0..3 {
        unsafe { coco_test_input_phase(1 + 2 * i as u16); }
        if let Err(e) = ready(&terminal) { return Err(e | ((i as u32) << 8)); }
        // The observer releases the physical key before the queued character
        // is consumed. Readiness must persist, and the byte must survive.
        unsafe { coco_test_input_phase(2 + 2 * i as u16); }
        if !pause(8) { return Err(0xbad70003); }
        if terminal.input_ready() != Ok(true) { return Err(0xbad70200 | i as u32); }
        let mut byte = [0];
        if terminal.read_exact(&mut byte).is_err() { return Err(0xbad70300 | i as u32); }
        if byte[0] != keys[i] { return Err(0xba740000 | ((i as u32) << 8) | byte[0] as u32); }
        if terminal.input_ready() != Ok(false) { return Err(0xbad70400 | i as u32); }
    }
    // The supervisor redirects stdin to a binary file. Explicit /term input
    // must not consume or transform its independent NUL/FF/CR payload.
    let mut inherited = unsafe { Console::new() };
    let mut tail = [0; 4];
    if inherited.read_exact(&mut tail).is_err() || tail != [0x52, 0, 0xff, 0x0d] {
        return Err(0xbad70004);
    }
    if inherited.read(&mut [0]).ok() != Some(0) { return Err(0xbad70005); }
    // RBF acknowledgement is not an EOF test, even after Read returned zero.
    if os9::input_ready(0) != Ok(true) { return Err(0xbad70006); }
    Ok(())
}

pub fn run(a: u16, b: u16, c: u16) -> u32 {
    #[cfg(target_os = "os9")]
    {
        let outcome = exercise([a as u8, b as u8, c as u8]);
        // Always signal termination, including assertion failure, so the
        // observer can retain the actual output rather than mask it as a hang.
        unsafe { coco_test_input_phase(7); }
        if let Err(error) = outcome { return error; }
    }
    ((a as u32) << 16) | (b ^ c) as u32
}
