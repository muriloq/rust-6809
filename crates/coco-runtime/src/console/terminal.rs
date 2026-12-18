use super::{Cell, Display, Error, Position, Result, Size, Style};
use core::ops::Range;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Erase { ToEnd, ToStart, All }

#[derive(Clone, Copy, PartialEq, Eq)]
enum State { Text, Escape, DiscardEscape, Csi, DiscardCsi, String, StringEscape }
struct Parser { state: State, args: [u16; 8], count: u8, private: bool, length: u8 }
impl Parser {
    const fn new() -> Self {
        Self { state: State::Text, args: [0; 8], count: 1, private: false, length: 0 }
    }
    fn csi(&mut self) { *self = Self::new(); self.state = State::Csi; }
}

/// Exclusive terminal with an optional retained canvas. No global cursor state.
/// New terminals clear their display and start with wrap/automatic scroll on.
pub struct Terminal<'a, B: Display> {
    display: B,
    canvas: Option<&'a mut [Cell]>,
    size: Size,
    columns: u16,
    position: Position,
    saved: Position,
    style: Style,
    saved_style: Style,
    top: u16,
    bottom: u16,
    viewport: u16,
    wrap: bool,
    auto_scroll: bool,
    visible: bool,
    pending: bool,
    clipped: bool,
    closed: bool,
    parser: Parser,
}

