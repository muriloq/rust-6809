#![no_std]
#![no_main]

extern crate alloc;
use alloc::vec::Vec;
use core::ops::Range;

mod support;
use support::{Args, File, Result, entry, find_from};

const ROWS: usize = 23;
const COLUMNS: usize = 80;

struct Keyboard {
    input: File,
    macro_bytes: Vec<u8>,
    recording: bool,
    playback: Option<(usize, usize)>,
    from_macro: bool,
}

impl Keyboard {
    fn key(&mut self) -> Result<Option<u8>> {
        self.from_macro = false;
        if let Some((index, times)) = self.playback {
            if let Some(&byte) = self.macro_bytes.get(index) {
                self.playback = if index + 1 == self.macro_bytes.len() {
                    if times > 1 {
                        Some((0, times - 1))
                    } else {
                        None
                    }
                } else {
                    Some((index + 1, times))
                };
                self.from_macro = true;
                return Ok(Some(byte));
            }
        }
        let byte = self.input.byte()?;
        if let Some(byte) = byte.filter(|_| self.recording) {
            self.macro_bytes.push(byte);
        }
        Ok(byte)
    }

    fn required(&mut self) -> Result<u8> {
        self.key()?
            .ok_or(b"keyboard input ended mid-command" as &[u8])
    }

    fn prompt(&mut self, output: &mut File, message: &[u8], terminal: bool) -> Result<Vec<u8>> {
        if terminal {
            output.raw(b"\x1b[24;1H\x1b[K")?;
            output.raw(message)?;
            output.finish()?;
        }
        let mut line = Vec::new();
        loop {
            match self.required()? {
                b'\r' | b'\n' => return Ok(line),
                8 | 127 => {
                    line.pop();
                }
                7 => return Err(b"input cancelled"),
                byte => {
                    line.push(byte);
                    if terminal {
                        output.raw(&[byte])?;
                        output.finish()?;
                    }
                }
            }
        }
    }
}

#[derive(Default)]
struct Editor {
    text: Vec<u8>,
    cursor: usize,
    mark: Option<usize>,
    kill: Vec<u8>,
    filename: Vec<u8>,
    search: Vec<u8>,
    wrap: usize,
    dirty: bool,
}

fn word(byte: u8) -> bool {
    byte.is_ascii_alphanumeric() || byte == b'_'
}

impl Editor {
    fn start(&self, pos: usize) -> usize {
        self.text[..pos]
            .iter()
            .rposition(|&byte| byte == b'\n')
            .map_or(0, |index| index + 1)
    }

    fn end(&self, pos: usize) -> usize {
        self.text[pos..]
            .iter()
            .position(|&byte| byte == b'\n')
            .map_or(self.text.len(), |index| pos + index)
    }

    fn word_forward(&self, mut pos: usize) -> usize {
        while self.text.get(pos).is_some_and(|&byte| !word(byte)) {
            pos += 1;
        }
        while self.text.get(pos).is_some_and(|&byte| word(byte)) {
            pos += 1;
        }
        pos
    }

    fn word_backward(&self, mut pos: usize) -> usize {
        while pos > 0 && !word(self.text[pos - 1]) {
            pos -= 1;
        }
        while pos > 0 && word(self.text[pos - 1]) {
            pos -= 1;
        }
        pos
    }

    fn insert(&mut self, bytes: &[u8]) {
        if bytes.is_empty() {
            return;
        }
        self.text
            .splice(self.cursor..self.cursor, bytes.iter().copied());
        if let Some(mark) = &mut self.mark {
            if *mark > self.cursor {
                *mark += bytes.len();
            }
        }
        self.cursor += bytes.len();
        self.dirty = true;
    }

    fn delete(&mut self, range: Range<usize>, keep: bool) {
        if range.is_empty() {
            return;
        }
        if keep {
            self.kill.clear();
            self.kill.extend_from_slice(&self.text[range.clone()]);
        }
        if let Some(mark) = &mut self.mark {
            *mark = (*mark).min(range.start) + (*mark).saturating_sub(range.end);
        }
        self.cursor = range.start;
        self.text.drain(range);
        self.dirty = true;
    }

    fn insert_key(&mut self, byte: u8) {
        self.insert(&[byte]);
        let line = self.start(self.cursor);
        if self.wrap > 0 && self.cursor - line > self.wrap && byte != b'\n' {
            if let Some(space) = self.text[line..self.cursor - 1]
                .iter()
                .rposition(|&byte| byte == b' ')
            {
                if space > 0 {
                    self.text[line + space] = b'\n';
                }
            }
        }
    }

