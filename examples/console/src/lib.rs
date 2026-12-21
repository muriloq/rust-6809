#![no_std]
use coco_console::{Cell,CellRenderer as Display,Input,Keyboard,Key,KeyEncoding,Result,Position,Size,Style,document::{DocumentView,TextLine,LineState}};
#[cfg(all(feature="compiled40",target_os="decb",not(coco_all_ram)))]
compile_error!("compiled40 uses the all-RAM launcher: add --all-ram --console-buffer");
#[cfg(all(feature="paged-menu",target_os="decb",not(coco_all_ram)))]
compile_error!("paged-menu needs the banked console layout from tools/build_console_viewer.py");
#[cfg(feature="compiled40")]
mod compiled_regular{include!(concat!(env!("OUT_DIR"),"/regular/font.rs"));}
#[cfg(feature="compiled40")]
mod compiled_bold{include!(concat!(env!("OUT_DIR"),"/bold/font.rs"));}
#[cfg(all(feature="paged-menu",target_os="decb"))]
mod pages;
#[cfg(target_os="decb")]
mod keys;
#[cfg(feature="paged-menu")]
const MAILBOX: usize = 0x4c00;
#[cfg(not(feature="paged-menu"))]
const MAILBOX: usize = 0x2600;
#[cfg(feature="paged-menu")]
const CACHE: usize = 0x4c20;
#[cfg(not(feature="paged-menu"))]
const CACHE: usize = 0x2620;
#[cfg(feature="paged-menu")]
const FONT_BANK: usize = 0x5a00;
#[cfg(not(feature="paged-menu"))]
const FONT_BANK: usize = 0x2d00;
#[cfg(feature="paged-menu")]
const CONTROL: usize = 0x64f0;
#[cfg(not(feature="paged-menu"))]
const CONTROL: usize = 0x37f0;

#[cfg(feature="paged-menu")]
static mut OUTER_FRAME:[u8;6144]=[0;6144];


