use super::{Cell, CellRenderer, Error, Position, Result, Size, Style};
use core::ops::Range;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]

#[doc = "PT: Interface pública `Erase`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `Erase`; see the module contract and bilingual reference."]
pub enum Erase { ToEnd, ToStart, All }

#[derive(Clone, Copy, PartialEq, Eq)]
enum State { Text, Escape, DiscardEscape, Csi, DiscardCsi, String, StringEscape }
struct Parser { state: State, args: [u16; 8], count: u8, private: bool, subparam:bool, length: u8 }
impl Parser {
    const fn new() -> Self {
        Self { state: State::Text, args: [0; 8], count: 1, private: false, subparam:false, length: 0 }
    }
    fn csi(&mut self) { *self = Self::new(); self.state = State::Csi; }
}

/// Exclusive terminal with an optional retained canvas. No global cursor state.
/// New terminals clear their display and start with wrap/automatic scroll on.

#[doc = "PT: Interface pública `Terminal`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `Terminal`; see the module contract and bilingual reference."]
pub struct Terminal<'a, B: CellRenderer> {
    display: B,
    canvas: Option<&'a mut [Cell]>,
    size: Size,
    columns: u16,
    rows: u16,
    position: Position,
    saved: Position,
    style: Style,
    saved_style: Style,
    top: u16,
    bottom: u16,
    viewport: u16,
    viewport_y: u16,
    word_wrap: bool,
    wrap: bool,
    auto_scroll: bool,
    visible: bool,
    pending: bool,
    clipped: bool,
    closed: bool,
    parser: Parser,
}

impl<B: CellRenderer> Terminal<'static, B> {

#[doc = "PT: Constrói o valor; consulte as validações e os efeitos de inicialização no contrato do tipo.\n\nEN: Construct the value; see the type contract for validation and initialization effects."]
pub fn new(display: B) -> Result<Self> { Self::create(display, None, 0, 0) }
}
impl<'a, B: CellRenderer> Terminal<'a, B> {
    /// The canvas must hold `columns * display.size().rows` cells. Only that
    /// prefix is used. `columns` must be at least the visible screen width.

#[doc = "PT: Usa a grade do chamador para reter linhas largas e permitir panning manual.\n\nEN: Use the caller grid to retain wide lines and allow manual panning."]
pub fn with_canvas(display: B, columns: u16, canvas: &'a mut [Cell]) -> Result<Self> {
        Self::create(display, Some(canvas), columns, 0)
    }
    /// PT: Retém uma grade maior que a janela em ambos os eixos, sem alocação.
    /// EN: Retain a grid larger than the viewport in both axes without allocation.
    pub fn with_canvas_size(display: B, size: Size, canvas: &'a mut [Cell]) -> Result<Self> {
        size.cells()?;
        Self::create(display, Some(canvas), size.columns, size.rows)
    }
    fn create(display: B, canvas: Option<&'a mut [Cell]>, columns: u16, rows: u16) -> Result<Self> {
        let size = display.size();
        size.cells()?;
        let columns = if canvas.is_none() { size.columns } else { columns };
        let rows = if rows == 0 { size.rows } else { rows };
        if rows < size.rows || columns < size.columns { return Err(Error::InvalidInput); }
        let n = Size::new(columns, rows).cells()?;
        if canvas.as_ref().is_some_and(|c| c.len() < n) { return Err(Error::BufferTooSmall); }
        let mut this = Self {
            display, canvas, size, columns, rows, position: Position::default(),
            saved: Position::default(), style: Style::DEFAULT, saved_style: Style::DEFAULT,
            top: 0, bottom: rows, viewport: 0, viewport_y: 0, word_wrap: false, wrap: true, auto_scroll: true,
            visible: true, pending: false, clipped: false, closed: false, parser: Parser::new(),
        };
        this.clear_screen()?;
        Ok(this)
    }
    fn active(&self) -> Result<()> { if self.closed { Err(Error::Closed) } else { Ok(()) } }

#[doc = "PT: Operação `size`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `size`; arguments and return follow the signature under the type contract in the library guide."]
pub fn size(&self) -> Size { self.size }

#[doc = "PT: Operação `logical_size`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `logical_size`; arguments and return follow the signature under the type contract in the library guide."]
pub fn logical_size(&self) -> Size { Size::new(self.columns, self.rows) }

#[doc = "PT: Operação `cursor_position`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `cursor_position`; arguments and return follow the signature under the type contract in the library guide."]
pub fn cursor_position(&self) -> Position { self.position }

#[doc = "PT: Operação `viewport_column`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `viewport_column`; arguments and return follow the signature under the type contract in the library guide."]
pub fn viewport_column(&self) -> u16 { self.viewport }

#[doc = "PT: Operação `line_wrap`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `line_wrap`; arguments and return follow the signature under the type contract in the library guide."]
pub fn line_wrap(&self) -> bool { self.wrap }

#[doc = "PT: Operação `auto_scroll`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `auto_scroll`; arguments and return follow the signature under the type contract in the library guide."]
pub fn auto_scroll(&self) -> bool { self.auto_scroll }

#[doc = "PT: Operação `style`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `style`; arguments and return follow the signature under the type contract in the library guide."]
pub fn style(&self) -> Style { self.style }

#[doc = "PT: Operação `display`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `display`; arguments and return follow the signature under the type contract in the library guide."]
pub fn display(&self) -> &B { &self.display }

