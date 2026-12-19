#![no_std]
use coco_console::{Cell,CellRenderer as Display,Input,Keyboard,Key,KeyEncoding,Result,Position,Size,Style,document::{DocumentView,TextLine,LineState}};
#[cfg(all(feature="compiled40",target_os="decb",not(coco_all_ram)))]
compile_error!("compiled40 uses the all-RAM launcher: add --all-ram --console-buffer");
#[cfg(feature="compiled40")]
mod compiled_regular{include!(concat!(env!("OUT_DIR"),"/regular/font.rs"));}
#[cfg(feature="compiled40")]
mod compiled_bold{include!(concat!(env!("OUT_DIR"),"/bold/font.rs"));}
trait WindowDisplay:Display{
 fn theme(&mut self,phase:u8,recolor:bool)->Result<()>;
 fn clear_all(&mut self)->Result<()>;
 fn frame(&mut self,wrap:bool)->Result<()>;
 fn status(&mut self,wrap:bool)->Result<()>;
 fn metrics(&self)->(u8,u8,u8,u8);
 fn blank_is_background(&self)->bool;
}
struct NativeWindow<B:coco_console::native::TextMemory>{inner:coco_console::native::NativeVdgRenderer<B>,phase:u8}
impl<B:coco_console::native::TextMemory> WindowDisplay for NativeWindow<B>{
 fn theme(&mut self,phase:u8,recolor:bool)->Result<()>{let _=recolor;self.phase=phase;self.inner.set_reverse_video(phase&1!=0)}
 fn clear_all(&mut self)->Result<()>{self.inner.fill(Cell::BLANK)}
 fn frame(&mut self,wrap:bool)->Result<()>{
  for y in 1..15{for x in 0..32{
   let mut mask=0;if y==1{mask|=12;}if y==14||y==3{mask|=3;}if x==0{mask|=10;}if x==31{mask|=5;}
   if mask!=0{let bits=if self.phase&1==0{mask^15}else{mask};self.inner.write_raw_cell(Position::new(x,y),0x80|bits)?;}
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
impl<M:coco_graphics::VideoMode,B:coco_video::VideoMemory> WindowDisplay for coco_console::display::RasterRenderer<'_,M,B>{
 fn theme(&mut self,phase:u8,recolor:bool)->Result<()>{
  use coco_graphics::mode::ModeColor;
  let(f,b)=if M::KIND==0{(1,0)}else if M::KIND==1{let f=(3+(phase>>1))&3;(f,(f+1)&3)}else{(8|((phase>>1)&7),0)};
  let(f,b)=if phase&1!=0{(b,f)}else{(f,b)};if recolor{self.recolor(M::Color::from_code(f),M::Color::from_code(b))?;}else{self.set_text_colors(M::Color::from_code(f),M::Color::from_code(b))?;}
  if M::KIND<2{self.set_color_set(if phase&(if M::KIND==0{2}else{8})==0{coco_video::ColorSet::Primary}else{coco_video::ColorSet::Alternate})?;}Ok(())
 }
 fn clear_all(&mut self)->Result<()>{self.clear_screen()}
 fn frame(&mut self,wrap:bool)->Result<()>{self.frame(wrap)}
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
  for(i,&v)in info.iter().enumerate(){core::ptr::write_volatile((0x2600+i)as*mut u8,v);}
 }
 #[cfg(not(target_os="decb"))]let _=(view,display,drawn,sync);
}
const fn attrs(flags:u8)->Style{let mut s=Style::DEFAULT;s.set_bold(flags&1!=0);s.set_underline(flags&2!=0);s.set_dashed_underline(flags&8!=0);s}
static LINES:[TextLine<'static>;17]=[
  TextLine::new("Olá, Crustáceos!",attrs(0)),
  TextLine::new("Minúsculas: ação, café, português.",attrs(0)),
  TextLine::new("Negrito: ÁÉÍÓÚ ãõç",attrs(1)),
  TextLine::new("Sublinhado: àâêô ü",attrs(2)),
  TextLine::new("Tracejado: Olá, Crustáceos!",attrs(8)),
  TextLine::new("Ambos: ABC abc Çç",attrs(3)),
  TextLine::new("Esta é uma linha longa, preservada inteira: use as setas para percorrer o texto e W para reorganizar as palavras. Nenhuma parte escondida é descartada quando mudamos a janela.",attrs(0)),
  TextLine::new("",attrs(0)),
  TextLine::new("Setas: navegação horizontal e vertical.",attrs(0)),
  TextLine::new("W: quebra de palavras. C: cores.",attrs(0)),
  TextLine::new("S: próxima fonte. Q: menu.",attrs(0)),
  TextLine::new("",attrs(0)),
  TextLine::verbatim("+-+",attrs(0)),
  TextLine::verbatim("| |",attrs(0)),
  TextLine::verbatim("+-+",attrs(0)),
  TextLine::new("A moldura permanece fixa durante o scroll.",attrs(0)),
  TextLine::new("Fim do texto retido.",attrs(0)),
 ];
fn viewer<B:WindowDisplay,I:Input>(mut display:B,input:I,encoding:KeyEncoding,cache:&mut[u8],mut phase:u8,wrap:bool,sync:bool)->Result<(u8,u8,bool)>{
 let mut view=DocumentView::new(&LINES,display.size())?;view.set_word_wrap(wrap);let mut styles=[LineState::EMPTY;24];
 let mut keyboard=Keyboard::with_encoding(input,encoding);let mut full=true;let mut dirty=true;let mut frame=true;let mut recolor=false;let action;
 loop{
  if dirty{
   wait_frame(sync);marker(0);
   if full||recolor{display.theme(phase,recolor)?;}
   if full{display.clear_all()?;if display.blank_is_background(){view.reset_cache_after_clear(cache,&mut styles)?;}else{styles.fill(LineState::EMPTY);}}
   if full{display.frame(view.word_wrap())?;}else if frame{display.status(view.word_wrap())?;}
   let drawn=if recolor{0}else{view.draw(&mut display,cache,&mut styles)?};report(&view,&display,drawn,sync);marker(1);
   full=false;dirty=false;frame=false;recolor=false;
  }
  marker(2);let before=view.position();match keyboard.read_key()?{
   Key::Up|Key::Char(b'k'|b'K')=>view.pan(0,-1),Key::Down|Key::Char(b'j'|b'J')=>view.pan(0,1),
   Key::Left|Key::Char(b'h'|b'H')=>view.pan(-4,0),Key::Right|Key::Char(b'l'|b'L')=>view.pan(4,0),
   Key::Char(b'w'|b'W')=>{view.set_word_wrap(!view.word_wrap());dirty=true;frame=true;},
   Key::Char(b'c'|b'C')=>{phase=phase.wrapping_add(1);recolor=true;dirty=true;},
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
 {let pitch=unsafe{core::ptr::read_volatile(0x37f2 as*const u8)};let(width,height)=if pitch==4{(3,8)}else{(5,7)};return coco_console::font::Font::compact_latin1(unsafe{core::slice::from_raw_parts(0x2d00 as*const u8,160*height as usize)},width,height).unwrap();}
 #[cfg(not(all(feature="menu",target_os="decb")))]
 {coco_console::font::Font::compact_latin1(&selected_font::BITMAP,selected_font::WIDTH,selected_font::HEIGHT).unwrap()}
}
#[cfg(feature="bitmap")]
fn layout()->(u8,u16){
 #[cfg(all(feature="menu",target_os="decb"))]{unsafe{(core::ptr::read_volatile(0x37f2 as*const u8),core::ptr::read_volatile(0x37f3 as*const u8)as u16)}}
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
  use coco_console::platform::FirmwareInput;
  let mut firmware=unsafe{coco_runtime::basic::Firmware::claim()}.map_err(|_|coco_console::Error::Unsupported)?;
  let hook=unsafe{firmware.vsync(tick)}.ok();let sync=hook.is_some();
  #[cfg(feature="bitmap")]
  let display=unsafe{
   use coco_video::{DisplayConfig,hdb::{HdbDisplay,VideoState,Machine}};use coco_graphics::VideoMode;
   unsafe extern "C"{static mut __coco_console_framebuffer:u8;}
   let video=HdbDisplay::claim(Mode::MODE,core::slice::from_raw_parts_mut(core::ptr::addr_of_mut!(__coco_console_framebuffer),Mode::BUFFER_BYTES),VideoState::BASIC,Machine::Coco12,DisplayConfig::default())?;
   let(pitch,columns)=layout();{let renderer=coco_console::display::RasterRenderer::<Mode,_>::new(video,font(),pitch,columns)?;
   #[cfg(feature="compiled40")]let renderer=renderer.with_compiled_fonts(&compiled_regular::FONT,Some(&compiled_bold::FONT))?;renderer}
  };
  #[cfg(not(feature="bitmap"))]
  let display=NativeWindow{inner:coco_console::native::NativeVdgRenderer::new(unsafe{core::slice::from_raw_parts_mut(0x400 as*mut u8,512)})?,phase:0};
  let cache=unsafe{core::slice::from_raw_parts_mut(0x2620 as*mut u8,1760)};
  let phase=if cfg!(feature="menu"){unsafe{core::ptr::read_volatile(0x37f1 as*const u8)}}else{0};let wrap=cfg!(feature="menu")&&unsafe{core::ptr::read_volatile(0x37f4 as*const u8)!=0};
  let(action,phase,wrap)=viewer(display,FirmwareInput::new(&mut firmware),KeyEncoding::ColorBasic,cache,phase,wrap,sync)?;
  drop(hook);
  unsafe{core::ptr::write_volatile(0x37f0 as*mut u8,action);core::ptr::write_volatile(0x37f1 as*mut u8,phase);core::ptr::write_volatile(0x37f4 as*mut u8,wrap as u8);}Ok(())
 })();
 #[cfg(target_os="os9")]
 let result=(||->Result<()>{
  use coco_runtime::fs::OpenOptions;use coco_console::platform::{Os9Input,Os9TextScreen,Os9Level};let level=if cfg!(feature="os9-level2"){Os9Level::Two}else{Os9Level::One};
  let device=option_env!("COCO_CONSOLE_DEVICE").unwrap_or(if cfg!(feature="os9-level2"){"/v1"}else{"/term"});let output=OpenOptions::new().read(true).write(true).open(device)?;
  #[cfg(feature="bitmap")]
  let display={use coco_graphics::VideoMode;let video=unsafe{coco_video::os9::Os9Display::open(output,Mode::MODE,level,coco_video::DisplayConfig::default())}?;let(pitch,columns)=layout();{let renderer=coco_console::display::RasterRenderer::<Mode,_>::new(video,font(),pitch,columns)?;
   #[cfg(feature="compiled40")]let renderer=renderer.with_compiled_fonts(&compiled_regular::FONT,Some(&compiled_bold::FONT))?;renderer}};
  #[cfg(not(feature="bitmap"))]
  let display=NativeWindow{inner:coco_console::native::NativeVdgRenderer::new(unsafe{Os9TextScreen::claim(output,level)}?)?,phase:0};
  static mut CACHE:[u8;1760]=[0;1760];let input=OpenOptions::new().read(true).write(true).open(device)?;
  viewer(display,unsafe{Os9Input::claim(input)}?,KeyEncoding::Os9,unsafe{&mut*core::ptr::addr_of_mut!(CACHE)},0,false,false)?;Ok(())
 })();
 #[cfg(not(any(target_os="decb",target_os="os9")))]let result:Result<()>=Err(coco_console::Error::Unsupported);
 if result.is_ok(){0}else{1}
}
#[panic_handler]fn panic(_: &core::panic::PanicInfo)->!{loop{}}
