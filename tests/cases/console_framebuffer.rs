use coco_runtime::console::{Cell, Display, Position, Size, Style, display::{Framebuffer,Mode}, font::Font};
static mut MEMORY:[u8;6146]=[0;6146];
pub fn run(a:u16,b:u16,_:u16)->u32 {
    let bytes=unsafe{&mut *core::ptr::addr_of_mut!(MEMORY)};
    bytes.fill(0); bytes[0]=0x6d; bytes[6145]=0xb7;
    let mode=match a%5{0=>Mode::Vdg,1=>Mode::Sg12,2=>Mode::Sg24,3=>Mode::Pmode3,_=>Mode::Pmode4};
    let mut glyph=[0xf8;8];
    let bitmap=matches!(mode,Mode::Pmode3|Mode::Pmode4);
    let width=if mode==Mode::Pmode3{4}else{match b%3{0=>8,1=>6,_=>5}};
    let columns=if mode==Mode::Pmode3{32}else{match width{8=>32,6=>40,_=>51}};
    let mut d=match if bitmap {
        let Ok(font)=Font::from_mut(&mut glyph,b'A',width,8)else{return 1;};
        Framebuffer::bitmap(mode,&mut bytes[1..6145],font,columns)
    }else{Framebuffer::native(mode,&mut bytes[1..6145])} {Ok(d)=>d,Err(_)=>return 2};
    if d.draw_cell(Position::new(1,1),Cell::new(b'A',Style::new(3,0))).is_err(){return 3;}
    if bitmap {
        let x=width as usize;
        if mode==Mode::Pmode4 {
            if d.memory()[8*32+x/8]&(0x80>>(x%8))==0{return 4;}
        }else if d.memory()[8*32+1]!=0xff{return 5;}
    }else{
        let repeats=match mode{Mode::Sg12=>6,Mode::Sg24=>12,_=>1};
        for line in 0..repeats {if d.memory()[(repeats+line)*32+1]!=0x41{return 6;}}
    }
    if d.copy_cells(Position::new(1,1),Size::new(1,1),Position::new(2,2)).is_err(){return 7;}
    if bitmap {
        if d.font_mut().unwrap().set_glyph(b'A',&[0;8]).is_err(){return 8;}
        if d.draw_cell(Position::new(1,1),Cell::new(b'A',Style::DEFAULT)).is_err(){return 9;}
    }
    drop(d);
    if bytes[0]!=0x6d||bytes[6145]!=0xb7{return 10;}
    0x4652414d
}
