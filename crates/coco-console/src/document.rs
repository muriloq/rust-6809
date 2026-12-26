//! PT: Texto emprestado, janela e word wrap sem copiar ou descartar a fonte.
//! EN: Borrowed text, viewport and word wrapping without copying or discarding source.
use crate::{Cell,CellRenderer,Error,Position,Result,Size,Style};
const fn char_count(text:&str)->u16{let bytes=text.as_bytes();let mut at=0;let mut count=0u16;while at<bytes.len(){if bytes[at]&0xc0!=0x80{count=count.saturating_add(1);}at+=1;}count}
/// PT: Uma linha original e seu atributo. EN: An original line and its style.
#[derive(Clone,Copy)]
pub struct TextLine<'a>{text:&'a str,pub style:Style,pub wrap:bool,pan:bool,columns:u16}
impl<'a> TextLine<'a>{
    /// PT: Texto original sem cópia. EN: Original text without copying.
    pub const fn text(&self)->&'a str{self.text}
    /// PT: Linha que pode quebrar por palavras. EN: Word-wrappable line.
    pub const fn new(text:&'a str,style:Style)->Self{Self{text,style,wrap:true,pan:true,columns:char_count(text)}}
    /// PT: Bloco literal; W nunca o reorganiza. EN: Literal block; W never reflows it.
    pub const fn verbatim(text:&'a str,style:Style)->Self{Self{text,style,wrap:false,pan:true,columns:char_count(text)}}
    /// A wrappable line that remains at the left when the viewport pans.
    pub const fn stationary(text:&'a str,style:Style)->Self{
        Self{text,style,wrap:true,pan:false,columns:char_count(text)}
    }
}
/// PT: Trecho visual referenciando os bytes originais. EN: Visual span borrowing original bytes.
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub struct TextSpan<'a>{pub text:&'a str,pub line:u16,pub column:u16,pub style:Style,pub columns:u16}

/// Reflow paragraphs as left-aligned Latin-1 rows for a pre-rendered viewport.
/// ASCII whitespace collapses to a single space and empty paragraphs are
/// skipped. Long words continue onto the next row. The sink owns row storage.
pub fn wrap_normalized_rows<const WIDTH: usize, E>(
    paragraphs: &[&str],
    mut emit: impl FnMut([u8; WIDTH]) -> core::result::Result<(), E>,
) -> core::result::Result<(), E> {
    for paragraph in paragraphs {
        wrap_normalized_parts("", paragraph, &mut emit)?;
    }
    Ok(())
}

// Share the wrapping loop between ordinary and numbered paragraphs. The
// callback is dynamic only once per emitted row, avoiding duplicated parsers
// for each iterator/closure type on the memory-constrained target.
#[inline(never)]
fn wrap_normalized_parts<const WIDTH: usize, E>(
    prefix: &str, text: &str,
    emit: &mut dyn FnMut([u8; WIDTH]) -> core::result::Result<(), E>,
) -> core::result::Result<(), E> {
    const { assert!(WIDTH > 0); }
    let mut row = [b' '; WIDTH];
    let mut used = 0;
    for word in core::iter::once(prefix).chain(text.split_ascii_whitespace()) {
        if used > 0 && word.chars().count() >= WIDTH - used {
            emit(row)?;
            row = [b' '; WIDTH];
            used = 0;
        }
        if used > 0 { used += 1; }
        for character in word.chars() {
            if used == WIDTH {
                emit(row)?;
                row = [b' '; WIDTH];
                used = 0;
            }
            row[used] = if (32..=255).contains(&(character as u32)) { character as u8 } else { b'?' };
            used += 1;
        }
    }
    if used > 0 { emit(row)?; }
    Ok(())
}

/// Wrap a body and numbered choices, preserving the normalized-row rules.
/// Prefixes use a stack buffer; choices are borrowed and never formatted into
/// allocated strings. Each choice starts a fresh paragraph, including empty text.
#[inline(never)]
pub fn wrap_numbered_rows<'a, const WIDTH: usize, E>(
    body: &str,
    choices: impl IntoIterator<Item = &'a str>,
    mut emit: impl FnMut([u8; WIDTH]) -> core::result::Result<(), E>,
) -> core::result::Result<(), E> {
    wrap_normalized_parts("", body, &mut emit)?;
    for (index, text) in choices.into_iter().enumerate() {
        // Three decimal digits per byte exceeds usize's decimal width.
        let mut prefix = [0u8; 3 * core::mem::size_of::<usize>() + 3];
        let mut at = prefix.len() - 1;
        prefix[at] = b']';
        let mut number = index + 1;
        loop {
            at -= 1;
            prefix[at] = b'0' + (number % 10) as u8;
            number /= 10;
            if number == 0 { break; }
        }
        at -= 1;
        prefix[at] = b'[';
        // Every byte written above is ASCII.
        let prefix = core::str::from_utf8(&prefix[at..]).unwrap();
        wrap_normalized_parts(prefix, text, &mut emit)?;
    }
    Ok(())
}

