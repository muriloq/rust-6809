#![no_std]
#![no_main]

extern crate alloc;
use alloc::vec::Vec;
use core::ops::Range;

mod pattern;
mod support;
use pattern::Pattern;
use support::{Args, File, Result, entry, strip_line, trim_start};

#[derive(Default)]
struct Editor {
    lines: Vec<Vec<u8>>,
    current: usize,
    filename: Vec<u8>,
    modified: bool,
    quiet: bool,
}

fn number(bytes: &mut &[u8]) -> Option<usize> {
    let mut parsed = None;
    while let Some(&digit) = bytes.first().filter(|ch| ch.is_ascii_digit()) {
        parsed = Some(
            parsed
                .unwrap_or(0usize)
                .saturating_mul(10)
                .saturating_add((digit - b'0') as usize),
        );
        *bytes = &bytes[1..];
    }
    parsed
}

fn delimited<'a>(bytes: &mut &'a [u8], delimiter: u8) -> Result<&'a [u8]> {
    let mut escaped = false;
    for (index, &byte) in bytes.iter().enumerate() {
        if !escaped && byte == delimiter {
            let part = &bytes[..index];
            *bytes = &bytes[index + 1..];
            return Ok(part);
        }
        escaped = !escaped && byte == b'\\';
    }
    Err(b"unterminated expression")
}

fn load(path: &[u8]) -> Result<Vec<Vec<u8>>> {
    let mut input = File::read_file(path)?;
    read_lines(&mut input, false)
}

fn read_lines(input: &mut File, until_dot: bool) -> Result<Vec<Vec<u8>>> {
    let mut lines = Vec::new();
    let mut line = Vec::new();
    while input.line(&mut line)? {
        if until_dot && strip_line(&line) == b"." {
            break;
        }
        if !line.ends_with(b"\n") {
            line.push(b'\n');
        }
        lines.push(core::mem::take(&mut line));
    }
    Ok(lines)
}

fn replace(line: &mut Vec<u8>, pattern: &Pattern, replacement: &[u8], global: bool) -> bool {
    let original = strip_line(line);
    let mut result = Vec::new();
    let mut position = 0;
    let mut found = false;
    while let Some(range) = pattern.find(original, position) {
        found = true;
        result.extend_from_slice(&original[position..range.start]);
        let mut escaped = false;
        for &byte in replacement {
            if escaped {
                result.push(byte);
                escaped = false;
            } else if byte == b'\\' {
                escaped = true;
            } else if byte == b'&' {
                result.extend_from_slice(&original[range.clone()]);
            } else {
                result.push(byte);
            }
        }
        position = range.end;
        if !global {
            break;
        }
        if range.is_empty() {
            let Some(&byte) = original.get(position) else {
                break;
            };
            result.push(byte);
            position += 1;
        }
    }
    if found {
        result.extend_from_slice(&original[position..]);
        result.push(b'\n');
        *line = result;
    }
    found
}

impl Editor {
    fn address(&self, bytes: &mut &[u8]) -> Result<Option<usize>> {
        *bytes = trim_start(bytes);
        let initial = match bytes.first().copied() {
            Some(b'.' | b'$') => {
                let current = bytes[0] == b'.';
                *bytes = &bytes[1..];
                Some(if current {
                    self.current
                } else {
                    self.lines.len()
                })
            }
            Some(delimiter @ (b'/' | b'?')) => {
                *bytes = &bytes[1..];
                let re = Pattern::compile(delimited(bytes, delimiter)?, false)?;
                let len = self.lines.len();
                let found = (1..=len)
                    .find_map(|offset| {
                        let base = self.current.saturating_sub(1);
                        let line = if delimiter == b'/' {
                            (base + offset) % len
                        } else {
                            (base + len - offset) % len
                        };
                        re.find(strip_line(&self.lines[line]), 0).map(|_| line + 1)
                    })
                    .ok_or(b"pattern not found" as &[u8])?;
                Some(found)
            }
            _ => number(bytes),
        };
        let mut value = initial.unwrap_or(self.current);
        let mut addressed = initial.is_some();
        while let Some(sign @ (b'+' | b'-')) = bytes.first().copied() {
            *bytes = &bytes[1..];
            let amount = number(bytes).unwrap_or(1);
            value = if sign == b'+' {
                value.checked_add(amount)
            } else {
                value.checked_sub(amount)
            }
            .ok_or(b"invalid line address" as &[u8])?;
            addressed = true;
        }
        Ok(addressed.then_some(value))
    }

