//! PT: Coordenadas, recorte e proporção. EN: Coordinates, clipping and aspect ratio.
use crate::{*,font::Font};
/// PT: Posição lógica com sinal. EN: Signed logical position.
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub struct Point { pub x:i16,pub y:i16 }
impl Point{pub const fn new(x:i16,y:i16)->Self{Self{x,y}}}
/// PT: Retângulo lógico semiaberto. EN: Half-open logical rectangle.
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub struct Rect { pub origin:Point,pub width:u16,pub height:u16 }
impl Rect{pub const fn new(x:i16,y:i16,width:u16,height:u16)->Self{Self{origin:Point::new(x,y),width,height}}}
/// PT: Empréstimo de desenho com política explícita. EN: Drawing borrow with explicit policy.
pub struct Canvas<'s,'m,M:VideoMode>{pub(crate) surface:&'s mut Surface<'m,M>,pub(crate) policy:ColorConflictPolicy,width:u16,height:u16}
fn floor(n:i32,d:i32)->i32{let q=n/d;if n%d<0{q-1}else{q}}
fn ceil(n:i32,d:i32)->i32{-floor(-n,d)}
// Squares and mapped cell bounds avoid repeated wide multiplication/division.
const fn squares()->[u16;256]{let mut out=[0;256];let mut i=0;while i<256{out[i]=(i*i)as u16;i+=1;}out}
#[cfg_attr(all(target_arch="mc6809",feature="lowram-lut"),unsafe(link_section=".coco_lut.squares"))]
static SQUARES:[u16;256]=squares();
fn square(n:u16)->u32{if n<256{SQUARES[n as usize]as u32}else{n as u32*n as u32}}
fn root(limit:u32,max:u16)->u16{
 let(mut lo,mut hi)=(0,max+1);while hi-lo>1{let mid=lo+(hi-lo)/2;if square(mid)<=limit{lo=mid;}else{hi=mid;}}lo
}
const fn cells<const N:usize>(physical:u16,logical:u16)->[u16;N]{
 let mut out=[0;N];let mut i=0;while i<N{let start=i as u32*physical as u32/logical as u32;let end=((i as u32+1)*physical as u32+logical as u32-1)/logical as u32;out[i]=((start<<2)|(end-start))as u16;i+=1;}out
}
macro_rules! map {($name:ident,$section:literal,$n:expr,$physical:expr,$logical:expr)=>{
 #[cfg_attr(all(target_arch="mc6809",feature="lowram-lut"),unsafe(link_section=$section))]
 static $name:[u16;$n]=cells::<$n>($physical,$logical);
};}
map!(X64,".coco_lut.x64",256,64,256);map!(X128,".coco_lut.x128",256,128,256);map!(X256,".coco_lut.x256",256,256,256);
map!(Y32,".coco_lut.y32",192,32,192);map!(Y64,".coco_lut.y64",192,64,192);map!(Y96,".coco_lut.y96",192,96,192);map!(Y192,".coco_lut.y192",192,192,192);
fn xmap(width:u16)->&'static[u16;256]{match width{64=>&X64,128=>&X128,_=>&X256}}
fn ymap(height:u16)->&'static[u16;192]{match height{32=>&Y32,64=>&Y64,96=>&Y96,_=>&Y192}}
impl<'s,'m,M:VideoMode> Canvas<'s,'m,M>{
    /// PT: Espaço lógico quadrado 256×192. EN: Square-unit logical 256×192 space.
    pub fn new(surface:&'s mut Surface<'m,M>,policy:ColorConflictPolicy)->Self{Self{surface,policy,width:256,height:192}}
    /// PT: Geometria de exibição do modo, independente da escala do emulador.
    /// EN: Mode display geometry, independent of emulator output scaling.
    pub fn for_display(surface:&'s mut Surface<'m,M>,policy:ColorConflictPolicy)->Self{let(width,height)=M::GEOMETRY.logical_size();Self{surface,policy,width,height}}
    /// PT: Sem transformação de proporção. EN: Without aspect transformation.
    pub fn native(surface:&'s mut Surface<'m,M>,policy:ColorConflictPolicy)->Self{Self{surface,policy,width:M::WIDTH,height:M::HEIGHT}}
    /// PT: Sobrescreve as dimensões lógicas; o chamador define a proporção.
    /// EN: Override logical dimensions; the caller defines the aspect ratio.
    pub fn with_logical_size(mut self,width:u16,height:u16)->Result<Self>{
        if width==0||height==0||width>i16::MAX as u16||height>i16::MAX as u16{return Err(Error::InvalidInput);}
        self.width=width;self.height=height;Ok(self)
    }
    pub fn dimensions(&self)->(u16,u16){(self.width,self.height)}
    pub fn policy(&self)->ColorConflictPolicy{self.policy}
    /// PT: Limpa a superfície toda. EN: Clear the whole surface.
    pub fn clear(&mut self,color:M::Color){self.surface.clear(color)}
    /// PT: Pixel lógico; coordenadas externas são recortadas. EN: Logical pixel; outside coordinates are clipped.
    pub fn pixel(&mut self,p:Point,color:M::Color)->Result<()>{
        if p.x<0||p.y<0||p.x as u16>=self.width||p.y as u16>=self.height{return Ok(());}
        // A subpixel point remains visible; geometric fills use area boundaries.
        let x=(p.x as u32*M::WIDTH as u32/self.width as u32)as u16;
        let y=(p.y as u32*M::HEIGHT as u32/self.height as u32)as u16;
        self.surface.write_pixel(x,y,color,self.policy)
    }
    /// PT: Preenchimento recortado, transformado antes dos kernels. EN: Clipped fill transformed before kernels.
    pub fn fill_rect(&mut self,r:Rect,color:M::Color)->Result<()>{
        let x0=(r.origin.x as i32).max(0).min(self.width as i32);let y0=(r.origin.y as i32).max(0).min(self.height as i32);
        let x1=(r.origin.x as i32+r.width as i32).max(0).min(self.width as i32);let y1=(r.origin.y as i32+r.height as i32).max(0).min(self.height as i32);
        if x1<=x0||y1<=y0{return Ok(());}
        let left=x0*M::WIDTH as i32/self.width as i32;let right=ceil(x1*M::WIDTH as i32,self.width as i32).min(M::WIDTH as i32);
        let top=y0*M::HEIGHT as i32/self.height as i32;let bottom=ceil(y1*M::HEIGHT as i32,self.height as i32).min(M::HEIGHT as i32);
        for y in top..bottom{self.surface.span(left as u16,y as u16,(right-left)as u16,color,self.policy)?;}Ok(())
    }

#[doc = "PT: Operação `rect`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `rect`; arguments and return follow the signature under the type contract in the library guide."]
pub fn rect(&mut self,r:Rect,color:M::Color)->Result<()>{
        if r.width==0||r.height==0{return Ok(());}
        let right=r.origin.x as i32+r.width as i32-1;let bottom=r.origin.y as i32+r.height as i32-1;
        self.fill_rect(Rect::new(r.origin.x,r.origin.y,r.width,1),color)?;
        if bottom>=i16::MIN as i32&&bottom<=i16::MAX as i32{self.fill_rect(Rect::new(r.origin.x,bottom as i16,r.width,1),color)?;}
        self.fill_rect(Rect::new(r.origin.x,r.origin.y,1,r.height),color)?;
        if right>=i16::MIN as i32&&right<=i16::MAX as i32{self.fill_rect(Rect::new(right as i16,r.origin.y,1,r.height),color)?;}Ok(())
    }
    /// PT: Linha Bresenham com recorte por pixel e trabalho limitado a 65536 passos.
    /// EN: Bresenham line with pixel clipping and at most 65536 steps.
    pub fn line(&mut self,from:Point,to:Point,color:M::Color)->Result<()>{self.line_with_poll(from,to,color,||false).map(|_|())}
    /// PT: Linha nativa ou com tabelas 256×192; callback a cada oito passos. true cancela.
    /// EN: Native or 256×192 lookup line; callback every eight steps. true cancels.
    /// Returns true on completion, false on cancellation; partial pixels remain.
    pub fn line_with_poll(&mut self,from:Point,to:Point,color:M::Color,mut cancel:impl FnMut()->bool)->Result<bool>{
        let(mut x,mut y)=(from.x as i32,from.y as i32);let(tx,ty)=(to.x as i32,to.y as i32);
        let contained=[from,to].iter().all(|p|p.x>=0&&p.x<self.width as i16&&p.y>=0&&p.y<self.height as i16);
        let native=self.width==M::WIDTH&&self.height==M::HEIGHT&&contained;
        let mapped=self.width==256&&self.height==192&&contained;
        let dx=(tx-x).abs();let sx=if x<tx{1}else{-1};let dy=-(ty-y).abs();let sy=if y<ty{1}else{-1};let mut e=dx+dy;let mut steps=0u8;
        loop{
            if steps==0&&cancel(){return Ok(false);}steps=(steps+1)&7;
            if native{self.surface.span(x as u16,y as u16,1,color,self.policy)?;}
            else if mapped{let xx=xmap(M::WIDTH)[x as usize];let yy=ymap(M::HEIGHT)[y as usize];for row in 0..yy&3{self.surface.span(xx>>2,(yy>>2)+row,xx&3,color,self.policy)?;}}
            else{self.fill_rect(Rect::new(x as i16,y as i16,1,1),color)?;}
            if x==tx&&y==ty{break;}let twice=2*e;if twice>=dy{e+=dy;x+=sx;}if twice<=dx{e+=dx;y+=sy;}
        }Ok(true)
    }
    /// PT: Elipse com dimensões até o tamanho do canvas; posição pode ser recortada.
    /// EN: Ellipse up to canvas size; its position may be clipped.
    pub fn ellipse(&mut self,r:Rect,color:M::Color,filled:bool)->Result<()>{self.ellipse_with_poll(r,color,filled,||false).map(|_|())}
    /// PT: Elipse por intervalos com lookup de quadrados; callback por linha nativa.
    /// EN: Span ellipse with square lookup; callback once per native row.
    /// Returns true on completion, false on cancellation; partial pixels remain.
    pub fn ellipse_with_poll(&mut self,r:Rect,color:M::Color,filled:bool,mut cancel:impl FnMut()->bool)->Result<bool>{
        if r.width>self.width||r.height>self.height{return Err(Error::InvalidInput);}
        if r.width==0||r.height==0{return Ok(true);}
        let l=floor(r.origin.x as i32*M::WIDTH as i32,self.width as i32);let t=floor(r.origin.y as i32*M::HEIGHT as i32,self.height as i32);
        let right=ceil((r.origin.x as i32+r.width as i32)*M::WIDTH as i32,self.width as i32);
        let bottom=ceil((r.origin.y as i32+r.height as i32)*M::HEIGHT as i32,self.height as i32);
        let w=(right-l)as u16;let h=(bottom-t)as u16;
        let stroke_x=ceil(M::WIDTH as i32,self.width as i32).max(1)as u16;
        let stroke_y=ceil(M::HEIGHT as i32,self.height as i32).max(1)as u16;
        let iw=w.saturating_sub(stroke_x*2);let ih=h.saturating_sub(stroke_y*2);
        let(w2,h2,iw2,ih2)=(square(w),square(h),square(iw),square(ih));
        let extent=|dy2:u32,width:u16,ww:u32,hh:u32|->Option<u16>{if width==0||hh==0||dy2>hh{None}else{Some(root((hh-dy2)*ww/hh,width))}};
        for y in t.max(0)..bottom.min(M::HEIGHT as i32){
            if cancel(){return Ok(false);}
            let dy=(2*y+1-t-bottom).unsigned_abs()as u16;let dy2=square(dy);
            if let Some(outer)=extent(dy2,w,w2,h2){
                let left=(l+right-outer as i32)>>1;let end=(l+right+outer as i32+1)>>1;
                let inner=if filled{None}else{extent(dy2,iw,iw2,ih2)};
                let spans=if let Some(inner)=inner{let il=(l+right-inner as i32)>>1;let ir=(l+right+inner as i32+1)>>1;[(left,il),(ir,end)]}else{[(left,end),(0,0)]};
                for(a,b)in spans{let a=a.max(0).min(M::WIDTH as i32);let b=b.max(0).min(M::WIDTH as i32);if b>a{self.surface.span(a as u16,y as u16,(b-a)as u16,color,self.policy)?;}}
            }
        }Ok(true)
    }
    /// PT: Círculo lógico corrigido para a saída 4:3. EN: Logical circle corrected for 4:3 output.
    pub fn circle(&mut self,center:Point,radius:u16,color:M::Color,filled:bool)->Result<()>{self.circle_with_poll(center,radius,color,filled,||false).map(|_|())}
    /// PT: Círculo cancelável entre linhas nativas. EN: Circle cancellable between native rows.
    /// Returns true on completion, false on cancellation; partial pixels remain.
    pub fn circle_with_poll(&mut self,center:Point,radius:u16,color:M::Color,filled:bool,cancel:impl FnMut()->bool)->Result<bool>{
        let d=radius.checked_mul(2).and_then(|v|v.checked_add(1)).ok_or(Error::InvalidInput)?;
        let x=center.x as i32-radius as i32;let y=center.y as i32-radius as i32;
        if x<i16::MIN as i32||y<i16::MIN as i32{return Err(Error::InvalidInput);}
        self.ellipse_with_poll(Rect::new(x as i16,y as i16,d,d),color,filled,cancel)
    }
    /// PT: Zoom mínimo que representa cada pixel da fonte. EN: Minimum zoom retaining every font pixel.
    pub fn minimum_text_zoom(&self)->u16{
        self.width.div_ceil(M::WIDTH).max(self.height.div_ceil(M::HEIGHT))
    }
    /// PT: Texto com escala uniforme; None escolhe zoom mínimo. EN: Uniformly scaled text; None chooses minimum zoom.
    pub fn text(&mut self,origin:Point,text:&str,font:&Font<'_>,foreground:M::Color,background:Option<M::Color>,zoom:Option<u8>)->Result<()>{
        let minimum=self.minimum_text_zoom();
        let zoom=zoom.map(u16::from).unwrap_or(minimum);
        if zoom<minimum{return Err(Error::InvalidInput);}
        let mut x=origin.x as i32;let mut y=origin.y as i32;
        for ch in text.chars(){if ch=='\n'{x=origin.x as i32;y+=font.height()as i32*zoom as i32;continue;}
            let glyph=if ch as u32>255{b'?'}else{ch as u8};
            for row in 0..font.height(){let bits=font.row(glyph,row);for column in 0..font.width(){
                let color=if bits&(0x80>>column)!=0{Some(foreground)}else{background};
                let px=x+column as i32*zoom as i32;let py=y+row as i32*zoom as i32;
                if let Some(c)=color{if px>=i16::MIN as i32&&px<=i16::MAX as i32&&py>=i16::MIN as i32&&py<=i16::MAX as i32{self.fill_rect(Rect::new(px as i16,py as i16,zoom as u16,zoom as u16),c)?;}}
            }}
            x+=font.width()as i32*zoom as i32;if x>i16::MAX as i32{return Err(Error::InvalidInput);}
        }Ok(())
    }
    /// PT: Bitmap monocromático MSB, linhas com stride explícito. EN: MSB monochrome bitmap with explicit row stride.
    pub fn bitmap(&mut self,origin:Point,size:(u16,u16),stride:usize,bytes:&[u8],foreground:M::Color,background:Option<M::Color>)->Result<()>{
        if stride<usize::from(size.0).div_ceil(8)||stride.checked_mul(size.1 as usize).is_none_or(|n|n>bytes.len()){
            return Err(Error::BufferTooSmall);
        }
        let left=(-i32::from(origin.x)).max(0).min(i32::from(size.0)) as u16;
        let top=(-i32::from(origin.y)).max(0).min(i32::from(size.1)) as u16;
        let right=(i32::from(self.width)-i32::from(origin.x)).max(0).min(i32::from(size.0)) as u16;
        let bottom=(i32::from(self.height)-i32::from(origin.y)).max(0).min(i32::from(size.1)) as u16;
        for y in top..bottom{for x in left..right{
            let c=if bytes[y as usize*stride+x as usize/8]&(0x80>>(x%8))!=0{Some(foreground)}else{background};
            let px=origin.x as i32+x as i32;let py=origin.y as i32+y as i32;
            if let Some(c)=c{self.fill_rect(Rect::new(px as i16,py as i16,1,1),c)?;}
        }}Ok(())
    }
}