    /// PT: Atributos oferecidos pelo renderizador atual.
    /// EN: The current renderer's effective attributes.
    pub fn capabilities(&self) -> crate::ConsoleCapabilities { self.display.capabilities() }

    /// Mutating a font through this accessor requires `redraw()` afterward.

#[doc = "PT: Operação `display_mut`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `display_mut`; arguments and return follow the signature under the type contract in the library guide."]
pub fn display_mut(&mut self) -> &mut B { &mut self.display }

#[doc = "PT: Operação `cell`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `cell`; arguments and return follow the signature under the type contract in the library guide."]
pub fn cell(&self, column: u16, row: u16) -> Option<Cell> {
        if column >= self.columns || row >= self.rows { return None; }
        self.canvas.as_ref().map(|c| c[row as usize * self.columns as usize + column as usize])
    }

#[doc = "PT: Operação `set_style`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `set_style`; arguments and return follow the signature under the type contract in the library guide."]
pub fn set_style(&mut self, style: Style) -> Result<()> { self.active()?; self.style = style; Ok(()) }

#[doc = "PT: Habilita/desabilita a quebra adiada, independentemente da rolagem automática.\n\nEN: Enable/disable deferred wrapping independently of automatic scrolling."]
pub fn set_line_wrap(&mut self, enabled: bool) -> Result<()> {
        self.active()?; self.wrap = enabled; self.pending = false; self.clipped = false; Ok(())
    }

#[doc = "PT: Controla rolagem automática; desligada, LF na última linha permanece ali.\n\nEN: Control automatic scrolling; when disabled, LF on the bottom row remains there."]
pub fn set_auto_scroll(&mut self, enabled: bool) -> Result<()> { self.active()?; self.auto_scroll = enabled; Ok(()) }

#[doc = "PT: Operação `set_cursor_visible`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `set_cursor_visible`; arguments and return follow the signature under the type contract in the library guide."]
pub fn set_cursor_visible(&mut self, visible: bool) -> Result<()> {
        self.active()?; self.visible = visible; self.sync_cursor()
    }
    fn sync_cursor(&mut self) -> Result<()> {
        let p = self.position;
        let mut cursor = None;
        if self.visible {
            for y in 0..self.size.rows {
                if let Some((row, start, end)) = self.view_line(y.saturating_add(self.viewport_y)) {
                    if p.row == row && p.column >= start && p.column < end {
                        cursor = Some(Position::new(p.column - start, y)); break;
                    }
                }
            }
        }
        self.display.cursor(cursor)
    }
    fn unpend(&mut self) { self.pending = false; self.clipped = false; }

#[doc = "PT: Move o cursor lógico, limitado à grade e sem rolagem implícita.\n\nEN: Move the logical cursor, clamped to the grid without implicit scrolling."]
pub fn move_to(&mut self, column: u16, row: u16) -> Result<()> {
        self.active()?;
        self.position = Position::new(column.min(self.columns - 1), row.min(self.rows - 1));
        self.unpend(); self.sync_cursor()
    }

#[doc = "PT: Operação `home`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `home`; arguments and return follow the signature under the type contract in the library guide."]
pub fn home(&mut self) -> Result<()> { self.move_to(0, 0) }

#[doc = "PT: Move o cursor lógico, limitado à grade e sem rolagem implícita.\n\nEN: Move the logical cursor, clamped to the grid without implicit scrolling."]
pub fn move_left(&mut self, count: u16) -> Result<()> { self.move_to(self.position.column.saturating_sub(count), self.position.row) }

#[doc = "PT: Move o cursor lógico, limitado à grade e sem rolagem implícita.\n\nEN: Move the logical cursor, clamped to the grid without implicit scrolling."]
pub fn move_right(&mut self, count: u16) -> Result<()> { self.move_to(self.position.column.saturating_add(count), self.position.row) }

#[doc = "PT: Move o cursor lógico, limitado à grade e sem rolagem implícita.\n\nEN: Move the logical cursor, clamped to the grid without implicit scrolling."]
pub fn move_up(&mut self, count: u16) -> Result<()> {
        let min = if self.position.row >= self.top && self.position.row < self.bottom { self.top } else { 0 };
        self.move_to(self.position.column, self.position.row.saturating_sub(count).max(min))
    }

#[doc = "PT: Move o cursor lógico, limitado à grade e sem rolagem implícita.\n\nEN: Move the logical cursor, clamped to the grid without implicit scrolling."]
pub fn move_down(&mut self, count: u16) -> Result<()> {
        let max = if self.position.row >= self.top && self.position.row < self.bottom { self.bottom - 1 } else { self.rows - 1 };
        self.move_to(self.position.column, self.position.row.saturating_add(count).min(max))
    }

#[doc = "PT: Operação `save_cursor`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `save_cursor`; arguments and return follow the signature under the type contract in the library guide."]
pub fn save_cursor(&mut self) -> Result<()> {
        self.active()?; self.saved = self.position; self.saved_style = self.style; Ok(())
    }

#[doc = "PT: Operação `restore_cursor`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `restore_cursor`; arguments and return follow the signature under the type contract in the library guide."]
pub fn restore_cursor(&mut self) -> Result<()> {
        self.active()?; self.style = self.saved_style; self.move_to(self.saved.column, self.saved.row)
    }

#[doc = "PT: Define linhas zero-based com fim exclusivo, valida limites e leva o cursor ao início.\n\nEN: Set zero-based rows with an exclusive end, validate bounds and home the cursor."]
pub fn set_scroll_region(&mut self, rows: Range<u16>) -> Result<()> {
        self.active()?;
        if rows.start >= rows.end || rows.end > self.rows { return Err(Error::InvalidInput); }
        self.top = rows.start; self.bottom = rows.end; self.home()
    }

#[doc = "PT: Operação `reset_scroll_region`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `reset_scroll_region`; arguments and return follow the signature under the type contract in the library guide."]
pub fn reset_scroll_region(&mut self) -> Result<()> { self.set_scroll_region(0..self.rows) }

#[doc = "PT: Define a coluna da janela horizontal; requer canvas retido.\n\nEN: Set the horizontal viewport column; requires a retained canvas."]
pub fn set_viewport_column(&mut self, column: u16) -> Result<()> {
        self.active()?;
        if self.canvas.is_none() { return Err(Error::Unsupported); }
        self.viewport = if self.word_wrap { 0 } else { column.min(self.columns - self.size.columns) }; self.redraw()
    }

#[doc = "PT: Move apenas a janela horizontal para a esquerda, sem alterar texto ou cursor lógico.\n\nEN: Move only the horizontal viewport left without changing text or the logical cursor."]
pub fn pan_left(&mut self, count: u16) -> Result<()> { self.set_viewport_column(self.viewport.saturating_sub(count)) }

#[doc = "PT: Move apenas a janela horizontal para a direita, limitado à grade retida.\n\nEN: Move only the horizontal viewport right, clamped to the retained grid."]
pub fn pan_right(&mut self, count: u16) -> Result<()> { self.set_viewport_column(self.viewport.saturating_add(count)) }