trait WindowDisplay:Display{
 fn theme(&mut self,phase:u8,recolor:bool)->Result<()>;
 fn clear_all(&mut self)->Result<()>;
 fn window(&self)->Window;
 fn frame(&mut self,window:Window,wrap:bool,outer_wrap:bool)->Result<()>;
 fn border(&mut self,window:Window,focused:bool)->Result<()>;
 fn save_frame(&self,scratch:&mut[u8])->Result<()>;
 fn move_body(&mut self,position:Position,phase:u8,source:Option<&[u8]>)->Result<()>;
 fn body_size(&self)->Size;
 fn status(&mut self,wrap:bool)->Result<()>;
 fn metrics(&self, origin:Position)->(u8,u8,u8,u8);
 fn blank_is_background(&self)->bool;
 fn page(&self)->usize{0}
 fn buffered(&self)->bool{false}
 fn present(&mut self)->Result<()>{Ok(())}
}
trait ConsoleText: coco_console::native::TextMemory {
 fn page(&self)->usize{0}
 fn buffered(&self)->bool{false}
 fn present(&mut self)->Result<()>{Ok(())}
}
impl ConsoleText for &mut[u8]{}
#[cfg(target_os="os9")]
impl ConsoleText for coco_console::platform::Os9TextScreen{}
#[cfg(all(feature="paged-menu",target_os="decb"))]
impl ConsoleText for pages::Pages {
 fn page(&self)->usize{self.index()}
 fn buffered(&self)->bool{true}
 fn present(&mut self)->Result<()>{Ok(pages::Pages::present(self)?)}
}
struct NativeWindow<B:coco_console::native::TextMemory>{inner:coco_console::native::NativeVdgRenderer<B>}
impl<B:ConsoleText> WindowDisplay for NativeWindow<B>{
 fn page(&self)->usize{self.inner.buffer().page()}
 fn buffered(&self)->bool{self.inner.buffer().buffered()}
 fn present(&mut self)->Result<()>{self.inner.buffer_mut().present()}
 fn theme(&mut self,phase:u8,recolor:bool)->Result<()>{
  if recolor{self.inner.set_reverse_video(phase&1!=0)}else{self.inner.use_page_reverse_state(phase&1!=0)}
 }
 fn clear_all(&mut self)->Result<()>{self.inner.fill(Cell::BLANK)}
 fn window(&self)->Window{Window::centered(self.size(),20,6)}
 fn frame(&mut self,window:Window,wrap:bool,outer_wrap:bool)->Result<()>{
  draw_samples(self,1..window.origin.row-1,window.origin.row+window.size.rows+1..16,outer_wrap)?;
  self.status(wrap)
 }
 fn border(&mut self,window:Window,focused:bool)->Result<()>{
  let left=window.origin.column-1;
  let top=window.origin.row-1;
  let right=left+window.size.columns+1;
  let bottom=top+window.size.rows+1;
  for y in top..=bottom{for x in left..=right{
   let edge=x==left||x==right;
   let glyph=if y==top||y==bottom{
    if edge{b'+'}else if focused||(x-left)&1==0{b'-'}else{b' '}
   }else if edge{
    if focused||(y-top)&1==0{b'!'}else{b' '}
   }else{continue};
   self.draw_cell(Position::new(x,y),Cell::new(glyph,Style::DEFAULT))?;
  }}
  Ok(())
 }
 fn body_size(&self)->Size{Size::new(32,15)}
 fn save_frame(&self,scratch:&mut[u8])->Result<()>{scratch[..512].copy_from_slice(&self.inner.memory()?[..512]);Ok(())}
 fn move_body(&mut self,position:Position,phase:u8,source:Option<&[u8]>)->Result<()>{
  let bytes=self.inner.buffer_mut().bytes_mut()?;
  let fill=if phase&1==0{0x60}else{0x20};
  move_body(&mut bytes[..512],source,32,32,position,fill);
  Ok(())
 }
 fn status(&mut self,wrap:bool)->Result<()>{let label=if wrap{b"W:ON "}else{b"W:OFF"};for(i,&glyph)in label.iter().enumerate(){self.inner.draw_cell(Position::new(13+i as u16,0),Cell::new(glyph,Style::DEFAULT))?;}Ok(())}
 fn metrics(&self, origin:Position)->(u8,u8,u8,u8){(origin.column as u8,origin.row as u8,8,12)}
 fn blank_is_background(&self)->bool{true}
}
impl<B:coco_console::native::TextMemory> Display for NativeWindow<B>{
 fn capabilities(&self)->coco_console::ConsoleCapabilities{self.inner.capabilities()}
 fn size(&self)->Size{self.inner.size()}
 fn draw_cell(&mut self,p:Position,c:Cell)->Result<()>{self.inner.draw_cell(p,c)}
 fn copy_cells(&mut self,_:Position,_:Size,_:Position)->Result<()>{Err(coco_console::Error::Unsupported)}
 fn cursor(&mut self,_:Option<Position>)->Result<()>{self.inner.cursor(None)}
 fn close(&mut self)->Result<()>{self.inner.close()}
}
#[cfg(feature="bitmap")]
trait ConsoleVideo: coco_video::VideoMemory {
 fn page(&self)->usize{0}
 fn buffered(&self)->bool{false}
 fn present(&mut self)->Result<()>{Ok(())}
}
#[cfg(all(feature="bitmap",target_os="decb",not(feature="paged-menu")))]
impl ConsoleVideo for coco_video::hdb::HdbDisplay<'_>{}
#[cfg(all(feature="bitmap",target_os="os9"))]
impl ConsoleVideo for coco_video::os9::Os9Display{}
#[cfg(all(feature="paged-menu",feature="bitmap",target_os="decb"))]
impl ConsoleVideo for pages::Pages {
 fn page(&self)->usize{self.index()}
 fn buffered(&self)->bool{true}
 fn present(&mut self)->Result<()>{Ok(pages::Pages::present(self)?)}
}
#[cfg(feature="bitmap")]
impl<M:coco_graphics::VideoMode,B:ConsoleVideo> WindowDisplay for coco_console::display::RasterRenderer<'_,M,B>{
 fn page(&self)->usize{self.video().page()}
 fn buffered(&self)->bool{self.video().buffered()}
 fn present(&mut self)->Result<()>{self.video_mut().present()}
 fn theme(&mut self,phase:u8,recolor:bool)->Result<()>{
  use coco_graphics::mode::ModeColor;
  let(f,b)=if M::KIND==0{(1,0)}else if M::KIND==1{let f=(3+(phase>>1))&3;(f,(f+1)&3)}else{(8|((phase>>1)&7),0)};
  let(f,b)=if phase&1!=0{(b,f)}else{(f,b)};if recolor{self.recolor(M::Color::from_code(f),M::Color::from_code(b))?;}else{self.set_text_colors(M::Color::from_code(f),M::Color::from_code(b))?;}
  if M::KIND<2{self.set_color_set(if phase&(if M::KIND==0{2}else{8})==0{coco_video::ColorSet::Primary}else{coco_video::ColorSet::Alternate})?;}Ok(())
 }
 fn clear_all(&mut self)->Result<()>{self.clear_screen()}
 fn window(&self)->Window{
  let g=self.geometry();
  Window::centered(self.size(),(M::WIDTH*2/3-2)/g.cell_width,(M::HEIGHT/2-2)/g.cell_height)
 }
 fn frame(&mut self,window:Window,wrap:bool,outer_wrap:bool)->Result<()>{
  let g=self.geometry();
  let header_end=self.header_end();
  let first=if g.y<header_end{1}else{0};
  draw_samples(self,first..window.origin.row,window.origin.row+window.size.rows+1..g.rows,outer_wrap)?;
  self.draw_status(wrap)
 }
 fn border(&mut self,window:Window,focused:bool)->Result<()>{self.focus_border(window.origin,window.size,focused)}
 fn body_size(&self)->Size{
  Size::new((M::BUFFER_BYTES/M::HEIGHT as usize) as u16,M::HEIGHT-self.header_end())
 }
 fn save_frame(&self,scratch:&mut[u8])->Result<()>{scratch[..M::BUFFER_BYTES].copy_from_slice(&self.memory()?[..M::BUFFER_BYTES]);Ok(())}
 fn move_body(&mut self,position:Position,_:u8,source:Option<&[u8]>)->Result<()>{
  let stride=M::BUFFER_BYTES/M::HEIGHT as usize;
  let start=self.header_end() as usize*stride;
  let fill=self.background_byte();
  move_body(&mut self.video_mut().memory_mut()?[..M::BUFFER_BYTES],source,start,stride,position,fill);
  Ok(())
 }
 fn status(&mut self,wrap:bool)->Result<()>{self.update_status(wrap)}
 fn blank_is_background(&self)->bool{self.blank_is_background()}
 fn metrics(&self, origin:Position)->(u8,u8,u8,u8){let g=self.geometry();((g.x+origin.column*g.cell_width) as u8,(g.y+origin.row*g.cell_height) as u8,g.cell_width as u8,g.cell_height as u8)}
}
#[cfg(target_os="decb")]
static VSYNC:coco_runtime::critical::Mutex<core::cell::Cell<u8>>=coco_runtime::critical::Mutex::new(core::cell::Cell::new(0));
#[cfg(target_os="decb")]
unsafe extern "C" fn tick(){coco_runtime::critical::with(|cs|{let value=VSYNC.borrow(cs);value.set(value.get().wrapping_add(1));});}
fn wait_frame(enabled:bool){
 #[cfg(target_os="decb")]
 if enabled{let first=coco_runtime::critical::with(|cs|VSYNC.borrow(cs).get());for _ in 0..2048{if coco_runtime::critical::with(|cs|VSYNC.borrow(cs).get())!=first{break;}}}
 #[cfg(not(target_os="decb"))]let _=enabled;
}
#[cfg(target_os="decb")]
fn wait_for_blank() -> bool {
    // Select the falling FS edge so a new SAM base is ready before the
    // rising-edge reload. The banked menu runs with IRQ/FIRQ masked.
    use core::ptr::{read_volatile, write_volatile};
    unsafe {
        let control = read_volatile(0xff03 as *const u8);
        write_volatile(0xff03 as *mut u8, (control & 0x3c) | 4);
        let _ = read_volatile(0xff02 as *const u8);
        let mut edge = false;
        for _ in 0..8192u16 {
            if read_volatile(0xff03 as *const u8) & 0x80 != 0 {
                edge = true;
                break;
            }
        }
        let _ = read_volatile(0xff02 as *const u8);
        write_volatile(0xff03 as *mut u8, control);
        edge
    }
}

