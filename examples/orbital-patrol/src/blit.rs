//! The sprite benchmark's packed word copies, used for a flat background.
//! Sprites draw before projectiles; transparency for hits uses Frame::pixel.
use crate::game::Point;
use coco_graphics::{Pmode3,sprite::Frame};

unsafe extern "C" {
    fn sprite_cache_1(packet:*const u8);
    fn sprite_cache_2(packet:*const u8);
    fn sprite_cache_3(packet:*const u8);
    fn sprite_words_4(packet:*const u8);
    fn sprite_words_5(packet:*const u8);
    fn sprite_words_8(packet:*const u8);
    fn sprite_words_9(packet:*const u8);
    fn sprite_clear_rect(packet:*const u8);
    fn sprite_clear_rect_stack(packet:*const u8);
}

pub struct Cache {
    tags: [[u8; 4]; 2],
}

impl Cache {
    pub const fn new() -> Self { Self { tags: [[255;4];2] } }

    #[inline(never)]
    pub fn draw(&mut self,memory:&mut[u8],frame:&Frame<'_,Pmode3>,at:Point,slot:usize,tag:u8) {
        let (width,height)=frame.size();
        let rows=(height/2) as u8;
        let stride=(width/4) as u8;
        let phase=(at.x as u8)&3;
        let clipped=at.y.saturating_neg().max(0) as u8;
        if clipped>=rows*2 { return; }
        let bytes=stride+u8::from(phase!=0);
        let top=at.y.max(0) as usize;
        let left=(at.x as usize)/4;
        let visible=usize::from(rows*2-clipped);
        if memory.len()!=6144 || at.x<0 || left+usize::from(bytes)>32 || top+visible>192 {
            return;
        }
        let native=frame.native_bytes().as_ptr() as u16;
        let source=if phase==0 {
            native
        } else {
            // Six disjoint 288-byte slots in $4400..$4abf. The BASIC stack
            // ends at $43ff, and game code starts above $4c00.
            let phase_index=usize::from(phase);
            let cached=0x4400+(slot as u16*3+u16::from(phase-1))*288;
            if self.tags[slot][phase_index]!=tag {
                let [d0,d1]=cached.to_be_bytes();
                let [s0,s1]=native.to_be_bytes();
                let packet=[d0,d1,s0,s1,stride,rows];
                // Checked 16x16 and 32x32 borrowed frames use at most 288
                // destination bytes. Native calls finish before the slice ends.
                unsafe {
                    match phase {
                        1=>sprite_cache_1(packet.as_ptr()),
                        2=>sprite_cache_2(packet.as_ptr()),
                        _=>sprite_cache_3(packet.as_ptr()),
                    }
                }
                self.tags[slot][phase_index]=tag;
            }
            cached
        };
        let mut destination=(memory.as_mut_ptr() as u16)+(top as u16)*32+left as u16;
        let mut source=source+u16::from(clipped/2)*u16::from(bytes);
        if clipped&1!=0 {
            // The topmost visible row is the second scanline of a pair.
            unsafe { core::ptr::copy_nonoverlapping(source as *const u8,destination as *mut u8,usize::from(bytes)); }
            destination+=32;
            source+=u16::from(bytes);
        }
        let remaining=(visible/2) as u8;
        if remaining==0 { return; }
        let [d0,d1]=destination.to_be_bytes();
        let [s0,s1]=source.to_be_bytes();
        let packet=[d0,d1,s0,s1,remaining];
        // Each specialized kernel writes width bytes twice per source row
        // into the checked rectangle on the hidden page.
        unsafe {
            match bytes {
                4=>sprite_words_4(packet.as_ptr()),
                5=>sprite_words_5(packet.as_ptr()),
                8=>sprite_words_8(packet.as_ptr()),
                _=>sprite_words_9(packet.as_ptr()),
            }
        }
    }
}

#[inline(never)]
pub fn clear(memory:&mut[u8],left:u8,right:u8,top:u8,bottom:u8) {
    if left>=right || top>=bottom { return; }
    let address=(memory.as_mut_ptr() as u16)+u16::from(top)*32+u16::from(left);
    let [hi,lo]=address.to_be_bytes();
    let width=right-left;
    let packet=[hi,lo,width,bottom-top,0];
    // Bounds are clipped to the hidden page by the renderer. Stack-fill is
    // faster only for the wide strips; S remains the real machine stack.
    unsafe {
        if width>8 { sprite_clear_rect_stack(packet.as_ptr()); }
        else { sprite_clear_rect(packet.as_ptr()); }
    }
}
