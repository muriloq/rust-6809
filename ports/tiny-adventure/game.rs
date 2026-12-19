use csv::ReaderBuilder;
use std::fs;

const FIRST_TAG: &str = "BEGINNING";

struct Choice { tag: String, text: String }
struct Sentence { text: String, health: i16, options: Vec<Choice> }

// CoCo: retain one scene at a time. Reopening the external CSV avoids keeping
// its entire contents, a HashMap and a second copy of every string in RAM.
#[inline(never)]
fn scene(filename: &str, tag: &str) -> Result<Option<Sentence>, &'static str> {
    let file = fs::File::open(filename).map_err(|_|"Cannot open STORY.CSV")?;
    let mut reader = ReaderBuilder::new().delimiter(b';').buffer_capacity(256).from_reader(file);
    let mut found: Option<Sentence> = None;
    for row in reader.records() {
        let row = row.map_err(|_|"Invalid STORY.CSV record")?;
        let kind = row.get(0).unwrap_or("").trim_matches(|c:char|c.is_ascii_whitespace());
        if kind == "SITUATION" {
            if found.is_some() { break; }
            if row.get(1).unwrap_or("").trim_matches(|c:char|c.is_ascii_whitespace()) == tag {
                found = Some(Sentence {
                    text: row.get(2).unwrap_or("").trim_matches(|c:char|c.is_ascii_whitespace()).to_string(),
                    health: row.get(3).unwrap_or("").trim_matches(|c:char|c.is_ascii_whitespace()).parse().unwrap_or(0),
                    options: Vec::new(),
                });
            }
        } else if kind == "OPTION" {
            if let Some(ref mut sentence) = found {
                sentence.options.push(Choice {
                    tag: row.get(1).unwrap_or("").trim_matches(|c:char|c.is_ascii_whitespace()).to_string(),
                    text: row.get(2).unwrap_or("").trim_matches(|c:char|c.is_ascii_whitespace()).to_string(),
                });
            }
        }
    }
    Ok(found)
}


use coco_console::{Cell,CellRenderer,Position,Size,Style,Input,Keyboard,Key,KeyEncoding};

