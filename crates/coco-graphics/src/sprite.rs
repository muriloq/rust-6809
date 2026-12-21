//! Borrowed native sprite frames. Coordinates are native pixels, positions are 24.8 fixed point.
use crate::*;
use core::marker::PhantomData;

/// Supported sprite formats.
pub trait SpriteMode: VideoMode {}
impl SpriteMode for Pmode3 {} impl SpriteMode for Pmode4 {} impl SpriteMode for Sg24 {}
/// A validated frame. Rows are independently byte aligned, most significant pixel first.
/// SG24 bytes use the same duplicated occupancy bits as a surface.
pub struct Frame<'a,M:SpriteMode>{width:u16,height:u16,data:&'a[u8],mask:Option<&'a[u8]>,transparent:u8,opaque:bool,row_shift:u8,mode:PhantomData<M>}
impl<'a,M:SpriteMode> Frame<'a,M>{
    /// Opaque native frame: every source pixel replaces the destination.
    pub fn opaque(width:u16,height:u16,data:&'a[u8])->Result<Self>{let mut frame=Self::validate(width,height,data,None,0)?;frame.opaque=true;Ok(frame)}
    /// Compact borrowed rows before optional display row repetition.
    pub fn native_bytes(&self)->&'a[u8]{self.data}
    /// Explicitly request color-key transparency; use `opaque` to replace every pixel.
    pub fn new(width:u16,height:u16,data:&'a[u8],transparent:M::Color)->Result<Self>{Self::validate(width,height,data,None,transparent.code())}
    fn stride(width:u16)->usize{(width as usize+Self::unit()-1)/Self::unit()}
    fn unit()->usize{if M::KIND==0{8}else if M::KIND==1{4}else{2}}
    fn validate(width:u16,height:u16,data:&'a[u8],mask:Option<&'a[u8]>,transparent:u8)->Result<Self>{
        if width==0||height==0||width>32767||height>32767{return Err(Error::InvalidInput)}
        let len=Self::stride(width).checked_mul(height as usize).ok_or(Error::InvalidInput)?;
        if data.len()!=len||mask.is_some_and(|m|m.len()!=len){return Err(Error::BufferTooSmall)}
        if M::KIND==3&&data.iter().any(|b|b&128==0||(b>>2)&3!=b&3){return Err(Error::NonCanonical)}
        if let Some(m)=mask{if data.iter().zip(m).any(|(d,m)|d&m!=0){return Err(Error::NonCanonical)}}
        Ok(Self{width,height,data,mask,transparent,opaque:false,row_shift:0,mode:PhantomData})
    }
    /// Repeat source rows without copying data so artwork pixels are square on a
    /// 4:3 display: twice in PMODE 3, four times in SG24, once in PMODE 4.
    /// Drawing, clipping, bounds and pixel collisions all use the rendered size.
    /// Calling this again has no additional effect.
    pub fn with_square_pixels(mut self)->Result<Self>{
        let shift=if M::KIND==3{2}else if M::KIND==1{1}else{0};
        let height=(self.height as u32>>self.row_shift)<<shift;
        if height>32767{return Err(Error::InvalidInput)}
        self.height=height as u16;self.row_shift=shift;Ok(self)
    }
    pub fn size(&self)->(u16,u16){(self.width,self.height)}
    /// Transparent pixels return None; explicit masks can represent opaque black.
    pub fn pixel(&self,x:u16,y:u16)->Option<M::Color>{
        if x>=self.width||y>=self.height{return None}
        let y=y>>self.row_shift;
        let b=self.data[y as usize*Self::stride(self.width)+x as usize/Self::unit()];
        let code=if M::KIND==0{(b>>(7-x%8))&1}else if M::KIND==1{(b>>(6-2*(x%4)))&3}else if b&(if x%2==0{10}else{5})!=0{8|((b>>4)&7)}else{0};
        let transparent=if let Some(m)=self.mask{m[y as usize*Self::stride(self.width)+x as usize/8]&(128>>(x%8))!=0}else{code==self.transparent};
        if transparent&&!self.opaque{None}else{Some(M::Color::from_code(code))}
    }
    pub fn draw(&self,surface:&mut Surface<'_,M>,x:i16,y:i16)->Result<()>{self.draw_with_policy(surface,x,y,ColorConflictPolicy::RecolorGroup)}
    /// RejectConflict is transactional across the entire clipped frame.
    pub fn draw_with_policy(&self,surface:&mut Surface<'_,M>,x:i16,y:i16,policy:ColorConflictPolicy)->Result<()>{
        // Common path composes complete packed source bytes, including shifted
        // origins and repeated rows. Edge clipping and strict SG policies retain
        // the reference pixel path below.
        let source_rows=self.height>>self.row_shift;
        if policy==ColorConflictPolicy::RecolorGroup&&x>=0&&y>=0
            &&x as i32+self.width as i32<=M::WIDTH as i32&&y as i32+self.height as i32<=M::HEIGHT as i32
            &&self.width as usize%Self::unit()==0&&source_rows<=255
            &&(M::KIND!=3||self.transparent==0||self.opaque){
            let unit=Self::unit();let stride=Self::stride(self.width);
            // SAFETY: Constructors validate lengths and native encoding; the
            // checks above prove full source-byte and repeated destination bounds.
            unsafe{crate::kernels::sprite_blit(surface.sprite_bytes_mut(),y as usize*32+x as usize/unit,self.data,self.mask,
                stride as u8,source_rows as u8,1<<self.row_shift,
                if M::KIND==3{(x as u8)&1}else{((x as usize%unit)*(8/unit))as u8},M::KIND|if self.opaque{128}else{0},
                if M::KIND==0{if self.transparent==0{0}else{255}}else{self.transparent*0x55});}
            return Ok(())
        }
        // Simulate each destination pair using a two-byte scratch surface is unnecessary:
        // inspect its final requested colors, including preserved neighbours, before writing.
        if M::KIND==3&&policy==ColorConflictPolicy::RejectConflict{
            for sy in 0..self.height{let dy=y as i32+sy as i32;if dy<0||dy>=M::HEIGHT as i32{continue}
                for pair in 0..M::WIDTH/2{let mut colors=[0u8;2];
                    for side in 0..2{let dx=pair*2+side;let sx=dx as i32-x as i32;
                        colors[side as usize]=if sx>=0&&sx<self.width as i32{self.pixel(sx as u16,sy).unwrap_or(surface.pixel(dx,dy as u16)?).code()}else{surface.pixel(dx,dy as u16)?.code()};}
                    if colors[0]!=0&&colors[1]!=0&&colors[0]!=colors[1]{return Err(Error::ColorConflict)}
                }
            }
        }
        for sy in 0..self.height{let dy=y as i32+sy as i32;if dy<0||dy>=M::HEIGHT as i32{continue}
            for sx in 0..self.width{let dx=x as i32+sx as i32;if dx<0||dx>=M::WIDTH as i32{continue}
                if let Some(color)=self.pixel(sx,sy){surface.write_pixel(dx as u16,dy as u16,color,if policy==ColorConflictPolicy::RejectConflict{ColorConflictPolicy::RecolorGroup}else{policy})?;}
            }
        }Ok(())
    }
}
impl<'a> Frame<'a,Pmode4>{
    /// AND mask: one preserves, zero replaces. Sprite bits under preserved pixels must be zero.
    pub fn masked(width:u16,height:u16,data:&'a[u8],and_mask:&'a[u8])->Result<Self>{Self::validate(width,height,data,Some(and_mask),0)}
}
/// Validated animation shared by independent instances.
pub struct Animation<'a,M:SpriteMode>{frames:&'a[Frame<'a,M>],sequence:&'a[usize],ticks:u16,looping:bool}
impl<'a,M:SpriteMode> Animation<'a,M>{
    pub fn new(frames:&'a[Frame<'a,M>],sequence:&'a[usize],ticks:u16,looping:bool)->Result<Self>{
        if ticks==0||sequence.is_empty()||sequence.iter().any(|i|*i>=frames.len()){return Err(Error::InvalidInput)}
        Ok(Self{frames,sequence,ticks,looping})
    }
}
/// Instance state. Velocity and position have eight fractional bits; arithmetic saturates.
pub struct Sprite<'a,M:SpriteMode>{animation:&'a Animation<'a,M>,pub x:i32,pub y:i32,pub vx:i32,pub vy:i32,step:usize,elapsed:u16,finished:bool}
impl<'a,M:SpriteMode> Sprite<'a,M>{
    pub fn new(animation:&'a Animation<'a,M>)->Self{Self{animation,x:0,y:0,vx:0,vy:0,step:0,elapsed:0,finished:false}}
    pub fn frame(&self)->&Frame<'a,M>{&self.animation.frames[self.animation.sequence[self.step]]}
    pub fn position(&self)->(i16,i16){((self.x>>8).clamp(-32768,32767)as i16,(self.y>>8).clamp(-32768,32767)as i16)}
    pub fn finished(&self)->bool{self.finished}
    pub fn tick(&mut self){self.x=self.x.saturating_add(self.vx);self.y=self.y.saturating_add(self.vy);if self.finished{return}self.elapsed+=1;if self.elapsed==self.animation.ticks{self.elapsed=0;if self.step+1<self.animation.sequence.len(){self.step+=1}else if self.animation.looping{self.step=0}else{self.finished=true}}}
    pub fn draw(&self,s:&mut Surface<'_,M>)->Result<()>{let(x,y)=self.position();self.frame().draw(s,x,y)}
    pub fn collides(&self,other:&Self,precise:bool)->bool{
        let(ax,ay)=self.position();let(bx,by)=other.position();let a=self.frame();let b=other.frame();
        let left=(ax as i32).max(bx as i32);let top=(ay as i32).max(by as i32);
        let right=(ax as i32+a.width as i32).min(bx as i32+b.width as i32);let bottom=(ay as i32+a.height as i32).min(by as i32+b.height as i32);
        if left>=right||top>=bottom{return false}if !precise{return true}
        for y in top..bottom{for x in left..right{if a.pixel((x-ax as i32)as u16,(y-ay as i32)as u16).is_some()&&b.pixel((x-bx as i32)as u16,(y-by as i32)as u16).is_some(){return true}}}false
    }
}
