//! Seven-scanline, 40-column PMODE4 text rows for a pre-rendered viewport.
//! Assemble `asm/pmode4_40.inc` with the display driver to link this renderer.

pub const COLUMNS: usize = 40;
pub const ROW_BYTES: usize = 7 * 32;

unsafe extern "C" {
    fn tiny_footer_glyph(packet: *const u16);
}

const fn placements() -> [[u16; 32]; 4] {
    let mut table = [[0; 32]; 4];
    let shifts = [0, 6, 4, 2];
    let mut phase = 0;
    while phase < shifts.len() {
        let mut bits = 0;
        while bits < 32 {
            table[phase][bits] = ((bits as u16) << 11) >> shifts[phase];
            bits += 1;
        }
        phase += 1;
    }
    table
}

static PLACEMENTS: [[u16; 32]; 4] = placements();

/// Draw a Latin-1 row using a packed 5×7 font starting at code point 32.
/// The caller clears the destination beforehand. The first and last eight
/// pixels are margins, and each character occupies six pixels.
pub fn draw_row(
    dest: &mut [u8; ROW_BYTES],
    cells: &[u8; COLUMNS],
    font: &[u8; 224 * 7],
) {
    for (column, &glyph) in cells.iter().enumerate() {
        if glyph <= b' ' { continue; }
        let column_byte = (8 + column * 6) / 8;
        let glyph_byte = (usize::from(glyph) - 32) * 7;
        let dest = dest.as_mut_ptr().wrapping_add(column_byte);
        let glyph = font.as_ptr().wrapping_add(glyph_byte);
        let placements = PLACEMENTS[column & 3].as_ptr();
        let packet = [dest as u16, glyph as u16, placements as u16];
        // Each glyph writes at most two bytes in each of seven scanlines.
        // The packet, font and lookup table outlive this synchronous call.
        unsafe { tiny_footer_glyph(packet.as_ptr()); }
    }
}

/// Compile the 5x7 font's scanlines into byte offsets in the placement table.
/// The source font uses its upper five bits; its low three bits are unused.
pub struct IndexedFont([u8; 224 * 7]);
impl IndexedFont {
    pub const fn new(font: &[u8; 224 * 7]) -> Self {
        let mut out = [0; 224 * 7];
        let mut i = 0;
        while i < out.len() { out[i] = (font[i] >> 2) & 62; i += 1; }
        Self(out)
    }
}

unsafe extern "C" { fn tiny_footer_row(packet: *const u16); }

/// Render all forty cells with one native call. The destination must be clear.
/// The native routine preserves D/X/Y/U and writes only this 224-byte row.
pub fn draw_row_indexed(dest: &mut [u8; ROW_BYTES], cells: &[u8; COLUMNS], font: &IndexedFont) {
    let packet = [unsafe { dest.as_mut_ptr().add(1) } as u16, cells.as_ptr() as u16,
                  font.0.as_ptr() as u16, PLACEMENTS.as_ptr() as u16];
    unsafe { tiny_footer_row(packet.as_ptr()); }
}
