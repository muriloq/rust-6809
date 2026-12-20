use std::{fs, io::{Read, Seek, SeekFrom}};
use core::ptr::write_volatile as write;

const FIRST_TAG: &str = "BEGINNING";
// Each image starts one scanline before its SAM base. Keep both full-frame
// buffers in RAM under the BASIC ROM so the Disk BASIC program and strings
// below $8000 remain intact.
const FRAME_A: *mut u8 = 0x81e0 as *mut u8;
const FRAME_B: *mut u8 = 0x99e0 as *mut u8;
struct StoryEntry { tag: &'static str, image: u8, options: &'static [u8], offset:[u16;2], length:[u16;2] }
include!("story_index.rs");

unsafe extern "C" {
    fn tiny_game_stack();
    fn tiny_wobble_start();
    fn tiny_wobble_stop();
    fn tiny_wobble_io_begin();
    fn tiny_wobble_io_end();
    fn tiny_wobble_select_frame_a();
    fn tiny_wobble_select_frame_b();
    fn tiny_wobble_tick() -> u8;
}

fn key() -> u8 {
    loop {
        tiny_game_waiting();
        let value = tiny_game_poll_key();
        if value == 0 { continue; }
        // Consume one event per physical press. This keeps held digits from
        // racing through several CSV choices while the image remains visible.
        while tiny_game_poll_key() == value {}
        return value;
    }
}

fn load_image(file: &mut fs::File, index: usize, buffer: *mut u8) -> Result<(), u8> {
    // CoCo usize is 16-bit. WOBBLE.DAT exceeds 64 KiB, so widen before
    // multiplying or indices 11..15 wrap back into the start of the file.
    let offset = (index as u32) * 6144;
    file.seek(SeekFrom::Start(offset as u64)).map_err(|_| 1)?;
    let frame = unsafe { core::slice::from_raw_parts_mut(buffer, 6144) };
    file.read_exact(frame).map_err(|_| 2)?;
    Ok(())
}

#[unsafe(no_mangle)]
#[inline(never)]
pub extern "C" fn tiny_game_waiting() { unsafe { write(0x3e06 as *mut u8, 2); } }

#[unsafe(no_mangle)]
pub extern "C" fn tiny_game_poll_key() -> u8 { unsafe { tiny_wobble_tick() } }

#[unsafe(no_mangle)]
pub extern "C" fn tiny_game_run() {
    let mut tag_index = match STORY_INDEX.iter().position(|entry| entry.tag == FIRST_TAG) {
        Some(index) => index,
        None => return,
    };
    unsafe { write(0x3e07 as *mut u8, 0); }
    let mut images = match fs::File::open("WOBBLE.DAT") { Ok(file) => file, Err(_) => return };
    if let Err(code) = load_image(&mut images, tag_index, FRAME_A) {
        unsafe { write(0x3e07 as *mut u8, code); }
        return;
    }
    unsafe { tiny_wobble_start(); }
    let mut displayed = 0u8;

    loop {
        let next_tag = loop {
            match key() {
                b'Q' | 3 | 27 => { unsafe { tiny_wobble_stop(); } return; }
                13 if STORY_INDEX[tag_index].options.is_empty() => {
                    unsafe { tiny_wobble_stop(); }
                    return;
                }
                b @ b'0'..=b'9' => {
                    if let Some(&choice) = STORY_INDEX[tag_index].options.get((b - b'0') as usize) {
                        if choice != u8::MAX { break choice; }
                        unsafe { tiny_wobble_stop(); }
                        return;
                    }
                }
                _ => {}
            }
        };
        // Keep SAM in Wobblemode while the next 6 KiB scene is read. Stopping
        // here restores Disk BASIC's VDG text mode, exposing the stale command
        // screen between every pair of story images.
        tag_index = next_tag as usize;
        let target = displayed ^ 1;
        let buffer = if target == 0 { FRAME_A } else { FRAME_B };
        unsafe { tiny_wobble_io_begin(); }
        let loaded = load_image(&mut images, tag_index, buffer);
        unsafe { tiny_wobble_io_end(); }
        if let Err(code) = loaded {
            unsafe { write(0x3e07 as *mut u8, code); }
            break;
        }
        // Publish only at the next field sync. The file read touched only the
        // hidden buffer, so the visible framebuffer stays intact during I/O.
        unsafe {
            if target == 0 { tiny_wobble_select_frame_a(); }
            else { tiny_wobble_select_frame_b(); }
        }
        displayed = target;
    }
    unsafe { tiny_wobble_stop(); }
}

fn main() { unsafe { tiny_game_stack(); } }
