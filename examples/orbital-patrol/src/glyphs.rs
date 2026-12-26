//! Packed records shared by the game and the build-time font resource.
use coco_graphics::font::FONT_5X7;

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

pub const MASKS: [u16; 32] = masks();

const CHARS: &[u8] = b"0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz .+/_->!:,";
pub const COUNT: usize = CHARS.len();

#[derive(Clone, Copy)]
#[repr(C)]
pub struct Glyph { pub masks: [u8;14] }

pub const fn table() -> ([Glyph;COUNT],[u8;128]) {
    let mut glyphs=[Glyph { masks:[0;14] };COUNT];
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
            let width=8-left-ink.trailing_zeros() as u8;
            row=0;
            while row<7 {
                let bits=((FONT_5X7[offset+row]<<left)>>3) as usize;
                let word=MASKS[bits]<<6;
                glyphs[i].masks[row*2]=(word>>8) as u8;
                glyphs[i].masks[row*2+1]=word as u8;
                row+=1;
            }
            // Packed rows use only the upper ten bits. Store width in
            // three unused low bits of the first row; the kernel masks
            // these bits before applying glyph alignment.
            glyphs[i].masks[1] |= width;
        }
        i+=1;
    }
    (glyphs,lookup)
}
