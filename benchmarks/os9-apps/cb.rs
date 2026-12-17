#![no_std]
#![no_main]

extern crate alloc;
use alloc::vec::Vec;

mod support;
use support::{Args, File, Result, entry, strip_line};

struct Formatter<'a> {
    output: &'a mut File,
    line: Vec<u8>,
    depth: usize,
    parens: usize,
    label: bool,
    space: bool,
}

fn comment_end(source: &[u8], index: usize) -> usize {
    if source[index..].starts_with(b"//") {
        return source[index..]
            .iter()
            .position(|&byte| byte == b'\n')
            .map_or(source.len(), |length| index + length);
    }
    source[index + 2..]
        .windows(2)
        .position(|window| window == b"*/")
        .map_or(source.len(), |length| index + length + 4)
}

fn quoted_end(source: &[u8], start: usize, quote: u8) -> usize {
    let mut index = start + 1;
    while let Some(&byte) = source.get(index) {
        index += 1;
        if byte == quote {
            break;
        }
        if byte == b'\\' && index < source.len() {
            index += 1;
        }
    }
    index
}

impl Formatter<'_> {
    fn append(&mut self, bytes: &[u8]) {
        if self.space && !self.line.is_empty() {
            self.line.push(b' ');
        }
        self.space = false;
        self.line.extend_from_slice(bytes);
    }

    fn emit(&mut self) -> Result {
        if !self.line.is_empty() {
            let depth = if self.line.starts_with(b"#") {
                0
            } else if self.label {
                self.depth.saturating_sub(1)
            } else {
                self.depth
            };
            for _ in 0..depth {
                self.output.raw(b"   ")?;
            }
            self.output.text(&self.line)?;
            self.output.text(b"\n")?;
            self.line.clear();
        }
        self.space = false;
        self.label = false;
        Ok(())
    }

    fn format(&mut self, source: &[u8]) -> Result {
        let mut index = 0;
        while let Some(&byte) = source.get(index) {
            match byte {
                b' ' | b'\t' => self.space = true,
                b'\n' if self.parens == 0 => self.emit()?,
                b'\n' => self.space = true,
                b'#' if self.line.is_empty() => {
                    let end = source[index..]
                        .iter()
                        .position(|&ch| ch == b'\n')
                        .map_or(source.len(), |length| index + length);
                    self.append(&source[index..end]);
                    self.emit()?;
                    index = end;
                    continue;
                }
                b'\'' | b'"' => {
                    let end = quoted_end(source, index, byte);
                    self.append(&source[index..end]);
                    index = end;
                    continue;
                }
                b'/' if source.get(index + 1).is_some_and(|ch| b"/*".contains(ch)) => {
                    let end = comment_end(source, index);
                    self.append(&source[index..end]);
                    self.emit()?;
                    index = end;
                    continue;
                }
                b'{' => {
                    self.append(b"{");
                    let mut end = index + 1;
                    while source.get(end).is_some_and(|ch| b" \t".contains(ch)) {
                        end += 1;
                    }
                    if source[end..].starts_with(b"/*") || source[end..].starts_with(b"//") {
                        let comment = comment_end(source, end);
                        self.append(&source[index + 1..comment]);
                        index = comment - 1;
                    }
                    self.emit()?;
                    self.depth += 1;
                }
                b'}' => {
                    self.emit()?;
                    self.depth = self.depth.saturating_sub(1);
                    self.append(b"}");
                    if !source.get(index + 1).is_some_and(|ch| b";,".contains(ch)) {
                        self.emit()?;
                    }
                }
                b'(' => {
                    self.parens += 1;
                    self.append(b"(");
                }
                b')' => {
                    self.parens = self.parens.saturating_sub(1);
                    self.append(b")");
                }
                b';' if self.parens == 0 => {
                    self.append(b";");
                    self.emit()?;
                }
                b':' if self.parens == 0
                    && (self.line.starts_with(b"case ") || self.line == b"default") =>
                {
                    self.append(b":");
                    self.label = true;
                    self.emit()?;
                }
                _ => self.append(&[byte]),
            }
            index += 1;
        }
        self.emit()
    }
}

fn run(args: Args<'_>) -> Result {
    let mut input = match args.get(0) {
        Some(path) => File::read_file(path)?,
        None => File::input()?,
    };
    let mut output = File::output()?;
    let mut body = Vec::new();
    let mut line = Vec::new();
    while input.line(&mut line)? {
        body.extend_from_slice(strip_line(&line));
        body.push(b'\n');
    }
    Formatter {
        output: &mut output,
        line: Vec::new(),
        depth: 0,
        parens: 0,
        label: false,
        space: false,
    }
    .format(&body)?;
    output.finish()
}

entry!(run);
