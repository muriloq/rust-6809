use crate::{Cell,CellRenderer,ConsoleCapabilities,Error,Position,Result,Size};
use coco_video::{Mode,MemoryBuffer,VideoMemory};
use core::ptr::{read_volatile,write_volatile};
/// PT: Glifos VDG em texto ou SG, sem kernels bitmap. EN: VDG glyphs in text/SG without bitmap kernels.
pub struct NativeGlyphRenderer<B:VideoMemory>{buffer:B,repeats:usize,cursor:Option<Position>,closed:bool}
impl<'a>NativeGlyphRenderer<MemoryBuffer<'a>>{
 pub fn native(mode:Mode,memory:&'a mut[u8])->Result<Self>{Self::from_video(MemoryBuffer::new(mode,memory)?)}
}
impl<B:VideoMemory>NativeGlyphRenderer<B>{
 pub fn from_video(mut buffer:B)->Result<Self>{
  if !matches!(buffer.mode(),Mode::Vdg|Mode::Sg4|Mode::Sg8|Mode::Sg12|Mode::Sg24){return Err(Error::InvalidInput);}
  let repeats=buffer.mode().text_repeats();
  if buffer.memory()?.len()<512*repeats{return Err(Error::BufferTooSmall);}
  for b in &mut buffer.memory_mut()?[..512*repeats]{unsafe{write_volatile(b,0x60);}}
  Ok(Self{buffer,repeats,cursor:None,closed:false})
 }

#[doc = "PT: Empresta bytes somente para leitura, incluindo o cursor visível; o guard deve continuar ativo.\n\nEN: Borrow read-only bytes, including a visible cursor; the guard must remain active."]
pub fn memory(&self)->Result<&[u8]>{Ok(self.buffer.memory()?)}
 fn hide(&mut self)->Result<()>{if let Some(p)=self.cursor.take(){self.toggle(p)?;}Ok(())}
 fn toggle(&mut self,p:Position)->Result<()>{let memory=self.buffer.memory_mut()?;if memory.len()<512*self.repeats{return Err(Error::BufferTooSmall);}for y in 0..self.repeats{let i=(p.row as usize*self.repeats+y)*32+p.column as usize;unsafe{let b=memory.as_mut_ptr().add(i);write_volatile(b,read_volatile(b)^0x40);}}Ok(())}
 fn valid(p:Position,s:Size)->bool{p.column<=32&&p.row<=16&&s.columns<=32-p.column&&s.rows<=16-p.row}
}
impl<B:VideoMemory>CellRenderer for NativeGlyphRenderer<B>{
 fn capabilities(&self) -> ConsoleCapabilities { ConsoleCapabilities::NATIVE_GLYPHS }
 fn size(&self)->Size{Size::new(32,16)}
 fn draw_cell(&mut self,p:Position,c:Cell)->Result<()>{
  if self.closed{return Err(Error::Closed);}if p.column>=32||p.row>=16{return Err(Error::InvalidInput);}self.hide()?;
  let code=(c.glyph.to_ascii_uppercase()&63)|if c.style.inverse(){0}else{0x40};let memory=self.buffer.memory_mut()?;if memory.len()<512*self.repeats{return Err(Error::BufferTooSmall);}
  for y in 0..self.repeats{unsafe{write_volatile(memory.as_mut_ptr().add((p.row as usize*self.repeats+y)*32+p.column as usize),code);}}Ok(())
 }
 fn copy_cells(&mut self,from:Position,size:Size,to:Position)->Result<()>{
  if self.closed{return Err(Error::Closed);}if !Self::valid(from,size)||!Self::valid(to,size){return Err(Error::InvalidInput);}self.hide()?;
  let memory=self.buffer.memory_mut()?;if memory.len()<512*self.repeats{return Err(Error::BufferTooSmall);}let rows=size.rows as usize*self.repeats;
  for j in 0..rows{let y=if to.row>from.row{rows-1-j}else{j};for i in 0..size.columns as usize{let x=if to.column>from.column{size.columns as usize-1-i}else{i};unsafe{let v=read_volatile(memory.as_ptr().add((from.row as usize*self.repeats+y)*32+from.column as usize+x));write_volatile(memory.as_mut_ptr().add((to.row as usize*self.repeats+y)*32+to.column as usize+x),v);}}}Ok(())
 }
 fn cursor(&mut self,p:Option<Position>)->Result<()>{if self.closed{return Err(Error::Closed);}if p.is_some_and(|p|p.column>=32||p.row>=16){return Err(Error::InvalidInput);}self.hide()?;if let Some(p)=p{self.toggle(p)?;self.cursor=Some(p);}Ok(())}
 fn close(&mut self)->Result<()>{if self.closed{return Ok(());}let hidden=self.hide();self.closed=true;let close=self.buffer.close().map_err(Error::from);hidden.and(close)}
}
impl<B:VideoMemory>Drop for NativeGlyphRenderer<B>{fn drop(&mut self){let _=self.close();}}
