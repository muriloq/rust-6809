use coco_runtime::console::{Cell, Position, Size, Terminal, display::CellDisplay};
pub fn run(a:u16,_:u16,_:u16)->u32 {
    let mut screen=[Cell::BLANK;32]; let mut canvas=[Cell::BLANK;64];
    let Ok(display)=CellDisplay::new(&mut screen,Size::new(8,4)) else{return 1;};
    let Ok(mut t)=Terminal::with_canvas(display,16,&mut canvas) else{return 2;};
    if t.set_line_wrap(false).is_err() || t.set_auto_scroll(false).is_err(){return 3;}
    if t.write_str("abcdefghijklmnopqr").is_err(){return 4;}
    if t.cell(15,0).unwrap().glyph!=b'p'||t.cell(0,1).unwrap().glyph!=b' '||t.viewport_column()!=0{return 5;}
    if t.pan_right(8).is_err()||t.display().cells()[0].glyph!=b'i'{return 6;}
    if t.cursor_position()!=Position::new(15,0){return 7;}
    if t.move_to(0,3).is_err()||t.write_str("OLD\nNEW").is_err(){return 8;}
    if t.cell(0,3).unwrap().glyph!=b'N'||t.cell(0,0).unwrap().glyph!=b'a'{return 9;}
    if t.set_scroll_region(1..4).is_err()||t.scroll_up(1).is_err(){return 10;}
    if t.cell(0,2).unwrap().glyph!=b'N'||t.cell(0,3).unwrap().glyph!=b' '{return 11;}
    if t.set_viewport_column(0).is_err()||t.batch().at(1,1).text("+---+").down(1).left(5).text("|   |").down(1).left(5).text("+---+").finish().is_err(){return 12;}
    if t.cell(1,1).unwrap().glyph!=b'+'||t.cell(1,2).unwrap().glyph!=b'|'||t.cell(1,3).unwrap().glyph!=b'+'{return 13;}
    for &byte in b"\x1b[2;2H\x1b[31;7mZ\x1b[?7h" {if t.write_bytes(&[byte]).is_err(){return 14;}}
    let c=t.cell(1,1).unwrap(); if c.glyph!=b'Z'||c.style.foreground()!=1||!c.style.inverse()||!t.line_wrap(){return 15;}
    if t.write_bytes(&[b'A'+(a%26)as u8]).is_err(){return 16;}
    if t.cell(2,1).unwrap().glyph!=b'A'+(a%26)as u8{return 17;}
    0x434f4e53
}