#[cfg(all(any(feature="menu",feature="compiled40"),target_os="decb"))]
unsafe extern "C"{fn coco_viewer_begin();fn coco_viewer_end();fn coco_viewer_ready();}
fn marker(which:u8){
 #[cfg(all(any(feature="menu",feature="compiled40"),target_os="decb"))]
 unsafe{match which{0=>coco_viewer_begin(),1=>coco_viewer_end(),_=>coco_viewer_ready()}}
 #[cfg(not(all(any(feature="menu",feature="compiled40"),target_os="decb")))]let _=which;
}
fn report<B:WindowDisplay>(view:&DocumentView<'_,'_>,display:&B,window:Window,drawn:u16,sync:bool,focused:bool,outer:Position,outer_wrap:bool){
 #[cfg(target_os="decb")]
 unsafe{
  let(x,y,cw,ch)=display.metrics(window.origin);let s=view.size();let p=view.position();let rows=view.rows();
  let caps=display.capabilities();
  let attributes=caps.lowercase as u8 | (caps.bold as u8)<<1 | (caps.underline as u8)<<2
      | (caps.dashed_underline as u8)<<3 | (caps.inverse as u8)<<4;
  let info=[b'V',b'I',b'E',b'W',s.columns as u8,s.rows as u8,cw,ch,x,y,view.word_wrap()as u8,p.column as u8,(p.row>>8)as u8,p.row as u8,(rows>>8)as u8,rows as u8,(drawn>>8)as u8,drawn as u8,sync as u8,focused as u8,outer.column as u8,outer.row as u8,outer_wrap as u8,attributes];
  for(i,&v)in info.iter().enumerate(){core::ptr::write_volatile((MAILBOX+i)as*mut u8,v);}
 }
 #[cfg(not(target_os="decb"))]let _=(view,display,window,drawn,sync,focused,outer,outer_wrap);
}
const fn attrs(flags:u8)->Style{let mut s=Style::DEFAULT;s.set_bold(flags&1!=0);s.set_underline(flags&2!=0);s.set_dashed_underline(flags&8!=0);s.set_inverse(flags&4!=0);s}
static SAMPLES:[(&[u8],Style);7]=[
 (b"Ol\xe1, Crust\xe1ceos!",attrs(0)),
 (b"Negrito: \xc1\xc9\xcd\xd3\xda \xe3\xf5\xe7",attrs(1)),
 (b"Min\xfasculas: a\xe7\xe3o, caf\xe9, portugu\xeas.",attrs(0)),
 (b"Sublinhado: \xe0\xe2\xea\xf4 \xfc",attrs(2)),
 (b"Tracejado: Ol\xe1, Crust\xe1ceos!",attrs(8)),
 (b"Inverso: \xc0 noite, a\xe7\xe3o, caf\xe9.",attrs(4)),
 (b"Inverso e tracejado: ABC abc \xc7\xe7",attrs(12)),
];
static LINES:[TextLine<'static>;2]=[
 TextLine::new("Esta é uma linha longa, preservada inteira: use as setas para percorrer o texto e W para reorganizar as palavras. Nenhuma parte escondida é descartada quando mudamos a janela.",Style::DEFAULT),
 TextLine::new("À noite, vovô Kowalsky vê o ímã cair perto dos botões do pinguim queixoso, põe açúcar, água e chá de tâmaras, e dá um pé de alface ao jabuti feliz.",Style::DEFAULT),
];

