//! The game uses 128 logical columns and 192 rows in each video mode.
use coco_graphics::Mode;
use coco_video::{ColorSet, DisplayConfig};

#[cfg(feature = "sg24")]
pub const MODE: Mode = Mode::Sg24;
#[cfg(all(not(feature = "sg24"), feature = "pmode4"))]
pub const MODE: Mode = Mode::Pmode4;
#[cfg(not(any(feature = "sg24", feature = "pmode4")))]
pub const MODE: Mode = Mode::Pmode3;

pub const SG: bool = cfg!(feature = "sg24");
pub const ARTIFACT: bool = cfg!(feature = "pmode4");
pub const PMODE3: bool = !SG && !ARTIFACT;
const ALTERNATE_PMODE3: bool = PMODE3 && cfg!(feature = "pmode3-alternate-palette");
pub const PRIMARY_PMODE3: bool = PMODE3 && !ALTERNATE_PMODE3;
const PMODE3_INK: [u8; 4] = if ALTERNATE_PMODE3 { [0, 2, 1, 3] } else { [2, 1, 0, 3] };
pub const CONFIG: DisplayConfig = DisplayConfig {
    color_set: if ARTIFACT || ALTERNATE_PMODE3 { ColorSet::Alternate } else { ColorSet::Primary },
};
pub const BACKGROUND: u8 = if SG { 0x80 } else if PMODE3 { PMODE3_INK[0] * 0x55 } else { 0 };

pub fn bitmap_ink(index: u8) -> u8 {
    // Use white for yellow and orange for red on the composite palette.
    if PMODE3 { return PMODE3_INK[index as usize]; }
    if !ARTIFACT { return index; }
    let ink = [0, 3, 2, 1][index as usize];
    if unsafe { core::ptr::read_volatile(0x4c7f as *const u8) } & 1 != 0 {
        ((ink & 1) << 1) | (ink >> 1)
    } else {
        ink
    }
}

/// Native ink for the effect and projectile palettes.
pub const fn sprite_ink(index: u8) -> u8 {
    if PMODE3 { PMODE3_INK[index as usize] }
    else if index == 0 { 0 }
    else { 3 }
}
pub const fn sprite_sg_ink(index:u8)->u8 {if index==0{0}else{4}}

pub fn occupied(byte: u8, x: u8) -> bool {
    if SG { byte & (if x & 2 == 0 { 10 } else { 5 }) != 0 }
    else { (byte ^ BACKGROUND) & (0xc0 >> (2*(x&3))) != 0 }
}

pub fn sg_span(memory: &mut [u8], row: u8, first: u8, last: u8, index: u8) {
    let attr=0x80 | (index<<4);
    let filled=if index==0 { BACKGROUND } else { attr|15 };
    let mut dst=usize::from(row)*32+usize::from(first/2);
    let mut x=first;
    if x&1!=0 {
        sg_half(&mut memory[dst],5,attr,index);
        dst+=1;
        x+=1;
    }
    let pairs=usize::from((last-x)/2);
    memory[dst..dst+pairs].fill(filled);
    if last&1!=0 {
        sg_half(&mut memory[dst+pairs],10,attr,index);
    }
}

fn sg_half(byte:&mut u8,mask:u8,attribute:u8,index:u8) {
    if index==0 {
        let remaining=*byte&!mask;
        *byte=if remaining&15==0 { BACKGROUND } else { remaining };
    } else {
        *byte=attribute|(*byte&15)|mask;
    }
}
