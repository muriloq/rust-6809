//! Only interactive CoCo terminals use CR as the Rust text newline. A file or
//! pipe is a byte stream: Read/BufRead must preserve CR, LF, NUL and high bytes.
pub(super) fn input_byte(byte: u8, terminal: bool) -> u8 {
    if terminal && byte == b'\r' { b'\n' } else { byte }
}
