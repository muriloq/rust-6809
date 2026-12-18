use coco_console::{Cell,CellRenderer,Position,Size,Style,display::BitmapRenderer};
use coco_graphics::{Pmode4,VideoMode,ColorConflictPolicy,font::Font};
use coco_video::MemoryBuffer;
static mut MEMORY:[u8;6144+2]=[0;6144+2];
pub fn run(a:u16,_:u16,_:u16)->u32{
 let bytes=unsafe{&mut *core::ptr::addr_of_mut!(MEMORY)};bytes[0]=0x6d;bytes[6144+1]=0xb7;
 let mut glyph=[0xf0;8];let Ok(font)=Font::from_mut(&mut glyph,b'A',8,8)else{return 1;};
 let Ok(video)=MemoryBuffer::new(Pmode4::MODE,&mut bytes[1..6144+1])else{return 2;};
 let Ok(mut d)=BitmapRenderer::<Pmode4,_>::from_video(video,font,32,ColorConflictPolicy::RecolorGroup)else{return 3;};
 if d.draw_cell(Position::new(0,0),Cell::new(b'A',Style::DEFAULT)).is_err(){return 4;}
 let before=d.memory().unwrap()[0];if before==0||before==0x80{return 5;}
 if d.cursor(Some(Position::new(0,0))).is_err()||d.cursor(None).is_err(){return 6;}
 if d.copy_cells(Position::new(0,0),Size::new(1,1),Position::new(1,1)).is_err(){return 7;}
 if d.font_mut().unwrap().set_glyph(b'A',&[0;8]).is_err(){return 8;}
 if d.draw_cell(Position::new(0,0),Cell::new(b'A',Style::DEFAULT)).is_err(){return 9;}
 drop(d);if bytes[0]!=0x6d||bytes[6144+1]!=0xb7{return 10;}
 let _=a;0x4652414d
}