impl<B: Display> Terminal<'static, B> {
    pub fn new(display: B) -> Result<Self> { Self::create(display, None, 0) }
}
impl<'a, B: Display> Terminal<'a, B> {
    /// The canvas must hold `columns * display.size().rows` cells. Only that
    /// prefix is used. `columns` must be at least the visible screen width.
    pub fn with_canvas(display: B, columns: u16, canvas: &'a mut [Cell]) -> Result<Self> {
        Self::create(display, Some(canvas), columns)
    }
    fn create(display: B, canvas: Option<&'a mut [Cell]>, columns: u16) -> Result<Self> {
        let size = display.size();
        size.cells()?;
        let columns = if canvas.is_none() { size.columns } else { columns };
        if columns < size.columns { return Err(Error::InvalidInput); }
        let n = Size::new(columns, size.rows).cells()?;
        if canvas.as_ref().is_some_and(|c| c.len() < n) { return Err(Error::BufferTooSmall); }
        let mut this = Self {
            display, canvas, size, columns, position: Position::default(),
            saved: Position::default(), style: Style::DEFAULT, saved_style: Style::DEFAULT,
            top: 0, bottom: size.rows, viewport: 0, wrap: true, auto_scroll: true,
            visible: true, pending: false, clipped: false, closed: false, parser: Parser::new(),
        };
        this.clear_screen()?;
        Ok(this)
    }
    fn active(&self) -> Result<()> { if self.closed { Err(Error::Closed) } else { Ok(()) } }
    pub fn size(&self) -> Size { self.size }
    pub fn logical_size(&self) -> Size { Size::new(self.columns, self.size.rows) }
    pub fn cursor_position(&self) -> Position { self.position }
    pub fn viewport_column(&self) -> u16 { self.viewport }
    pub fn line_wrap(&self) -> bool { self.wrap }
    pub fn auto_scroll(&self) -> bool { self.auto_scroll }
    pub fn style(&self) -> Style { self.style }
    pub fn display(&self) -> &B { &self.display }
    /// Mutating a font through this accessor requires `redraw()` afterward.
    pub fn display_mut(&mut self) -> &mut B { &mut self.display }
    pub fn cell(&self, column: u16, row: u16) -> Option<Cell> {
        if column >= self.columns || row >= self.size.rows { return None; }
        self.canvas.as_ref().map(|c| c[row as usize * self.columns as usize + column as usize])
    }
    pub fn set_style(&mut self, style: Style) -> Result<()> { self.active()?; self.style = style; Ok(()) }
    pub fn set_line_wrap(&mut self, enabled: bool) -> Result<()> {
        self.active()?; self.wrap = enabled; self.pending = false; self.clipped = false; Ok(())
    }
    pub fn set_auto_scroll(&mut self, enabled: bool) -> Result<()> { self.active()?; self.auto_scroll = enabled; Ok(()) }
    pub fn set_cursor_visible(&mut self, visible: bool) -> Result<()> {
        self.active()?; self.visible = visible; self.sync_cursor()
    }
    fn sync_cursor(&mut self) -> Result<()> {
        let p = self.position;
        self.display.cursor(if self.visible && p.column >= self.viewport && p.column - self.viewport < self.size.columns {
            Some(Position::new(p.column - self.viewport, p.row))
        } else { None })
    }
    fn unpend(&mut self) { self.pending = false; self.clipped = false; }
    pub fn move_to(&mut self, column: u16, row: u16) -> Result<()> {
        self.active()?;
        self.position = Position::new(column.min(self.columns - 1), row.min(self.size.rows - 1));
        self.unpend(); self.sync_cursor()
    }
    pub fn home(&mut self) -> Result<()> { self.move_to(0, 0) }
    pub fn move_left(&mut self, count: u16) -> Result<()> { self.move_to(self.position.column.saturating_sub(count), self.position.row) }
    pub fn move_right(&mut self, count: u16) -> Result<()> { self.move_to(self.position.column.saturating_add(count), self.position.row) }
    pub fn move_up(&mut self, count: u16) -> Result<()> {
        let min = if self.position.row >= self.top && self.position.row < self.bottom { self.top } else { 0 };
        self.move_to(self.position.column, self.position.row.saturating_sub(count).max(min))
    }
    pub fn move_down(&mut self, count: u16) -> Result<()> {
        let max = if self.position.row >= self.top && self.position.row < self.bottom { self.bottom - 1 } else { self.size.rows - 1 };
        self.move_to(self.position.column, self.position.row.saturating_add(count).min(max))
    }
    pub fn save_cursor(&mut self) -> Result<()> {
        self.active()?; self.saved = self.position; self.saved_style = self.style; Ok(())
    }
    pub fn restore_cursor(&mut self) -> Result<()> {
        self.active()?; self.style = self.saved_style; self.move_to(self.saved.column, self.saved.row)
    }
    pub fn set_scroll_region(&mut self, rows: Range<u16>) -> Result<()> {
        self.active()?;
        if rows.start >= rows.end || rows.end > self.size.rows { return Err(Error::InvalidInput); }
        self.top = rows.start; self.bottom = rows.end; self.home()
    }
    pub fn reset_scroll_region(&mut self) -> Result<()> { self.set_scroll_region(0..self.size.rows) }
    pub fn set_viewport_column(&mut self, column: u16) -> Result<()> {
        self.active()?;
        if self.canvas.is_none() { return Err(Error::Unsupported); }
        self.viewport = column.min(self.columns - self.size.columns); self.redraw()
    }
    pub fn pan_left(&mut self, count: u16) -> Result<()> { self.set_viewport_column(self.viewport.saturating_sub(count)) }
    pub fn pan_right(&mut self, count: u16) -> Result<()> { self.set_viewport_column(self.viewport.saturating_add(count)) }
    pub fn redraw(&mut self) -> Result<()> {
        self.active()?;
        if self.canvas.is_none() { return Err(Error::Unsupported); }
        self.display.cursor(None)?;
        for row in 0..self.size.rows {
            for column in 0..self.size.columns {
                let cell = self.canvas.as_ref().unwrap()[row as usize * self.columns as usize + (column + self.viewport) as usize];
                self.display.draw_cell(Position::new(column, row), cell)?;
            }
        }
        self.sync_cursor()
    }
    fn put(&mut self, column: u16, row: u16, cell: Cell) -> Result<()> {
        if let Some(c) = self.canvas.as_mut() { c[row as usize * self.columns as usize + column as usize] = cell; }
        if column >= self.viewport && column - self.viewport < self.size.columns {
            self.display.draw_cell(Position::new(column - self.viewport, row), cell)?;
        }
        Ok(())
    }
    fn blank(&mut self, row: u16, start: u16, end: u16) -> Result<()> {
        for col in start..end { self.put(col, row, Cell::new(b' ', self.style))?; }
        Ok(())
    }
    pub fn clear_screen(&mut self) -> Result<()> {
        self.active()?;
        for row in 0..self.size.rows { self.blank(row, 0, self.columns)?; }
        self.home()
    }
    pub fn erase_line(&mut self, how: Erase) -> Result<()> {
        self.active()?;
        let p = self.position;
        let (start, end) = match how { Erase::ToEnd => (p.column, self.columns), Erase::ToStart => (0, p.column + 1), Erase::All => (0, self.columns) };
        self.blank(p.row, start, end)?; self.sync_cursor()
    }
    pub fn erase_screen(&mut self, how: Erase) -> Result<()> {
        self.active()?;
        let p = self.position;
        for row in 0..self.size.rows {
            match how {
                Erase::All => self.blank(row, 0, self.columns)?,
                Erase::ToEnd if row >= p.row => self.blank(row, if row == p.row { p.column } else { 0 }, self.columns)?,
                Erase::ToStart if row <= p.row => self.blank(row, 0, if row == p.row { p.column + 1 } else { self.columns })?,
                _ => (),
            }
        }
        self.sync_cursor()
    }
    fn copy(&mut self, source: Position, size: Size, destination: Position) -> Result<()> {
        if size.columns == 0 || size.rows == 0 { return Ok(()); }
        if let Some(c) = self.canvas.as_mut() {
            let stride = self.columns as usize;
            for step in 0..size.rows {
                let row = if destination.row > source.row { size.rows - 1 - step } else { step };
                let from = (source.row + row) as usize * stride + source.column as usize;
                let to = (destination.row + row) as usize * stride + destination.column as usize;
                c.copy_within(from..from + size.columns as usize, to);
            }
            self.redraw()
        } else { self.display.copy_cells(source, size, destination) }
    }
    fn scroll(&mut self, top: u16, bottom: u16, count: u16, down: bool) -> Result<()> {
        let n = count.min(bottom - top);
        if n == 0 { return Ok(()); }
        let remaining = bottom - top - n;
        self.copy(Position::new(0, if down { top } else { top + n }), Size::new(self.columns, remaining), Position::new(0, if down { top + n } else { top }))?;
        let start = if down { top } else { bottom - n };
        for row in start..start + n { self.blank(row, 0, self.columns)?; }
        Ok(())
    }
    pub fn scroll_up(&mut self, count: u16) -> Result<()> {
        self.active()?; self.scroll(self.top, self.bottom, count, false)?; self.sync_cursor()
    }
    pub fn scroll_down(&mut self, count: u16) -> Result<()> {
        self.active()?; self.scroll(self.top, self.bottom, count, true)?; self.sync_cursor()
    }
    pub fn insert_lines(&mut self, count: u16) -> Result<()> {
        self.active()?;
        if self.position.row >= self.top && self.position.row < self.bottom { self.scroll(self.position.row, self.bottom, count, true)?; }
        self.sync_cursor()
    }
    pub fn delete_lines(&mut self, count: u16) -> Result<()> {
        self.active()?;
        if self.position.row >= self.top && self.position.row < self.bottom { self.scroll(self.position.row, self.bottom, count, false)?; }
        self.sync_cursor()
    }
    pub fn insert_chars(&mut self, count: u16) -> Result<()> { self.shift_chars(count, true) }
    pub fn delete_chars(&mut self, count: u16) -> Result<()> { self.shift_chars(count, false) }
    fn shift_chars(&mut self, count: u16, insert: bool) -> Result<()> {
        self.active()?; self.unpend();
        let p = self.position;
        let n = count.min(self.columns - p.column);
        self.copy(Position::new(if insert { p.column } else { p.column + n }, p.row), Size::new(self.columns - p.column - n, 1), Position::new(if insert { p.column + n } else { p.column }, p.row))?;
        let start = if insert { p.column } else { self.columns - n };
        self.blank(p.row, start, start + n)?; self.sync_cursor()
    }
    fn index(&mut self, reverse: bool) -> Result<()> {
        self.unpend();
        if reverse {
            if self.position.row == self.top { if self.auto_scroll { self.scroll(self.top, self.bottom, 1, true)?; } }
            else { self.position.row = self.position.row.saturating_sub(1); }
        } else if self.position.row == self.bottom - 1 {
            if self.auto_scroll { self.scroll(self.top, self.bottom, 1, false)?; }
        } else { self.position.row = self.position.row.saturating_add(1).min(self.size.rows - 1); }
        Ok(())
    }
    pub fn newline(&mut self) -> Result<()> {
        self.active()?; self.position.column = 0; self.index(false)?; self.sync_cursor()
    }
    /// Raw glyph output: bypasses escape/control interpretation.
    pub fn put_char(&mut self, glyph: u8) -> Result<()> {
        self.active()?; self.glyph(glyph)?; self.sync_cursor()
    }
    fn glyph(&mut self, glyph: u8) -> Result<()> {
        if self.clipped { return Ok(()); }
        if self.pending { self.position.column = 0; self.index(false)?; }
        self.put(self.position.column, self.position.row, Cell::new(glyph, self.style))?;
        if self.position.column + 1 == self.columns {
            if self.wrap { self.pending = true; } else { self.clipped = true; }
        } else { self.position.column += 1; }
        Ok(())
    }
    pub fn write_char(&mut self, c: char) -> Result<()> {
        self.write_bytes(&[if c as u32 <= 255 { c as u8 } else { b'?' }])
    }
    /// ASCII/Latin-1 text; unmapped Unicode scalars become `?`.
    pub fn write_str(&mut self, text: &str) -> Result<()> {
        self.active()?;
        for c in text.chars() { self.byte(if c as u32 <= 255 { c as u8 } else { b'?' })?; }
        self.sync_cursor()
    }
    pub fn write_line(&mut self, text: &str) -> Result<()> { self.write_str(text)?; self.newline() }
    /// Interpret byte-oriented text and ANSI escapes. Binary glyphs use put_char.
    pub fn write_bytes(&mut self, bytes: &[u8]) -> Result<()> {
        self.active()?;
        for &b in bytes { self.byte(b)?; }
        self.sync_cursor()
    }
    pub fn flush(&mut self) -> Result<()> { self.active()?; self.sync_cursor()?; self.display.flush() }
    pub fn close(&mut self) -> Result<()> {
        if !self.closed { self.display.close()?; self.closed = true; }
        Ok(())
    }
    pub fn reset(&mut self) -> Result<()> {
        self.active()?; self.parser = Parser::new(); self.style = Style::DEFAULT;
        self.saved_style = Style::DEFAULT; self.saved = Position::default();
        self.top = 0; self.bottom = self.size.rows; self.viewport = 0;
        self.wrap = true; self.auto_scroll = true; self.visible = true; self.unpend(); self.clear_screen()
    }
    fn byte(&mut self, b: u8) -> Result<()> {
        if b == 0x18 || b == 0x1a { self.parser.state = State::Text; return Ok(()); }
        match self.parser.state {
            State::String => { if b == 7 { self.parser.state = State::Text; } else if b == 27 { self.parser.state = State::StringEscape; } }
            State::StringEscape => { self.parser.state = if b == b'\\' { State::Text } else if b == 27 { State::StringEscape } else { State::String }; }
            _ if b == 27 => self.parser.state = State::Escape,
            State::Text => match b {
                0 | 127 => (),
                7 => self.display.bell()?,
                8 => { self.move_left(1)?; }
                9 => { let next = self.position.column / 8 * 8; self.move_to(next.saturating_add(8), self.position.row)?; }
                10..=12 => { self.position.column = 0; self.index(false)?; }
                13 => { self.position.column = 0; self.unpend(); }
                1..=31 => (),
                _ => self.glyph(b)?,
            },
            State::Escape => {
                self.parser.state = State::Text;
                match b {
                    b'[' => self.parser.csi(),
                    b']' | b'P' | b'^' | b'_' => self.parser.state = State::String,
                    b'7' => self.save_cursor()?, b'8' => self.restore_cursor()?,
                    b'D' => self.index(false)?, b'M' => self.index(true)?,
                    b'E' => { self.position.column = 0; self.index(false)?; }
                    b'c' => self.reset()?,
                    // Unsupported escape intermediates consume their final too.
                    0x20..=0x2f => self.parser.state = State::DiscardEscape,
                    _ => (),
                }
            }
            State::DiscardEscape => { if (0x30..=0x7e).contains(&b) { self.parser.state = State::Text; } }
            State::DiscardCsi => { if (0x40..=0x7e).contains(&b) { self.parser.state = State::Text; } }
            State::Csi => {
                self.parser.length = self.parser.length.saturating_add(1);
                if (0x40..=0x7e).contains(&b) {
                    self.parser.state = State::Text;
                    if self.parser.length <= 64 { self.csi(b)?; }
                } else if self.parser.length > 64 { self.parser.state = State::DiscardCsi; }
                else if b.is_ascii_digit() {
                    let p = &mut self.parser.args[self.parser.count as usize - 1];
                    if let Some(n) = p.checked_mul(10).and_then(|v| v.checked_add((b - b'0') as u16)) { *p = n; }
                    else { self.parser.state = State::DiscardCsi; }
                } else if b == b';' && self.parser.count < 8 { self.parser.count += 1; }
                else if b == b'?' && self.parser.length == 1 { self.parser.private = true; }
                else { self.parser.state = State::DiscardCsi; }
            }
        }
        Ok(())
    }
    fn csi(&mut self, final_byte: u8) -> Result<()> {
        let args = self.parser.args;
        let count = self.parser.count;
        let n = args[0].max(1);
        if self.parser.private {
            if final_byte == b'h' || final_byte == b'l' {
                for &arg in &args[..count as usize] { match arg {
                    7 => self.set_line_wrap(final_byte == b'h')?,
                    25 => self.set_cursor_visible(final_byte == b'h')?, _ => (),
                }}
            }
            return Ok(());
        }
        match final_byte {
            b'A' => self.move_up(n)?, b'B' | b'e' => self.move_down(n)?,
            b'C' | b'a' => self.move_right(n)?, b'D' => self.move_left(n)?,
            b'E' => { self.move_down(n)?; self.move_to(0, self.position.row)?; }
            b'F' => { self.move_up(n)?; self.move_to(0, self.position.row)?; }
            b'G' | b'`' => self.move_to(n - 1, self.position.row)?,
            b'd' => self.move_to(self.position.column, n - 1)?,
            b'H' | b'f' => self.move_to(args[1].max(1) - 1, n - 1)?,
            b'J' | b'K' if args[0] <= 2 => {
                let how = match args[0] { 0 => Erase::ToEnd, 1 => Erase::ToStart, _ => Erase::All };
                if final_byte == b'J' { self.erase_screen(how)?; } else { self.erase_line(how)?; }
            }
            b'S' => self.scroll_up(n)?, b'T' => self.scroll_down(n)?,
            b'L' => self.insert_lines(n)?, b'M' => self.delete_lines(n)?,
            b'@' => self.insert_chars(n)?, b'P' => self.delete_chars(n)?,
            b'X' => { self.blank(self.position.row, self.position.column, self.position.column.saturating_add(n).min(self.columns))?; }
            b's' => self.save_cursor()?, b'u' => self.restore_cursor()?,
            b'r' => {
                let bottom = if args[1] == 0 { self.size.rows } else { args[1] };
                if n <= bottom && bottom <= self.size.rows { self.set_scroll_region(n - 1..bottom)?; }
            }
            b'm' => for &arg in &args[..count as usize] { match arg {
                0 => self.style = Style::DEFAULT,
                1 => self.style.set_bold(true), 22 => self.style.set_bold(false),
                4 => self.style.set_underline(true), 24 => self.style.set_underline(false),
                7 => self.style.set_inverse(true), 27 => self.style.set_inverse(false),
                30..=37 => self.style.set_foreground((arg - 30) as u8),
                40..=47 => self.style.set_background((arg - 40) as u8),
                39 => self.style.set_foreground(7), 49 => self.style.set_background(0),
                _ => (),
            }},
            _ => (),
        }
        Ok(())
    }
    pub fn batch(&mut self) -> Batch<'_, 'a, B> { Batch { terminal: self, result: Ok(()) } }
}
impl<B: Display> Drop for Terminal<'_, B> { fn drop(&mut self) { let _ = self.close(); } }
impl<B: Display> core::fmt::Write for Terminal<'_, B> {
    fn write_str(&mut self, text: &str) -> core::fmt::Result { Terminal::write_str(self, text).map_err(|_| core::fmt::Error) }
}
impl<B: Display> crate::io::Write for Terminal<'_, B> {
    fn write(&mut self, bytes: &[u8]) -> crate::io::Result<usize> {
        self.write_bytes(bytes).map_err(|e| match e { Error::Io(e) => e, Error::Unsupported => crate::io::Error::Unsupported, _ => crate::io::Error::InvalidInput })?;
        Ok(bytes.len())
    }
}

