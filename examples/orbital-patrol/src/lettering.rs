//! Packed PMODE 3 lettering with one blank pixel between glyph ink bounds.
use coco_graphics::font::Font;

#[cfg(all(target_arch = "mc6809", not(feature = "sg24")))]
pub const TITLE_FONT: [u8; (b'T' - b' ' + 1) as usize * 8] = {
    let mut rows = [0; (b'T' - b' ' + 1) as usize * 8];
    let mut i = 0;
    while i < rows.len() {
        rows[i] = coco_graphics::font::FONT_4X8[i];
        i += 1;
    }
    rows
};

const fn masks() -> [u16; 32] {
    let mut table = [0; 32];
    let mut bits = 0;
    while bits < 32 {
        let mut x = 0;
        while x < 5 {
            if bits & (16 >> x) != 0 { table[bits] |= 3 << (8 - 2*x); }
            x += 1;
        }
        bits += 1;
    }
    table
}

const MASKS: [u16; 32] = masks();

fn bounds(rows: &[u8]) -> (u8, u8) {
    let ink = rows.iter().fold(0, |merged, row| merged | row);
    if ink == 0 { return (0, 0); }
    let left = ink.leading_zeros() as u8;
    (left, 8 - left - ink.trailing_zeros() as u8)
}

#[inline(never)]
pub fn label(memory: &mut [u8], font: &Font<'_>, string: &[u8], x: Option<u8>, y: u8, ink: u8, zoom: u8) {
    let mut x = u16::from(x.unwrap_or_else(|| {
        let width = string.iter().fold(0u16, |sum, &letter| {
            let width = font.glyph_rows(letter).map_or(0, |rows| bounds(rows).1);
            sum + u16::from(if width == 0 { 4 } else { width * zoom + 1 })
        }).saturating_sub(1);
        (128u16.saturating_sub(width) / 2) as u8
    }));
    for &letter in string {
        let Some(rows) = font.glyph_rows(letter) else { continue; };
        let (left, width) = bounds(rows);
        if width == 0 { x += 4; continue; }
        if x + u16::from(width * zoom) > 128 { break; }
        let base = usize::from(y) * 32;
        if zoom == 1 {
            let phase = (x & 3) as u8;
            let mut offset = base + usize::from(x / 4);
            let fill = u16::from(ink) * 0x5555;
            for &row in rows {
                let bits = usize::from((row << left) >> 3);
                let word = (MASKS[bits] << (6 - phase * 2)) & fill;
                memory[offset] |= (word >> 8) as u8;
                if word as u8 != 0 { memory[offset+1] |= word as u8; }
                offset += 32;
            }
        } else {
            let mut offset = base;
            for &row in rows {
                let mut bits = row << left;
                for col in 0..u16::from(width) {
                    if bits & 128 != 0 {
                        for dx in [0, 1] {
                            let px = x + 2 * col + dx;
                            let at = offset + usize::from(px / 4);
                            let color = ink << (6 - 2 * (px & 3));
                            memory[at] |= color;
                            memory[at+32] |= color;
                        }
                    }
                    bits <<= 1;
                }
                offset += 64;
            }
        }
        x += u16::from(width * zoom + 1);
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn visible_glyph_bounds_are_separated_by_one_pixel_at_both_scales() {
        for zoom in [1, 2] {
            let font = Font::new(&[0b0110_0000, 0b1100_0000], b'A', 4, 1).unwrap();
            let mut page = [0; 6144];
            label(&mut page, &font, b"AB", Some(5), 0, 1, zoom);
            for x in 0..22usize {
                let pixel = page[x/4] >> (6 - 2 * (x & 3)) & 3;
                assert_eq!(pixel != 0, (5..5+2*zoom as usize).contains(&x)
                    || (6+2*zoom as usize..6+4*zoom as usize).contains(&x));
            }
        }
    }
}

#[cfg(target_arch = "mc6809")]
mod standard {
    use super::MASKS;
    use coco_graphics::font::FONT_5X7;

    unsafe extern "C" { fn orbital_glyph(packet:*const u8); }

    const CHARS: &[u8] = b"0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz .-+/_->";
    const COUNT: usize = CHARS.len();

    #[derive(Clone, Copy)]
    struct Glyph { width: u8, masks: [u8;14] }

    const fn table() -> ([Glyph;COUNT],[u8;128]) {
        let mut glyphs=[Glyph { width:0, masks:[0;14] };COUNT];
        let mut lookup=[0;128];
        let mut i=0;
        while i<COUNT {
            let ch=CHARS[i];
            lookup[ch as usize]=i as u8;
            let offset=(ch-32) as usize*7;
            let mut row=0;
            let mut ink=0u8;
            while row<7 { ink|=FONT_5X7[offset+row]; row+=1; }
            if ink!=0 {
                let left=ink.leading_zeros() as u8;
                glyphs[i].width=8-left-ink.trailing_zeros() as u8;
                row=0;
                while row<7 {
                    let bits=((FONT_5X7[offset+row]<<left)>>3) as usize;
                    let word=MASKS[bits]<<6;
                    glyphs[i].masks[row*2]=(word>>8) as u8;
                    glyphs[i].masks[row*2+1]=word as u8;
                    row+=1;
                }
            }
            i+=1;
        }
        (glyphs,lookup)
    }
    static TABLE: ([Glyph;COUNT],[u8;128]) = table();

    fn glyph(letter:u8)->&'static Glyph {
        &TABLE.0[usize::from(TABLE.1[usize::from(letter&127)])]
    }

    #[inline(never)]
    pub fn paint(memory:&mut[u8],text:&[u8],x:Option<u8>,y:u8,ink:u8) {
        let mut x=u16::from(x.unwrap_or_else(|| {
            let width=text.iter().map(|&letter| {
                let width=glyph(letter).width;
                u16::from(if width==0 {4}else{width+1})
            }).sum::<u16>().saturating_sub(1);
            (128u16.saturating_sub(width)/2) as u8
        }));
        let base=memory.as_mut_ptr() as u16+u16::from(y)*32;
        for &letter in text {
            let glyph=glyph(letter);
            if glyph.width==0 { x+=4; continue; }
            let end=x+u16::from(glyph.width);
            if end>128 { break; }
            let [d0,d1]=(base+x/4).to_be_bytes();
            let [s0,s1]=(glyph.masks.as_ptr() as u16).to_be_bytes();
            let packet=[d0,d1,s0,s1,ink*0x55,(x&3) as u8];
            // All callers draw into the pre-cleared seven-row region. The
            // native routine skips a zero mask rather than touching a neighbour.
            unsafe { orbital_glyph(packet.as_ptr()); }
            x=end+1;
        }
    }
}

