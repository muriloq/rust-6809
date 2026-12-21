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
