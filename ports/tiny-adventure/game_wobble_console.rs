#[cfg(not(feature="music-full"))]
use csv::ReaderBuilder;
use std::{fs,io::{Read,Seek,SeekFrom}};
use core::ptr::{read_volatile as read,write_volatile as write};
use coco_graphics::font::FONT_5X7;

const FIRST_TAG: &str = "BEGINNING";
// Shared with GOBLIN.BAS. 2 requests a Disk BASIC boot after exit.
const BOOT_REQUEST: *mut u8 = 0x2829 as *mut u8;

struct Choice { tag: String, text: String }
struct Sentence { image:u8, text: String, health: i16, options: Vec<Choice> }

// The generated index contains UTF-8 byte ranges in the unchanged CSVs.
struct StoryEntry{tag:&'static str,image:u8,options:&'static[u8],offset:[u16;2],length:[u16;2]}
include!("story_index.rs");

#[cfg(not(feature="music-full"))]
#[inline(never)]
fn scene(portuguese:bool, tag: &str) -> Result<Option<Sentence>, &'static str> {
    let Some(entry)=STORY_INDEX.iter().find(|entry|entry.tag==tag)else{return Ok(None);};
    let language=portuguese as usize;
    let mut file = fs::File::open(if portuguese{"storypt.csv"}else{"story.csv"}).map_err(|_|"Cannot open STORY.CSV")?;
    file.seek(SeekFrom::Start(entry.offset[language]as u64)).map_err(|_|"Cannot seek STORY.CSV")?;
    let mut block=vec![0;entry.length[language]as usize];
    file.read_exact(&mut block).map_err(|_|"Cannot read STORY.CSV block")?;
    drop(file);
    let mut reader = ReaderBuilder::new().delimiter(b';').has_headers(false).buffer_capacity(256)
        .from_reader(block.as_slice());
    let mut found: Option<Sentence> = None;
    for row in reader.records() {
        let row = row.map_err(|_|"Invalid STORY.CSV record")?;
        let kind = row.get(0).unwrap_or("").trim_matches(|c:char|c.is_ascii_whitespace());
        if kind == "SITUATION" {
            if found.is_some() { break; }
            if row.get(1).unwrap_or("").trim_matches(|c:char|c.is_ascii_whitespace()) == tag {
                found = Some(Sentence {
                    image:entry.image,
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



#[cfg(feature="music-full")]
include!("packed_index.rs");

#[cfg(feature="music-full")]
#[inline(never)]
fn scene(portuguese:bool, tag:&str)->Result<Option<Sentence>, &'static str>{
 let Some(index)=STORY_INDEX.iter().position(|scene|scene.tag==tag)else{return Ok(None);};
 let (offset,length)=PACKED_STORY[portuguese as usize][index];
 let mut file=fs::File::open("SCENES.DAT").map_err(|_|"Cannot open SCENES.DAT")?;
 file.seek(SeekFrom::Start(offset as u64)).map_err(|_|"Cannot seek SCENES.DAT")?;
 let mut block=vec![0;length as usize];
 file.read_exact(&mut block).map_err(|_|"Cannot read SCENES.DAT block")?;
 let (health, body) = block.split_first_chunk::<2>().ok_or("Invalid SCENES.DAT header")?;
 let health = i16::from_be_bytes(*health);
 let mut fields=core::str::from_utf8(body).map_err(|_|"Invalid SCENES.DAT record")?.split('\0');
 let text=fields.next().unwrap_or("").to_string();
 let expected_options = STORY_INDEX[index].options.len();
 let mut options = Vec::new();
 while let Some(tag)=fields.next(){
  if options.len() == expected_options { return Err("Extra SCENES.DAT option"); }
  let text=fields.next().ok_or("Invalid SCENES.DAT option")?;
  options.push(Choice{tag:tag.to_string(),text:text.to_string()});
 }
 if options.len() != expected_options { return Err("Missing SCENES.DAT option"); }
 Ok(Some(Sentence{image:STORY_INDEX[index].image,text,health,options}))
}


// These entry points share the raster's SAM/PIA and DAC ownership. The
// stack trampoline enters Rust once while BANKED BASIC is suspended. The
// renderer publishes four row pointers before the next field, and keeps
// their backing storage live until the raster is held or stopped.
unsafe extern "C"{
 fn tiny_game_stack();fn tiny_wobble_start();fn tiny_wobble_hold();fn tiny_wobble_stop();
 fn tiny_wobble_tick()->u8;
 fn tiny_wobble_blank();
 fn tiny_footer_glyph(packet:*const u16);
 fn tiny_footer_queue(rows:*const u16);
}
#[cfg(feature="music")]
unsafe extern "C"{fn tiny_music_start();fn tiny_music_stop();}
const WIDTH:usize=40;
const HEIGHT:usize=4;
const MAX_TEXT_ROWS: usize = 512;
// Disk BASIC reserves $0E00..$3EFF for graphics with PCLEAR 7 / CLEAR
// 200,&H3EFF. Keep all video pages there, below the linked executable.
const FRAME:*mut u8=0x0fe0 as*mut u8; // SAM base $1000; 144 rows
// Keep the first footer scanline clear for the shifted Wobblemode field.
const FOOTER:*mut u8=0x2200 as*mut u8;
const GLYPH_TOP:usize=3*32;
const fn placements()->[[u16;32];4]{
 let shifts=[0,6,4,2];let mut out=[[0;32];4];let mut phase=0;
 while phase<4{let mut bits=0;while bits<32{out[phase][bits]=((bits as u16)<<11)>>shifts[phase];bits+=1;}phase+=1;}out
}
// The native text cache is discarded between scenes. Reuse it for
// most of the staged image, with the remainder in low graphics RAM.
const IMAGE_BYTES:usize=144*32;
const IMAGE_HIGH_BYTES:usize=core::mem::size_of::<TextCache>();
const IMAGE_LOW_BYTES:usize=IMAGE_BYTES-IMAGE_HIGH_BYTES;
const IMAGE_LOW:*mut u8=0x2840 as*mut u8;
#[repr(C)]
struct TextCache {
 shadow:[u8;6*224],
 transition:[u8;2*224],
 pointers:[u16;MAX_TEXT_ROWS],
}
union Workspace {
 text:core::mem::ManuallyDrop<TextCache>,
 image:[u8;IMAGE_HIGH_BYTES],
}
static mut WORKSPACE:Workspace=Workspace{image:[0;IMAGE_HIGH_BYTES]};
static PLACEMENTS:[[u16;32];4]=placements();
struct Ui{raster:Vec<u8>,row_count:usize,top:usize,painted:bool,portuguese:bool,running:bool,blanked:bool}
impl Ui{
 fn open()->Self{
  // The narrated loader shows a black page ending at $1000.
  // Leave its last row black until the first field sync.
  let reserved=if cfg!(feature="opening-voice"){32}else{0};
  unsafe{
   core::slice::from_raw_parts_mut(FRAME.add(reserved),4608+32+1536-reserved).fill(0);
  }
  Self{raster:Vec::new(),row_count:0,top:0,painted:false,portuguese:false,running:false,blanked:false}
 }
 fn pause(&mut self){
  self.raster=Vec::new();self.row_count=0;self.painted=false;
 }
 fn close(&mut self){if self.running{unsafe{tiny_wobble_stop();}self.running=false;}}
 fn hold_for_io(&mut self){
  if self.running&&!self.blanked {
   unsafe { tiny_wobble_hold(); }
   self.blanked=true;
  }
 }
 fn load_image(&mut self,image:Option<u8>)->Result<(),&'static str>{
  let mut file=if let Some(image)=image {
   let bundle=STORY_INDEX.iter().position(|entry|entry.image==image).ok_or("Image index missing")?;
   let offset=(bundle as u32)*4608;
   let mut file=fs::File::open("WOBBLE.DAT").map_err(|_|"Cannot open WOBBLE.DAT")?;
   file.seek(SeekFrom::Start(offset as u64)).map_err(|_|"Cannot seek WOBBLE.DAT")?;
   file
  }else{
   #[cfg(feature="opening-voice")]
   {
    let mut file=fs::File::open("TITLE.DAT").map_err(|_|"Cannot open TITLE.DAT")?;
    let mut header=[0;5];
    file.read_exact(&mut header).map_err(|_|"Cannot read title header")?;
    if header!=[0,0x12,0,0x0f,0xe0]{return Err("Invalid title header");}
    file
   }
   #[cfg(not(feature="opening-voice"))]
   fs::File::open("TITLE.DAT").map_err(|_|"Cannot open TITLE.DAT")?
  };
  // SAFETY: The raster has not started or is held by hold_for_io. Neither
  // staging region overlaps the visible image. The text cache is inactive.
  unsafe {
   let upper=core::ptr::addr_of_mut!(WORKSPACE.image).cast::<u8>();
   file.read_exact(core::slice::from_raw_parts_mut(IMAGE_LOW,IMAGE_LOW_BYTES)).map_err(|_|"Cannot read image")?;
   file.read_exact(core::slice::from_raw_parts_mut(upper,IMAGE_HIGH_BYTES)).map_err(|_|"Cannot read image")?;
   drop(file);
   let reserved=if cfg!(feature="opening-voice")&&image.is_none()&&!self.running{32}else{0};
   core::ptr::copy_nonoverlapping(IMAGE_LOW.add(reserved),FRAME.add(reserved),IMAGE_LOW_BYTES-reserved);
   core::ptr::copy_nonoverlapping(upper,FRAME.add(IMAGE_LOW_BYTES),IMAGE_HIGH_BYTES);
  }
  Ok(())
 }
 fn commit(&mut self){
  let cache=unsafe{core::ptr::addr_of_mut!(WORKSPACE.text).cast::<TextCache>()};
  let rows=unsafe{core::ptr::addr_of!((*cache).pointers).cast::<u16>()};
  if self.running&&!self.blanked {
   // Publish only pointers here. The next field copies during the scene.
   unsafe { tiny_footer_queue(rows.add(self.top)); }
   return;
  }
  let base=FOOTER;
  if self.blanked {
   unsafe {
    tiny_wobble_blank();
    core::slice::from_raw_parts_mut(base,1536).fill(0);
   }
  }
  for i in 0..HEIGHT{
   let source=unsafe{core::ptr::read_unaligned(rows.add(self.top+i))}as*const u8;
   let destination=unsafe{base.add(GLYPH_TOP+i*320)};
   unsafe{core::ptr::copy_nonoverlapping(source,destination,224);}
  }
  unsafe{
   if !self.running||self.blanked{tiny_wobble_start();self.running=true;self.blanked=false;}
  }
 }
 fn prepare(&mut self,lines:&[&str])->Result<(), &'static str>{
  self.pause();
  // Build the word-wrapped document only once per situation.
  let mut rows: Vec<[u8; WIDTH]> = Vec::new();
  fn push_row(rows: &mut Vec<[u8; WIDTH]>, row: [u8; WIDTH]) -> Result<(), &'static str> {
   if rows.len() == MAX_TEXT_ROWS { return Err("Too many console rows"); }
   rows.try_reserve(1).map_err(|_| "Console text exceeds memory")?;
   rows.push(row);
   Ok(())
  }
  for line in lines{
   let mut row=[b' ';WIDTH];let mut length=0;
   for word in line.split_ascii_whitespace(){
    if length>0&&length+1+word.chars().count()>WIDTH{push_row(&mut rows, row)?;row=[b' ';WIDTH];length=0;}
    if length>0{length+=1;}
    for character in word.chars(){
     if length==WIDTH{push_row(&mut rows, row)?;row=[b' ';WIDTH];length=0;}
     row[length]=if (32..=255).contains(&(character as u32)){character as u8}else{b'?'};length+=1;
    }
   }
   if length>0{push_row(&mut rows, row)?;}
  }
  let raster_bytes = rows.len().saturating_sub(8).checked_mul(224)
      .ok_or("Console raster exceeds address space")?;
  self.raster.try_reserve_exact(raster_bytes).map_err(|_| "Console raster exceeds memory")?;
  self.raster.resize(raster_bytes, 0);
  self.row_count = rows.len();
  // SAFETY: Disk I/O has released the image view. The raster is stopped or
  // held while preparing the cache, and the row count fits its pointer table.
  let cache=unsafe{core::ptr::addr_of_mut!(WORKSPACE.text).cast::<TextCache>()};
  let shadow=unsafe{core::ptr::addr_of_mut!((*cache).shadow).cast::<u8>()};
  let transition=unsafe{core::ptr::addr_of_mut!((*cache).transition).cast::<u8>()};
  unsafe{core::slice::from_raw_parts_mut(shadow,6*224).fill(0);core::slice::from_raw_parts_mut(transition,448).fill(0);}
  // Seven scanlines per document row; three empty margins stay in front.
  for (line,row)in rows.iter().enumerate(){for (column,&code)in row.iter().enumerate(){
   if code==b' '{continue;}
   let dest=unsafe{(if line<6{shadow.add(line*224)}else if line<8{transition.add((line-6)*224)}else{self.raster.as_mut_ptr().add((line-8)*224)}).add((8+column*6)/8)};
   let glyph=unsafe{FONT_5X7.as_ptr().add((code as usize-32)*7)};
   let table=PLACEMENTS[column&3].as_ptr();let packet=[dest as u16,glyph as u16,table as u16];
   // SAFETY: Each packet contains three target words. The glyph and placement
   // table are static, and the seven scanline writes fit the selected row.
   // The assembly consumes the packet before returning.
   unsafe{tiny_footer_glyph(packet.as_ptr());}
  }}
  // Precompute source addresses once. Scroll publication then takes four
  // native word loads/stores, within the short vertical-blank CPU window.
  let pointers=unsafe{core::ptr::addr_of_mut!((*cache).pointers).cast::<u16>()};
  for index in 0..self.row_count.max(HEIGHT){
   let source=unsafe{if index>=self.row_count{shadow.add(5*224)}else if index<6{shadow.add(index*224)}else if index<8{transition.add((index-6)*224)}else{self.raster.as_ptr().add((index-8)*224)}};
   unsafe{core::ptr::write_unaligned(pointers.add(index),source as u16);}
  }
  drop(rows);self.painted=false;self.top=0;
  Ok(())
 }
 fn body(&mut self, lines: &[&str]) -> Result<(), &'static str> {
  self.prepare(lines)?;
  self.render(0);
  Ok(())
 }
 fn render(&mut self,requested:usize)->i16{
  let top=requested.min(self.row_count.saturating_sub(HEIGHT));
  if self.painted&&top==self.top{return top as i16;}
  self.top=top;self.painted=true;unsafe{core::ptr::write_volatile(0x2818 as*mut u16,top as u16);}
  self.commit();top as i16
 }
 fn scroll(&mut self,delta:i16){
  let requested=if delta<0{self.top.saturating_sub((-delta)as usize)}else{self.top.saturating_add(delta as usize)};
  self.render(requested);
 }
 fn scene(&mut self,data:&Sentence)->Result<(), &'static str>{
  let options:Vec<String>=data.options.iter().enumerate().map(|(i,c)|format!("[{}] {}",i,c.text)).collect();
  let mut lines=vec![data.text.as_str()];for text in &options{lines.push(text.as_str());}
  self.prepare(&lines)
 }
 fn label(&self,pt:&'static str,en:&'static str)->&'static str{if self.portuguese{pt}else{en}}
 fn language(&mut self)->Option<bool>{
  report_tag("LANGUAGE");self.body(&["Português / English?","[1] Português","[2] English"]).ok()?;
  loop{match key(){b'1'|b'P'=>return Some(true),b'2'|b'E'=>return Some(false),b'Q'|3|27=>return None,_=>{}}}
 }
 fn ending_menu(&mut self,text:&str,narrative:Option<&str>)->bool{
  let lines=[text,self.label("[0] Reiniciar","[0] Restart"),"[1] BASIC",narrative.unwrap_or("")];
  if self.body(&lines).is_err() { return false; }
  loop{match key(){
   b'0'=>return true,
   b'1'|b'Q'|3|27=>return false,
   94=>self.scroll(-1),
   10=>self.scroll(1),
   9|b' '=>self.scroll(HEIGHT as i16),
   8=>self.scroll(-(HEIGHT as i16)),
   _=>{}
  }}
 }
 fn vault(&mut self,data:&Sentence)->Result<(), &'static str>{
  let [_, basic_choice] = data.options.as_slice() else { return Err("Invalid VAULT options"); };
  self.scene(data)?;
  self.render(0);
  loop{match key(){
   b'0'=>break,
   b'1'|b'Q'|3|27=>return Ok(()),
   94=>self.scroll(-1),
   10=>self.scroll(1),
   9|b' '=>self.scroll(HEIGHT as i16),
   8=>self.scroll(-(HEIGHT as i16)),
   _=>{}
  }}
  self.hold_for_io();
  report_tag("DISK2");
  let basic=format!("[1] {}",basic_choice.text);
  self.body(&[self.label("Insira o disco 2 no drive 0.","Insert Disk 2 in drive 0."),
              self.label("[Enter] Continuar","[Enter] Continue"),basic.as_str()])?;
  loop{match key(){
   13=>{unsafe{write(BOOT_REQUEST,2);}return Ok(());},
   b'1'|b'Q'|3|27=>return Ok(()),
   _=>{}
  }}
 }
}
#[unsafe(no_mangle)]
#[inline(never)]
pub extern "C" fn tiny_game_transition_ready(){unsafe{write(0x2828 as*mut u8,read(0x2828 as*mut u8).wrapping_add(1));}}
#[unsafe(no_mangle)]
#[inline(never)]
pub extern "C" fn tiny_game_waiting(){unsafe{write(0x2806 as*mut u8,2);}}
#[unsafe(no_mangle)]
#[inline(never)]
pub extern "C" fn tiny_game_poll_key()->u8{unsafe{read(0x2801 as*mut u8)}}
fn key()->u8{
 tiny_game_waiting();
 loop {
   let value=unsafe{tiny_wobble_tick()};
   if value!=0 {
     while unsafe{tiny_wobble_tick()}==value {}
     return value;
   }
 }
}
fn report_tag(tag:&str){for i in 0..16{unsafe{write((0x2808+i)as*mut u8,tag.as_bytes().get(i).copied().unwrap_or(0));}}}
#[inline(never)]
fn play_story(ui:&mut Ui,portuguese:bool)->Option<(&'static str,Option<String>)>{
 #[cfg(feature="music")]
 unsafe{tiny_music_start();}
 let mut health=100;let mut current_tag=FIRST_TAG.to_string();
 loop{
  ui.hold_for_io();
  ui.pause();report_tag(&current_tag);
  let data=match scene(portuguese,&current_tag){
   Ok(Some(s))=>s,
   Ok(None)=>return Some((ui.label("Fim da história.","End of the story."),None)),
   Err(e)=>return Some((ui.label("Erro ao ler a história.",e),None)),
  };
  if let Err(e)=ui.load_image(Some(data.image)){return Some((ui.label("Erro ao ler a imagem.",e),None));}
  if current_tag == "VAULT" {
   return ui.vault(&data).err().map(|e| (ui.label("Erro nas opções de VAULT.", e), None));
  }
  if data.options.is_empty(){
   let message=if health+data.health<=0{ui.label("Você morreu :(","You're DEAD :(")}
               else{ui.label("Fim da história.","End of the story.")};
   return Some((message,Some(data.text)));
  }
  if let Err(e) = ui.scene(&data) {
   return Some((ui.label("Texto excede a memória do console.", e), None));
  }
  ui.render(0);
  loop{match key(){
   b'Q'|3|27=>return None,
   94=>ui.scroll(-1),
   10=>ui.scroll(1),
   9|b' '=>ui.scroll(HEIGHT as i16),
   8=>ui.scroll(-(HEIGHT as i16)),
   b @ b'0'..=b'9'=>{if let Some(option)=data.options.get((b-b'0')as usize){ui.hold_for_io();current_tag=option.tag.clone();health+=data.health;break;}},
   _=>{}
  }}
  if health<=0{return Some((ui.label("Você morreu :(","You're DEAD :("),None));}
 }
}

#[unsafe(no_mangle)]
pub extern "C" fn tiny_game_run(){
 unsafe{write(BOOT_REQUEST,0);}
 let mut ui=Ui::open();
 loop{
  ui.pause();
  if ui.load_image(None).is_err(){break;}
  let Some(portuguese)=ui.language()else{break;};
  ui.portuguese=portuguese;
  let Some((message,narrative))=play_story(&mut ui,portuguese)else{break;};
  if !ui.ending_menu(message,narrative.as_deref()){break;}
  ui.hold_for_io();
  #[cfg(feature="music")]
  unsafe{tiny_music_stop();}
 }
 ui.close();
}
fn main(){unsafe{tiny_game_stack();}}
