#![no_std]
#![no_main]

extern crate alloc;

use alloc::vec::Vec;
mod support;
use support::{Args, File, Result, entry};

#[derive(Clone, Copy)]
enum Selection {
    All,
    Single,
    Repeated,
    Count,
}

fn key(mut line: &[u8], fields: usize, chars: usize) -> &[u8] {
    for _ in 0..fields {
        line = support::trim_start(line);
        let end = line
            .iter()
            .position(u8::is_ascii_whitespace)
            .unwrap_or(line.len());
        line = &line[end..];
    }
    &line[chars.min(line.len())..]
}

fn emit(output: &mut File, selection: Selection, bytes: &[u8], count: u16) -> Result {
    match selection {
        Selection::Single if count != 1 => return Ok(()),
        Selection::Repeated if count < 2 => return Ok(()),
        Selection::Count => {
            output.number(count, 0, b' ')?;
            output.raw(b" ")?;
        }
        _ => {}
    }
    output.text(bytes)
}

fn run(args: Args<'_>) -> Result {
    let mut fields = 0;
    let mut chars = 0;
    let mut selection = Selection::All;
    let mut paths = [None, None];
    let mut paths_count = 0;
    for argument in args.iter() {
        match argument {
            b"-u" => selection = Selection::Single,
            b"-d" => selection = Selection::Repeated,
            b"-c" => selection = Selection::Count,
            [mode @ (b'-' | b'^' | b'+'), first, rest @ ..] if first.is_ascii_digit() => {
                let mut number = (first - b'0') as usize;
                for &digit in rest {
                    if !digit.is_ascii_digit() {
                        return Err(b"invalid skip count");
                    }
                    number = number
                        .saturating_mul(10)
                        .saturating_add((digit - b'0') as usize);
                }
                if *mode == b'-' {
                    fields = number;
                } else {
                    chars = number;
                }
            }
            _ if paths_count < paths.len() => {
                paths[paths_count] = Some(argument);
                paths_count += 1;
            }
            _ => return Err(b"usage: uniq [-cdu] [-fields] [^chars] [input [output]]"),
        }
    }
    let mut input = match paths[0] {
        Some(path) => File::read_file(path)?,
        None => File::input()?,
    };
    let mut output = match paths[1] {
        Some(path) => File::create(path)?,
        None => File::output()?,
    };
    let mut previous = Vec::new();
    let mut line = Vec::new();
    let mut count: u16 = 0;
    while input.line(&mut line)? {
        if count != 0 && key(&previous, fields, chars) == key(&line, fields, chars) {
            count = count.saturating_add(1);
            continue;
        }
        if count != 0 {
            emit(&mut output, selection, &previous, count)?;
        }
        core::mem::swap(&mut previous, &mut line);
        count = 1;
    }
    if count != 0 {
        emit(&mut output, selection, &previous, count)?;
    }
    output.finish()
}

entry!(run);
