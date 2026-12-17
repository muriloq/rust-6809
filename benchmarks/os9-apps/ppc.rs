#![no_std]
#![no_main]

extern crate alloc;

use alloc::vec::Vec;
mod support;
use support::{Args, File, Result, entry};

const PAGE_LINES: u16 = 60;

fn header(output: &mut File, path: &[u8], time: [u8; 6], page: u16) -> Result {
    output.text(b"\n\n")?;
    output.raw(path)?;
    for _ in path.len()..44 {
        output.raw(b" ")?;
    }
    output.number(time[1] as u16, 2, b'0')?;
    output.raw(b"/")?;
    output.number(time[2] as u16, 2, b'0')?;
    output.raw(b"/")?;
    output.number((time[0] % 100) as u16, 2, b'0')?;
    output.raw(b"  ")?;
    output.number(time[3] as u16, 2, b'0')?;
    output.raw(b":")?;
    output.number(time[4] as u16, 2, b'0')?;
    output.raw(b":")?;
    output.number(time[5] as u16, 2, b'0')?;
    output.raw(b"       Page ")?;
    output.number(page, 3, b' ')?;
    output.text(b"\n\n")
}

fn run(args: Args<'_>) -> Result {
    if args.get(0).is_none() {
        return Err(b"usage: ppc [-n] file ...");
    }

    let mut numbered = true;
    let mut printing = true;
    let mut output = File::output()?;
    let mut line = Vec::new();
    for path in args.iter() {
        if path == b"-n" {
            numbered = false;
            continue;
        }
        if path.starts_with(b"-") {
            return Err(b"unknown ppc option");
        }
        let mut input = File::read_file(path)?;
        let time = support::date()?;
        let (mut line_number, mut on_page, mut page) = (0u16, 0u16, 1u16);
        header(&mut output, path, time, page)?;
        while input.line(&mut line)? {
            line_number = line_number.saturating_add(1);
            on_page = on_page.saturating_add(1);
            match line.as_slice() {
                b"/*page*/\n" => on_page = PAGE_LINES,
                b"/*noprint*/\n" => printing = false,
                b"/*print*/\n" => printing = true,
                _ if printing => {
                    if on_page >= PAGE_LINES {
                        output.raw(b"\x0c")?;
                        page += 1;
                        on_page = 0;
                        header(&mut output, path, time, page)?;
                    }
                    if numbered {
                        output.number(line_number, 3, b' ')?;
                        output.raw(b"=")?;
                    }
                    output.text(&line)?;
                }
                _ => {}
            }
        }
        output.raw(b"\x0c")?;
    }
    output.finish()
}

entry!(run);
