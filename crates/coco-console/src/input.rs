use super::{Error, Result};

/// `None` means no byte is ready, never EOF. EOF is `UnexpectedEof`.
/// Implementations must serialize readers of their underlying input path.

#[doc = "PT: Interface pública `Input`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `Input`; see the module contract and bilingual reference."]
pub trait Input {
    fn try_read_byte(&mut self) -> Result<Option<u8>>;
    fn input_ready(&mut self) -> Result<bool> { Err(Error::Unsupported) }
    fn idle(&mut self) -> Result<()> { core::hint::spin_loop(); Ok(()) }
    fn read_byte(&mut self) -> Result<u8> {
        loop { if let Some(b) = self.try_read_byte()? { return Ok(b); } self.idle()?; }
    }
    fn close(&mut self) -> Result<()> { Ok(()) }
}

#[doc = "PT: Interface pública `NoInput`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `NoInput`; see the module contract and bilingual reference."]
pub struct NoInput;
impl Input for NoInput {
    fn try_read_byte(&mut self) -> Result<Option<u8>> { Err(Error::Unsupported) }
}

/// Blocking adapter for redirected files/pipes. Nonblocking readiness is
/// deliberately unsupported unless the underlying driver provides it.

#[doc = "PT: Interface pública `ReaderInput`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `ReaderInput`; see the module contract and bilingual reference."]
pub struct ReaderInput<R: coco_runtime::io::Read>(pub R);
impl<R: coco_runtime::io::Read> Input for ReaderInput<R> {
    fn try_read_byte(&mut self) -> Result<Option<u8>> { Err(Error::Unsupported) }
    fn read_byte(&mut self) -> Result<u8> {
        let mut b = [0];
        match self.0.read(&mut b) {
            Ok(0) | Err(coco_runtime::io::Error::Os(211)) => Err(Error::UnexpectedEof),
            Ok(1) => Ok(b[0]), Ok(_) => Err(Error::InvalidInput), Err(e) => Err(e.into()),
        }
    }
}

/// A new key press or a typematic event for the same held key.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum KeyEvent<T> {
    Press(T),
    Repeat(T),
}

/// Clock-independent typematic state for a scanner that identifies one held
/// key. The caller supplies ticks and decides which actions may repeat.
pub struct KeyRepeat<K, T> {
    held: Option<(K, T, bool)>,
    delay: u8,
    initial: u8,
    interval: u8,
}

impl<K: Copy + Eq, T: Copy> KeyRepeat<K, T> {
    /// Delays are in caller-supplied ticks. A zero interval is treated as one.
    pub fn new(initial: u8, interval: u8) -> Self {
        Self { held: None, delay: 0, initial, interval: interval.max(1) }
    }

    pub fn tick(&mut self) { self.delay = self.delay.saturating_sub(1); }

    /// Decode only a new press. Return its value and whether it may repeat.
    /// A decoded event without a held key is emitted once.
    pub fn update(
        &mut self, physical: Option<K>, decode: impl FnOnce() -> Option<(T, bool)>,
    ) -> Option<KeyEvent<T>> {
        if let Some(key) = physical {
            if let Some((previous, value, repeat)) = self.held {
                if key == previous {
                    if !repeat || self.delay != 0 { return None; }
                    self.delay = self.interval;
                    return Some(KeyEvent::Repeat(value));
                }
            }
            self.held = decode().map(|(value, repeat)| (key, value, repeat));
            self.delay = self.initial;
            self.held.map(|(_, value, _)| KeyEvent::Press(value))
        } else {
            self.held = None;
            decode().map(|(value, _)| KeyEvent::Press(value))
        }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]

#[doc = "PT: Interface pública `Key`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `Key`; see the module contract and bilingual reference."]
pub enum Key {
    Char(u8), Enter, Backspace, Tab, Escape,
    Up, Down, Left, Right, Home, End, Insert, Delete, PageUp, PageDown,
    UnknownSequence,
}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]

#[doc = "PT: Interface pública `KeyEncoding`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `KeyEncoding`; see the module contract and bilingual reference."]
pub enum KeyEncoding { Ansi, ColorBasic, Os9 }
#[derive(Clone, Copy, Debug, PartialEq, Eq)]

#[doc = "PT: Interface pública `LineEnd`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `LineEnd`; see the module contract and bilingual reference."]
pub enum LineEnd { Enter, Eof, Full }
#[derive(Clone, Copy, Debug, PartialEq, Eq)]