    /// PT: Linha superior da janela, em linhas visuais quando há word wrap.
    /// EN: Top viewport row, measured in visual rows when word wrapping.
    pub fn viewport_row(&self) -> u16 { self.viewport_y }
    /// PT: Indica quebra de palavras apenas na visualização; a grade original é preservada.
    /// EN: Whether view-only word wrapping is enabled; the source grid stays intact.
    pub fn word_wrap(&self) -> bool { self.word_wrap }
    /// PT: Alterna a quebra visual de palavras sem reescrever a grade ou mudar o cursor lógico.
    /// EN: Toggle view-only word wrapping without rewriting the grid or logical cursor.
    pub fn set_word_wrap(&mut self, enabled: bool) -> Result<()> {
        self.active()?;
        if self.canvas.is_none() { return Err(Error::Unsupported); }
        self.word_wrap = enabled; self.viewport = 0; self.viewport_y = 0; self.redraw()
    }
    /// PT: Move a janela verticalmente, preservando todas as células retidas.
    /// EN: Move the vertical viewport while preserving every retained cell.
    pub fn set_viewport_row(&mut self, row: u16) -> Result<()> {
        self.active()?;
        if self.canvas.is_none() { return Err(Error::Unsupported); }
        let mut last = self.rows;
        if self.word_wrap {
            last = 0;
            while last < u16::MAX && self.view_line(last).is_some() { last += 1; }
        }
        self.viewport_y = row.min(last.saturating_sub(self.size.rows)); self.redraw()
    }
    /// PT: Move a janela para cima sem remover texto.
    /// EN: Pan upward without deleting text.
    pub fn pan_up(&mut self, count: u16) -> Result<()> { self.set_viewport_row(self.viewport_y.saturating_sub(count)) }
    /// PT: Move a janela para baixo sem remover texto.
    /// EN: Pan downward without deleting text.
    pub fn pan_down(&mut self, count: u16) -> Result<()> { self.set_viewport_row(self.viewport_y.saturating_add(count)) }
    // Map a visual line to its original row and [start,end) source columns.
    // Long words split only when they cannot fit on an otherwise empty line.
    fn view_line(&self, mut line: u16) -> Option<(u16,u16,u16)> {
        if !self.word_wrap {
            return if line < self.rows { Some((line,self.viewport,self.viewport+self.size.columns)) } else { None };
        }
        let cells = self.canvas.as_ref()?;
        for row in 0..self.rows {
            let offset = row as usize * self.columns as usize;
            let mut length = self.columns;
            while length > 0 && cells[offset + length as usize - 1] == Cell::BLANK { length -= 1; }
            let mut start = 0u16;
            loop {
                let mut end = start.saturating_add(self.size.columns).min(length);
                let mut next = end;
                if end < length {
                    // A word ending exactly at the right edge needs no split.
                    if cells[offset+end as usize].glyph != b' ' {
                        let mut space = end;
                        while space > start && cells[offset+space as usize-1].glyph != b' ' { space -= 1; }
                        if space > start { end = space-1; next = space; }
                    }
                    while next < length && cells[offset+next as usize].glyph == b' ' { next += 1; }
                }
                if line == 0 { return Some((row,start,end)); }
                line -= 1;
                if next >= length { break; }
                start = next;
            }
        }
        None
    }
    /// PT: Redesenha a janela sem alterar texto oculto ou cursor lógico.
    /// EN: Redraw the viewport without changing hidden text or the logical cursor.
    pub fn redraw(&mut self) -> Result<()> {
        self.active()?;
        if self.canvas.is_none() { return Err(Error::Unsupported); }
        self.display.cursor(None)?;
        let blank=Cell::BLANK;
        self.display.fill(blank)?;
        for y in 0..self.size.rows {
            if let Some((row,start,end)) = self.view_line(y.saturating_add(self.viewport_y)) {
                for column in start..end {
                    let cell = self.canvas.as_ref().unwrap()[row as usize * self.columns as usize + column as usize];
                    if cell!=blank{self.display.draw_cell(Position::new(column-start,y),cell)?;}
                }
            }
        }
        self.sync_cursor()
    }
    fn put(&mut self, column: u16, row: u16, cell: Cell) -> Result<()> {
        if let Some(c) = self.canvas.as_mut() { c[row as usize * self.columns as usize + column as usize] = cell; }
        if self.word_wrap { return self.redraw(); }
        if column >= self.viewport && column - self.viewport < self.size.columns && row >= self.viewport_y && row - self.viewport_y < self.size.rows {
            self.display.draw_cell(Position::new(column - self.viewport, row-self.viewport_y), cell)?;
        }
        Ok(())
    }
    fn blank(&mut self, row: u16, start: u16, end: u16) -> Result<()> {
        for col in start..end { self.put(col, row, Cell::new(b' ', self.style))?; }
        Ok(())
    }

#[doc = "PT: Operação `clear_screen`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `clear_screen`; arguments and return follow the signature under the type contract in the library guide."]
pub fn clear_screen(&mut self) -> Result<()> {
        self.active()?;
        let cell=Cell::new(b' ',self.style);
        if let Some(canvas)=self.canvas.as_mut(){
            let used=self.columns as usize*self.rows as usize;
            for slot in &mut canvas[..used]{*slot=cell;}
        }
        self.display.cursor(None)?;
        self.display.fill(cell)?;
        self.home()
    }

#[doc = "PT: Operação `erase_line`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `erase_line`; arguments and return follow the signature under the type contract in the library guide."]
pub fn erase_line(&mut self, how: Erase) -> Result<()> {
        self.active()?;
        let p = self.position;
        let (start, end) = match how { Erase::ToEnd => (p.column, self.columns), Erase::ToStart => (0, p.column + 1), Erase::All => (0, self.columns) };
        self.blank(p.row, start, end)?; self.sync_cursor()
    }

#[doc = "PT: Operação `erase_screen`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `erase_screen`; arguments and return follow the signature under the type contract in the library guide."]
pub fn erase_screen(&mut self, how: Erase) -> Result<()> {
        self.active()?;
        let p = self.position;
        for row in 0..self.rows {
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

#[doc = "PT: Operação `scroll_up`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `scroll_up`; arguments and return follow the signature under the type contract in the library guide."]
pub fn scroll_up(&mut self, count: u16) -> Result<()> {
        self.active()?; self.scroll(self.top, self.bottom, count, false)?; self.sync_cursor()
    }

#[doc = "PT: Operação `scroll_down`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `scroll_down`; arguments and return follow the signature under the type contract in the library guide."]
pub fn scroll_down(&mut self, count: u16) -> Result<()> {
        self.active()?; self.scroll(self.top, self.bottom, count, true)?; self.sync_cursor()
    }

#[doc = "PT: Operação `insert_lines`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `insert_lines`; arguments and return follow the signature under the type contract in the library guide."]
pub fn insert_lines(&mut self, count: u16) -> Result<()> {
        self.active()?;
        if self.position.row >= self.top && self.position.row < self.bottom { self.scroll(self.position.row, self.bottom, count, true)?; }
        self.sync_cursor()
    }

#[doc = "PT: Operação `delete_lines`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `delete_lines`; arguments and return follow the signature under the type contract in the library guide."]
pub fn delete_lines(&mut self, count: u16) -> Result<()> {
        self.active()?;
        if self.position.row >= self.top && self.position.row < self.bottom { self.scroll(self.position.row, self.bottom, count, false)?; }
        self.sync_cursor()
    }

#[doc = "PT: Operação `insert_chars`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `insert_chars`; arguments and return follow the signature under the type contract in the library guide."]
pub fn insert_chars(&mut self, count: u16) -> Result<()> { self.shift_chars(count, true) }

#[doc = "PT: Operação `delete_chars`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `delete_chars`; arguments and return follow the signature under the type contract in the library guide."]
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
        } else { self.position.row = self.position.row.saturating_add(1).min(self.rows - 1); }
        Ok(())
    }

#[doc = "PT: Operação `newline`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `newline`; arguments and return follow the signature under the type contract in the library guide."]
pub fn newline(&mut self) -> Result<()> {
        self.active()?; self.position.column = 0; self.index(false)?; self.sync_cursor()
    }
    /// Raw glyph output: bypasses escape/control interpretation.

#[doc = "PT: Operação `put_char`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `put_char`; arguments and return follow the signature under the type contract in the library guide."]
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

#[doc = "PT: Operação `write_char`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `write_char`; arguments and return follow the signature under the type contract in the library guide."]
pub fn write_char(&mut self, c: char) -> Result<()> {
        self.write_bytes(&[if c as u32 <= 255 { c as u8 } else { b'?' }])
    }
    /// ASCII/Latin-1 text; unmapped Unicode scalars become `?`.

#[doc = "PT: Operação `write_str`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `write_str`; arguments and return follow the signature under the type contract in the library guide."]
pub fn write_str(&mut self, text: &str) -> Result<()> {
        self.active()?;
        for c in text.chars() { self.byte(if c as u32 <= 255 { c as u8 } else { b'?' })?; }
        self.sync_cursor()
    }

#[doc = "PT: Operação `write_line`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `write_line`; arguments and return follow the signature under the type contract in the library guide."]
pub fn write_line(&mut self, text: &str) -> Result<()> { self.write_str(text)?; self.newline() }
    /// Interpret byte-oriented text and ANSI escapes. Binary glyphs use put_char.

#[doc = "PT: Operação `write_bytes`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `write_bytes`; arguments and return follow the signature under the type contract in the library guide."]
pub fn write_bytes(&mut self, bytes: &[u8]) -> Result<()> {
        self.active()?;
        for &b in bytes { self.byte(b)?; }
        self.sync_cursor()
    }

#[doc = "PT: Operação `flush`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `flush`; arguments and return follow the signature under the type contract in the library guide."]
pub fn flush(&mut self) -> Result<()> { self.active()?; self.sync_cursor()?; self.display.flush() }

#[doc = "PT: Encerra explicitamente e retorna falhas de liberação; prefira isto a depender de drop.\n\nEN: Close explicitly and report cleanup failures; prefer this to relying on drop."]
pub fn close(&mut self) -> Result<()> {
        if !self.closed { self.display.close()?; self.closed = true; }
        Ok(())
    }

#[doc = "PT: Operação `reset`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `reset`; arguments and return follow the signature under the type contract in the library guide."]
pub fn reset(&mut self) -> Result<()> {
        self.active()?; self.parser = Parser::new(); self.style = Style::DEFAULT;
        self.saved_style = Style::DEFAULT; self.saved = Position::default();
        self.top = 0; self.bottom = self.rows; self.viewport = 0; self.viewport_y = 0; self.word_wrap = false;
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
                } else if b==b':'&&!self.parser.private&&self.parser.count==1&&self.parser.args[0]==4&&!self.parser.subparam{self.parser.subparam=true;self.parser.count=2;}
                else if b == b';' && !self.parser.subparam && self.parser.count < 8 { self.parser.count += 1; }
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
        if self.parser.subparam{
            if final_byte==b'm'{match args[1]{5=>self.style.set_dashed_underline(true),1=>self.style.set_underline(true),0=>{self.style.set_underline(false);self.style.set_dashed_underline(false);},_=>()}}
            return Ok(());
        }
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
                let bottom = if args[1] == 0 { self.rows } else { args[1] };
                if n <= bottom && bottom <= self.rows { self.set_scroll_region(n - 1..bottom)?; }
            }
            b'm' => for &arg in &args[..count as usize] { match arg {
                0 => self.style = Style::DEFAULT,
                1 => self.style.set_bold(true), 22 => self.style.set_bold(false),
                4 => self.style.set_underline(true), 24 => {self.style.set_underline(false);self.style.set_dashed_underline(false);},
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

#[doc = "PT: Inicia comandos imediatos, sem alocar string; finish retorna o primeiro erro.\n\nEN: Begin immediate commands without allocating a string; finish returns the first error."]
pub fn batch(&mut self) -> Batch<'_, 'a, B> { Batch { terminal: self, result: Ok(()) } }
}
impl<B: CellRenderer> Drop for Terminal<'_, B> { fn drop(&mut self) { let _ = self.close(); } }
impl<B: CellRenderer> core::fmt::Write for Terminal<'_, B> {
    fn write_str(&mut self, text: &str) -> core::fmt::Result { Terminal::write_str(self, text).map_err(|_| core::fmt::Error) }
}
impl<B: CellRenderer> coco_runtime::io::Write for Terminal<'_, B> {
    fn write(&mut self, bytes: &[u8]) -> coco_runtime::io::Result<usize> {
        self.write_bytes(bytes).map_err(|e| match e { Error::Io(e) => e, Error::Unsupported => coco_runtime::io::Error::Unsupported, _ => coco_runtime::io::Error::InvalidInput })?;
        Ok(bytes.len())
    }
}