    fn vertical(&mut self, down: bool, count: usize) {
        let column = self.cursor - self.start(self.cursor);
        let mut start = self.start(self.cursor);
        for _ in 0..count {
            if down {
                let end = self.end(start);
                if end == self.text.len() {
                    break;
                }
                start = end + 1;
            } else {
                if start == 0 {
                    break;
                }
                start = self.start(start - 1);
            }
        }
        self.cursor = (start + column).min(self.end(start));
    }

    fn load(&mut self, path: Vec<u8>) -> Result {
        let mut source = File::read_file(&path)?;
        let mut text = Vec::new();
        let mut line = Vec::new();
        while source.line(&mut line)? {
            text.extend_from_slice(&line);
        }
        self.text = text;
        self.filename = path;
        self.cursor = 0;
        self.mark = None;
        self.dirty = false;
        Ok(())
    }

    fn save(&mut self, output: &mut File) -> Result {
        let mut file = File::create(&self.filename)?;
        file.text(&self.text)?;
        let mut lines = self.text.iter().filter(|&&byte| byte == b'\n').count();
        if !self.text.is_empty() && !self.text.ends_with(b"\n") {
            file.text(b"\n")?;
            lines += 1;
        }
        file.finish()?;
        self.dirty = false;
        output.raw(b"[Wrote ")?;
        output.number(lines as u16, 0, b' ')?;
        output.text(if lines == 1 {
            b" line]\n"
        } else {
            b" lines]\n"
        })?;
        output.finish()
    }

    fn redraw(&self, output: &mut File) -> Result {
        let cursor_start = self.start(self.cursor);
        let column = self.cursor - cursor_start;
        let left = column.saturating_sub(COLUMNS - 1);
        let mut top = cursor_start;
        let mut cursor_row = 1;
        while cursor_row < ROWS && top > 0 {
            top = self.start(top - 1);
            cursor_row += 1;
        }
        output.raw(b"\x1b[H\x1b[J")?;
        let mut start = top;
        for row in 0..ROWS {
            let end = self.end(start);
            let left_edge = (start + left).min(end);
            let right_edge = (left_edge + COLUMNS).min(end);
            for &byte in &self.text[left_edge..right_edge] {
                output.raw(&[if byte.is_ascii_graphic() || byte == b' ' {
                    byte
                } else {
                    b' '
                }])?;
            }
            if end == self.text.len() || row + 1 == ROWS {
                break;
            }
            output.raw(b"\r\n")?;
            start = end + 1;
        }
        output.raw(b"\x1b[24;1H")?;
        if self.dirty {
            output.raw(b"* ")?;
        }
        output.raw(if self.filename.is_empty() {
            b"[New buffer]"
        } else {
            &self.filename
        })?;
        output.raw(b"\x1b[")?;
        output.number(cursor_row as u16, 0, b' ')?;
        output.raw(b";")?;
        output.number((column - left + 1) as u16, 0, b' ')?;
        output.raw(b"H")?;
        output.finish()
    }

