use crate::{Cell,CellRenderer,ConsoleCapabilities,Error,Position,Result,Size};
use coco_graphics::{*,font::Font};
use coco_video::{MemoryBuffer,VideoMemory};
use core::ptr::{read_volatile,write_volatile};
/// PT: Tradução explícita ANSI -> cores lógicas. EN: Explicit ANSI -> logical color mapping.
#[derive(Clone,Copy)]
pub struct AnsiPalette{pub monochrome:[u8;8],pub indexed:[u8;8],pub semigraphics:[u8;8]}
impl Default for AnsiPalette{fn default()->Self{Self{monochrome:[0,1,1,1,1,1,1,1],indexed:[0,1,2,3,0,1,2,3],semigraphics:[0,11,8,9,10,14,13,12]}}}
/// PT: Texto sobre memória de vídeo ou RAM. EN: Text over video memory or ordinary RAM.
pub struct TextRenderer<'f,B:VideoMemory>{buffer:B,font:Option<Font<'f>>,size:Size,cell_width:u16,cell_height:u16,origin_x:u16,font_width:u8,font_height:u8,cursor:Option<Position>,policy:ColorConflictPolicy,palette:AnsiPalette,closed:bool}
/// PT: Conveniência para texto em RAM. EN: Convenience type for text in RAM.
pub type Framebuffer<'m,'f>=TextRenderer<'f,MemoryBuffer<'m>>;
impl<'m> TextRenderer<'static,MemoryBuffer<'m>>{
    pub fn native(mode:Mode,memory:&'m mut[u8])->Result<Self>{Self::from_video(MemoryBuffer::new(mode,memory)?,None,32,ColorConflictPolicy::RejectConflict)}
}
impl<'m,'f> TextRenderer<'f,MemoryBuffer<'m>>{
    pub fn bitmap(mode:Mode,memory:&'m mut[u8],font:Font<'f>,columns:u16,policy:ColorConflictPolicy)->Result<Self>{Self::from_video(MemoryBuffer::new(mode,memory)?,Some(font),columns,policy)}
}
impl<'f,B:VideoMemory> TextRenderer<'f,B>{
    /// PT: Política SG obrigatória; tamanhos de fonte são corrigidos para 4:3.
    /// EN: Explicit SG policy; font sizes are corrected for 4:3.
    pub fn from_video(mut buffer:B,font:Option<Font<'f>>,columns:u16,policy:ColorConflictPolicy)->Result<Self>{
        if !matches!(columns,10|16|21|32|40|42|51){return Err(Error::InvalidInput);}
        let mode=buffer.mode();if columns==10&&!matches!(mode,Mode::Sg12|Mode::Sg24){return Err(Error::InvalidInput);}if columns==42&&mode!=Mode::Pmode4{return Err(Error::InvalidInput);}let(w,h)=mode.pixels();
        let(width,height,fw,fh,rows)=if let Some(f)=&font{
            if !cfg!(feature="bitmap")||mode==Mode::Vdg{return Err(Error::Unsupported);}
            let zoom=((256+w-1)/w).max((192+h-1)/h);
            let lw=f.width()as u16*zoom;let lh=f.height()as u16*zoom;
            if lw as u32*w as u32%256!=0||lh as u32*h as u32%192!=0{return Err(Error::InvalidInput);}
            let cw=(lw as u32*w as u32/256)as u16;let ch=(lh as u32*h as u32/192)as u16;
            if columns.checked_mul(cw).is_none_or(|n|n>w)||ch>h{return Err(Error::InvalidInput);}
            (cw,ch,f.width(),f.height(),h/ch)
        }else{
            if columns!=32||!matches!(mode,Mode::Vdg|Mode::Sg4|Mode::Sg8|Mode::Sg12|Mode::Sg24){return Err(Error::InvalidInput);}
            (8,12,8,12,16)
        };
        let memory=buffer.memory_mut()?;if memory.len()<mode.bytes(){return Err(Error::BufferTooSmall);}
        let blank=if font.is_none(){0x60}else if mode.pia_bits()==0{0x80}else{0};
        for b in &mut memory[..mode.bytes()]{unsafe{write_volatile(b,blank);}}
        Ok(Self{buffer,font,size:Size::new(columns,rows),cell_width:width,cell_height:height,origin_x:if matches!(columns,10|16|21){(w-columns*width)/2}else{0},font_width:fw,font_height:fh,cursor:None,policy,palette:AnsiPalette::default(),closed:false})
    }

#[doc = "PT: Operação `mode`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `mode`; arguments and return follow the signature under the type contract in the library guide."]
pub fn mode(&self)->Mode{self.buffer.mode()}

#[doc = "PT: Empresta bytes somente para leitura, incluindo o cursor visível; o guard deve continuar ativo.\n\nEN: Borrow read-only bytes, including a visible cursor; the guard must remain active."]
pub fn memory(&self)->Result<&[u8]>{Ok(self.buffer.memory()?)}

#[doc = "PT: Operação `font`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `font`; arguments and return follow the signature under the type contract in the library guide."]
pub fn font(&self)->Option<&Font<'f>>{self.font.as_ref()}

#[doc = "PT: Empresta os glifos editáveis; substituir métricas exige reconstruir o renderizador.\n\nEN: Borrow editable glyphs; replacing metrics requires rebuilding the renderer."]
pub fn font_mut(&mut self)->Option<&mut Font<'f>>{self.font.as_mut()}

#[doc = "PT: Valida a tradução das cores ANSI para as cores lógicas do modo; não cria uma paleta RGB.\n\nEN: Validate ANSI-to-logical color translation for the mode; does not create an RGB palette."]
pub fn set_palette(&mut self,p:AnsiPalette)->Result<()>{
        if p.monochrome.iter().any(|&v|v>1)||p.indexed.iter().any(|&v|v>3)||p.semigraphics.iter().any(|&v|v!=0&&!(8..16).contains(&v)){return Err(Error::InvalidInput);}self.palette=p;Ok(())
    }
    fn valid(&self,p:Position,s:Size)->bool{p.column<=self.size.columns&&p.row<=self.size.rows&&s.columns<=self.size.columns-p.column&&s.rows<=self.size.rows-p.row}
    fn toggle(&mut self,p:Position)->Result<()>{
        if self.font.is_none(){let repeat=self.mode().text_repeats();let memory=self.buffer.memory_mut()?;if memory.len()<512*repeat{return Err(Error::BufferTooSmall);}
            for y in 0..repeat{let o=(p.row as usize*repeat+y)*32+p.column as usize;unsafe{let b=memory.as_mut_ptr().add(o);write_volatile(b,read_volatile(b)^0x40);}}return Ok(());}
        fn toggle<M:VideoMode>(memory:&mut[u8],p:Position,cw:u16,ch:u16,origin:u16)->Result<()>{let mut s=Surface::<M>::from_bytes(memory)?;for x in origin+p.column*cw..origin+(p.column+1)*cw{s.toggle_pixel(x,(p.row+1)*ch-1)?;}Ok(())}
        let mode=self.mode();let memory=self.buffer.memory_mut()?;
        dispatch!(mode,toggle(memory,p,self.cell_width,self.cell_height,self.origin_x))
    }
    fn hide(&mut self)->Result<()>{if let Some(p)=self.cursor.take(){self.toggle(p)?;}Ok(())}
}
macro_rules! dispatch{($m:expr,$f:ident($($args:expr),*))=>{match $m{
    Mode::Pmode0=>$f::<Pmode0>($($args),*),Mode::Pmode1=>$f::<Pmode1>($($args),*),Mode::Pmode2=>$f::<Pmode2>($($args),*),Mode::Pmode3=>$f::<Pmode3>($($args),*),Mode::Pmode4=>$f::<Pmode4>($($args),*),
    Mode::Sg4=>$f::<Sg4>($($args),*),Mode::Sg8=>$f::<Sg8>($($args),*),Mode::Sg12=>$f::<Sg12>($($args),*),Mode::Sg24=>$f::<Sg24>($($args),*),Mode::Vdg=>Err(Error::Unsupported)
}};}
use dispatch;
impl<B:VideoMemory> CellRenderer for TextRenderer<'_,B>{
    fn capabilities(&self) -> ConsoleCapabilities { super::text_capabilities(self.font.as_ref()) }
    fn size(&self)->Size{self.size}
    fn draw_cell(&mut self,p:Position,cell:Cell)->Result<()>{
        if self.closed{return Err(Error::Closed);}if p.column>=self.size.columns||p.row>=self.size.rows{return Err(Error::InvalidInput);}
        if self.font.as_ref().is_some_and(|f|f.width()!=self.font_width||f.height()!=self.font_height){return Err(Error::InvalidInput);}
        self.hide()?;
        if self.font.is_none(){let repeats=self.mode().text_repeats();let memory=self.buffer.memory_mut()?;if memory.len()<512*repeats{return Err(Error::BufferTooSmall);}
            let code=(cell.glyph.to_ascii_uppercase()&63)|if cell.style.inverse(){0}else{0x40};
            for y in 0..repeats{unsafe{write_volatile(memory.as_mut_ptr().add((p.row as usize*repeats+y)*32+p.column as usize),code);}}return Ok(());}
        fn paint<M:VideoMode>(memory:&mut[u8],font:&Font<'_>,p:Position,c:Cell,cw:u16,ch:u16,origin:u16,palette:AnsiPalette,policy:ColorConflictPolicy)->Result<()>{
            let mut surface=Surface::<M>::from_bytes(memory)?;
            let(fg,bg)=if c.style.inverse(){(c.style.background(),c.style.foreground())}else{(c.style.foreground(),c.style.background())};
            let colors=if M::KIND==0{palette.monochrome}else if M::KIND==1{palette.indexed}else{palette.semigraphics};
            for y in 0..ch{let row=(y as u32*font.height()as u32/ch as u32)as u8;let bits=super::styled_row(font,c.glyph,row,c.style);
                for x in 0..cw{let column=(x as u32*font.width()as u32/cw as u32)as u8;
                    let on=bits&(0x80>>column)!=0;
                    surface.write_pixel(origin+p.column*cw+x,p.row*ch+y,M::Color::from_code(colors[if on{fg}else{bg}as usize]),policy)?;
                }
            }Ok(())
        }
        let mode=self.mode();let memory=self.buffer.memory_mut()?;let font=self.font.as_ref().unwrap();
        dispatch!(mode,paint(memory,font,p,cell,self.cell_width,self.cell_height,self.origin_x,self.palette,self.policy))
    }
    fn copy_cells(&mut self,from:Position,size:Size,to:Position)->Result<()>{
        if self.closed{return Err(Error::Closed);}if !self.valid(from,size)||!self.valid(to,size){return Err(Error::InvalidInput);}self.hide()?;
        if self.font.is_none(){let repeat=self.mode().text_repeats();let rows=size.rows as usize*repeat;let memory=self.buffer.memory_mut()?;if memory.len()<512*repeat{return Err(Error::BufferTooSmall);}
            for j in 0..rows{let y=if to.row>from.row{rows-1-j}else{j};for i in 0..size.columns as usize{let x=if to.column>from.column{size.columns as usize-1-i}else{i};unsafe{let b=read_volatile(memory.as_ptr().add((from.row as usize*repeat+y)*32+from.column as usize+x));write_volatile(memory.as_mut_ptr().add((to.row as usize*repeat+y)*32+to.column as usize+x),b);}}}return Ok(());}
        fn copy<M:VideoMode>(memory:&mut[u8],from:Position,size:Size,to:Position,cw:u16,ch:u16,origin:u16,policy:ColorConflictPolicy)->Result<()>{
            let mut surface=Surface::<M>::from_bytes(memory)?;surface.copy_within((origin+from.column*cw,from.row*ch),(size.columns*cw,size.rows*ch),(origin+to.column*cw,to.row*ch),policy)?;Ok(())}
        let mode=self.mode();let memory=self.buffer.memory_mut()?;
        dispatch!(mode,copy(memory,from,size,to,self.cell_width,self.cell_height,self.origin_x,self.policy))
    }
    fn cursor(&mut self,p:Option<Position>)->Result<()>{if self.closed{return Err(Error::Closed);}if p.is_some_and(|p|p.column>=self.size.columns||p.row>=self.size.rows){return Err(Error::InvalidInput);}self.hide()?;if let Some(p)=p{self.toggle(p)?;self.cursor=Some(p);}Ok(())}
    fn close(&mut self)->Result<()>{if self.closed{return Ok(());}let hidden=self.hide();self.closed=true;let close=self.buffer.close().map_err(Error::from);hidden.and(close)}
}
impl<B:VideoMemory> Drop for TextRenderer<'_,B>{fn drop(&mut self){let _=self.close();}}