#[doc = "PT: Interface pública `LineRead`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `LineRead`; see the module contract and bilingual reference."]
pub struct LineRead { pub length: usize, pub end: LineEnd }

/// Optional ANSI key decoder around any byte input. `try_read_key` retains
/// fragmented sequences. Call `finish_escape()` after the application's desired
/// escape timeout to distinguish a lone Escape from a sequence prefix.

#[doc = "PT: Interface pública `Keyboard`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `Keyboard`; see the module contract and bilingual reference."]
pub struct Keyboard<I: Input> {
    input: I,
    sequence: [u8; 8],
    length: u8,
    closed: bool,
    skip_lf: bool,
    encoding: KeyEncoding,
    pending: Option<u8>,
}
impl<I: Input> Keyboard<I> {

#[doc = "PT: Constrói o valor; consulte as validações e os efeitos de inicialização no contrato do tipo.\n\nEN: Construct the value; see the type contract for validation and initialization effects."]
pub fn new(input: I) -> Self { Self::with_encoding(input, KeyEncoding::Ansi) }

#[doc = "PT: Escolhe a interpretação dos códigos nativos/ANSI; leituras raw continuam disponíveis.\n\nEN: Select native/ANSI key-code interpretation; raw reads remain available."]
pub fn with_encoding(input: I, encoding: KeyEncoding) -> Self {
        Self { input, sequence: [0; 8], length: 0, closed: false, skip_lf: false, encoding, pending: None }
    }

#[doc = "PT: Operação `input`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `input`; arguments and return follow the signature under the type contract in the library guide."]
pub fn input(&self) -> &I { &self.input }
    fn active(&self) -> Result<()> { if self.closed { Err(Error::Closed) } else { Ok(()) } }
    /// Switching between byte and key reads cancels an unfinished key sequence.

#[doc = "PT: Tenta ler sem bloquear; None significa ausência momentânea, não EOF.\n\nEN: Try a nonblocking read; None means temporarily unavailable, not EOF."]
pub fn try_read_byte(&mut self) -> Result<Option<u8>> {
        self.active()?; self.length = 0;
        if let Some(b) = self.pending.take() { Ok(Some(b)) } else { self.input.try_read_byte() }
    }

#[doc = "PT: Lê bloqueando conforme o transporte e retorna erro distinto no EOF.\n\nEN: Read blocking according to the transport and report EOF distinctly."]
pub fn read_byte(&mut self) -> Result<u8> {
        self.active()?; self.length = 0;
        if let Some(b) = self.pending.take() { Ok(b) } else { self.input.read_byte() }
    }

#[doc = "PT: Consulta prontidão; não é teste de EOF e pode ser indisponível no transporte.\n\nEN: Query readiness; this is not an EOF test and may be unsupported by the transport."]
pub fn input_ready(&mut self) -> Result<bool> { self.active()?; self.input.input_ready() }

#[doc = "PT: Tenta ler sem bloquear; None significa ausência momentânea, não EOF.\n\nEN: Try a nonblocking read; None means temporarily unavailable, not EOF."]
pub fn try_read_char(&mut self) -> Result<Option<char>> { Ok(self.try_read_byte()?.map(char::from)) }

#[doc = "PT: Lê bloqueando conforme o transporte e retorna erro distinto no EOF.\n\nEN: Read blocking according to the transport and report EOF distinctly."]
pub fn read_char(&mut self) -> Result<char> { Ok(char::from(self.read_byte()?)) }
    /// Readiness via a one-byte lookahead would consume driver input. Use the
    /// platform input's `input_ready` service for a non-consuming query.

#[doc = "PT: Tenta ler sem bloquear; None significa ausência momentânea, não EOF.\n\nEN: Try a nonblocking read; None means temporarily unavailable, not EOF."]
pub fn try_read_key(&mut self) -> Result<Option<Key>> {
        self.active()?;
        loop {
            let b = if let Some(b) = self.pending.take() { b } else {
                match self.input.try_read_byte()? { Some(b) => b, None => return Ok(None) }
            };
            if let Some(key) = self.decode(b) { return Ok(Some(key)); }
        }
    }
    /// Blocking key read. Three idle intervals distinguish a standalone Escape;
    /// OS-9 idle intervals are ticks. Event loops can choose their own timeout
    /// with try_read_key/finish_escape instead.

#[doc = "PT: Lê bloqueando conforme o transporte e retorna erro distinto no EOF.\n\nEN: Read blocking according to the transport and report EOF distinctly."]
pub fn read_key(&mut self) -> Result<Key> {
        let mut waiting = 0;
        loop {
            if let Some(key) = self.try_read_key()? { return Ok(key); }
            if self.length != 0 {
                waiting += 1;
                if waiting == 3 {
                    if let Some(key) = self.finish_escape() {
                        return Ok(key);
                    }
                }
            } else { waiting = 0; }
            self.input.idle()?;
        }
    }

#[doc = "PT: Resolve uma sequência Escape pendente após o timeout escolhido pela aplicação.\n\nEN: Resolve a pending Escape sequence after the application-selected timeout."]
pub fn finish_escape(&mut self) -> Option<Key> {
        let n = self.length;
        self.length = 0;
        match n { 0 => None, 1 => Some(Key::Escape), _ => Some(Key::UnknownSequence) }
    }
    fn decode(&mut self, b: u8) -> Option<Key> {
        if self.length == 0 {
            if self.encoding != KeyEncoding::Ansi {
                match b {
                    8 => return Some(Key::Left), 9 => return Some(Key::Right),
                    10 => return Some(Key::Down),
                    12 if self.encoding == KeyEncoding::Os9 => return Some(Key::Up),
                    12 if self.encoding == KeyEncoding::ColorBasic => return Some(Key::Home),
                    94 if self.encoding == KeyEncoding::ColorBasic => return Some(Key::Up),
                    b'_' if self.encoding == KeyEncoding::ColorBasic => return Some(Key::PageUp),
                    b'[' if self.encoding == KeyEncoding::ColorBasic => return Some(Key::PageDown),
                    _ => (),
                }
            }
            return match b {
                27 => { self.sequence[0] = b; self.length = 1; None }
                13 | 10 => Some(Key::Enter), 8 | 127 => Some(Key::Backspace),
                9 => Some(Key::Tab), _ => Some(Key::Char(b)),
            };
        }
        if self.length == 1 && b != b'[' && b != b'O' {
            self.length = 0;
            self.pending = Some(b);
            return Some(Key::Escape);
        }
        if self.length as usize == self.sequence.len() {
            self.length = 0; return Some(Key::UnknownSequence);
        }
        self.sequence[self.length as usize] = b;
        self.length += 1;
        if self.length < 3 || !(0x40..=0x7e).contains(&b) { return None; }
        let key = match b {
            b'A' => Key::Up, b'B' => Key::Down, b'C' => Key::Right, b'D' => Key::Left,
            b'H' => Key::Home, b'F' => Key::End,
            b'~' => match &self.sequence[2..self.length as usize - 1] {
                b"1" | b"7" => Key::Home, b"2" => Key::Insert, b"3" => Key::Delete,
                b"4" | b"8" => Key::End, b"5" => Key::PageUp, b"6" => Key::PageDown,
                _ => Key::UnknownSequence,
            },
            _ => Key::UnknownSequence,
        };
        self.length = 0;
        Some(key)
    }
    /// Small blocking byte-line editor: CR/LF, backspace and delete. No echo.
    /// CRLF counts as one terminator across successive calls. `Full` leaves the
    /// remainder unread; the caller may continue with another buffer.

#[doc = "PT: Edita uma linha sem eco em buffer do chamador e informa Enter, EOF ou capacidade atingida.\n\nEN: Edit a line without echo in caller storage and report Enter, EOF or full capacity."]
pub fn read_line(&mut self, buffer: &mut [u8]) -> Result<LineRead> {
        self.active()?;
        let mut n = 0;
        while n < buffer.len() {
            let b = match self.read_byte() {
                Ok(b) => b,
                Err(Error::UnexpectedEof) => return Ok(LineRead { length: n, end: LineEnd::Eof }),
                Err(e) => return Err(e),
            };
            if self.skip_lf { self.skip_lf = false; if b == 10 { continue; } }
            match b {
                13 | 10 => { self.skip_lf = b == 13; return Ok(LineRead { length: n, end: LineEnd::Enter }); }
                8 | 127 => n = n.saturating_sub(1),
                _ => { buffer[n] = b; n += 1; }
            }
        }
        Ok(LineRead { length: n, end: LineEnd::Full })
    }

#[doc = "PT: Encerra explicitamente e retorna falhas de liberação; prefira isto a depender de drop.\n\nEN: Close explicitly and report cleanup failures; prefer this to relying on drop."]
pub fn close(&mut self) -> Result<()> {
        if !self.closed { self.input.close()?; self.closed = true; }
        Ok(())
    }
}
impl<I: Input> Drop for Keyboard<I> { fn drop(&mut self) { let _ = self.close(); } }