    fn command(
        &mut self,
        key: u8,
        repeat: usize,
        keyboard: &mut Keyboard,
        output: &mut File,
        terminal: bool,
    ) -> Result<bool> {
        let from_macro = keyboard.from_macro;
        match key {
            0 => self.mark = Some(self.cursor),
            1 => self.cursor = self.start(self.cursor),
            2 => self.cursor = self.cursor.saturating_sub(repeat),
            4 => self.delete(
                self.cursor..self.cursor.saturating_add(repeat).min(self.text.len()),
                false,
            ),
            5 => self.cursor = self.end(self.cursor),
            6 => self.cursor = self.cursor.saturating_add(repeat).min(self.text.len()),
            7 => self.mark = None,
            8 | 127 => self.delete(self.cursor.saturating_sub(repeat)..self.cursor, false),
            11 => {
                let mut end = self.end(self.cursor);
                if end == self.cursor && end < self.text.len() {
                    end += 1;
                }
                self.delete(self.cursor..end, true);
            }
            14 | 16 => self.vertical(key == 14, repeat),
            18 | 19 => {
                let search = keyboard.prompt(output, b"Search: ", terminal)?;
                if !search.is_empty() {
                    self.search = search;
                }
                let next = if key == 19 {
                    find_from(&self.text, &self.search, self.cursor)
                        .map(|found| found + self.search.len())
                } else if !self.search.is_empty() {
                    self.text[..self.cursor]
                        .windows(self.search.len())
                        .rposition(|part| part == self.search)
                } else {
                    None
                };
                if let Some(next) = next {
                    self.cursor = next;
                }
            }
            23 => {
                if let Some(mark) = self.mark.take() {
                    self.delete(mark.min(self.cursor)..mark.max(self.cursor), true);
                }
            }
            24 => match keyboard.required()? {
                3 => {
                    if !self.dirty
                        || !terminal
                        || keyboard
                            .prompt(output, b"Discard changes? (y/n) ", terminal)?
                            .first()
                            == Some(&b'y')
                    {
                        return Ok(false);
                    }
                }
                6 | 18 => {
                    let path = keyboard.prompt(output, b"Read file: ", terminal)?;
                    self.load(path)?;
                }
                save @ (19 | 23) => {
                    if save == 23 || self.filename.is_empty() {
                        self.filename = keyboard.prompt(output, b"Write file: ", terminal)?;
                    }
                    self.save(output)?;
                }
                b'(' if !from_macro && !keyboard.recording => {
                    keyboard.macro_bytes.clear();
                    keyboard.recording = true;
                }
                b')' if keyboard.recording => {
                    keyboard.recording = false;
                    keyboard
                        .macro_bytes
                        .truncate(keyboard.macro_bytes.len().saturating_sub(2));
                }
                b'e' if !from_macro && !keyboard.recording && !keyboard.macro_bytes.is_empty() => {
                    keyboard.playback = Some((0, repeat.max(1)));
                }
                b'f' => self.wrap = repeat,
                _ => {}
            },
            25 => {
                let text = self.kill.clone();
                for _ in 0..repeat {
                    self.insert(&text);
                }
            }
            27 => match keyboard.required()? {
                b'<' => self.cursor = 0,
                b'>' => self.cursor = self.text.len(),
                b'f' => {
                    for _ in 0..repeat {
                        self.cursor = self.word_forward(self.cursor);
                    }
                }
                b'b' => {
                    for _ in 0..repeat {
                        self.cursor = self.word_backward(self.cursor);
                    }
                }
                b'd' => {
                    let mut end = self.cursor;
                    for _ in 0..repeat {
                        end = self.word_forward(end);
                    }
                    self.delete(self.cursor..end, true);
                }
                case @ (b'u' | b'l' | b'c') => {
                    for _ in 0..repeat {
                        let end = self.word_forward(self.cursor);
                        let mut last_word = false;
                        for byte in &mut self.text[self.cursor..end] {
                            if case == b'u' || (case == b'c' && !last_word) {
                                *byte = byte.to_ascii_uppercase();
                            } else {
                                *byte = byte.to_ascii_lowercase();
                            }
                            last_word = word(*byte);
                        }
                        self.dirty |= self.cursor != end;
                        self.cursor = end;
                    }
                }
                _ => {}
            },
            b'\r' | b'\n' => {
                for _ in 0..repeat {
                    self.insert_key(b'\n');
                }
            }
            b'\t' | b' '..=b'~' => {
                for _ in 0..repeat {
                    self.insert_key(key);
                }
            }
            _ => {}
        }
        Ok(true)
    }
}

fn run(args: Args<'_>) -> Result {
    let terminal = File::on_terminal();
    let mut editor = Editor::default();
    if let Some(path) = args.get(0) {
        editor.load(path.to_vec())?;
    }
    let mut keyboard = Keyboard {
        input: File::keyboard()?,
        macro_bytes: Vec::new(),
        recording: false,
        playback: None,
        from_macro: false,
    };
    let mut output = File::output()?;
    loop {
        if terminal {
            editor.redraw(&mut output)?;
        }
        let Some(mut key) = keyboard.key()? else {
            break;
        };
        let mut repeat = 1usize;
        if key == 21 {
            key = keyboard.required()?;
            repeat = 4;
            if key.is_ascii_digit() {
                repeat = 0;
                while key.is_ascii_digit() {
                    repeat = repeat
                        .saturating_mul(10)
                        .saturating_add((key - b'0') as usize);
                    key = keyboard.required()?;
                }
            }
        }
        if !editor.command(key, repeat, &mut keyboard, &mut output, terminal)? {
            break;
        }
    }
    if terminal {
        output.raw(b"\x1b[24;1H\x1b[K")?;
    }
    output.finish()
}

entry!(run);