struct Spans<'a,'b>{lines:&'b[TextLine<'a>],width:u16,wrap:bool,line:usize,start:usize,column:u16}
impl<'a> Iterator for Spans<'a,'_>{
 type Item=TextSpan<'a>;
 fn next(&mut self)->Option<Self::Item>{
  let source=self.lines.get(self.line)?;let rest=&source.text[self.start..];
  let mut end=rest.len();let mut next=end;let mut cells=0u16;
  if self.wrap&&source.wrap{
   for (at,ch)in rest.char_indices(){if cells==self.width{end=at;next=at;break;}let _=ch;cells+=1;}
   if end<rest.len(){
    if rest.as_bytes()[end]!=b' '{if let Some(space)=rest[..end].rfind(' '){if space>0{end=space;next=space+1;}}}
    while next<rest.len()&&rest.as_bytes()[next]==b' '{next+=1;}
   }
  }
  let columns=if end==rest.len(){source.columns-self.column}else{char_count(&rest[..end])};
  let result=TextSpan{text:&rest[..end],line:self.line as u16,column:self.column,style:source.style,columns};
  if next==rest.len(){self.line+=1;self.start=0;self.column=0;}
  else{self.column=self.column.saturating_add(char_count(&rest[..next]));self.start+=next;}
  Some(result)
 }
}
/// PT: Estado de uma linha do cache. EN: One cached row's style and occupied columns.
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub struct LineState{key:u16,start:u16,end:u16}
impl LineState{/// PT: Entrada inválida do cache. EN: Invalid cache entry.
 pub const EMPTY:Self=Self{key:0,start:u16::MAX,end:0};
 /// PT: Estado após preencher com Cell::BLANK. EN: State after filling Cell::BLANK.
 pub const BLANK:Self=Self{key:7<<8,start:0,end:0};}
