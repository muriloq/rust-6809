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

trait WindowDisplay:Display{
 fn theme(&mut self,phase:u8,recolor:bool)->Result<()>;
 fn clear_all(&mut self)->Result<()>;
 fn frame(&mut self,wrap:bool)->Result<()>;
 fn status(&mut self,wrap:bool)->Result<()>;
 fn metrics(&self)->(u8,u8,u8,u8);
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
 fn frame(&mut self,wrap:bool)->Result<()>{
  for y in 1..15{for x in 0..32{
   let edge=x==0||x==31;
   // VDG alphanumeric has no vertical bar, so use its exclamation glyph.
   let glyph=match(y,edge){(1|3|14,true)=>b'+',(1|3|14,false)=>b'-',(_,true)=>b'!',_=>continue};
   self.inner.draw_cell(Position::new(x,y),Cell::new(glyph,Style::DEFAULT))?;
  }}
  self.status(wrap)
 }
 fn status(&mut self,wrap:bool)->Result<()>{let label=if wrap{b"W:ON "}else{b"W:OFF"};for(i,&glyph)in label.iter().enumerate(){self.inner.draw_cell(Position::new(13+i as u16,2),Cell::new(glyph,Style::DEFAULT))?;}Ok(())}
 fn metrics(&self)->(u8,u8,u8,u8){(1,4,8,12)}
 fn blank_is_background(&self)->bool{true}
}
impl<B:coco_console::native::TextMemory> Display for NativeWindow<B>{
 fn size(&self)->Size{Size::new(30,10)}
 fn draw_cell(&mut self,p:Position,c:Cell)->Result<()>{
  if p.column>=30||p.row>=10{return Err(coco_console::Error::InvalidInput);}
  self.inner.draw_cell(Position::new(p.column+1,p.row+4),c)
 }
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
 fn frame(&mut self,wrap:bool)->Result<()>{self.frame(wrap)?;self.viewport_border()}
 fn status(&mut self,wrap:bool)->Result<()>{self.update_status(wrap)}
 fn blank_is_background(&self)->bool{self.blank_is_background()}
 fn metrics(&self)->(u8,u8,u8,u8){let g=self.geometry();(g.x as u8,g.y as u8,g.cell_width as u8,g.cell_height as u8)}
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
fn report<B:WindowDisplay>(view:&DocumentView<'_,'_>,display:&B,drawn:u16,sync:bool){
 #[cfg(target_os="decb")]
 unsafe{
  let(x,y,cw,ch)=display.metrics();let s=view.size();let p=view.position();let rows=view.rows();
  let info=[b'V',b'I',b'E',b'W',s.columns as u8,s.rows as u8,cw,ch,x,y,view.word_wrap()as u8,p.column as u8,(p.row>>8)as u8,p.row as u8,(rows>>8)as u8,rows as u8,(drawn>>8)as u8,drawn as u8,sync as u8];
  for(i,&v)in info.iter().enumerate(){core::ptr::write_volatile((MAILBOX+i)as*mut u8,v);}
 }
 #[cfg(not(target_os="decb"))]let _=(view,display,drawn,sync);
}
const fn attrs(flags:u8)->Style{let mut s=Style::DEFAULT;s.set_bold(flags&1!=0);s.set_underline(flags&2!=0);s.set_dashed_underline(flags&8!=0);s.set_inverse(flags&4!=0);s}
static LINES:[TextLine<'static>;15]=[
  TextLine::stationary("Olá, Crustáceos!",attrs(0)),
  TextLine::stationary("Minúsculas: ação, café, português.",attrs(0)),
  TextLine::stationary("Negrito: ÁÉÍÓÚ ãõç",attrs(1)),
  TextLine::stationary("Sublinhado: àâêô ü",attrs(2)),
  TextLine::stationary("Tracejado: Olá, Crustáceos!",attrs(8)),
  TextLine::stationary("Inverso: À noite, ação, café.",attrs(4)),
  TextLine::stationary("Inverso e tracejado: ABC abc Çç",attrs(12)),
  TextLine::new("Esta é uma linha longa, preservada inteira: use as setas para percorrer o texto e W para reorganizar as palavras. Nenhuma parte escondida é descartada quando mudamos a janela.",attrs(0)),
  TextLine::new("À noite, vovô Kowalsky vê o ímã cair perto dos botões do pinguim queixoso, põe açúcar, água e chá de tâmaras, e dá um pé de alface ao jabuti feliz.",attrs(0)),
  TextLine::stationary("",attrs(0)),
  TextLine::stationary("Setas: navegação horizontal e vertical.",attrs(0)),
  TextLine::stationary("Shift + setas: movem uma página.",attrs(0)),
  TextLine::stationary("Segure uma tecla para repetir.",attrs(0)),
  TextLine::stationary("W: quebra de palavras. C: cores.",attrs(0)),
  TextLine::stationary("S: próxima fonte. Q: menu.",attrs(0)),
];
#[derive(Clone, Copy)]
struct PageCache {
 phase: u8,
 wrap: bool,
 ready: bool,
 position: Position,
 styles: [LineState; 24],
}
impl PageCache {
 const EMPTY: Self = Self { phase: 0, wrap: false, ready: false, position: Position::new(0,0), styles: [LineState::EMPTY; 24] };
}
fn viewer<B:WindowDisplay,I:Input>(mut display:B,input:I,encoding:KeyEncoding,cache:&mut[u8],mut phase:u8,wrap:bool,sync:bool)->Result<(u8,u8,bool)>{
 let mut view=DocumentView::new(&LINES,display.size())?;
 view.set_word_wrap(wrap);
 let mut pages=[PageCache::EMPTY;2];
 let mut keyboard=Keyboard::with_encoding(input,encoding);
 let mut dirty=true;
 let action;
 loop{
  if dirty{
   let index=display.page();
   let page=&mut pages[index];
   let cells=&mut cache[index*1760..(index+1)*1760];
   if !display.buffered(){wait_frame(sync);}
   marker(0);
   if !page.ready{
    display.theme(phase,false)?;
    display.clear_all()?;
    if display.blank_is_background(){view.reset_cache_after_clear(cells,&mut page.styles)?;}
    display.frame(view.word_wrap())?;
   }else{
    if page.phase!=phase{
     // The hidden page can be one palette behind the last rendered page.
     display.theme(page.phase,false)?;
     display.theme(phase,true)?;
    }
    if page.wrap!=view.word_wrap(){display.status(view.word_wrap())?;}
   }
   let position=view.position();
   let drawn=if page.ready&&page.wrap==view.word_wrap()&&page.position.row==position.row{
    if page.position.column==position.column{0}else{view.draw_horizontal(&mut display,cells,&mut page.styles)?}
   }else{view.draw(&mut display,cells,&mut page.styles)?};
   page.ready=true;page.phase=phase;page.wrap=view.word_wrap();page.position=position;
   display.present()?;
   report(&view,&display,drawn,sync||display.buffered());marker(1);
   dirty=false;
  }
  marker(2);let before=view.position();match keyboard.read_key()?{
   Key::Up|Key::Char(b'k'|b'K')=>view.pan(0,-1),Key::Down|Key::Char(b'j'|b'J')=>view.pan(0,1),
   Key::Left|Key::Char(b'h'|b'H')=>view.pan(-4,0),Key::Right|Key::Char(b'l'|b'L')=>view.pan(4,0),
   #[cfg(target_os="decb")]
   Key::Char(keys::PAGE_LEFT)=>view.pan(-(view.size().columns as i16),0),
   #[cfg(target_os="decb")]
   Key::Char(keys::PAGE_RIGHT)=>view.pan(view.size().columns as i16,0),
   Key::PageUp=>view.pan(0,-(view.size().rows as i16)),
   Key::PageDown=>view.pan(0,view.size().rows as i16),
   Key::Char(b'w'|b'W')=>{view.set_word_wrap(!view.word_wrap());dirty=true;},
   Key::Char(b'c'|b'C')=>{phase=phase.wrapping_add(1);dirty=true;},
   #[cfg(target_os="decb")]
   Key::Char(b's'|b'S')=>{action=1;break;},
   Key::Escape|Key::Char(b'q'|b'Q')=>{action=0;break;},_=>()
  }
  dirty|=before!=view.position();
 }
 keyboard.close()?;display.close()?;Ok((action,phase,view.word_wrap()))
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
   let(pitch,columns)=layout();{let renderer=coco_console::display::RasterRenderer::<Mode,_>::new(video,font(),pitch,columns)?;
   #[cfg(feature="compiled40")]let renderer=renderer.with_compiled_fonts(&compiled_regular::FONT,Some(&compiled_bold::FONT))?;renderer}
  };
   #[cfg(all(not(feature="bitmap"),not(feature="paged-menu")))]
  let display=NativeWindow{inner:coco_console::native::NativeVdgRenderer::new(unsafe{core::slice::from_raw_parts_mut(0x400 as*mut u8,512)})?};
  #[cfg(all(not(feature="bitmap"),feature="paged-menu"))]
  let display=NativeWindow{inner:coco_console::native::NativeVdgRenderer::new(unsafe{pages::Pages::claim(coco_video::Mode::Vdg)}?)?};
  let cache=unsafe{core::slice::from_raw_parts_mut(CACHE as*mut u8,if cfg!(feature="paged-menu"){3520}else{1760})};
  let phase=if cfg!(feature="menu"){unsafe{core::ptr::read_volatile((CONTROL+1) as*const u8)}}else{0};let wrap=cfg!(feature="menu")&&unsafe{core::ptr::read_volatile((CONTROL+4) as*const u8)!=0};
  let(action,phase,wrap)=viewer(display,keys::ConsoleInput::new(&mut firmware,sync),KeyEncoding::ColorBasic,cache,phase,wrap,sync)?;
  drop(hook);
  unsafe{core::ptr::write_volatile((CONTROL+0) as*mut u8,action);core::ptr::write_volatile((CONTROL+1) as*mut u8,phase);core::ptr::write_volatile((CONTROL+4) as*mut u8,wrap as u8);}Ok(())
 })();
 #[cfg(target_os="os9")]
 let result=(||->Result<()>{
  use coco_runtime::fs::OpenOptions;use coco_console::platform::{Os9Input,Os9TextScreen,Os9Level};let level=if cfg!(feature="os9-level2"){Os9Level::Two}else{Os9Level::One};
  let device=option_env!("COCO_CONSOLE_DEVICE").unwrap_or(if cfg!(feature="os9-level2"){"/v1"}else{"/term"});let output=OpenOptions::new().read(true).write(true).open(device)?;
  #[cfg(feature="bitmap")]
  let display={use coco_graphics::VideoMode;let video=unsafe{coco_video::os9::Os9Display::open(output,Mode::MODE,level,coco_video::DisplayConfig::default())}?;let(pitch,columns)=layout();{let renderer=coco_console::display::RasterRenderer::<Mode,_>::new(video,font(),pitch,columns)?;
   #[cfg(feature="compiled40")]let renderer=renderer.with_compiled_fonts(&compiled_regular::FONT,Some(&compiled_bold::FONT))?;renderer}};
  #[cfg(not(feature="bitmap"))]
  let display=NativeWindow{inner:coco_console::native::NativeVdgRenderer::new(unsafe{Os9TextScreen::claim(output,level)}?)?};
  static mut CACHE:[u8;1760]=[0;1760];let input=OpenOptions::new().read(true).write(true).open(device)?;
  viewer(display,unsafe{Os9Input::claim(input)}?,KeyEncoding::Os9,unsafe{&mut*core::ptr::addr_of_mut!(CACHE)},0,false,false)?;Ok(())
 })();
 #[cfg(not(any(target_os="decb",target_os="os9")))]let result:Result<()>=Err(coco_console::Error::Unsupported);
 if result.is_ok(){0}else{1}
}
#[panic_handler]fn panic(_: &core::panic::PanicInfo)->!{loop{}}
