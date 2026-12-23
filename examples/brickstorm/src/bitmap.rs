//! Borrowed byte-packed bitmaps with optional AND masks, clipping and strides.
//! The safe interface is format-independent. Sub-byte alignment belongs to the
//! asset (SG24 callers supply pre-shifted poses). No allocation is performed.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Error { Dimensions, BufferTooSmall }
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Backend {
    /// Portable slice/iterator implementation and reference path.
    Rust,
    /// Straight-line const-generic copies for rows of 1..=12 bytes.
    /// Larger widths use the portable implementation.
    CompiledRust,
    /// MC6809 word/burst copy with byte tails and masked-byte bursts.
    /// The host uses the portable implementation.
    InlineAsm,
}
#[derive(Clone, Copy)]
pub struct Bitmap<'a> {
    pixels: &'a [u8],
    preserve: Option<&'a [u8]>,
    width: u16,
    height: u16,
    stride: u16,
}
pub struct Surface<'a> {
    bytes: &'a mut [u8],
    width: u16,
    height: u16,
    stride: u16,
}
fn required(width:u16,height:u16,stride:u16)->Result<usize,Error>{
    if stride<width{return Err(Error::Dimensions)}
    if width==0||height==0{return Ok(0)}
    (height as usize-1).checked_mul(stride as usize).and_then(|n|n.checked_add(width as usize)).ok_or(Error::Dimensions)
}
impl<'a> Bitmap<'a> {
    /// Borrow a packed image. Width and stride are byte counts; height is rows.
    ///
    /// ```
    /// use brickstorm::bitmap::{Bitmap, Error, Surface};
    /// let pixels = [0xff; 16];
    /// let image = Bitmap::new(&pixels, 4, 4, 4)?;
    /// let mut memory = [0; 48];
    /// let mut surface = Surface::new(&mut memory, 8, 6, 8)?;
    /// image.draw(&mut surface, 2, 1);
    /// # Ok::<(), Error>(())
    /// ```
    pub fn new(pixels:&'a [u8],width:u16,height:u16,stride:u16)->Result<Self,Error>{
        if pixels.len()<required(width,height,stride)?{return Err(Error::BufferTooSmall)}
        Ok(Self{pixels,preserve:None,width,height,stride})
    }
    /// Each output byte is `(old & preserve) | pixels`.
    pub fn with_mask(mut self,preserve:&'a [u8])->Result<Self,Error>{
        if preserve.len()<required(self.width,self.height,self.stride)?{return Err(Error::BufferTooSmall)}
        self.preserve=Some(preserve);Ok(self)
    }
    /// Use the native inline-assembly blitter on MC6809 and the portable
    /// implementation on the host. Coordinates are byte columns/scanlines.
    pub fn draw(self,surface:&mut Surface<'_>,x:i16,y:i16){self.blit(surface,x,y,Backend::InlineAsm);}
    /// Clip once, then blit complete bytes. Source and destination can have
    /// independent padded strides. Origins are in bytes and scanlines.
    pub fn blit(self,surface:&mut Surface<'_>,x:i16,y:i16,backend:Backend){
        let sx=if x<0{x.unsigned_abs()as usize}else{0};let sy=if y<0{y.unsigned_abs()as usize}else{0};
        let dx=x.max(0)as usize;let dy=y.max(0)as usize;
        let width=(self.width as usize).saturating_sub(sx).min((surface.width as usize).saturating_sub(dx));
        let rows=(self.height as usize).saturating_sub(sy).min((surface.height as usize).saturating_sub(dy));
        if width==0||rows==0{return}
        let source=sy*self.stride as usize+sx;let dest=dy*surface.stride as usize+dx;
        #[cfg(target_os="decb")]
        if backend==Backend::InlineAsm {
            // SAFETY: validated dimensions and clipping prove every accessed
            // source/mask/destination row. All lengths fit target address space.
            unsafe{native(surface.bytes.as_mut_ptr().add(dest),self.pixels.as_ptr().add(source),self.preserve.map_or(core::ptr::null(),|m|m.as_ptr().add(source)),width as u16,rows as u16,surface.stride-width as u16,self.stride-width as u16)};
            return
        }
        for row in 0..rows {
            let s=source+row*self.stride as usize;let d=dest+row*surface.stride as usize;
            let target=&mut surface.bytes[d..d+width];let pixels=&self.pixels[s..s+width];
            let mask=self.preserve.map(|m|&m[s..s+width]);
            if backend==Backend::CompiledRust {compiled(target,pixels,mask);continue}
            rust_row(target,pixels,mask);
        }
    }
}
impl<'a> Surface<'a>{
    pub(crate) fn bytes_mut(&mut self)->&mut[u8]{self.bytes}
    pub fn new(bytes:&'a mut[u8],width:u16,height:u16,stride:u16)->Result<Self,Error>{
        if bytes.len()<required(width,height,stride)?{return Err(Error::BufferTooSmall)}
        Ok(Self{bytes,width,height,stride})
    }
    /// Fixed-height masked column for tiny sprites; straight-line safe Rust.
    pub(crate) fn column4(&mut self,x:i16,y:i16,pixel:u8,preserve:u8){
        if x<0||y<0||x as u16>=self.width||y as u32+4>self.height as u32{
            Bitmap::new(&[pixel;4],1,4,1).unwrap().with_mask(&[preserve;4]).unwrap().blit(self,x,y,Backend::Rust);return
        }
        let pitch=self.stride as usize;let start=y as usize*pitch+x as usize;
        let row=&mut self.bytes[start..start+3*pitch+1];
        row[0]=(row[0]&preserve)|pixel;row[pitch]=(row[pitch]&preserve)|pixel;
        row[2*pitch]=(row[2*pitch]&preserve)|pixel;row[3*pitch]=(row[3*pitch]&preserve)|pixel;
    }

}
fn rust_row(dst:&mut[u8],src:&[u8],mask:Option<&[u8]>){
    if let Some(mask)=mask{for((d,s),m)in dst.iter_mut().zip(src).zip(mask){*d=(*d&*m)|*s;}}else{dst.copy_from_slice(src)}
}
#[inline(always)]
fn fixed<const N:usize>(dst:&mut[u8],src:&[u8],mask:Option<&[u8]>){
    let dst:&mut[u8;N]=dst.try_into().unwrap();let src:&[u8;N]=src.try_into().unwrap();let mask=mask.map(|m|<&[u8;N]>::try_from(m).unwrap());
    // Fixed indices intentionally expose straight-line stores to LLVM.
    macro_rules! pixel{($i:expr)=>{if N>$i{dst[$i]=if let Some(m)=mask{(dst[$i]&m[$i])|src[$i]}else{src[$i]};}}}
    pixel!(0);pixel!(1);pixel!(2);pixel!(3);pixel!(4);pixel!(5);
    pixel!(6);pixel!(7);pixel!(8);pixel!(9);pixel!(10);pixel!(11);
}
fn compiled(dst:&mut[u8],src:&[u8],mask:Option<&[u8]>){
    match dst.len(){1=>fixed::<1>(dst,src,mask),2=>fixed::<2>(dst,src,mask),3=>fixed::<3>(dst,src,mask),4=>fixed::<4>(dst,src,mask),5=>fixed::<5>(dst,src,mask),6=>fixed::<6>(dst,src,mask),7=>fixed::<7>(dst,src,mask),8=>fixed::<8>(dst,src,mask),9=>fixed::<9>(dst,src,mask),10=>fixed::<10>(dst,src,mask),11=>fixed::<11>(dst,src,mask),12=>fixed::<12>(dst,src,mask),_=>rust_row(dst,src,mask)}
}
#[cfg(target_os="decb")]
unsafe fn native(dst:*mut u8,src:*const u8,mask:*const u8,width:u16,rows:u16,dst_gap:u16,src_gap:u16){
    let packet=[(dst as u16).to_be(),(src as u16).to_be(),(mask as u16).to_be(),width.to_be(),rows.to_be(),dst_gap.to_be(),src_gap.to_be()];
    // Generic register input is supported by this MC6809 Rust toolchain.
    // Save all hardware registers used because explicit-register clobbers are
    // unavailable. The stack is balanced; IRQ remains enabled throughout.
    unsafe{core::arch::asm!(
        "pshs d,x,y,u", "tfr {packet},x",
        "ldd 10,x", "pshs d", "ldd 12,x", "pshs d",
        "ldd 8,x", "pshs d", "ldd 6,x", "pshs d",
        "ldy ,x", "ldu 4,x", "ldx 2,x", "cmpu #0", "lbne 30f",
        // Opaque: eight-byte bursts, then a word/byte tail.
        "20:", "ldu ,s", "21:", "cmpu #8", "blo 22f",
        "ldd ,x++", "std ,y++", "ldd ,x++", "std ,y++",
        "ldd ,x++", "std ,y++", "ldd ,x++", "std ,y++",
        "leau -8,u", "bra 21b",
        "22:", "cmpu #2", "blo 23f", "ldd ,x++", "std ,y++", "leau -2,u", "bra 22b",
        "23:", "cmpu #0", "beq 24f", "lda ,x+", "sta ,y+",
        "24:", "ldd 4,s", "leax d,x", "ldd 6,s", "leay d,y",
        "ldd 2,s", "subd #1", "std 2,s", "lbne 20b", "lbra 40f",
        // Masked: four bytes per burst, then a byte tail. U is the mask.
        "30:", "ldd ,s", "pshs d", "31:", "ldd ,s", "cmpd #4", "blo 32f",
        "lda ,y", "anda ,u+", "ora ,x+", "sta ,y+",
        "lda ,y", "anda ,u+", "ora ,x+", "sta ,y+",
        "lda ,y", "anda ,u+", "ora ,x+", "sta ,y+",
        "lda ,y", "anda ,u+", "ora ,x+", "sta ,y+",
        "ldd ,s", "subd #4", "std ,s", "bra 31b",
        "32:", "ldd ,s", "beq 33f",
        "lda ,y", "anda ,u+", "ora ,x+", "sta ,y+",
        "ldd ,s", "subd #1", "std ,s", "bra 32b",
        "33:", "leas 2,s", "ldd 4,s", "leax d,x", "leau d,u", "ldd 6,s", "leay d,y",
        "ldd 2,s", "subd #1", "std 2,s", "lbne 30b",
        "40:", "leas 8,s", "puls d,x,y,u",
        packet=in(reg)packet.as_ptr()as u16,
    )}
}
#[cfg(test)]mod tests{
use super::*;
#[test]fn all_sizes_strides_masks_and_clipping_match_scalar_oracle(){
 for width in [0,1,2,3,7,8,9,12,17,31,32]{for height in [0,1,4,13,23]{for masked in [false,true]{
 let stride=width+3;let src:Vec<u8>=(0..stride as usize*height as usize).map(|i|(i*37)as u8).collect();let mask:Vec<u8>=(0..src.len()).map(|i|if i&1==0{0xa5}else{0x5a}).collect();
 for(x,y)in [(-40,-30),(-3,-2),(0,0),(1,1),(31,23),(32,24)]{let mut expected=vec![0x69;37*24+2];
 for sy in 0..height as i32{for sx in 0..width as i32{let dx=sx+x as i32;let dy=sy+y as i32;if dx>=0&&dx<32&&dy>=0&&dy<24{let s=sy as usize*stride as usize+sx as usize;let d=1+dy as usize*37+dx as usize;expected[d]=if masked{(expected[d]&mask[s])|src[s]}else{src[s]};}}}
 for backend in [Backend::Rust,Backend::CompiledRust,Backend::InlineAsm]{let mut actual=vec![0x69;37*24+2];let mut surface=Surface::new(&mut actual[1..1+37*24],32,24,37).unwrap_or_else(|_|panic!("bitmap surface dimensions"));let mut image=Bitmap::new(&src,width,height,stride).unwrap_or_else(|_|panic!("bitmap test dimensions"));if masked{image=image.with_mask(&mask).unwrap()}image.blit(&mut surface,x,y,backend);assert_eq!(actual,expected,"{width}x{height}, {x},{y}, {masked}, {backend:?}");}
 }
 }}}
}
#[test]fn invalid_buffers_are_rejected(){assert!(Bitmap::new(&[0;4],3,2,3).is_err());assert!(Bitmap::new(&[0;4],3,1,2).is_err());assert!(Bitmap::new(&[0;4],2,2,2).unwrap().with_mask(&[0;3]).is_err());assert!(Surface::new(&mut[0;4],3,2,3).is_err());}
}
#[cfg(all(target_os="decb",feature="blitter-check"))]
#[unsafe(no_mangle)]
#[inline(never)]
pub extern "C" fn brickstorm_bitmap_begin(){unsafe{core::ptr::write_volatile(0x4c71 as *mut u8,1);}}
#[cfg(all(target_os="decb",feature="blitter-check"))]
#[unsafe(no_mangle)]
#[inline(never)]
pub extern "C" fn brickstorm_bitmap_end(){unsafe{core::ptr::write_volatile(0x4c71 as *mut u8,2);}}
#[cfg(all(target_os="decb",feature="blitter-check"))]
fn describe(width:u16,height:u16,masked:bool,backend:u8,x:i16,y:i16){let w=width.to_be_bytes();let h=height.to_be_bytes();let xb=x.to_be_bytes();let yb=y.to_be_bytes();for(i,v)in[w[0],w[1],h[0],h[1],masked as u8,backend,xb[0],xb[1],yb[0],yb[1]].into_iter().enumerate(){unsafe{core::ptr::write_volatile((0x4c72+i)as *mut u8,v);}}}
#[cfg(all(target_os="decb",feature="blitter-check"))]
fn check_case(pixels:&[u8],masks:&[u8],actual:&mut[u8],expected:&mut[u8],width:u16,height:u16,stride:u16,dw:u16,dh:u16,dp:u16,masked:bool,x:i16,y:i16)->bool{
 actual.fill(0x69);expected.fill(0x69);
 let mut image=Bitmap::new(pixels,width,height,stride).unwrap_or_else(|_|panic!("bitmap test dimensions"));if masked{image=image.with_mask(masks).unwrap_or_else(|_|panic!("bitmap mask dimensions"));}
 describe(width,height,masked,0,x,y);brickstorm_bitmap_begin();
 image.blit(&mut Surface::new(&mut expected[1..889],dw,dh,dp).unwrap_or_else(|_|panic!("bitmap surface dimensions")),x,y,Backend::Rust);
 brickstorm_bitmap_end();describe(width,height,masked,2,x,y);brickstorm_bitmap_begin();
 image.blit(&mut Surface::new(&mut actual[1..889],dw,dh,dp).unwrap_or_else(|_|panic!("bitmap surface dimensions")),x,y,Backend::InlineAsm);
 brickstorm_bitmap_end();actual==expected
}
/// Compare actual assembly with Rust using game-reserved scratch RAM.
#[cfg(all(target_os="decb",feature="blitter-check"))]
pub(crate) unsafe fn native_self_check()->bool{
 let pixels=unsafe{core::slice::from_raw_parts_mut(0x4400 as*mut u8,1024)};
 let masks=unsafe{core::slice::from_raw_parts_mut(0x4800 as*mut u8,1024)};
 let actual=unsafe{core::slice::from_raw_parts_mut(0x0e00 as*mut u8,890)};
 let expected=unsafe{core::slice::from_raw_parts_mut(0x2600 as*mut u8,890)};
 for(i,p)in pixels.iter_mut().enumerate(){*p=i.wrapping_mul(37)as u8;}for(i,m)in masks.iter_mut().enumerate(){*m=if i&1==0{0xa5}else{0x5a};}
 for width in [1,2,3,7,8,9,12,17,31,32]{for height in [1,4,13,23]{for masked in [false,true]{for(x,y)in[(-3,-2),(0,0),(1,1),(31,23)]{
 if !check_case(pixels,masks,actual,expected,width,height,35,32,24,37,masked,x,y){return false}
 }}}}
 // Exercise both high bytes of the 16-bit width and row counters.
 for width in [33,63,64,127,128,255,256,257,511,513]{for masked in [false,true]{for x in [-3,0,1]{
 if !check_case(pixels,masks,actual,expected,width,1,width+3,600,1,600,masked,x,0){return false}
 }}}
 for height in [255,256,257]{for masked in [false,true]{for y in [-2,0,1]{
 if !check_case(pixels,masks,actual,expected,1,height,1,2,260,2,masked,0,y){return false}
 }}}
 true
}