    fn range(first: usize, last: usize, length: usize) -> Result<Range<usize>> {
        if first == 0 || first > last || last > length {
            return Err(b"invalid line range");
        }
        Ok(first - 1..last)
    }

    fn print(&mut self, output: &mut File, range: Range<usize>, numbered: bool) -> Result {
        let last = range.end;
        for index in range {
            if numbered {
                output.number((index + 1) as u16, 0, b' ')?;
                output.raw(b"\t")?;
            }
            output.text(&self.lines[index])?;
        }
        self.current = last;
        Ok(())
    }

    fn write_file(&mut self, output: &mut File, range: Range<usize>, path: &[u8]) -> Result {
        let whole_buffer = range.start == 0 && range.end == self.lines.len();
        let mut disk = File::create(path)?;
        let mut count = 0u16;
        for index in range {
            let line = &self.lines[index];
            disk.text(line)?;
            count = count.saturating_add(line.len() as u16);
        }
        disk.finish()?;
        if whole_buffer {
            self.modified = false;
        }
        self.report_count(output, count)
    }

    fn report_count(&self, output: &mut File, count: u16) -> Result {
        if !self.quiet {
            output.number(count, 0, b' ')?;
            output.text(b"\n")?;
        }
        Ok(())
    }

    fn command(&mut self, mut bytes: &[u8], input: &mut File, output: &mut File) -> Result<bool> {
        let mut first = self.address(&mut bytes)?;
        let mut last = first;
        if let Some(separator @ (b',' | b';')) = bytes.first().copied() {
            bytes = &bytes[1..];
            if separator == b';' {
                self.current = first.unwrap_or(self.current);
            }
            first = Some(first.unwrap_or(if separator == b',' { 1 } else { self.current }));
            last = Some(self.address(&mut bytes)?.unwrap_or(self.lines.len()));
        }
        let span = |editor: &Self| {
            Self::range(
                first.unwrap_or(editor.current),
                last.unwrap_or(editor.current),
                editor.lines.len(),
            )
        };

        let bytes = trim_start(bytes);
        let (command, arguments) = bytes
            .split_first()
            .map_or((b'\n', &[][..]), |(&command, tail)| (command, tail));
        match command {
            b'q' | b'Q' => {
                if command == b'q' && self.modified {
                    self.modified = false;
                    return Err(b"buffer modified");
                }
                return Ok(false);
            }
            b'p' | b'n' => self.print(output, span(self)?, command == b'n')?,
            b'\n' => {
                let next = last.unwrap_or(self.current + 1);
                self.print(output, Self::range(next, next, self.lines.len())?, false)?;
            }
            b'=' => {
                output.number(last.unwrap_or(self.lines.len()) as u16, 0, b' ')?;
                output.text(b"\n")?;
            }
            b'a' | b'i' | b'c' => {
                let at = last.unwrap_or(self.current);
                if at > self.lines.len() {
                    return Err(b"invalid insert address");
                }
                let insertion = match command {
                    b'i' => first.unwrap_or(at).saturating_sub(1),
                    b'c' => {
                        let range = span(self)?;
                        let start = range.start;
                        self.lines.drain(range);
                        start
                    }
                    _ => at,
                };
                let text = read_lines(input, true)?;
                self.current = insertion + text.len();
                self.lines.splice(insertion..insertion, text);
                self.modified = true;
            }
            b'd' => {
                let range = span(self)?;
                let start = range.start;
                self.lines.drain(range);
                self.current = (start + 1).min(self.lines.len());
                self.modified = true;
            }
            b'm' | b't' => {
                let range = span(self)?;
                let mut address = arguments;
                let mut at = self
                    .address(&mut address)?
                    .ok_or(b"missing destination" as &[u8])?;
                if at > self.lines.len() {
                    return Err(b"invalid destination");
                }
                let count = range.len();
                let text = if command == b'm' {
                    if at > range.start && at < range.end {
                        return Err(b"destination inside range");
                    }
                    if at >= range.end {
                        at -= count;
                    }
                    self.lines.drain(range).collect::<Vec<_>>()
                } else {
                    self.lines[range].to_vec()
                };
                self.lines.splice(at..at, text);
                self.current = at + count;
                self.modified = true;
            }
            b's' => {
                let (&delimiter, mut rest) = arguments
                    .split_first()
                    .ok_or(b"missing substitute expression" as &[u8])?;
                let re = Pattern::compile(delimited(&mut rest, delimiter)?, false)?;
                let replacement = delimited(&mut rest, delimiter)?;
                let global = rest.contains(&b'g');
                let mut found = false;
                for index in span(self)? {
                    if replace(&mut self.lines[index], &re, replacement, global) {
                        self.current = index + 1;
                        found = true;
                    }
                }
                if !found {
                    return Err(b"pattern not found");
                }
                self.modified = true;
                if rest.contains(&b'p') {
                    self.print(output, self.current - 1..self.current, false)?;
                }
            }
            b'g' | b'v' => {
                let (&delimiter, mut rest) = arguments
                    .split_first()
                    .ok_or(b"missing global expression" as &[u8])?;
                let re = Pattern::compile(delimited(&mut rest, delimiter)?, false)?;
                let operation = rest.first().copied().unwrap_or(b'p');
                if !b"pnd".contains(&operation) {
                    return Err(b"unsupported global command");
                }
                let range = Self::range(
                    first.unwrap_or(1),
                    last.unwrap_or(self.lines.len()),
                    self.lines.len(),
                )?;
                let mut index = range.start;
                let mut remaining = range.len();
                while remaining > 0 {
                    remaining -= 1;
                    if re.find(strip_line(&self.lines[index]), 0).is_some() != (command == b'v') {
                        if operation == b'd' {
                            self.lines.remove(index);
                            self.current = (index + 1).min(self.lines.len());
                            self.modified = true;
                            continue;
                        }
                        self.print(output, index..index + 1, operation == b'n')?;
                    }
                    index += 1;
                }
            }
            b'r' | b'e' | b'E' | b'w' | b'f' => {
                let path = trim_start(arguments);
                let path = if path.is_empty() {
                    self.filename.clone()
                } else {
                    path.to_vec()
                };
                if path.is_empty() {
                    return Err(b"no current file");
                }
                match command {
                    b'f' => {
                        output.raw(&path)?;
                        output.text(b"\n")?;
                        self.filename = path;
                    }
                    b'w' => {
                        let range = if self.lines.is_empty() && first.is_none() {
                            0..0
                        } else {
                            Self::range(
                                first.unwrap_or(1),
                                last.unwrap_or(self.lines.len()),
                                self.lines.len(),
                            )?
                        };
                        self.write_file(output, range, &path)?;
                        if self.filename.is_empty() {
                            self.filename = path;
                        }
                    }
                    b'e' if self.modified => return Err(b"buffer modified"),
                    _ => {
                        let text = load(&path)?;
                        let count = text
                            .iter()
                            .fold(0u16, |count, line| count.saturating_add(line.len() as u16));
                        if command == b'r' {
                            let at = last.unwrap_or(self.lines.len());
                            if at > self.lines.len() {
                                return Err(b"invalid read address");
                            }
                            self.current = at + text.len();
                            self.lines.splice(at..at, text);
                            self.modified = true;
                        } else {
                            self.current = text.len();
                            self.lines = text;
                            self.modified = false;
                        }
                        if command != b'r' || self.filename.is_empty() {
                            self.filename = path;
                        }
                        self.report_count(output, count)?;
                    }
                }
            }
            _ => return Err(b"unknown edit command"),
        }
        Ok(true)
    }
}

fn run(args: Args<'_>) -> Result {
    let mut editor = Editor::default();
    let mut input = File::input()?;
    let mut output = File::output()?;
    for argument in args.iter() {
        if argument == b"-" || argument == b"-s" {
            editor.quiet = true;
        } else {
            editor.filename = argument.to_vec();
            editor.lines = load(argument)?;
            editor.current = editor.lines.len();
        }
    }
    let mut line = Vec::new();
    while input.line(&mut line)? {
        match editor.command(strip_line(&line), &mut input, &mut output) {
            Ok(true) => {}
            Ok(false) => break,
            Err(_) => output.text(b"?\n")?,
        }
        output.finish()?;
    }
    output.finish()
}

entry!(run);