use coco_console::display::RasterRenderer;
use coco_graphics::{VideoMode,font::Font};
#[cfg(not(feature="sg24"))]use coco_graphics::{Pmode4 as Mode,BinaryColor};
#[cfg(feature="sg24")]use coco_graphics::{Sg24 as Mode,SgColor,Ink};
use coco_video::{DisplayConfig,hdb::{HdbDisplay,VideoState,Machine}};
type Screen=RasterRenderer<'static,Mode,HdbDisplay<'static>>;
struct Ui{screen:Screen,cache:&'static mut[u8],bars:[u8;80],blank:bool,portuguese:bool}
impl Ui{
 fn open()->Self{
  let ram=unsafe{core::slice::from_raw_parts_mut(0x0e00 as*mut u8,6144)};
  ram.fill(if cfg!(feature="sg24"){0x8f}else{255}); // Clear stale loader pixels.
  let video=unsafe{HdbDisplay::claim(Mode::MODE,ram,VideoState::BASIC,Machine::Coco12,DisplayConfig::default())}.unwrap_or_else(|_|panic!("Game display/input error"));
  #[cfg(not(feature="sg24"))]
  let mut screen=RasterRenderer::new(video,Font::console_standard(),6,40).unwrap_or_else(|_|panic!("Display error"));
  #[cfg(feature="sg24")]
  let mut screen=RasterRenderer::new(video,Font::console_small(),4,15).unwrap_or_else(|_|panic!("Display error"));
  #[cfg(not(feature="sg24"))]
  screen.set_text_colors(BinaryColor::Off,BinaryColor::On).unwrap_or_else(|_|panic!("Display error"));
  #[cfg(feature="sg24")]
  screen.set_text_colors(SgColor::Black,SgColor::Ink(Ink::Green)).unwrap_or_else(|_|panic!("Display error"));
  screen.clear_screen().unwrap_or_else(|_|panic!("Game display/input error"));
  tiny_game_video_ready();
  let cache=unsafe{core::slice::from_raw_parts_mut(0x2620 as*mut u8,992)};
  Self{screen,cache,bars:[255;80],blank:true,portuguese:false}
 }
 fn clear(&mut self){self.screen.clear_screen().unwrap_or_else(|_|panic!("Game display/input error"));self.bars.fill(255);self.cache.fill(b' ');self.blank=true;}
 #[inline(never)]
 fn bar(&mut self,row:u16,text:&str,bold:bool){let mut chars=text.chars();let mut style=Style::DEFAULT;style.set_bold(bold);for x in 0..self.screen.size().columns{let ch=chars.next().unwrap_or(' ');let glyph=if ch as u32<=255{ch as u8}else{b'?'};let at=if row==0{x as usize}else{40+x as usize};if self.bars[at]!=glyph{self.screen.draw_cell(Position::new(x,row),Cell::new(glyph,style)).unwrap_or_else(|_|panic!("Game display/input error"));self.bars[at]=glyph;}}}
 fn body(&mut self,lines:&[&str],scroll:i16)->i16{
  // Decode UTF-8 before measuring cells; the font uses Latin-1 glyph slots.
  let width=self.screen.size().columns as usize;
  let mut rows:Vec<Vec<u8>>=Vec::new();
  for line in lines{
   let mut row=Vec::new();
   for word in line.split_ascii_whitespace(){
    if !row.is_empty() && row.len()+1+word.chars().count()>width{rows.push(row);row=Vec::new();}
    if !row.is_empty(){row.push(b' ');}
    for character in word.chars(){let byte=if character as u32<=255{character as u8}else{b'?'};if row.len()==width{rows.push(row);row=Vec::new();}row.push(byte);}
   }
   rows.push(row);
  }
  let height=(self.screen.size().rows-2)as usize;
  let top=(scroll.max(0)as usize).min(rows.len().saturating_sub(height));
  for y in 0..height{for x in 0..width{
   let ch=rows.get(y+top).and_then(|row|row.get(x)).copied().unwrap_or(b' ');let at=y*width+x;
   if self.cache[at]!=ch || self.blank && ch!=b' '{self.screen.draw_cell(Position::new(x as u16,y as u16+2),Cell::new(ch,Style::DEFAULT)).unwrap_or_else(|_|panic!("Display error"));}
   self.cache[at]=ch;
  }}
  self.blank=false;top as i16
 }
 #[inline(never)]
 fn scene(&mut self,data:&Sentence,scroll:i16)->i16{
  let options:Vec<String>=data.options.iter().enumerate().map(|(i,c)|format!("[{}] {}",i,c.text)).collect();
  let mut lines=vec![data.text.as_str(),""];
  for (i,text) in options.iter().enumerate(){if i>0{lines.push("");}lines.push(text.as_str());}
  self.body(&lines,scroll)
 }
 fn label(&self,pt:&'static str,en:&'static str)->&'static str{if self.portuguese{pt}else{en}}
 fn title(&self)->&'static str{if cfg!(feature="sg24"){self.label("Caverna","Goblins")}else{self.label("A Caverna dos Goblins","Cave of the Goblins")}}
 fn language<I:Input>(&mut self,keys:&mut Keyboard<I>)->Option<bool>{
  report_tag("LANGUAGE");self.clear();self.bar(0,if cfg!(feature="sg24"){"PT / EN?"}else{"Português / English?"},true);
  self.body(&["[1] Português","[2] English"],0);
  loop{tiny_game_waiting();match keys.read_key().unwrap_or_else(|_|panic!("Keyboard error")){
   Key::Char(b'1'|b'p'|b'P')=>return Some(true),
   Key::Char(b'2'|b'e'|b'E')=>return Some(false),
   Key::Char(b'q'|b'Q')|Key::Escape=>return None,_=>{}
  }}
 }
 fn message<I:Input>(&mut self,keys:&mut Keyboard<I>,text:&str){
  self.clear();self.bar(0,self.title(),true);self.body(&[text],0);self.bar(self.screen.size().rows-1,self.label("Enter/Q: BASIC","Enter/Q: BASIC"),false);
  loop{tiny_game_waiting();match keys.read_key().unwrap_or_else(|_|panic!("Game display/input error")){Key::Enter|Key::Escape|Key::Char(b'q'|b'Q')=>break,_=>{}}}
 }
}
#[unsafe(no_mangle)]
#[inline(never)]
pub extern "C" fn tiny_game_video_ready(){unsafe{core::ptr::write_volatile(0x2606 as*mut u8,1);}}
#[unsafe(no_mangle)]
#[inline(never)]
pub extern "C" fn tiny_game_waiting(){unsafe{core::ptr::write_volatile(0x2606 as*mut u8,2);}}
fn report_tag(tag:&str){for i in 0..16{unsafe{core::ptr::write_volatile((0x2608+i)as*mut u8,tag.as_bytes().get(i).copied().unwrap_or(0));}}}
#[unsafe(no_mangle)]
pub extern "C" fn tiny_game_run(){
 let mut firmware=unsafe{coco_runtime::basic::Firmware::claim()}.unwrap_or_else(|_|panic!("Game display/input error"));
 let mut keys=Keyboard::with_encoding(coco_console::platform::FirmwareInput::new(&mut firmware),KeyEncoding::ColorBasic);
 let mut ui=Ui::open();
 let Some(portuguese)=ui.language(&mut keys)else{keys.close().unwrap_or_else(|_|panic!("Keyboard error"));ui.screen.close().unwrap_or_else(|_|panic!("Display error"));return;};
 ui.portuguese=portuguese;let filename=if portuguese{"storypt.csv"}else{"story.csv"};
 let mut health=100;let mut current_tag=FIRST_TAG.to_string();
 'game:loop{
  report_tag(&current_tag);
  let data=match scene(filename,&current_tag){Ok(Some(s))=>s,Ok(None)=>{ui.message(&mut keys,ui.label("Fim da história.","End of the story."));break;},Err(e)=>{ui.message(&mut keys,ui.label("Erro ao ler o arquivo da história.",e));break;}};
  ui.clear();ui.bar(0,&if cfg!(feature="sg24"){format!("{} {}%",ui.title(),health)}else{format!("{}   {} {}%",ui.title(),ui.label("Vida","Life"),health)},true);let mut scroll=ui.scene(&data,0);
  loop{
   if data.options.is_empty(){ui.bar(ui.screen.size().rows-1,ui.label("Enter / Q","Enter / Q"),false);}
   tiny_game_waiting();
   match keys.read_key().unwrap_or_else(|_|panic!("Game display/input error")){
    Key::Char(b'q'|b'Q')|Key::Escape=>break 'game,
    Key::Up=>scroll=ui.scene(&data,scroll.saturating_sub(1)),
    Key::Down=>scroll=ui.scene(&data,scroll.saturating_add(1)),
    Key::Right|Key::Char(b' ')=>scroll=ui.scene(&data,scroll.saturating_add((ui.screen.size().rows-2)as i16)),
    Key::Left=>scroll=ui.scene(&data,scroll.saturating_sub((ui.screen.size().rows-2)as i16)),
    Key::Char(b @ b'0'..=b'9')=>{
     if let Some(option)=data.options.get((b-b'0')as usize){current_tag=option.tag.clone();health+=data.health;break;}
    },
    Key::Enter=>{if data.options.is_empty(){health+=data.health;break;}},
    _=>{}
   }
  }
  if health<=0{ui.message(&mut keys,ui.label("Você morreu :(","You're DEAD :("));break;}
 }
 keys.close().unwrap_or_else(|_|panic!("Game display/input error"));ui.screen.close().unwrap_or_else(|_|panic!("Game display/input error"));
}
unsafe extern "C"{fn tiny_game_stack();}
fn main(){unsafe{tiny_game_stack();}}