#[cfg(target_arch = "mc6809")]
pub use standard::paint;

/// SG24 uses the compact 3×5 font and shared-color pixel pairs.
#[cfg(all(target_arch = "mc6809", feature = "sg24"))]
pub fn sg_paint(memory:&mut[u8],text:&[u8],x:Option<u8>,y:u8,ink:u8,height:u8) {
    use coco_graphics::font::FONT_3X5_UPPER;
    fn glyph(value:u8) -> &'static [u8] {
        const PLUS: [u8; 5] = [0, 0x40, 0xe0, 0x40, 0];
        const UNDERSCORE: [u8; 5] = [0, 0, 0, 0, 0xe0];
        if value == b'+' { return &PLUS; }
        if value == b'_' { return &UNDERSCORE; }
        let first=usize::from(value.to_ascii_uppercase().clamp(32,95)-32)*5;
        &FONT_3X5_UPPER[first..first+5]
    }
    let width=text.iter().map(|&value| {
        let width=bounds(glyph(value)).1;
        if width==0 {4} else {width+1}
    }).sum::<u8>().saturating_sub(1);
    let mut cursor=x.unwrap_or_else(||64u8.saturating_sub(width)/2);
    let attr=0x80|(ink<<4);
    for &value in text {
        let rows=glyph(value);
        let (shift,width)=bounds(rows);
        if width==0 { cursor+=4; continue; }
        if cursor+width>64 { break; }
        let odd=cursor&1!=0;
        let start=usize::from(y)*32+usize::from(cursor/2);
        for (row,&raw) in rows.iter().enumerate() {
            let bits=(raw<<shift)>>5;
            let a=if bits&4!=0 {10}else{0};
            let b=if bits&2!=0 {10}else{0};
            let c=if bits&1!=0 {10}else{0};
            let (first,second)=if odd {(a>>1,b|(c>>1))}else{(a|(b>>1),c)};
            for dy in 0..height {
                let col=start+(row*usize::from(height)+usize::from(dy))*32;
                if first!=0 { memory[col]=attr|(memory[col]&15)|first; }
                if second!=0 { memory[col+1]=attr|(memory[col+1]&15)|second; }
            }
        }
        cursor+=width+1;
    }
}
