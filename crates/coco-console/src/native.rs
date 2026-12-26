//! PT: Renderização VDG sem dependência gráfica. EN: VDG rendering without a graphics dependency.
use crate::{Cell,CellRenderer,ConsoleCapabilities,Error,Position,Result,Size};
use core::ptr::{read_volatile,write_volatile};
/// PT: Aproxima Latin-1 no alfabeto maiúsculo do VDG nativo; não cria glifos.
/// EN: Approximate Latin-1 using native VDG uppercase; does not synthesize glyphs.
pub fn vdg_glyph(glyph:u8)->u8{match glyph{192..=197|224..=229=>b'A',199|231=>b'C',200..=203|232..=235=>b'E',204..=207|236..=239=>b'I',210..=214|242..=246=>b'O',217..=220|249..=252=>b'U',_=>glyph.to_ascii_uppercase()}}
/// PT: Memória de texto emprestada do proprietário. EN: Text memory borrowed from its owner.
pub trait TextMemory{
    fn bytes(&self)->Result<&[u8]>;
    fn bytes_mut(&mut self)->Result<&mut[u8]>;
    fn close(&mut self)->Result<()>{Ok(())}
}
impl TextMemory for &mut[u8]{fn bytes(&self)->Result<&[u8]>{Ok(self)}fn bytes_mut(&mut self)->Result<&mut[u8]>{Ok(self)}}
#[cfg(all(feature="video",target_arch="mc6809",not(target_os="os9")))]
impl TextMemory for coco_video::hdb::DoubleBuffer<'_> {
    fn bytes(&self) -> Result<&[u8]> { Ok(coco_video::VideoMemory::memory(self)?) }
    fn bytes_mut(&mut self) -> Result<&mut [u8]> { Ok(coco_video::VideoMemory::memory_mut(self)?) }
    fn close(&mut self) -> Result<()> { Ok(coco_video::VideoMemory::close(self)?) }
}
/// PT: Console VDG 32×16, com glifos do hardware. EN: Hardware-glyph 32×16 VDG console.
pub struct NativeVdgRenderer<B:TextMemory>{buffer:B,cursor:Option<Position>,closed:bool,reverse:bool}
impl<B:TextMemory> NativeVdgRenderer<B>{
    /// PT: Valida e limpa a tela de texto. EN: Validate and clear the text screen.
    pub fn new(mut buffer:B)->Result<Self>{
        if buffer.bytes()?.len()<512{return Err(Error::BufferTooSmall);}
        for b in &mut buffer.bytes_mut()?[..512]{unsafe{write_volatile(b,0x60);}}
        Ok(Self{buffer,cursor:None,closed:false,reverse:false})
    }
    /// PT: Vídeo inverso global, mantendo os atributos por célula.
    /// EN: Global inverse video while retaining per-cell attributes.
    pub fn set_reverse_video(&mut self,reverse:bool)->Result<()>{
        if self.closed{return Err(Error::Closed);}self.hide()?;
        if self.reverse!=reverse{
            let bytes=self.buffer.bytes_mut()?;if bytes.len()<512{return Err(Error::BufferTooSmall);}
            for b in &mut bytes[..512]{unsafe{let value=read_volatile(b);write_volatile(b,if value&0x80!=0{value^15}else{value^0x40});}}
            self.reverse=reverse;
        }Ok(())
    }
    pub fn memory(&self)->Result<&[u8]>{self.buffer.bytes()}
    /// Get the buffer owner for presentation after drawing.
    pub fn buffer_mut(&mut self)->&mut B{&mut self.buffer}
    pub fn buffer(&self)->&B{&self.buffer}
    /// Set the drawing state of an already-painted page without modifying pixels.
    /// Use only when the caller knows the current page's actual inverse state.
    pub fn use_page_reverse_state(&mut self,reverse:bool)->Result<()>{
        if self.closed{return Err(Error::Closed);}
        self.hide()?;
        self.reverse=reverse;
        Ok(())
    }
    fn hide(&mut self)->Result<()>{if let Some(p)=self.cursor.take(){let memory=self.buffer.bytes_mut()?;if memory.len()<512{return Err(Error::BufferTooSmall);}
        let b=&mut memory[p.row as usize*32+p.column as usize];unsafe{write_volatile(b,read_volatile(b)^0x40);}}Ok(())}
    /// PT: Byte VDG raw, para molduras nativas fora da interpretação de texto.
    /// EN: Raw VDG byte for native borders outside text interpretation.
    pub fn write_raw_cell(&mut self,p:Position,code:u8)->Result<()>{
        if self.closed{return Err(Error::Closed);}if p.column>=32||p.row>=16{return Err(Error::InvalidInput);}
        self.hide()?;let bytes=self.buffer.bytes_mut()?;if bytes.len()<512{return Err(Error::BufferTooSmall);}
        unsafe{write_volatile(bytes.as_mut_ptr().add(p.row as usize*32+p.column as usize),code);}Ok(())
    }
    fn valid(p:Position,size:Size)->bool{p.column<=32&&p.row<=16&&size.columns<=32-p.column&&size.rows<=16-p.row}
}
impl<B:TextMemory> CellRenderer for NativeVdgRenderer<B>{
    fn capabilities(&self) -> ConsoleCapabilities { ConsoleCapabilities::NATIVE_GLYPHS }
    fn size(&self)->Size{Size::new(32,16)}
    fn draw_cell(&mut self,p:Position,c:Cell)->Result<()>{
        if self.closed{return Err(Error::Closed);}if p.column>=32||p.row>=16{return Err(Error::InvalidInput);}self.hide()?;
        let code=(vdg_glyph(c.glyph)&63)|if c.style.inverse()^self.reverse{0}else{0x40};
        let bytes=self.buffer.bytes_mut()?;if bytes.len()<512{return Err(Error::BufferTooSmall);}
        unsafe{write_volatile(bytes.as_mut_ptr().add(p.row as usize*32+p.column as usize),code);}Ok(())
    }
    fn fill(&mut self,c:Cell)->Result<()>{
        if self.closed{return Err(Error::Closed);}self.hide()?;
        let code=(vdg_glyph(c.glyph)&63)|if c.style.inverse()^self.reverse{0}else{0x40};
        let bytes=self.buffer.bytes_mut()?;if bytes.len()<512{return Err(Error::BufferTooSmall);}
        for byte in &mut bytes[..512]{unsafe{write_volatile(byte,code);}}Ok(())
    }
    fn copy_cells(&mut self,from:Position,size:Size,to:Position)->Result<()>{
        if self.closed{return Err(Error::Closed);}if !Self::valid(from,size)||!Self::valid(to,size){return Err(Error::InvalidInput);}self.hide()?;
        let b=self.buffer.bytes_mut()?;if b.len()<512{return Err(Error::BufferTooSmall);}
        for j in 0..size.rows{let y=if to.row>from.row{size.rows-1-j}else{j};for i in 0..size.columns{let x=if to.column>from.column{size.columns-1-i}else{i};unsafe{let v=read_volatile(b.as_ptr().add((from.row+y)as usize*32+(from.column+x)as usize));write_volatile(b.as_mut_ptr().add((to.row+y)as usize*32+(to.column+x)as usize),v);}}}Ok(())
    }
    fn cursor(&mut self,p:Option<Position>)->Result<()>{
        if self.closed{return Err(Error::Closed);}if p.is_some_and(|p|p.column>=32||p.row>=16){return Err(Error::InvalidInput);}self.hide()?;
        if let Some(p)=p{let memory=self.buffer.bytes_mut()?;if memory.len()<512{return Err(Error::BufferTooSmall);}
        let b=&mut memory[p.row as usize*32+p.column as usize];unsafe{write_volatile(b,read_volatile(b)^0x40);}self.cursor=Some(p);}Ok(())
    }
    fn close(&mut self)->Result<()>{if !self.closed{let hidden=self.hide();self.closed=true;let closed=self.buffer.close();hidden.and(closed)}else{Ok(())}}
}
impl<B:TextMemory> Drop for NativeVdgRenderer<B>{fn drop(&mut self){let _=self.close();}}
