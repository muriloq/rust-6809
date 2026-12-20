use csv::ReaderBuilder;
use std::{fs,io::{Read,Seek,SeekFrom}};
use core::ptr::{read_volatile as read,write_volatile as write};
use core::sync::atomic::{compiler_fence,Ordering};
use coco_graphics::font::FONT_5X7;

const FIRST_TAG: &str = "BEGINNING";

struct Choice { tag: String, text: String }
struct Sentence { image:u8, text: String, health: i16, options: Vec<Choice> }

// The generated index contains UTF-8 byte ranges in the unchanged CSVs.
struct StoryEntry{tag:&'static str,image:u8,options:&'static[u8],offset:[u16;2],length:[u16;2]}
include!("story_index.rs");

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



unsafe extern "C"{fn tiny_game_stack();fn tiny_raster_start();fn tiny_raster_stop();fn tiny_raster_hold();fn tiny_raster_blank();fn tiny_footer_glyph(packet:*const u16);fn tiny_footer_pointers(rows:*const u16);}
#[repr(C)]
struct ImagePacket{source:*const u8,size:u16,tail:*const u8,tail_size:u16,output:*mut u8,capacity:u16}
const WIDTH:usize=40;
const HEIGHT:usize=4;
const PENDING:*mut u8=0x261c as*mut u8;
const SHADOW:*mut u8=0x2800 as*mut u8;
const fn placements()->[[u16;32];4]{
 let shifts=[0,6,4,2];let mut out=[[0;32];4];let mut phase=0;
 while phase<4{let mut bits=0;while bits<32{out[phase][bits]=((bits as u16)<<11)>>shifts[phase];bits+=1;}phase+=1;}out
}
// Keep complete compressed images until the file is closed and text is ready.
#[cfg(feature="deflate")]
unsafe extern "C"{fn tiny_inflate(packet:*const ImagePacket)->i16;}
#[cfg(not(feature="deflate"))]
unsafe extern "C"{fn tiny_rle(packet:*const ImagePacket)->i16;}
const IMAGE_HEAD:usize=if cfg!(feature="deflate"){1024}else{3072};
const IMAGE_LIMIT:usize=if cfg!(feature="deflate"){2560}else{4644};
static mut IMAGE_STAGE:[u8;IMAGE_HEAD]=[0;IMAGE_HEAD];
static PLACEMENTS:[[u16;32];4]=placements();
struct Ui{raster:Vec<u8>,row_count:usize,top:usize,painted:bool,portuguese:bool,running:bool,held:bool,next_image:u8,image_bytes:usize,image_tail:Vec<u8>}
impl Ui{
 fn open()->Self{
  unsafe{
   core::slice::from_raw_parts_mut(0x2600 as*mut u8,32).fill(0);
   // Native SG4 blank: black in every cell, including image redraws.
   core::slice::from_raw_parts_mut(0x400 as*mut u8,512).fill(0x80);
   core::slice::from_raw_parts_mut(0x0e00 as*mut u8,6144).fill(0x80);
   core::slice::from_raw_parts_mut(0x2e00 as*mut u8,32).fill(0xa5);
  }
  Self{raster:Vec::new(),row_count:0,top:0,painted:false,portuguese:false,running:false,held:false,next_image:0,image_bytes:0,image_tail:Vec::new()}
 }
 fn pause(&mut self){
  if self.running{unsafe{tiny_raster_hold();}self.running=false;self.held=true;}
  self.raster=Vec::new();self.row_count=0;self.painted=false;
 }
 fn close(&mut self){unsafe{core::slice::from_raw_parts_mut(0x400 as*mut u8,512).fill(0x60);}if self.running||self.held{unsafe{tiny_raster_stop();}self.running=false;self.held=false;}}
 fn load_image(&mut self,image:u8)->Result<(),&'static str>{
  let extension=if cfg!(feature="deflate"){*b"SGZ"}else{*b"RLE"};
  let name=[b'S',b'C',b'0'+image/10,b'0'+image%10,b'.',extension[0],extension[1],extension[2]];
  let name=unsafe{core::str::from_utf8_unchecked(&name)};
  let mut file=fs::File::open(name).map_err(|_|"Image file missing")?;
  let mut header=[0;2];file.read_exact(&mut header).map_err(|_|"Invalid image file")?;
  let size=u16::from_be_bytes(header)as usize;
  if size==0||size>IMAGE_LIMIT{return Err("Invalid image file");}
  let compressed=unsafe{core::slice::from_raw_parts_mut(core::ptr::addr_of_mut!(IMAGE_STAGE).cast::<u8>(),size.min(IMAGE_HEAD))};
  file.read_exact(compressed).map_err(|_|"Invalid image file")?;
  self.image_tail=vec![0;size.saturating_sub(IMAGE_HEAD)];
  file.read_exact(&mut self.image_tail).map_err(|_|"Invalid image file")?;drop(file);
  unsafe{write(0x262a as*mut u16,self.image_tail.as_ptr()as u16);write(0x262c as*mut u16,size as u16);}
  self.image_bytes=size;self.next_image=image;Ok(())
 }
 fn commit(&mut self){
  if self.next_image!=0{
   // Disk is closed and the text cache and complete compressed image are ready. Only
   // now blank briefly while replacing the front buffer; never during I/O.
   unsafe{
    tiny_game_transition_ready();tiny_raster_blank();
    let packet=ImagePacket{source:core::ptr::addr_of!(IMAGE_STAGE).cast::<u8>(),size:self.image_bytes.min(IMAGE_HEAD)as u16,tail:self.image_tail.as_ptr(),tail_size:self.image_tail.len()as u16,output:0x0e00 as*mut u8,capacity:4608};
    #[cfg(feature="deflate")]
    let failed=tiny_inflate(&packet)!=0;
    #[cfg(not(feature="deflate"))]
    let failed=tiny_rle(&packet)!=0;write(0x2629 as*mut u8,failed as u8);
    if failed{core::slice::from_raw_parts_mut(0x0e00 as*mut u8,4608).fill(0x80);}
    write(0x261a as*mut u8,self.next_image);
   }
   self.next_image=0;self.image_tail=Vec::new();
  }
  if !self.running{unsafe{core::slice::from_raw_parts_mut(0x2000 as*mut u8,1536).fill(0);}}
  compiler_fence(Ordering::SeqCst);unsafe{write(PENDING,1);}
  if !self.running{unsafe{tiny_raster_start();}self.running=true;}
  while unsafe{read(PENDING)}!=0{core::hint::spin_loop();}
  compiler_fence(Ordering::SeqCst);
  unsafe{let p=0x261b as*mut u8;write(p,read(p).wrapping_add(1));}
 }
 fn prepare(&mut self,lines:&[&str]){
  self.pause();
  // Build the word-wrapped document only once per situation.
  let mut rows:Vec<[u8;WIDTH]>=Vec::new();
  for line in lines{
   let mut row=[b' ';WIDTH];let mut length=0;
   for word in line.split_ascii_whitespace(){
    if length>0&&length+1+word.chars().count()>WIDTH{rows.push(row);row=[b' ';WIDTH];length=0;}
    if length>0{length+=1;}
    for character in word.chars(){
     if length==WIDTH{rows.push(row);row=[b' ';WIDTH];length=0;}
     row[length]=if (32..=255).contains(&(character as u32)){character as u8}else{b'?'};length+=1;
    }
   }
   if length>0{rows.push(row);}
  }
  self.row_count=rows.len();self.raster=vec![0;self.row_count.saturating_sub(8)*224];
  unsafe{core::slice::from_raw_parts_mut(SHADOW,6*224).fill(0);core::slice::from_raw_parts_mut(0x2640 as*mut u8,448).fill(0);}
  // Seven scanlines per document row; three empty margins stay in front.
  for (line,row)in rows.iter().enumerate(){for (column,&code)in row.iter().enumerate(){
   if code==b' '{continue;}
   let dest=unsafe{(if line<6{SHADOW.add(line*224)}else if line<8{(0x2640 as*mut u8).add((line-6)*224)}else{self.raster.as_mut_ptr().add((line-8)*224)}).add((8+column*6)/8)};
   let glyph=unsafe{FONT_5X7.as_ptr().add((code as usize-32)*7)};
   let table=PLACEMENTS[column&3].as_ptr();let packet=[dest as u16,glyph as u16,table as u16];
   unsafe{tiny_footer_glyph(packet.as_ptr());}
  }}
  // Precompute source addresses once. Scroll publication then takes four
  // native word loads/stores, within the short vertical-blank CPU window.
  for index in 0..self.row_count.max(HEIGHT){
   let source=unsafe{if index>=self.row_count{SHADOW.add(5*224)}else if index<6{SHADOW.add(index*224)}else if index<8{(0x2640 as*const u8).add((index-6)*224)}else{self.raster.as_ptr().add((index-8)*224)}};
   unsafe{write((0x2d40+index*2)as*mut u16,source as u16);}
  }
  drop(rows);self.painted=false;self.top=0;
 }
 fn body(&mut self,lines:&[&str]){self.prepare(lines);self.render(0);}
 fn render(&mut self,requested:usize)->i16{
  let top=requested.min(self.row_count.saturating_sub(HEIGHT));
  if self.painted&&top==self.top{return top as i16;}
  while self.running&&unsafe{read(PENDING)}!=0{core::hint::spin_loop();}
  unsafe{tiny_footer_pointers((0x2d40+top*2)as*const u16);}
  self.top=top;self.painted=true;unsafe{core::ptr::write_volatile(0x2618 as*mut u16,top as u16);}
  self.commit();top as i16
 }
 fn scroll(&mut self,delta:i16){
  let requested=if delta<0{self.top.saturating_sub((-delta)as usize)}else{self.top.saturating_add(delta as usize)};
  self.render(requested);
 }
 fn scene(&mut self,data:&Sentence){
  let options:Vec<String>=data.options.iter().enumerate().map(|(i,c)|format!("[{}] {}",i,c.text)).collect();
  let mut lines=vec![data.text.as_str()];for text in &options{lines.push(text.as_str());}
  self.prepare(&lines);
 }
 fn label(&self,pt:&'static str,en:&'static str)->&'static str{if self.portuguese{pt}else{en}}
 fn language(&mut self)->Option<bool>{
  report_tag("LANGUAGE");self.body(&["Português / English?","[1] Português","[2] English"]);
  loop{match key(){b'1'|b'P'=>return Some(true),b'2'|b'E'=>return Some(false),b'Q'|3|27=>return None,_=>{}}}
 }
 fn message(&mut self,text:&str){
  self.body(&[text,self.label("Enter/Q: BASIC","Enter/Q: BASIC")]);
  loop{match key(){13|b'Q'|3|27=>break,_=>{}}}
 }
}
#[unsafe(no_mangle)]
#[inline(never)]
pub extern "C" fn tiny_game_transition_ready(){unsafe{write(0x2628 as*mut u8,read(0x2628 as*mut u8).wrapping_add(1));}}
#[unsafe(no_mangle)]
#[inline(never)]
pub extern "C" fn tiny_game_waiting(){unsafe{write(0x2606 as*mut u8,2);}}
#[unsafe(no_mangle)]
#[inline(never)]
pub extern "C" fn tiny_game_poll_key()->u8{unsafe{read(0x2601 as*mut u8)}}
fn key()->u8{
 tiny_game_waiting();loop{let value=tiny_game_poll_key();if value!=0{unsafe{write(0x2601 as*mut u8,0);}return value;}core::hint::spin_loop();}
}
fn report_tag(tag:&str){for i in 0..16{unsafe{write((0x2608+i)as*mut u8,tag.as_bytes().get(i).copied().unwrap_or(0));}}}
#[unsafe(no_mangle)]
pub extern "C" fn tiny_game_run(){
 let mut ui=Ui::open();
 if ui.load_image(2).is_err(){ui.close();return;}
 let Some(portuguese)=ui.language()else{ui.close();return;};
 ui.portuguese=portuguese;
 let mut health=100;let mut current_tag=FIRST_TAG.to_string();
 'game:loop{
  ui.pause();report_tag(&current_tag);
  let data=match scene(portuguese,&current_tag){Ok(Some(s))=>s,Ok(None)=>{ui.message(ui.label("Fim da história.","End of the story."));break;},Err(e)=>{ui.message(ui.label("Erro ao ler a história.",e));break;}};
  ui.scene(&data);
  if let Err(e)=ui.load_image(data.image){ui.message(ui.label("Erro ao ler a imagem.",e));break;}
  ui.render(0);
  if unsafe{read(0x2629 as*mut u8)}!=0{ui.message("Invalid compressed image");break;}
  loop{match key(){
   b'Q'|3|27=>break 'game,
   94=>ui.scroll(-1),
   10=>ui.scroll(1),
   9|b' '=>ui.scroll(HEIGHT as i16),
   8=>ui.scroll(-(HEIGHT as i16)),
   b @ b'0'..=b'9'=>{if let Some(option)=data.options.get((b-b'0')as usize){current_tag=option.tag.clone();health+=data.health;break;}},
   13=>{if data.options.is_empty(){health+=data.health;break;}},_=>{}
  }}
  if health<=0{ui.message(ui.label("Você morreu :(","You're DEAD :("));break;}
 }
 ui.close();
}
fn main(){unsafe{tiny_game_stack();}}
