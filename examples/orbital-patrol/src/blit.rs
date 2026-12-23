//! The sprite benchmark's packed word copies, used for a flat background.
//! Sprites draw before projectiles; transparency for hits uses Frame::pixel.
use crate::game::{SG, Point, SHIP_HEIGHT, SHIP_WIDTH};
use crate::screen;

unsafe extern "C" {
    fn sprite_cache_1(packet:*const u8);
    fn sprite_cache_2(packet:*const u8);
    fn sprite_cache_3(packet:*const u8);
    fn sprite_words_2(packet:*const u8);
    fn sprite_words_4(packet:*const u8);
    fn sprite_words_5(packet:*const u8);
    fn sprite_words_8(packet:*const u8);
    fn sprite_words_9(packet:*const u8);
    fn sprite_words_16(packet:*const u8);
    fn sprite_clear_rect(packet:*const u8);
    fn sprite_clear_rect_stack(packet:*const u8);
    fn orbital_sprite_overlay(packet:*const u8);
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
        debug_assert_eq!(source.len(),usize::from(SHIP_WIDTH/4)*16);
        debug_assert!((0..=128-i16::from(SHIP_WIDTH)).contains(&at.x) &&
            (0..=192-i16::from(SHIP_HEIGHT)).contains(&at.y));
        let native=source.as_ptr() as u16;
        let phase=if screen::SG { ((at.x as u8)>>1)&1 } else { (at.x as u8)&3 };
        let source=if phase==0 {
            native
        } else {
            // The $4400 cache fits three bitmap phases or one native SG24
            // phase (144 bytes). The private stack starts at $4500.
            let index=usize::from(phase-1);
            let cached=0x4400+u16::from(phase-1)*80;
            if self.tags[index]!=tag {
                let [d0,d1]=cached.to_be_bytes();
                let [s0,s1]=native.to_be_bytes();
                let packet=[d0,d1,s0,s1,SHIP_WIDTH/4,16];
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
        #[cfg(feature="generic-blitter")]
        {
            let stride=usize::from(SHIP_WIDTH/4)+usize::from(phase!=0);
            // Source is either the validated immutable frame or one of the
            // three 80-byte shift caches; neither aliases the video page.
            let pixels=unsafe{core::slice::from_raw_parts(source as *const u8,stride*16)};
            generic(memory,pixels,at,stride,16,None);
        }
        #[cfg(not(feature="generic-blitter"))]
        {        let destination=(memory.as_mut_ptr() as u16)+(at.y as u16)*32+(at.x as u16)/4;
        let [d0,d1]=destination.to_be_bytes();
        let [s0,s1]=source.to_be_bytes();
        let packet=[d0,d1,s0,s1,16];
        unsafe {
            if SG {
                if phase==0 { sprite_words_8(packet.as_ptr()); }
                else { sprite_words_9(packet.as_ptr()); }
            } else if phase==0 { sprite_words_4(packet.as_ptr()); }
            else { sprite_words_5(packet.as_ptr()); }
        }
        }

    }
}

#[inline(never)]
pub fn aligned(memory:&mut[u8], data:&[u8], at:Point, width:u8, overlap:bool) {
    // The game supplies fully visible, four-logical-pixel-aligned rectangles.
    #[cfg(feature="generic-blitter")]
    {
        let stride=usize::from(width/4);let rows=data.len()/stride;
        if overlap {
            let mut preserve=[0u8;256];if data.len()>preserve.len(){panic!("bitmap");}
            for(mask,&pixel)in preserve.iter_mut().zip(data){let used=(pixel|(pixel>>1))&0x55;*mask=!(used|(used<<1));}
            generic(memory,data,at,stride,rows,Some(&preserve[..data.len()]));
        }else{generic(memory,data,at,stride,rows,None);}
    }
    #[cfg(not(feature="generic-blitter"))]
    {    let offset = at.y as usize * 32 + at.x as usize / 4;
    let stride = usize::from(width / 4);
    let rows = data.len() / stride;
    let [d0,d1]=((memory.as_mut_ptr() as u16)+offset as u16).to_be_bytes();
    let [s0,s1]=(data.as_ptr() as u16).to_be_bytes();
    if overlap {
        let packet = [d0,d1,s0,s1,stride as u8,rows as u8];
        // Each packed source row and its repeated destinations fit the
        // aligned rectangle calculated by the game.
        unsafe { orbital_sprite_overlay(packet.as_ptr()); }
        return;
    }
    let packet=[d0,d1,s0,s1,rows as u8];
    unsafe {
        if width == 8 { sprite_words_2(packet.as_ptr()); }
        else if width == 32 { sprite_words_8(packet.as_ptr()); }
        else if SG { sprite_words_16(packet.as_ptr()); }
        else { sprite_words_4(packet.as_ptr()); }
    }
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

/// Preserve the game's two-scanline expansion using two interleaved views.
/// Mask generation (when needed) stays inside the timed game frame.
#[cfg(feature="generic-blitter")]
fn generic(memory:&mut[u8],pixels:&[u8],at:Point,stride:usize,rows:usize,preserve:Option<&[u8]>){
    use crate::generic_bitmap::{Bitmap,Surface};
    let mut bitmap=Bitmap::new(pixels,stride as u16,rows as u16,stride as u16).unwrap_or_else(|_|panic!("bitmap"));
    if let Some(mask)=preserve{bitmap=bitmap.with_mask(mask).unwrap_or_else(|_|panic!("bitmap"));}
    let origin=at.y as usize*32+at.x as usize/4;
    for repeat in 0..2{
        let target=&mut memory[origin+repeat*32..];
        let mut surface=Surface::new(target,stride as u16,rows as u16,64).unwrap_or_else(|_|panic!("bitmap"));
        bitmap.draw(&mut surface,0,0);
    }
}
