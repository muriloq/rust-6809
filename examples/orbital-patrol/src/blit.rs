//! The sprite benchmark's packed word copies, used for a flat background.
//! Sprites draw before projectiles; transparency for hits uses Frame::pixel.
use crate::game::Point;
use crate::screen;

unsafe extern "C" {
    fn sprite_cache_1(packet:*const u8);
    fn sprite_cache_2(packet:*const u8);
    fn sprite_cache_3(packet:*const u8);
    fn sprite_words_2(packet:*const u8);
    fn sprite_words_4(packet:*const u8);
    fn sprite_words_5(packet:*const u8);
    fn sprite_clear_rect(packet:*const u8);
    fn sprite_clear_rect_stack(packet:*const u8);
    fn orbital_copy_rows(packet:*const u8);
}

pub fn copy_rows(front:&[u8],back:&mut[u8],top:u8,rows:u8) {
    let offset=32*usize::from(top);
    let count=32*usize::from(rows);
    let visible=&front[offset..offset+count];
    let hidden=&mut back[offset..offset+count];
    let [s0,s1]=(visible.as_ptr() as u16).to_be_bytes();
    let [d0,d1]=(hidden.as_mut_ptr() as u16).to_be_bytes();
    // The video owner exclusively lends two different pages and the
    // slices above validate the complete span before entering the kernel.
    unsafe { orbital_copy_rows([d0,d1,s0,s1,rows].as_ptr()); }
}

pub struct Cache {
    tags: [u8; 3],
}

impl Cache {
    pub const fn new() -> Self { Self { tags: [255;3] } }

    #[inline(never)]
    pub fn draw_ship(&mut self,memory:&mut[u8],source:&[u8],at:Point,tag:u8) {
        debug_assert_eq!(source.len(),64);
        debug_assert!((0..=112).contains(&at.x) && (0..=160).contains(&at.y));
        let native=source.as_ptr() as u16;
        let phase=if screen::SG { ((at.x as u8)>>1)&1 } else { (at.x as u8)&3 };
        let source=if phase==0 {
            native
        } else {
            // Three 80-byte shift caches at $4400..$44ef. The private
            // game stack is above them at $4500..$4bff.
            let index=usize::from(phase-1);
            let cached=0x4400+u16::from(phase-1)*80;
            if self.tags[index]!=tag {
                let [d0,d1]=cached.to_be_bytes();
                let [s0,s1]=native.to_be_bytes();
                let packet=[d0,d1,s0,s1,4,16];
                unsafe {
                    if screen::SG { sprite_cache_1(packet.as_ptr()); }
                    else {
                        match phase {
                            1=>sprite_cache_1(packet.as_ptr()),
                            2=>sprite_cache_2(packet.as_ptr()),
                            _=>sprite_cache_3(packet.as_ptr()),
                        }
                    }
                }
                self.tags[index]=tag;
            }
            cached
        };
        let destination=(memory.as_mut_ptr() as u16)+(at.y as u16)*32+(at.x as u16)/4;
        let [d0,d1]=destination.to_be_bytes();
        let [s0,s1]=source.to_be_bytes();
        let packet=[d0,d1,s0,s1,16];
        unsafe {
            if phase==0 { sprite_words_4(packet.as_ptr()); }
            else { sprite_words_5(packet.as_ptr()); }
        }
    }
}

#[inline(never)]
pub fn aligned(memory:&mut[u8],data:&[u8],at:Point,width:u8) {
    // Formation and effect positions are four-pixel aligned, fully inside
    // the playfield. These assets have 8 or 16 packed source rows.
    let offset=at.y as usize*32+at.x as usize/4;
    let [d0,d1]=((memory.as_mut_ptr() as u16)+offset as u16).to_be_bytes();
    let [s0,s1]=(data.as_ptr() as u16).to_be_bytes();
    let packet=[d0,d1,s0,s1,width];
    unsafe {
        if width==8 { sprite_words_2(packet.as_ptr()); } else { sprite_words_4(packet.as_ptr()); }
    }
}

#[inline(never)]
pub fn clear(memory:&mut[u8],left:u8,right:u8,top:u8,bottom:u8) {
    if left>=right || top>=bottom { return; }
    let address=(memory.as_mut_ptr() as u16)+u16::from(top)*32+u16::from(left);
    let [hi,lo]=address.to_be_bytes();
    let width=right-left;
    let packet=[hi,lo,width,bottom-top,screen::BACKGROUND];
    // Bounds are clipped to the hidden page by the renderer. Stack-fill is
    // faster only for the wide strips; S remains the real machine stack.
    unsafe {
        if width>8 { sprite_clear_rect_stack(packet.as_ptr()); }
        else { sprite_clear_rect(packet.as_ptr()); }
    }
}
