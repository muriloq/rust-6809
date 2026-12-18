use coco_console::{Cell,CellRenderer,Position,Style,display::BitmapRenderer};
use coco_graphics::{Pmode4,Mode,ColorConflictPolicy,font::{Font,FONT_6X8}};
use coco_video::MemoryBuffer;
static mut MEMORY:[u8;6146]=[0;6146];
static mut EDITABLE:[u8;1792]=[0;1792];
pub fn run(a:u16,_:u16,_:u16)->u32{
 let columns=if a==0{40}else{42};
 let bytes=unsafe{&mut *core::ptr::addr_of_mut!(MEMORY)};bytes[0]=0xa5;bytes[6145]=0x5a;
 let data=unsafe{&mut *core::ptr::addr_of_mut!(EDITABLE)};data.copy_from_slice(&FONT_6X8);
 let Ok(mut font)=Font::from_mut(data,32,6,8)else{return 1;};
 if font.row(b'a',0)!=0||font.row(b'A',0)!=0x70||font.row(0xe3,0)!=0x50||font.row(0xe3,1)!=0xa0||font.row(0xe7,7)!=0x40{return 2;}
 let glyph=[0x50,0xa0,0xf8,0x08,0x78,0x88,0x78,0];
 if font.set_glyph(0xe3,&glyph).is_err(){return 3;}
 let Ok(buffer)=MemoryBuffer::new(Mode::Pmode4,&mut bytes[1..6145])else{return 4;};
 let Ok(mut renderer)=BitmapRenderer::<Pmode4,_>::from_video(buffer,font,columns,ColorConflictPolicy::RejectConflict)else{return 5;};
 for flags in 0..4{
  let mut style=Style::DEFAULT;style.set_bold(flags&1!=0);style.set_underline(flags&2!=0);
  if renderer.draw_cell(Position::new(columns-1,0),Cell::new(0xe3,style)).is_err(){return 6;}
  if renderer.cursor(Some(Position::new(columns-1,0))).is_err()||renderer.cursor(None).is_err(){return 7;}
  let Ok(memory)=renderer.memory()else{return 8;};let left=(columns-1)*6;
  for y in 0..8usize{for x in 0..256u16{
   let inside=x>=left&&x<left+6;let bits=if y==7&&flags&2!=0{0xfc}else{glyph[y]|if flags&1!=0{glyph[y]>>1}else{0}};
   let expected=inside&&bits&(0x80>>(x-left))!=0;
   let actual=memory[y*32+(x/8)as usize]&(0x80>>(x%8))!=0;
   if actual!=expected{return 9;}
  }}
 }
 drop(renderer);if bytes[0]!=0xa5||bytes[6145]!=0x5a{return 10;}0x50544252
}
