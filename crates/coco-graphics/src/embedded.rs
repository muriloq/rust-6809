use crate::*;
use embedded_graphics_core::{draw_target::DrawTarget,geometry::{OriginDimensions,Size},pixelcolor::{PixelColor,raw::{RawData,RawU1,RawU2,RawU8}},Pixel};
impl PixelColor for BinaryColor{type Raw=RawU1;}
impl From<RawU1> for BinaryColor{fn from(r:RawU1)->Self{if r.into_inner()==0{Self::Off}else{Self::On}}}
impl From<BinaryColor> for RawU1{fn from(c:BinaryColor)->Self{Self::new(c as u8)}}
impl PixelColor for Index2{type Raw=RawU2;}
impl From<RawU2> for Index2{fn from(r:RawU2)->Self{Self::new(r.into_inner()).unwrap()}}
impl From<Index2> for RawU2{fn from(c:Index2)->Self{Self::new(c.value())}}
impl PixelColor for SgColor{type Raw=RawU8;}
impl From<RawU8> for SgColor{fn from(r:RawU8)->Self{<Self as ModeColor>::from_code(r.into_inner())}}
impl From<SgColor> for RawU8{fn from(c:SgColor)->Self{Self::new(c.code())}}
impl<M:BitmapMode> OriginDimensions for Surface<'_,M>{fn size(&self)->Size{Size::new(M::WIDTH as u32,M::HEIGHT as u32)}}
impl<M:BitmapMode> DrawTarget for Surface<'_,M> where M::Color:PixelColor{
    type Color=M::Color;type Error=Error;
    fn draw_iter<I>(&mut self,pixels:I)->Result<()>where I:IntoIterator<Item=Pixel<Self::Color>>{
        for Pixel(p,c)in pixels{if p.x>=0&&p.y>=0&&p.x<M::WIDTH as i32&&p.y<M::HEIGHT as i32{self.set_pixel(p.x as u16,p.y as u16,c)?;}}Ok(())
    }
    fn clear(&mut self,color:Self::Color)->Result<()>{Surface::clear(self,color);Ok(())}
    fn fill_solid(&mut self,area:&embedded_graphics_core::primitives::Rectangle,color:Self::Color)->Result<()>{
        let x=area.top_left.x.max(0).min(M::WIDTH as i32);let y=area.top_left.y.max(0).min(M::HEIGHT as i32);
        let right=(area.top_left.x as i64+area.size.width as i64).max(0).min(M::WIDTH as i64)as i32;
        let bottom=(area.top_left.y as i64+area.size.height as i64).max(0).min(M::HEIGHT as i64)as i32;
        if right>x{for row in y..bottom{self.span(x as u16,row as u16,(right-x)as u16,color,ColorConflictPolicy::RejectConflict)?;}}Ok(())
    }
    fn fill_contiguous<I>(&mut self,area:&embedded_graphics_core::primitives::Rectangle,colors:I)->Result<()>where I:IntoIterator<Item=Self::Color>{
        // Use the library's position iterator so clipped colors are still consumed.
        use embedded_graphics_core::primitives::PointsIter;
        self.draw_iter(area.points().zip(colors).map(|(p,c)|Pixel(p,c)))
    }
}
impl<M:VideoMode> OriginDimensions for Canvas<'_,'_,M>{fn size(&self)->Size{let(w,h)=self.dimensions();Size::new(w as u32,h as u32)}}
impl<M:VideoMode> DrawTarget for Canvas<'_,'_,M> where M::Color:PixelColor{
    type Color=M::Color;type Error=Error;
    fn draw_iter<I>(&mut self,pixels:I)->Result<()>where I:IntoIterator<Item=Pixel<Self::Color>>{
        let(w,h)=self.dimensions();for Pixel(p,c)in pixels{if p.x>=0&&p.y>=0&&p.x<w as i32&&p.y<h as i32{self.fill_rect(Rect::new(p.x as i16,p.y as i16,1,1),c)?;}}Ok(())
    }
    fn clear(&mut self,color:Self::Color)->Result<()>{Canvas::clear(self,color);Ok(())}
    fn fill_solid(&mut self,area:&embedded_graphics_core::primitives::Rectangle,color:Self::Color)->Result<()>{
        let(w,h)=self.dimensions();let x=area.top_left.x.max(0).min(w as i32);let y=area.top_left.y.max(0).min(h as i32);
        let right=(area.top_left.x as i64+area.size.width as i64).max(0).min(w as i64)as i32;
        let bottom=(area.top_left.y as i64+area.size.height as i64).max(0).min(h as i64)as i32;
        if right>x&&bottom>y{self.fill_rect(Rect::new(x as i16,y as i16,(right-x)as u16,(bottom-y)as u16),color)?;}Ok(())
    }
    fn fill_contiguous<I>(&mut self,area:&embedded_graphics_core::primitives::Rectangle,colors:I)->Result<()>where I:IntoIterator<Item=Self::Color>{
        use embedded_graphics_core::primitives::PointsIter;
        self.draw_iter(area.points().zip(colors).map(|(p,c)|Pixel(p,c)))
    }
}
