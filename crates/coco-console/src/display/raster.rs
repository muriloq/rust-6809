//! PT: Console gráfico com margens e decoração em pixels nativos.
//! EN: Graphical console with native-pixel margins and decoration planes.
use crate::{Cell,CellRenderer,ConsoleCapabilities,Error,Position,Result,Size,Style};
use coco_graphics::{font::Font,mode::ModeColor,ColorConflictPolicy,Surface,VideoMode};
use coco_video::{ColorSet,VideoMemory};
use core::{marker::PhantomData,ptr::{read_volatile,write_volatile}};
/// PT: Geometria da janela, separada do documento. EN: Window geometry, separate from the document.
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub struct WindowGeometry{pub columns:u16,pub rows:u16,pub x:u16,pub y:u16,pub cell_width:u16,pub cell_height:u16,pub frame_x:u16,pub frame_y:u16,pub frame_width:u16,pub frame_height:u16,pub header_y:u16,pub scale_x:u8,pub scale_y:u8}
/// PT: Kernel selecionado pelo tipo; glifos preparados uma vez por linha fonte.
/// EN: Type-selected kernel; glyph bits are prepared once per source scanline.
pub struct RasterRenderer<'f,M:VideoMode,B:VideoMemory>{buffer:B,font:Font<'f>,geometry:WindowGeometry,foreground:u8,background:u8,closed:bool,#[cfg(feature="compiled-fonts")]compiled:Option<(&'f coco_graphics::compiled_font::CompiledFont,Option<&'f coco_graphics::compiled_font::CompiledFont>)>,_mode:PhantomData<M>}
impl<'f,M:VideoMode,B:VideoMemory> RasterRenderer<'f,M,B>{
 /// PT: Margem lateral ≥1; intervalo abaixo do glifo, sublinhado e margem final têm 1 pixel nativo cada.
 /// EN: Side margin >=1; glyph gap, underline and bottom margin each occupy one native pixel.
 pub fn new(buffer:B,font:Font<'f>,pitch:u8,columns:u16)->Result<Self>{
  if !matches!(pitch,4|6|8)||buffer.mode()!=M::MODE||M::KIND==2||M::WIDTH<32{return Err(Error::InvalidInput);}
  let font=font.for_console();let metrics=coco_graphics::font::ConsoleMetrics::new(&font,M::GEOMETRY,pitch)?;
  let(sx,sy)=(metrics.scale_x,metrics.scale_y);let(cw,ch)=(metrics.width,metrics.height);
  if cw>16||cw<=font.width()as u16*sx as u16||ch>M::HEIGHT||columns==0{return Err(Error::InvalidInput);}
  let mut columns=columns.min((M::WIDTH-4)/cw);if (M::WIDTH-columns*cw)/2&1!=0{columns=columns.saturating_sub(1);}let available=M::HEIGHT-9-5*sy as u16;let rows=available/ch;
  if columns==0||rows==0{return Err(Error::InvalidInput);}
  let fw=M::WIDTH;let fx=0;let top=6+5*sy as u16;
  let geometry=WindowGeometry{columns,rows,x:(M::WIDTH-columns*cw)/2,y:top+(available-rows*ch)/2,cell_width:cw,cell_height:ch,frame_x:fx,frame_y:1,frame_width:fw,frame_height:M::HEIGHT-2,header_y:3,scale_x:sx,scale_y:sy};
  let group=if M::KIND==0{8}else if M::KIND==1{4}else{2};
  if (0..columns).any(|column|cw+(geometry.x+column*cw)%group>16){return Err(Error::InvalidInput);}
  if buffer.memory()?.len()<M::BUFFER_BYTES{return Err(Error::BufferTooSmall);}
  Ok(Self{buffer,font,geometry,foreground:if M::KIND==3{8}else{1},background:0,closed:false,#[cfg(feature="compiled-fonts")]compiled:None,_mode:PhantomData})
 }
 /// PT: Acelera PMODE 4/40 com ASM; glifos ausentes usam a fonte bitmap.
 /// EN: Accelerate PMODE 4/40 with ASM; missing glyphs use the bitmap font.
 /// Descriptors must match this immutable 5x7 font, including a blank sixth
 /// column. Bold is optional. Underlines and final rows retain normal rules.
 #[cfg(feature="compiled-fonts")]
 pub fn with_compiled_fonts(mut self,regular:&'f coco_graphics::compiled_font::CompiledFont,bold:Option<&'f coco_graphics::compiled_font::CompiledFont>)->Result<Self>{
  if M::MODE!=coco_graphics::Mode::Pmode4||self.geometry.columns!=40||self.geometry.cell_width!=6||self.font.width()!=5||self.font.height()!=7||self.font.ink_width()!=5||self.font.ink_height()!=7{return Err(Error::InvalidInput);}
  for font in [Some(regular),bold].into_iter().flatten(){if font.geometry()!=(256,192,6144,0)||font.cell_size()!=(6,7)||!matches!(font.x_step(),1|2){return Err(Error::InvalidInput);}}
  self.compiled=Some((regular,bold));Ok(self)
 }
 #[cfg(feature="compiled-fonts")]
 fn paint_compiled(&mut self,p:Position,c:Cell)->Result<bool>{
  let Some((regular,bold))=self.compiled else{return Ok(false)};
  // Let the bitmap path apply the configured font's Latin-1 case folding.
  if !self.font.supports_lowercase()&&
     matches!(c.glyph,b'a'..=b'z'|224..=246|248..=254){return Ok(false);}
  let font=if c.style.bold()&&self.font.supports_bold(){let Some(font)=bold else{return Ok(false)};font}else{regular};
  let g=self.geometry;let x=g.x+p.column*g.cell_width;let y=g.y+p.row*g.cell_height;
  let foreground=if c.style.foreground()==0{self.background}else{self.foreground};let background=if c.style.background()==0{self.background}else{self.foreground};let(fg,bg)=if c.style.inverse(){(background,foreground)}else{(foreground,background)};
  match font.draw(self.buffer.memory_mut()?,x,y,c.glyph,if fg==0{0}else{255},if bg==0{0}else{255},ColorConflictPolicy::RecolorGroup){Ok(())=>{},Err(coco_graphics::Error::Unsupported)=>return Ok(false),Err(e)=>return Err(e.into())}
  let base=y+7;self.row(x,base,6,1,0,fg,bg)?;
  let decoration=if c.style.underline(){u16::MAX}else if c.style.dashed_underline(){let mut bits=0;for at in 0..6{if (x+at)&3!=3{bits|=0x8000>>at;}}bits}else{0};
  self.row(x,base+1,6,1,decoration,fg,bg)?;self.row(x,base+2,6,1,0,fg,bg)?;Ok(true)
 }
 /// Center the grid vertically and fit the fixed header above its first row.
 pub fn center_grid(&mut self){
  let height=5*self.header_scale_y();
  let g=&mut self.geometry;
  g.y=(M::HEIGHT-g.rows*g.cell_height)/2;
  if g.y>=height{g.header_y=g.header_y.min(g.y-height);}
 }
 /// PT: Geometria em pixels nativos. EN: Geometry in native pixels.
 pub fn geometry(&self)->WindowGeometry{self.geometry}
 /// PT: Indica se o glifo de espaço equivale ao fundo limpo.
 /// EN: Whether the space glyph equals the cleared background.
 pub fn blank_is_background(&self)->bool{self.font.glyph_rows(b' ').map_or(true,|rows|rows.iter().all(|&b|b==0))}
 /// PT: Bytes nativos para leitura e testes. EN: Native bytes for inspection and tests.
 pub fn memory(&self)->Result<&[u8]>{Ok(self.buffer.memory()?)}
 /// PT: Cores lógicas; SG exige preto em uma das duas cores.
 /// EN: Logical colors; SG requires one of the two colors to be black.
 pub fn set_text_colors(&mut self,foreground:M::Color,background:M::Color)->Result<()>{
  if self.closed{return Err(Error::Closed);}let(f,b)=(foreground.code(),background.code());
  if M::KIND==3&&f!=0&&b!=0{return Err(Error::InvalidInput);}self.foreground=f;self.background=b;Ok(())
 }
 /// PT: Recolore cada byte físico sem redesenhar os glifos; requer uma tela já desenhada com o par atual.
 /// EN: Recolor every physical byte without repainting glyphs; requires a screen drawn with the current pair.
 pub fn recolor(&mut self,foreground:M::Color,background:M::Color)->Result<()>{
  let(fg,bg)=(foreground.code(),background.code());if self.closed{return Err(Error::Closed);}if fg==bg||self.foreground==self.background||M::KIND==3&&fg!=0&&bg!=0{return Err(Error::InvalidInput);}
  if M::KIND==3{
   let ink=coco_graphics::Ink::new((fg|bg)&7).unwrap();
   let invert=(self.foreground==0)!=(fg==0);
   match self.buffer.surface::<M>(){
    Ok(mut surface)=>surface.recolor_sg(ink,invert)?,
    Err(coco_video::Error::Graphics(coco_graphics::Error::NonCanonical))=>{
     coco_graphics::RawSurface::new(self.buffer.memory_mut()?).recolor_sg(ink,invert);
    }
    Err(error)=>return Err(error.into()),
   }
   self.foreground=fg;self.background=bg;return Ok(());
  }
  let mut table=[0u8;256];
  for (n,out)in table.iter_mut().enumerate(){
   *out=if M::KIND==0{if self.foreground==fg{n as u8}else{!(n as u8)}}else if M::KIND==3{let bits=(n as u8&15)^if (self.foreground==0)!=(fg==0){15}else{0};if bits==0{0x80}else{0x80|(((fg|bg)&7)<<4)|bits}}
   else{let mut old=n as u8;let mut value=0;for _ in 0..if M::KIND==0{8}else{4}{value=(value<<if M::KIND==0{1}else{2})|if old>>(if M::KIND==0{7}else{6})==self.foreground{fg}else{bg};old<<=if M::KIND==0{1}else{2};}value};
  }
  coco_graphics::RawSurface::new(self.buffer.memory_mut()?).remap_bytes(&table);self.foreground=fg;self.background=bg;Ok(())
 }
 /// Access the presentation owner when finished drawing into its current page.
 pub fn video_mut(&mut self)->&mut B{&mut self.buffer}
 /// Return the current presentation owner without drawing.
 pub fn video(&self)->&B{&self.buffer}

 /// PT: CSS do hardware, independente dos índices. EN: Hardware CSS, independent of color indices.
 pub fn set_color_set(&mut self,set:ColorSet)->Result<()>{self.buffer.set_color_set(set)?;Ok(())}
 /// PT: Limpa todos os bytes físicos, incluindo bordas, margens e linhas parciais.
 /// EN: Clear every physical byte, including borders, margins and partial rows.
 pub fn clear_screen(&mut self)->Result<()>{if self.closed{return Err(Error::Closed);}let _=Surface::<M>::filled(self.buffer.memory_mut()?,M::Color::from_code(self.background))?;Ok(())}
 /// PT: Moldura independente do wrap, com indicador de estado.
 /// EN: Wrap-independent border with a state indicator.
 pub fn frame(&mut self,wrap:bool)->Result<()>{
  let g=self.geometry;let mut surface=self.buffer.surface::<M>()?;let ink=M::Color::from_code(self.foreground);
  surface.outline(g.frame_x,g.frame_y,g.frame_width,g.frame_height,ink,ColorConflictPolicy::RecolorGroup)?;
  let separator=g.header_y+5*g.scale_y as u16+1;surface.span(g.frame_x,separator,g.frame_width,ink,ColorConflictPolicy::RecolorGroup)?;
  drop(surface);self.label(wrap,0)
 }
 /// Draw a one-pixel outline immediately outside a rectangle of text cells.
 pub fn cell_border(&mut self,origin:Position,size:Size)->Result<()>{self.focus_border(origin,size,true)}
 /// Use a solid or dashed outline, replacing any previous stroke in place.
 pub fn focus_border(&mut self,origin:Position,size:Size,solid:bool)->Result<()>{
  let g=self.geometry;
  if origin.column>=g.columns||origin.row>=g.rows||size.columns>g.columns-origin.column||size.rows>g.rows-origin.row{
   return Err(Error::InvalidInput);
  }
  let x=g.x+origin.column*g.cell_width;let y=g.y+origin.row*g.cell_height;
  if x==0||y==0{return Err(Error::InvalidInput);}
  let width=size.columns*g.cell_width+2;let height=size.rows*g.cell_height+2;
  let ink=M::Color::from_code(self.foreground);
  let background=M::Color::from_code(self.background);
  let mut surface=self.buffer.surface::<M>()?;
  let policy=ColorConflictPolicy::RecolorGroup;
  if solid{return Ok(surface.outline(x-1,y-1,width,height,ink,policy)?);}
  for start in (0..width).step_by(4){
   let color=if start&4==0{ink}else{background};
   surface.span(x-1+start,y-1,4.min(width-start),color,policy)?;
   surface.span(x-1+start,y+height-2,4.min(width-start),color,policy)?;
  }
  for offset in 1..height-1{
   let color=if offset&4==0{ink}else{background};
   surface.write_pixel(x-1,y-1+offset,color,policy)?;
   surface.write_pixel(x+width-2,y-1+offset,color,policy)?;
  }
  Ok(())
 }
 /// Native scanline count occupied by the fixed header.
 pub fn header_end(&self)->u16{
  let g=self.geometry;
  g.header_y+5*self.header_scale_y()
 }
 fn header_scale_y(&self)->u16{
  if M::HEIGHT==64&&M::KIND==3{2}else{self.geometry.scale_y as u16}
 }
 /// Encoded background byte for an empty scanline.
 pub fn background_byte(&self)->u8{
  let color=self.background;
  if M::KIND==3{if color==0{0x80}else{0x8f|((color&7)<<4)}}
  else if M::KIND==1{color*85}else if color==0{0}else{255}
 }
 /// Draw a one-pixel border immediately around all scrolling cells.
 pub fn viewport_border(&mut self)->Result<()>{self.cell_border(Position::new(0,0),self.size())}
 /// Draw the fixed status header above the document.
 pub fn draw_status(&mut self,wrap:bool)->Result<()>{self.label(wrap,0)}
 /// PT: Atualiza somente os dois caracteres variáveis do indicador.
 /// EN: Update only the two changing status characters.
 pub fn update_status(&mut self,wrap:bool)->Result<()>{self.label(wrap,3)}
 fn label(&mut self,wrap:bool,start:usize)->Result<()>{
  let g=self.geometry;let label=if wrap{b"W:ON "}else{b"W:OFF"};let pitch=3*g.scale_x as u16+1;let x=(M::WIDTH-pitch*5)/2;let sy=self.header_scale_y();
  for i in start..5{
   let rows=header(label[i]);
   for row in 0..5{let bits=expand(rows[row],3,g.scale_x,0);
    self.row(x+i as u16*pitch,g.header_y+row as u16*sy,pitch,sy,bits,self.foreground,self.background)?;
   }
  }Ok(())
 }
 fn row(&mut self,x:u16,y:u16,width:u16,repeat:u16,bits:u16,fg:u8,bg:u8)->Result<()>{
  // Encode one scanline, then repeat the encoded bytes. No per-pixel Surface
  // calls, font lookup, coordinate division or palette selection in the loop.
  let group=if M::KIND==0{8}else if M::KIND==1{4}else{2};let first=x/group;let last=(x+width-1)/group;
  let mut bytes=[0u8;9];let mut masks=[0u8;9];let count=(last-first+1)as usize;
  if count>9||y+repeat>M::HEIGHT||x+width>M::WIDTH{return Err(Error::InvalidInput);}
  let attr=0x80|(((fg|bg)&7)<<4);
  const EXPAND:[u8;16]=[0,3,12,15,48,51,60,63,192,195,204,207,240,243,252,255];
  const PAIR:[u8;4]=[0,5,10,15];
  let phase=x%group;
  if width+phase>16{return Err(Error::InvalidInput);}
  let mut aligned=bits>>phase;let mut covered=COVER[width as usize]>>phase;
  for i in 0..count{
   if M::KIND==0{
    let ink=(aligned>>8)as u8;let mask=(covered>>8)as u8;aligned<<=8;covered<<=8;
    masks[i]=mask;let foreground=if fg==0{0}else{255};let background=if bg==0{0}else{255};bytes[i]=(((foreground^background)&ink)^background)&mask;
   }else if M::KIND==1{
    let ink=EXPAND[(aligned>>12)as usize];let mask=EXPAND[(covered>>12)as usize];aligned<<=4;covered<<=4;
    masks[i]=mask;bytes[i]=((((fg*85)^(bg*85))&ink)^(bg*85))&mask;
   }else{
    let ink=(aligned>>14)as usize;let mask=PAIR[(covered>>14)as usize];aligned<<=2;covered<<=2;
    masks[i]=mask;bytes[i]=((if fg!=0{PAIR[ink]}else{0})|(if bg!=0{PAIR[ink^3]}else{0}))&mask;
   }
  }
  // The SG masks change complete pixel pairs and set canonical attributes.
  // PMODE bytes have no encoding constraints. Preserve cached validation.
  let stride=M::WIDTH as usize/group as usize;let memory=unsafe{self.buffer.canonical_memory_mut()?};let mut at=y as usize*stride+first as usize;
  for _ in 0..repeat{
   for i in 0..count{unsafe{let p=memory.as_mut_ptr().add(at+i);let mask=masks[i];let all=if M::KIND==3{15}else{255};
    let value=if mask==all{bytes[i]}else{(read_volatile(p)&!mask)&all|bytes[i]};
    write_volatile(p,if M::KIND==3{if value==0{0x80}else{attr|value}}else{value});
   }}at+=stride;
  }Ok(())
 }
 #[cfg(not(target_arch="mc6809"))]
 fn paint(&mut self,p:Position,c:Cell)->Result<()>{
  let g=self.geometry;let x=g.x+p.column*g.cell_width;let y=g.y+p.row*g.cell_height;
  let foreground=if c.style.foreground()==0{self.background}else{self.foreground};let background=if c.style.background()==0{self.background}else{self.foreground};
  let(fg,bg)=if c.style.inverse(){(background,foreground)}else{(foreground,background)};
  let left=if g.cell_width>=8&&g.scale_x==1{(g.cell_width-self.font.width()as u16-1)/2}else{0};
  let height=self.font.height();let width=self.font.width();let bold=c.style.bold()&&self.font.supports_bold();
  // Resolve Latin-1 / uppercase / fallback once for the whole character.
  let mut rows=[0u8;32];if let Some(source)=self.font.glyph_rows(c.glyph){rows[..source.len()].copy_from_slice(source);}
  if !c.style.underline()&&!c.style.dashed_underline()&&rows[..height as usize].iter().all(|&b|b==0){return self.row(x,y,g.cell_width,g.cell_height,0,fg,bg);}
  let ink_mask=255<<(8-self.font.ink_width());let ink_height=self.font.ink_height();
  for row in 0..height{
   let mut bits=rows[row as usize];if row>=ink_height{bits=0;}if bold{bits|=bits>>1;}bits&=ink_mask;
   self.row(x,y+row as u16*g.scale_y as u16,g.cell_width,g.scale_y as u16,expand(bits,width,g.scale_x,left),fg,bg)?;
  }
  let base=y+height as u16*g.scale_y as u16;
  self.row(x,base,g.cell_width,1,0,fg,bg)?;
  let decoration=if c.style.underline(){u16::MAX}else if c.style.dashed_underline(){
   let mut bits=0;for at in 0..g.cell_width{if (x+at)&3!=3{bits|=0x8000>>at;}}bits
  }else{0};
  self.row(x,base+1,g.cell_width,1,decoration,fg,bg)?;
  self.row(x,base+2,g.cell_width,1,0,fg,bg)
 }
 #[cfg(target_arch="mc6809")]
 #[inline(never)]
 fn paint(&mut self,p:Position,c:Cell)->Result<()>{
  #[link(name="coco_graphics",kind="static")]
  unsafe extern "C"{fn coco_gfx_glyph(packet:*const u8);}
  let g=self.geometry;let x=g.x+p.column*g.cell_width;let y=g.y+p.row*g.cell_height;
  let foreground=if c.style.foreground()==0{self.background}else{self.foreground};let background=if c.style.background()==0{self.background}else{self.foreground};
  let(fg,bg)=if c.style.inverse(){(background,foreground)}else{(foreground,background)};
  if M::KIND==3&&fg==bg{return self.row(x,y,g.cell_width,g.cell_height,0,fg,bg);}
  let native=|color:u8|->u8{if M::KIND==0{if color==0{0}else{255}}else if M::KIND==1{color*85}else{if color==0{0x80}else{0x8f|((color&7)<<4)}}};
  let group=if M::KIND==0{8}else if M::KIND==1{4}else{2};let phase=x%group;let count=((phase+g.cell_width+group-1)/group)as u8;let covered=COVER[g.cell_width as usize]>>phase;
  const EXPAND:[u8;16]=[0,3,12,15,48,51,60,63,192,195,204,207,240,243,252,255];
  let(first,last)=if M::KIND==0{((covered>>8)as u8,covered as u8)}else if M::KIND==1{(EXPAND[(covered>>12)as usize],EXPAND[((covered>>8)&15)as usize])}else{(15,15)};
  let left=if g.cell_width>=8&&g.scale_x==1{(g.cell_width-self.font.width()as u16-1)/2}else{0};
  let rows=self.font.glyph_rows(c.glyph).unwrap_or(&[0;32]);let source=(rows.as_ptr()as u16).to_be_bytes();
  // The glyph kernel changes complete SG pairs, retaining canonical bytes.
  let address=(unsafe{self.buffer.canonical_memory_mut()?.as_mut_ptr().add(y as usize*(M::WIDTH/group)as usize+x as usize/group as usize)}as u16).to_be_bytes();
  let shift=if M::KIND==3{left}else{(phase+left)*if M::KIND==1{2}else{1}};
  let packet=[address[0],address[1],source[0],source[1],(M::WIDTH/group)as u8,self.font.height(),g.scale_y,count,(M::WIDTH/group)as u8-count,if M::KIND==3&&g.scale_x==3{4}else{M::KIND},shift as u8,first,if count==1{first}else{last},native(fg),native(bg),255<<(8-self.font.ink_width()),(c.style.bold()&&self.font.supports_bold())as u8,if c.style.underline(){1}else if c.style.dashed_underline(){2}else{0},(x&3)as u8,self.font.height()-self.font.ink_height()];
  unsafe{coco_gfx_glyph(packet.as_ptr());}Ok(())
 }

}
const COVER:[u16;17]=[0,0x8000,0xc000,0xe000,0xf000,0xf800,0xfc00,0xfe00,0xff00,0xff80,0xffc0,0xffe0,0xfff0,0xfff8,0xfffc,0xfffe,0xffff];
const fn triples()->[u16;32]{let mut out=[0;32];let mut n=0;while n<32{let mut bit=0;while bit<5{if n&(16>>bit)!=0{out[n]|=0xe000>>(bit*3);}bit+=1;}n+=1;}out}
#[cfg(any(not(target_arch="mc6809"),target_os="os9"))]
const TRIPLES:[u16;32]=triples();
#[cfg(all(target_arch="mc6809",not(target_os="os9")))]
unsafe extern "C"{#[link_name="coco_gfx_triples"]static TRIPLES:[u16;32];}
fn expand(bits:u8,_width:u8,scale:u8,left:u16)->u16{
 if scale==3{
  #[cfg(all(target_arch="mc6809",not(target_os="os9")))]let value=unsafe{TRIPLES[(bits>>3)as usize]};
  #[cfg(any(not(target_arch="mc6809"),target_os="os9"))]let value=TRIPLES[(bits>>3)as usize];
  value>>left
 }else{(bits as u16)<<8>>left}
}
// A fixed uppercase 3x5 status font. Main text uses the selected external bank.
fn header(code:u8)->[u8;5]{match code{b'W'=>[160,160,224,224,160],b'O'=>[64,160,160,160,64],b'N'=>[160,224,224,224,160],b'F'=>[224,128,192,128,128],b':'=>[0,64,0,64,0],_=>[0;5]}}
impl<M:VideoMode,B:VideoMemory>CellRenderer for RasterRenderer<'_,M,B>{
 fn capabilities(&self) -> ConsoleCapabilities {
  ConsoleCapabilities {
   lowercase: self.font.supports_lowercase(),
   bold: self.font.supports_bold(),
   underline: true,
   dashed_underline: true,
   inverse: true,
  }
 }
 fn size(&self)->Size{Size::new(self.geometry.columns,self.geometry.rows)}
 fn draw_cell(&mut self,p:Position,c:Cell)->Result<()>{if self.closed{return Err(Error::Closed);}if p.column>=self.geometry.columns||p.row>=self.geometry.rows{return Err(Error::InvalidInput);}#[cfg(feature="compiled-fonts")]if self.paint_compiled(p,c)?{return Ok(());}self.paint(p,c)}
 fn copy_cells(&mut self,_:Position,_:Size,_:Position)->Result<()>{Err(Error::Unsupported)}
 fn cursor(&mut self,p:Option<Position>)->Result<()>{if p.is_some(){Err(Error::Unsupported)}else{Ok(())}}
 fn close(&mut self)->Result<()>{if !self.closed{self.closed=true;self.buffer.close()?;}Ok(())}
}
impl<M:VideoMode,B:VideoMemory>Drop for RasterRenderer<'_,M,B>{fn drop(&mut self){let _=self.close();}}
