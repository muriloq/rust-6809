#![no_std]
#![no_main]

extern crate alloc;
use alloc::vec::Vec;

mod pattern;
mod support;
use pattern::Pattern;
use support::{Args, File, Result, entry, strip_line};

#[derive(Default)]
struct Options {
    count: bool,
    reverse_names: bool,
    number: bool,
    invert: bool,
}

fn scan(
    mut input: File,
    name: Option<&[u8]>,
    output: &mut File,
    re: &Pattern,
    options: &Options,
) -> Result {
    let mut line = Vec::new();
    let (mut line_number, mut selected) = (0u16, 0u16);
    let mut caption = name.filter(|_| !options.reverse_names);
    while input.line(&mut line)? {
        line_number = line_number.saturating_add(1);
        let bytes = strip_line(&line);
        let matches = !bytes.is_empty() && re.find(bytes, 0).is_some();
        if matches == options.invert {
            continue;
        }

        selected = selected.saturating_add(1);
        if options.count {
            continue;
        }
        if let Some(name) = caption.take() {
            output.raw(b"File ")?;
            output.raw(name)?;
            output.text(b"\n")?;
        }
        if options.number {
            output.number(line_number, 0, b' ')?;
            output.raw(b"\t")?;
        }
        output.text(&line)?;
    }
    if options.count {
        if let Some(name) = caption.take() {
            output.raw(b"File ")?;
            output.raw(name)?;
            output.text(b"\n")?;
        }
        output.number(selected, 0, b' ')?;
        output.text(b"\n")?;
    }
    Ok(())
}

fn run(args: Args<'_>) -> Result {
    let mut options = Options::default();
    let mut pattern = None;
    let mut files = Vec::new();
    let mut parse_options = true;
    for arg in args.iter() {
        if parse_options && arg == b"--" {
            parse_options = false;
        } else if parse_options && arg.starts_with(b"-") && arg.len() > 1 {
            for &option in &arg[1..] {
                match option.to_ascii_lowercase() {
                    b'c' => options.count = true,
                    b'f' => options.reverse_names = !options.reverse_names,
                    b'n' => options.number = true,
                    b'v' => options.invert = true,
                    _ => return Err(b"unknown dgrep option"),
                }
            }
        } else if pattern.is_none() {
            pattern = Some(Pattern::compile(arg, true)?);
        } else {
            files.push(arg);
        }
    }
    let re = pattern.ok_or(b"usage: dgrep [-cfnv] pattern [file ...]" as &[u8])?;
    let mut output = File::output()?;
    if files.is_empty() {
        scan(File::input()?, None, &mut output, &re, &options)?;
    } else {
        for path in files {
            scan(
                File::read_file(path)?,
                Some(path),
                &mut output,
                &re,
                &options,
            )?;
        }
    }
    output.finish()
}

entry!(run);