/// Immediate, allocation-free command chain. The first error stops the batch.
#[must_use = "call finish() to check the first terminal error"]
pub struct Batch<'t, 'a, B: Display> { terminal: &'t mut Terminal<'a, B>, result: Result<()> }
impl<B: Display> Batch<'_, '_, B> {
    fn apply(mut self, f: impl FnOnce(&mut Terminal<'_, B>) -> Result<()>) -> Self {
        if self.result.is_ok() { self.result = f(self.terminal); } self
    }
    pub fn text(self, text: &str) -> Self { self.apply(|t| t.write_str(text)) }
    pub fn line(self, text: &str) -> Self { self.apply(|t| t.write_line(text)) }
    pub fn at(self, column: u16, row: u16) -> Self { self.apply(|t| t.move_to(column, row)) }
    pub fn up(self, n: u16) -> Self { self.apply(|t| t.move_up(n)) }
    pub fn down(self, n: u16) -> Self { self.apply(|t| t.move_down(n)) }
    pub fn left(self, n: u16) -> Self { self.apply(|t| t.move_left(n)) }
    pub fn right(self, n: u16) -> Self { self.apply(|t| t.move_right(n)) }
    pub fn style(self, style: Style) -> Self { self.apply(|t| t.set_style(style)) }
    pub fn clear(self) -> Self { self.apply(|t| t.clear_screen()) }
    pub fn finish(self) -> Result<()> { self.result }
}