/// Immediate, allocation-free command chain. The first error stops the batch.
#[must_use = "call finish() to check the first terminal error"]

#[doc = "PT: Interface pública `Batch`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `Batch`; see the module contract and bilingual reference."]
pub struct Batch<'t, 'a, B: CellRenderer> { terminal: &'t mut Terminal<'a, B>, result: Result<()> }
impl<B: CellRenderer> Batch<'_, '_, B> {
    fn apply(mut self, f: impl FnOnce(&mut Terminal<'_, B>) -> Result<()>) -> Self {
        if self.result.is_ok() { self.result = f(self.terminal); } self
    }

#[doc = "PT: Desenha texto com escala lógica uniforme e recorte; zoom abaixo do mínimo é inválido.\n\nEN: Draw clipped text with uniform logical scale; zoom below the minimum is invalid."]
pub fn text(self, text: &str) -> Self { self.apply(|t| t.write_str(text)) }
    /// PT: Emite glifos UTF-8/Latin-1 sem interpretar escapes ou caracteres de controle.
    /// EN: Emit UTF-8/Latin-1 glyphs without interpreting escapes or control characters.
    pub fn literal(self, text: &str) -> Self {
        self.apply(|t| {
            t.active()?;
            for c in text.chars() { t.glyph(if c as u32 <= 255 { c as u8 } else { b'?' })?; }
            t.sync_cursor()
        })
    }


#[doc = "PT: Desenha uma linha inteira sem ponto flutuante, recortando pixels externos.\n\nEN: Draw an integer line without floating point, clipping outside pixels."]
pub fn line(self, text: &str) -> Self { self.apply(|t| t.write_line(text)) }

#[doc = "PT: Operação `at`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `at`; arguments and return follow the signature under the type contract in the library guide."]
pub fn at(self, column: u16, row: u16) -> Self { self.apply(|t| t.move_to(column, row)) }

#[doc = "PT: Operação `up`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `up`; arguments and return follow the signature under the type contract in the library guide."]
pub fn up(self, n: u16) -> Self { self.apply(|t| t.move_up(n)) }

#[doc = "PT: Operação `down`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `down`; arguments and return follow the signature under the type contract in the library guide."]
pub fn down(self, n: u16) -> Self { self.apply(|t| t.move_down(n)) }

#[doc = "PT: Operação `left`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `left`; arguments and return follow the signature under the type contract in the library guide."]
pub fn left(self, n: u16) -> Self { self.apply(|t| t.move_left(n)) }

#[doc = "PT: Operação `right`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `right`; arguments and return follow the signature under the type contract in the library guide."]
pub fn right(self, n: u16) -> Self { self.apply(|t| t.move_right(n)) }

#[doc = "PT: Operação `style`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `style`; arguments and return follow the signature under the type contract in the library guide."]
pub fn style(self, style: Style) -> Self { self.apply(|t| t.set_style(style)) }

#[doc = "PT: Limpa o destino conforme o contrato do tipo; não seleciona outro modo de vídeo.\n\nEN: Clear the destination under its type contract; does not select a different video mode."]
pub fn clear(self) -> Self { self.apply(|t| t.clear_screen()) }

#[doc = "PT: Devolve o primeiro erro acumulado ou sucesso; não há buffer de saída intermediário.\n\nEN: Return the first accumulated error or success; there is no intermediate output buffer."]
pub fn finish(self) -> Result<()> { self.result }
}