fn draw_samples(display:&mut impl Display,top:core::ops::Range<u16>,bottom:core::ops::Range<u16>,wrap:bool)->Result<()>{
 let columns=display.size().columns as usize;
 let mut samples=SAMPLES.into_iter();
 let mut pending:Option<(&[u8],Style)>=None;
 for row in top.chain(bottom){
  let Some((text,style))=pending.take().or_else(||samples.next())else{break;};
  let mut end=text.len().min(columns);
  if wrap&&end<text.len(){
   if text[end]!=b' '{
    if let Some(space)=text[..end].iter().rposition(|&ch|ch==b' ').filter(|&at|at!=0){end=space;}
   }
   let tail=&text[end..];
   let start=tail.iter().position(|&ch|ch!=b' ').unwrap_or(tail.len());
   if start<tail.len(){pending=Some((&tail[start..],style));}
  }
  let left=(columns-end)/2;
  for (offset,&ch) in text[..end].iter().enumerate(){
   display.draw_cell(Position::new((left+offset) as u16,row),Cell::new(ch,style))?;
  }
 }
 Ok(())
}

#[derive(Clone,Copy)]
struct Window{origin:Position,size:Size}
impl Window{
 fn centered(grid:Size,columns:u16,rows:u16)->Self{
  let size=Size::new(columns.clamp(1,grid.columns),rows.clamp(1,grid.rows));
  Self{origin:Position::new((grid.columns-size.columns)/2,(grid.rows-size.rows)/2),size}
 }
}
struct WindowCells<'a,B>{display:&'a mut B,window:Window}
impl<B:Display> Display for WindowCells<'_,B>{
 fn capabilities(&self)->coco_console::ConsoleCapabilities{self.display.capabilities()}
 fn size(&self)->Size{self.window.size}
 fn draw_cell(&mut self,p:Position,c:Cell)->Result<()>{
  self.display.draw_cell(Position::new(self.window.origin.column+p.column,self.window.origin.row+p.row),c)
 }
 fn copy_cells(&mut self,_:Position,_:Size,_:Position)->Result<()>{Err(coco_console::Error::Unsupported)}
 fn cursor(&mut self,_:Option<Position>)->Result<()>{Ok(())}
}

