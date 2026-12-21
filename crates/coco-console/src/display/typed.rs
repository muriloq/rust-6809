//! PT: Renderizador bitmap tipado para código vinculado pequeno.
//! EN: Typed bitmap renderer for a small linked image.
use crate::{Cell,CellRenderer,ConsoleCapabilities,Error,Position,Result,Size};
use coco_graphics::{*,font::Font};
use coco_video::VideoMemory;
use super::bitmap::AnsiPalette;
use core::ptr::{read_volatile,write_volatile};
/// PT: Texto sobre memória de vídeo ou RAM. EN: Text over video memory or ordinary RAM.
pub struct BitmapRenderer<'f,M:VideoMode,B:VideoMemory>{buffer:B,font:Option<Font<'f>>,size:Size,cell_width:u16,cell_height:u16,origin_x:u16,font_width:u8,font_height:u8,cursor:Option<Position>,policy:ColorConflictPolicy,palette:AnsiPalette,closed:bool,_mode:core::marker::PhantomData<M>}
impl<'f,M:VideoMode,B:VideoMemory> BitmapRenderer<'f,M,B>{
    /// PT: Política SG obrigatória; tamanhos de fonte são corrigidos para 4:3.
    /// EN: Explicit SG policy; font sizes are corrected for 4:3.
    pub fn from_video(mut buffer:B,font:Font<'f>,columns:u16,policy:ColorConflictPolicy)->Result<Self>{
        if buffer.mode()!=M::MODE{return Err(Error::InvalidInput);}
        let font=Some(font);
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
        Ok(Self{buffer,font,size:Size::new(columns,rows),cell_width:width,cell_height:height,origin_x:if matches!(columns,10|16|21){(w-columns*width)/2}else{0},font_width:fw,font_height:fh,cursor:None,policy,palette:AnsiPalette::default(),closed:false,_mode:core::marker::PhantomData})
    }

#[doc = "PT: Operação `mode`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `mode`; arguments and return follow the signature under the type contract in the library guide."]
pub fn mode(&self)->Mode{self.buffer.mode()}
    /// PT: Seleciona o conjunto de cores do driver. EN: Select the driver's color set.
    pub fn set_color_set(&mut self,set:coco_video::ColorSet)->Result<()>{
        if self.closed{return Err(Error::Closed);}self.buffer.set_color_set(set)?;Ok(())
    }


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
    /// PT: Define a cor de fundo ANSI 0 e a tinta ANSI 1–7.
    /// EN: Set ANSI background slot 0 and foreground slots 1–7.
    pub fn set_text_colors(&mut self,foreground:M::Color,background:M::Color)->Result<()>{
        if self.closed{return Err(Error::Closed);}
        let colors=if M::KIND==0{&mut self.palette.monochrome}else if M::KIND==1{&mut self.palette.indexed}else{&mut self.palette.semigraphics};
        for color in colors.iter_mut(){*color=foreground.code();}colors[0]=background.code();Ok(())
    }
    fn valid(&self,p:Position,s:Size)->bool{p.column<=self.size.columns&&p.row<=self.size.rows&&s.columns<=self.size.columns-p.column&&s.rows<=self.size.rows-p.row}
    fn toggle(&mut self,p:Position)->Result<()>{
        if self.font.is_none(){let repeat=self.mode().text_repeats();let memory=self.buffer.memory_mut()?;if memory.len()<512*repeat{return Err(Error::BufferTooSmall);}
            for y in 0..repeat{let o=(p.row as usize*repeat+y)*32+p.column as usize;unsafe{let b=memory.as_mut_ptr().add(o);write_volatile(b,read_volatile(b)^0x40);}}return Ok(());}
        fn toggle<K:VideoMode>(memory:&mut[u8],p:Position,cw:u16,ch:u16,origin:u16)->Result<()>{let mut s=Surface::<K>::from_bytes(memory)?;for x in origin+p.column*cw..origin+(p.column+1)*cw{s.toggle_pixel(x,(p.row+1)*ch-1)?;}Ok(())}
        let memory=self.buffer.memory_mut()?;
        toggle::<M>(memory,p,self.cell_width,self.cell_height,self.origin_x)
    }
    fn hide(&mut self)->Result<()>{if let Some(p)=self.cursor.take(){self.toggle(p)?;}Ok(())}
}
impl<M:VideoMode,B:VideoMemory> CellRenderer for BitmapRenderer<'_,M,B>{
    fn capabilities(&self) -> ConsoleCapabilities { super::text_capabilities(self.font.as_ref()) }
    fn size(&self)->Size{self.size}
    fn draw_cell(&mut self,p:Position,cell:Cell)->Result<()>{
        if self.closed{return Err(Error::Closed);}if p.column>=self.size.columns||p.row>=self.size.rows{return Err(Error::InvalidInput);}
        if self.font.as_ref().is_some_and(|f|f.width()!=self.font_width||f.height()!=self.font_height){return Err(Error::InvalidInput);}
        self.hide()?;
        if self.font.is_none(){let repeats=self.mode().text_repeats();let memory=self.buffer.memory_mut()?;if memory.len()<512*repeats{return Err(Error::BufferTooSmall);}
            let code=(cell.glyph.to_ascii_uppercase()&63)|if cell.style.inverse(){0}else{0x40};
            for y in 0..repeats{unsafe{write_volatile(memory.as_mut_ptr().add((p.row as usize*repeats+y)*32+p.column as usize),code);}}return Ok(());}
        fn paint<K:VideoMode>(memory:&mut[u8],font:&Font<'_>,p:Position,c:Cell,cw:u16,ch:u16,origin:u16,palette:AnsiPalette,policy:ColorConflictPolicy)->Result<()>{
            let(fg,bg)=if c.style.inverse(){(c.style.background(),c.style.foreground())}else{(c.style.foreground(),c.style.background())};
            let colors=if K::KIND==0{palette.monochrome}else if K::KIND==1{palette.indexed}else{palette.semigraphics};
            if K::KIND==0{
                // Native monochrome modes keep the font's horizontal dot
                // size. Paint whole row bytes; only PMODE 2 doubles rows.
                if memory.len()<K::BUFFER_BYTES{return Err(Error::BufferTooSmall);}
                let x=origin+p.column*cw;let shift=(x&7)as u8;
                let mask=255u8<<(8-font.width());let first_mask=mask>>shift;
                let mut offset=p.row as usize*ch as usize*(K::WIDTH as usize/8)+x as usize/8;
                for y in 0..ch{
                    let row=if K::WIDTH==128&&K::HEIGHT==192{(y/2)as u8}else{y as u8};
                    let bits=super::styled_row(font,c.glyph,row,c.style);
                    let ink=bits&mask;
                    let value=(if colors[fg as usize]!=0{ink}else{0})|(if colors[bg as usize]!=0{mask&!ink}else{0});
                    unsafe{
                        let dest=memory.as_mut_ptr().add(offset);
                        let first=value>>shift;
                        write_volatile(dest,if first_mask==255{first}else{(read_volatile(dest)&!first_mask)|first});
                        if shift+font.width()>8{
                            let next_mask=mask<<(8-shift);let next=value<<(8-shift);
                            write_volatile(dest.add(1),(read_volatile(dest.add(1))&!next_mask)|next);
                        }
                    }
                    offset+=K::WIDTH as usize/8;
                }
                return Ok(());
            }
            if K::KIND==1{
                if memory.len()<K::BUFFER_BYTES{return Err(Error::BufferTooSmall);}
                const EXPAND:[u8;16]=[0,3,12,15,48,51,60,63,192,195,204,207,240,243,252,255];
                let left=origin+p.column*cw;let top=p.row*ch;
                let foreground=colors[fg as usize]*85;let background=colors[bg as usize]*85;
                for y in 0..ch{
                    let row=if K::HEIGHT==192{(y/2)as u8}else{y as u8};let bits=super::styled_row(font,c.glyph,row,c.style);
                    let mut at=0u8;
                    while at<font.width(){
                        let x=left+at as u16;let phase=(x&3)as u8;let count=(4-phase).min(font.width()-at);let shift=phase*2;
                        let mask=(255u8>>shift)&(255u8<<((4-phase-count)*2));
                        let ink=EXPAND[((bits<<at)>>4)as usize]>>shift;
                        let value=(((foreground^background)&ink)^background)&mask;
                        unsafe{let dest=memory.as_mut_ptr().add((top+y)as usize*(K::WIDTH as usize/4)+x as usize/4);write_volatile(dest,if mask==255{value}else{(read_volatile(dest)&!mask)|value});}
                        at+=count;
                    }
                }return Ok(());
            }
            if K::KIND==3{
                if memory.len()<K::BUFFER_BYTES{return Err(Error::BufferTooSmall);}
                let left=origin+p.column*cw;let top=p.row*ch;
                for y in 0..ch{
                    let row=if K::HEIGHT==192{(y/4)as u8}else if K::HEIGHT==96{(y/2)as u8}else{(y*3/4)as u8};
                    let bits=super::styled_row(font,c.glyph,row,c.style);
                    let mut offset=(top+y)as usize*32+left as usize/2;
                    let mut mask=if left&1==0{10}else{5};
                    for x in 0..font.width(){
                        let code=colors[if bits&(128>>x)!=0{fg}else{bg}as usize];
                        unsafe{
                            let dest=memory.as_mut_ptr().add(offset);let old=read_volatile(dest);
                            let value=if code==0{let bits=old&15&!mask;if bits==0{0x80}else{(old&0xf0)|bits}}
                            else{
                                let wanted=(code&7)<<4;let others=old&15&!mask;
                                if others!=0&&old&0x70!=wanted&&policy==ColorConflictPolicy::RejectConflict{return Err(coco_graphics::Error::ColorConflict.into());}
                                let ink=if policy==ColorConflictPolicy::PreserveGroupColor&&old&15!=0{old&0x70}else{wanted};
                                0x80|ink|(old&15)|mask
                            };
                            write_volatile(dest,value);
                        }
                        if mask==5{offset+=1;mask=10;}else{mask=5;}
                    }
                }return Ok(());
            }
            let mut surface=Surface::<K>::from_bytes(memory)?;
            for y in 0..ch{let row=(y as u32*font.height()as u32/ch as u32)as u8;let bits=super::styled_row(font,c.glyph,row,c.style);
                for x in 0..cw{let column=(x as u32*font.width()as u32/cw as u32)as u8;
                    let on=bits&(0x80>>column)!=0;
                    surface.write_pixel(origin+p.column*cw+x,p.row*ch+y,K::Color::from_code(colors[if on{fg}else{bg}as usize]),policy)?;
                }
            }Ok(())
        }
        let memory=self.buffer.memory_mut()?;let font=self.font.as_ref().unwrap();
        paint::<M>(memory,font,p,cell,self.cell_width,self.cell_height,self.origin_x,self.palette,self.policy)
    }
    fn fill(&mut self,cell:Cell)->Result<()>{
        if self.closed{return Err(Error::Closed);}
        if self.font.as_ref().is_some_and(|f|f.width()!=self.font_width||f.height()!=self.font_height){return Err(Error::InvalidInput);}
        self.hide()?;
        if (M::KIND<2||M::KIND==3&&self.policy==ColorConflictPolicy::RecolorGroup)&&!cell.style.underline()&&!cell.style.dashed_underline(){
            if let Some(font)=&self.font{
                // Fonts are editable: test the actual glyph, never assume
                // that the space code has no ink. Inverse uses foreground.
                if (0..font.height()).all(|row|font.row(cell.glyph,row)==0){
                    let background=if cell.style.inverse(){cell.style.foreground()}else{cell.style.background()};
                    let colors=if M::KIND==0{self.palette.monochrome}else if M::KIND==1{self.palette.indexed}else{self.palette.semigraphics};
                    let code=colors[background as usize];
                    let value=if M::KIND==0{if code==0{0}else{255}}else if M::KIND==1{code*85}else if code==0{0x80}else{0x8f|((code&7)<<4)};
                    let memory=self.buffer.memory_mut()?;
                    if memory.len()<M::BUFFER_BYTES{return Err(Error::BufferTooSmall);}
                    let start=self.origin_x;let end=start+self.size.columns*self.cell_width;
                    let group=if M::KIND==0{8}else if M::KIND==1{4}else{2};let scale=if M::KIND==1{2}else{1};
                    let first=start as usize/group;let last=(end as usize-1)/group;
                    let(left,right)=if M::KIND==3{(if start&1!=0{5}else{15},if end&1!=0{10}else{15})}
                     else{(255u8>>((start as usize%group)*scale),if end as usize%group==0{255}else{255u8<<((group-end as usize%group)*scale)})};
                    for y in 0..self.size.rows*self.cell_height{
                        for byte in first..=last{
                            let full=if M::KIND==3{15}else{255};let mask=(if byte==first{left}else{full})&(if byte==last{right}else{full});
                            unsafe{let p=memory.as_mut_ptr().add(y as usize*(M::WIDTH as usize/group)+byte);
                                let result=if M::KIND==3{
                                    let old=read_volatile(p);let bits=(old&15&!mask)|(value&mask);
                                    if bits==0{0x80}else if value&mask==0{(old&0xf0)|bits}else{(value&0xf0)|bits}
                                }else if mask==255{value}else{(read_volatile(p)&!mask)|(value&mask)};
                                write_volatile(p,result);
                            }
                        }
                    }
                    return Ok(());
                }
            }
        }
        for row in 0..self.size.rows{for column in 0..self.size.columns{self.draw_cell(Position::new(column,row),cell)?;}}
        Ok(())
    }
    fn copy_cells(&mut self,from:Position,size:Size,to:Position)->Result<()>{
        if self.closed{return Err(Error::Closed);}if !self.valid(from,size)||!self.valid(to,size){return Err(Error::InvalidInput);}self.hide()?;
        if self.font.is_none(){let repeat=self.mode().text_repeats();let rows=size.rows as usize*repeat;let memory=self.buffer.memory_mut()?;if memory.len()<512*repeat{return Err(Error::BufferTooSmall);}
            for j in 0..rows{let y=if to.row>from.row{rows-1-j}else{j};for i in 0..size.columns as usize{let x=if to.column>from.column{size.columns as usize-1-i}else{i};unsafe{let b=read_volatile(memory.as_ptr().add((from.row as usize*repeat+y)*32+from.column as usize+x));write_volatile(memory.as_mut_ptr().add((to.row as usize*repeat+y)*32+to.column as usize+x),b);}}}return Ok(());}
        fn copy<K:VideoMode>(memory:&mut[u8],from:Position,size:Size,to:Position,cw:u16,ch:u16,origin:u16,policy:ColorConflictPolicy)->Result<()>{
            let mut surface=Surface::<K>::from_bytes(memory)?;surface.copy_within((origin+from.column*cw,from.row*ch),(size.columns*cw,size.rows*ch),(origin+to.column*cw,to.row*ch),policy)?;Ok(())}
        let memory=self.buffer.memory_mut()?;
        copy::<M>(memory,from,size,to,self.cell_width,self.cell_height,self.origin_x,self.policy)
    }
    fn cursor(&mut self,p:Option<Position>)->Result<()>{if self.closed{return Err(Error::Closed);}if p.is_some_and(|p|p.column>=self.size.columns||p.row>=self.size.rows){return Err(Error::InvalidInput);}self.hide()?;if let Some(p)=p{self.toggle(p)?;self.cursor=Some(p);}Ok(())}
    fn close(&mut self)->Result<()>{if self.closed{return Ok(());}let hidden=self.hide();self.closed=true;let close=self.buffer.close().map_err(Error::from);hidden.and(close)}
}
impl<M:VideoMode,B:VideoMemory> Drop for BitmapRenderer<'_,M,B>{fn drop(&mut self){let _=self.close();}}
