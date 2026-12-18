use coco_console::{Cell,CellRenderer,Position,Size,Style,display::NativeGlyphRenderer};
use coco_graphics::Mode;
static mut MEMORY:[u8;6146]=[0;6146];
pub fn run(a:u16,_:u16,_:u16)->u32{
 let mode=match a%5{0=>Mode::Vdg,1=>Mode::Sg4,2=>Mode::Sg8,3=>Mode::Sg12,_=>Mode::Sg24};
 let bytes=unsafe{&mut *core::ptr::addr_of_mut!(MEMORY)};bytes[0]=0x6d;bytes[6145]=0xb7;
 let Ok(mut d)=NativeGlyphRenderer::native(mode,&mut bytes[1..6145])else{return 1;};
 if d.draw_cell(Position::new(1,1),Cell::new(b'A',Style::DEFAULT)).is_err(){return 2;}
 for y in 0..mode.text_repeats(){if d.memory().unwrap()[(mode.text_repeats()+y)*32+1]!=0x41{return 3;}}
 if d.copy_cells(Position::new(1,1),Size::new(1,1),Position::new(2,2)).is_err(){return 4;}
 drop(d);if bytes[0]!=0x6d||bytes[6145]!=0xb7{return 5;}0x4652414d
}