/// Move whole packed bytes so no pixels cross a row boundary. The caller
/// excludes the fixed header before passing the body.
fn move_body(bytes:&mut[u8],source:Option<&[u8]>,header:usize,stride:usize,position:Position,fill:u8){
 let left=position.column as usize;
 let up=position.row as usize*stride;
 let length=bytes.len();
 let remain=length-header-up;
 if let Some(source)=source{
  bytes[..header].copy_from_slice(&source[..header]);
  for (dst,src) in bytes[header..header+remain].chunks_exact_mut(stride)
      .zip(source[header+up..length].chunks_exact(stride)){
   dst[..stride-left].copy_from_slice(&src[left..]);
   dst[stride-left..].fill(fill);
  }
 }else{
  bytes.copy_within(header+up..,header);
  if left!=0{
   for row in bytes[header..header+remain].chunks_exact_mut(stride){
    row.copy_within(left..,0);
    row[stride-left..].fill(fill);
   }
  }
 }
 bytes[header+remain..].fill(fill);
}

#[derive(Clone, Copy)]
struct PageCache {
 phase: u8,
 wrap: bool,
 outer_wrap: bool,
 ready: bool,
 focused: bool,
 shifted: bool,
 position: Position,
 styles: [LineState; 24],
}
impl PageCache {
 const EMPTY: Self = Self { phase: 0, wrap: false, outer_wrap: false, ready: false, focused: false, shifted: false, position: Position::new(0,0), styles: [LineState::EMPTY; 24] };
}
fn viewer<B:WindowDisplay,I:Input>(mut display:B,input:I,encoding:KeyEncoding,cache:&mut[u8],mut phase:u8,wrap:bool,mut outer_wrap:bool,sync:bool)->Result<(u8,u8,bool,bool)>{
 let window=display.window();
 let mut view=DocumentView::new(&LINES,window.size)?;
 view.set_word_wrap(wrap);
 let mut pages=[PageCache::EMPTY;2];
 let mut keyboard=Keyboard::with_encoding(input,encoding);
 let mut dirty=true;
 let mut focused=true;
 #[cfg(feature="paged-menu")]
 let mut scratch=Some(unsafe{&mut *core::ptr::addr_of_mut!(OUTER_FRAME)}.as_mut_slice());
 #[cfg(not(feature="paged-menu"))]
 let mut scratch:Option<&mut[u8]>=None;
 let mut saved=false;
 let mut outer=Position::default();
 let body=display.body_size();
 let line_height=if body.rows==15{1}else{display.metrics(window.origin).3 as u16};
 let action;
 loop{
  if dirty{
   let index=display.page();
   let page=&mut pages[index];
   let cells=&mut cache[index*1760..(index+1)*1760];
   if !display.buffered(){wait_frame(sync);}
   marker(0);
   let shifted=!focused&&outer!=Position::default();
   let header_wrap=if focused{view.word_wrap()}else{outer_wrap};
   let drawn=if !focused&&saved{
    display.move_body(outer,phase,scratch.as_deref())?;
    page.ready=false;
    0
   }else{
    if page.shifted||page.outer_wrap!=outer_wrap{page.ready=false;}
    if !page.ready{
     display.theme(phase,false)?;
     display.clear_all()?;
     if display.blank_is_background(){view.reset_cache_after_clear(cells,&mut page.styles)?;}
     display.frame(window,header_wrap,outer_wrap)?;
    }else{
     if page.phase!=phase{
      // The hidden page can be one palette behind the last rendered page.
      display.theme(page.phase,false)?;
      display.theme(phase,true)?;
     }
     let previous_header=if page.focused{page.wrap}else{page.outer_wrap};
     if previous_header!=header_wrap{display.status(header_wrap)?;}
    }
    if !page.ready||page.focused!=focused{display.border(window,focused)?;}
    let position=view.position();
    let mut target=WindowCells{display:&mut display,window};
    let drawn=if page.ready&&page.wrap==view.word_wrap()&&page.position.row==position.row{
     if page.position.column==position.column{0}else{view.draw_horizontal(&mut target,cells,&mut page.styles)?}
    }else{view.draw(&mut target,cells,&mut page.styles)?};
    if !focused{
     if let Some(frame)=scratch.as_deref_mut(){display.save_frame(frame)?;saved=true;}
     if shifted{display.move_body(outer,phase,None)?;}
    }
    page.ready=true;page.phase=phase;page.wrap=view.word_wrap();page.position=position;
    page.focused=focused;page.outer_wrap=outer_wrap;
    drawn
   };
   page.shifted=shifted;
   display.present()?;
   report(&view,&display,window,drawn,sync||display.buffered(),focused,outer,outer_wrap);marker(1);
   dirty=false;
  }
  marker(2);
  let key=keyboard.read_key()?;
  let page_size=if focused{view.size()}else{Size::new(body.columns/2,body.rows/2)};
  let horizontal=if focused{4}else{1};
  let vertical=if focused{1}else{line_height as i16};
  let (dx,dy)=match key{
   Key::Up|Key::Char(b'k'|b'K')=>(0,-vertical),Key::Down|Key::Char(b'j'|b'J')=>(0,vertical),
   Key::Left|Key::Char(b'h'|b'H')=>(-horizontal,0),Key::Right|Key::Char(b'l'|b'L')=>(horizontal,0),
   #[cfg(target_os="decb")]
   Key::Char(keys::PAGE_LEFT)=>(-(page_size.columns as i16),0),
   #[cfg(target_os="decb")]
   Key::Char(keys::PAGE_RIGHT)=>(page_size.columns as i16,0),
   Key::PageUp=>(0,-(page_size.rows as i16)),
   Key::PageDown=>(0,page_size.rows as i16),
   Key::Tab|Key::Home=>{focused=!focused;saved=false;dirty=true;(0,0)},
   Key::Char(b'w'|b'W')=>{
    if focused{view.set_word_wrap(!view.word_wrap());}else{outer_wrap=!outer_wrap;}
    saved=false;dirty=true;(0,0)
   },
   Key::Char(b'c'|b'C')=>{phase=phase.wrapping_add(1);saved=false;dirty=true;(0,0)},
   #[cfg(target_os="decb")]
   Key::Char(b's'|b'S')=>{action=1;break;},
   Key::Escape|Key::Char(b'q'|b'Q')=>{action=0;break;},_=>(0,0)
  };
  if dx!=0||dy!=0{
   if focused{
    let before=view.position();
    view.pan(dx,dy);
    dirty|=view.position()!=before;
   }else{
    let before=outer;
    outer.column=(outer.column as i16+dx).clamp(0,body.columns as i16/2) as u16;
    outer.row=(outer.row as i16+dy).clamp(0,body.rows as i16/2) as u16;
    dirty|=outer!=before;
   }
  }
 }
 keyboard.close()?;display.close()?;Ok((action,phase,view.word_wrap(),outer_wrap))
}
#[cfg(feature="bitmap")]mod selected_font{include!(concat!(env!("OUT_DIR"),"/font.rs"));}
#[cfg(feature="bitmap")]
fn font()->coco_console::font::Font<'static>{
 #[cfg(all(feature="menu",target_os="decb"))]
 {let pitch=unsafe{core::ptr::read_volatile((CONTROL+2) as*const u8)};let(width,height)=if pitch==4{(3,8)}else{(5,7)};return coco_console::font::Font::compact_latin1(unsafe{core::slice::from_raw_parts(FONT_BANK as*const u8,160*height as usize)},width,height).unwrap();}
 #[cfg(not(all(feature="menu",target_os="decb")))]
 {coco_console::font::Font::compact_latin1(&selected_font::BITMAP,selected_font::WIDTH,selected_font::HEIGHT).unwrap()}
}
#[cfg(feature="bitmap")]
fn layout()->(u8,u16){
 #[cfg(all(feature="menu",target_os="decb"))]{unsafe{(core::ptr::read_volatile((CONTROL+2) as*const u8),core::ptr::read_volatile((CONTROL+3) as*const u8)as u16)}}
 #[cfg(not(all(feature="menu",target_os="decb")))]{(selected_font::PITCH,selected_font::COLUMNS)}
}
#[cfg(feature="pmode4")]type Mode=coco_graphics::Pmode4;
#[cfg(feature="pmode2")]type Mode=coco_graphics::Pmode2;
#[cfg(feature="pmode3")]type Mode=coco_graphics::Pmode3;
#[cfg(feature="sg8")]type Mode=coco_graphics::Sg8;
#[cfg(feature="sg12")]type Mode=coco_graphics::Sg12;
#[cfg(feature="sg24")]type Mode=coco_graphics::Sg24;
#[cfg_attr(all(any(feature="menu",feature="compiled40"),target_os="decb"),unsafe(export_name="coco_viewer_main"))]
#[cfg_attr(not(all(any(feature="menu",feature="compiled40"),target_os="decb")),unsafe(no_mangle))]
pub extern "C" fn coco_main()->u16{
 #[cfg(target_os="decb")]
 let result=(||->Result<()>{
  let mut firmware=unsafe{coco_runtime::basic::Firmware::claim()}.map_err(|_|coco_console::Error::Unsupported)?;
  let hook=if cfg!(feature="paged-menu"){None}else{unsafe{firmware.vsync(tick)}.ok()};let sync=hook.is_some();
  #[cfg(feature="bitmap")]
  let display=unsafe{
   use coco_video::{DisplayConfig,hdb::{HdbDisplay,VideoState,Machine}};use coco_graphics::VideoMode;
   unsafe extern "C"{static mut __coco_console_framebuffer:u8;}
   #[cfg(not(feature="paged-menu"))]
   let video=HdbDisplay::claim(Mode::MODE,core::slice::from_raw_parts_mut(core::ptr::addr_of_mut!(__coco_console_framebuffer),Mode::BUFFER_BYTES),VideoState::BASIC,Machine::Coco12,DisplayConfig::default())?;
   #[cfg(feature="paged-menu")]
   let video=pages::Pages::claim(Mode::MODE)?;
   let(pitch,columns)=layout();{let mut renderer=coco_console::display::RasterRenderer::<Mode,_>::new(video,font(),pitch,columns)?;renderer.center_grid();
   #[cfg(feature="compiled40")]let renderer=renderer.with_compiled_fonts(&compiled_regular::FONT,Some(&compiled_bold::FONT))?;renderer}
  };
   #[cfg(all(not(feature="bitmap"),not(feature="paged-menu")))]
  let display=NativeWindow{inner:coco_console::native::NativeVdgRenderer::new(unsafe{core::slice::from_raw_parts_mut(0x400 as*mut u8,512)})?};
  #[cfg(all(not(feature="bitmap"),feature="paged-menu"))]
  let display=NativeWindow{inner:coco_console::native::NativeVdgRenderer::new(unsafe{pages::Pages::claim(coco_video::Mode::Vdg)}?)?};
  let cache=unsafe{core::slice::from_raw_parts_mut(CACHE as*mut u8,if cfg!(feature="paged-menu"){3520}else{1760})};
  let phase=if cfg!(feature="menu"){unsafe{core::ptr::read_volatile((CONTROL+1) as*const u8)}}else{0};let wrap=cfg!(feature="menu")&&unsafe{core::ptr::read_volatile((CONTROL+4) as*const u8)!=0};
  let outer_wrap=cfg!(feature="menu")&&unsafe{core::ptr::read_volatile((CONTROL+5) as*const u8)!=0};
  let(action,phase,wrap,outer_wrap)=viewer(display,keys::ConsoleInput::new(&mut firmware,sync),KeyEncoding::ColorBasic,cache,phase,wrap,outer_wrap,sync)?;
  drop(hook);
  unsafe{core::ptr::write_volatile((CONTROL+0) as*mut u8,action);core::ptr::write_volatile((CONTROL+1) as*mut u8,phase);core::ptr::write_volatile((CONTROL+4) as*mut u8,wrap as u8);core::ptr::write_volatile((CONTROL+5) as*mut u8,outer_wrap as u8);}Ok(())
 })();
 #[cfg(target_os="os9")]
 let result=(||->Result<()>{
  use coco_runtime::fs::OpenOptions;use coco_console::platform::{Os9Input,Os9TextScreen,Os9Level};let level=if cfg!(feature="os9-level2"){Os9Level::Two}else{Os9Level::One};
  let device=option_env!("COCO_CONSOLE_DEVICE").unwrap_or(if cfg!(feature="os9-level2"){"/v1"}else{"/term"});let output=OpenOptions::new().read(true).write(true).open(device)?;
  #[cfg(feature="bitmap")]
  let display={use coco_graphics::VideoMode;let video=unsafe{coco_video::os9::Os9Display::open(output,Mode::MODE,level,coco_video::DisplayConfig::default())}?;let(pitch,columns)=layout();{let mut renderer=coco_console::display::RasterRenderer::<Mode,_>::new(video,font(),pitch,columns)?;renderer.center_grid();
   #[cfg(feature="compiled40")]let renderer=renderer.with_compiled_fonts(&compiled_regular::FONT,Some(&compiled_bold::FONT))?;renderer}};
  #[cfg(not(feature="bitmap"))]
  let display=NativeWindow{inner:coco_console::native::NativeVdgRenderer::new(unsafe{Os9TextScreen::claim(output,level)}?)?};
  static mut CACHE:[u8;1760]=[0;1760];let input=OpenOptions::new().read(true).write(true).open(device)?;
  viewer(display,unsafe{Os9Input::claim(input)}?,KeyEncoding::Os9,unsafe{&mut*core::ptr::addr_of_mut!(CACHE)},0,false,false,false)?;Ok(())
 })();
 #[cfg(not(any(target_os="decb",target_os="os9")))]let result:Result<()>=Err(coco_console::Error::Unsupported);
 if result.is_ok(){0}else{1}
}
#[panic_handler]fn panic(_: &core::panic::PanicInfo)->!{loop{}}