/// PT: Janela centralizada com fonte original retida pelo chamador; sem heap.
/// EN: Centered viewport whose source remains owned by the caller; no heap.
pub struct DocumentView<'a,'b>{lines:&'b[TextLine<'a>],size:Size,x:u16,y:u16,unwrapped_x:u16,wrap:bool,total:u16,width:u16,anchor:Position}
impl<'a,'b> DocumentView<'a,'b>{
 /// PT: Valida dimensões e comprimento representável. EN: Validate dimensions and representable lengths.
 pub fn new(lines:&'b[TextLine<'a>],size:Size)->Result<Self>{
  size.cells()?;
  if lines.len()>u16::MAX as usize||lines.iter().any(|l|l.text.len()>u16::MAX as usize){return Err(Error::InvalidInput);}
  let width=lines.iter().filter(|l|l.pan).map(|l|l.columns).max().unwrap_or(0);
  Ok(Self{lines,size,x:0,y:0,unwrapped_x:0,wrap:false,total:lines.len()as u16,width,anchor:Position::default()})
 }
 fn spans(&self)->Spans<'a,'b>{Spans{lines:self.lines,width:self.size.columns,wrap:self.wrap,line:0,start:0,column:0}}
 /// PT: Dimensões visíveis. EN: Visible dimensions.
 pub fn size(&self)->Size{self.size}
 /// PT: Posição da janela em linhas visuais. EN: Viewport position in visual rows.
 pub fn position(&self)->Position{Position::new(self.x,self.y)}
 /// PT: Estado do word wrap. EN: Word-wrap state.
 pub fn word_wrap(&self)->bool{self.wrap}
 /// PT: Quantidade de linhas visuais, limitada a 65535. EN: Visual row count, capped at 65535.
 pub fn rows(&self)->u16{self.total}
 /// PT: Consulta um trecho sem copiar a string. EN: Query a span without copying text.
 pub fn span(&self,index:u16)->Option<TextSpan<'a>>{self.spans().nth(index as usize)}
 /// PT: Alterna wrap preservando a linha/coluna original no topo e o panning horizontal anterior.
 /// EN: Toggle wrap while preserving the top source anchor and previous horizontal panning.
 pub fn set_word_wrap(&mut self,enabled:bool){
  if enabled==self.wrap{return;}
  let anchor=(self.anchor.row,if self.wrap{self.anchor.column}else if self.lines.get(self.anchor.row as usize).is_some_and(|line|line.pan){self.x}else{0});
  if enabled{self.unwrapped_x=self.x;self.x=0;}else{self.x=self.unwrapped_x;}
  self.wrap=enabled;let mut top=0;let mut total=0;
  for span in self.spans(){if total==u16::MAX{break;}if span.line==anchor.0&&span.column<=anchor.1{top=total;}total+=1;}
  self.total=total;self.y=top.min(self.rows().saturating_sub(self.size.rows));self.update_anchor();
 }
 /// PT: Move a janela sem alterar a fonte; linhas curtas permanecem centralizadas.
 /// EN: Pan without modifying source; short lines remain centered.
 pub fn pan(&mut self,dx:i16,dy:i16){
  // Separate the direction from the magnitude so a pan past zero never
  // wraps to the opposite edge on the 16-bit target.
  fn moved(position:u16,delta:i16)->u16{
   if delta<0{position.saturating_sub(delta.unsigned_abs())}
   else{position.saturating_add(delta as u16)}
  }
  self.x=if self.wrap{0}else{moved(self.x,dx).min(self.width.saturating_sub(self.size.columns))};
  let y=moved(self.y,dy).min(self.rows().saturating_sub(self.size.rows));
  if y!=self.y{self.y=y;self.update_anchor();}
 }
 /// Go to the start or end of a source line, including when wrapped.
 pub fn seek_line(&mut self,line:u16,end:bool){
  let Some(source)=self.lines.get(line as usize) else{return;};
  self.x=if end&&!self.wrap&&source.pan{source.columns.saturating_sub(self.size.columns)}else{0};
  let mut row=0;
  for (index,span) in self.spans().enumerate(){
   if span.line>line{break;}
   row=index as u16;
   if span.line==line&&!end{break;}
  }
  self.y=row.min(self.total.saturating_sub(self.size.rows));
  self.update_anchor();
 }
 fn update_anchor(&mut self){self.anchor=self.span(self.y).map(|s|Position::new(s.column,s.line)).unwrap_or_default();}
 fn top_spans(&self)->Spans<'a,'b>{
  let line=self.anchor.row as usize;let column=self.anchor.column;
  let start=self.lines.get(line).and_then(|l|l.text.char_indices().nth(column as usize).map(|(i,_)|i)).unwrap_or(0);
  Spans{lines:self.lines,width:self.size.columns,wrap:self.wrap,line,start,column}
 }
 /// PT: Inicializa o cache depois de o chamador preencher a janela com Cell::BLANK.
 /// EN: Initialize the cache after the caller fills the viewport with Cell::BLANK.
 pub fn reset_cache_after_clear(&self,glyphs:&mut[u8],styles:&mut[LineState])->Result<()>{
  if glyphs.len()<self.size.cells()?||styles.len()<self.size.rows as usize{return Err(Error::BufferTooSmall);}
  glyphs[..self.size.cells()?].fill(b' ');styles[..self.size.rows as usize].fill(LineState::BLANK);Ok(())
 }
 /// PT: Desenha apenas glifos/atributos alterados; caches pertencem ao chamador.
 /// EN: Draw only changed glyphs/styles using caller-owned caches.
 #[inline(never)]
 pub fn draw<B:CellRenderer>(&self,display:&mut B,glyphs:&mut[u8],styles:&mut[LineState])->Result<u16>{
  self.draw_inner(display,glyphs,styles,false)
 }
 /// Redraw a horizontal pan using a cache from the same visual row and wrap state.
 pub fn draw_horizontal<B:CellRenderer>(&self,display:&mut B,glyphs:&mut[u8],styles:&mut[LineState])->Result<u16>{
  self.draw_inner(display,glyphs,styles,true)
 }
 #[inline(never)]
 fn draw_inner<B:CellRenderer>(&self,display:&mut B,glyphs:&mut[u8],styles:&mut[LineState],horizontal_only:bool)->Result<u16>{
  if display.size()!=self.size||glyphs.len()<self.size.cells()?||styles.len()<self.size.rows as usize{return Err(Error::BufferTooSmall);}
  let rows=self.rows();let top=if rows<self.size.rows{(self.size.rows-rows)/2}else{0};let mut drawn=0;
  let mut spans=self.top_spans();
  for y in 0..self.size.rows{
   let span=if y>=top{spans.next()}else{None};let style=span.map_or(Style::DEFAULT,|s|s.style);
   let len=span.map_or(0,|s|s.columns);
   let pans=len>self.size.columns&&span.is_some_and(|s|self.lines[s.line as usize].pan);
   if horizontal_only&&!pans{continue;}
   let left=if len<self.size.columns{(self.size.columns-len)/2}else{0};
   let skip=if pans{self.x.min(len-self.size.columns)}else{0};
   let end=left+len.saturating_sub(skip).min(self.size.columns);let key=(style.colors as u16)<<8|style.flags as u16;let old=styles[y as usize];let unknown=old.start==u16::MAX;
   let mut chars=span.map(|s|s.text.chars().skip(skip as usize));
   for x in 0..self.size.columns{
    let ch=if x>=left{chars.as_mut().and_then(|c|c.next())}else{None};let glyph=ch.map_or(b' ',|c|if c as u32<=255{c as u8}else{b'?'});
    let at=y as usize*self.size.columns as usize+x as usize;
    let before=if x>=old.start&&x<old.end{old.key}else{7<<8};let after=if x>=left&&x<end{key}else{7<<8};
    if unknown||before!=after||glyphs[at]!=glyph{display.draw_cell(Position::new(x,y),Cell::new(glyph,if x>=left&&x<end{style}else{Style::DEFAULT}))?;drawn+=1;glyphs[at]=glyph;}
   }
   styles[y as usize].key=key;styles[y as usize].start=left;styles[y as usize].end=end;
  }Ok(drawn)
 }
}
