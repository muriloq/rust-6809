pub fn run(a:u16,b:u16,_:u16)->u32 {
    #[cfg(all(target_arch="mc6809",target_os="decb"))]
    {
        use coco_runtime::console::{Cell,Display,Position,Style,display::{Framebuffer,Mode},font::Font,platform::{HdbDisplay,Machine,VideoState}};
        let mode=match a%5{0=>Mode::Vdg,1=>Mode::Sg12,2=>Mode::Sg24,3=>Mode::Pmode3,_=>Mode::Pmode4};
        let previous=unsafe{core::ptr::read_volatile(0xff22 as *const u8)};
        let address=if mode==Mode::Vdg{0x400}else{0xe00};
        let memory=unsafe{core::slice::from_raw_parts_mut(address as *mut u8,mode.bytes())};
        let glyph=[0xf8;8];
        let width=if mode==Mode::Pmode3{4}else{match b%3{0=>8,1=>6,_=>5}};
        let columns=if mode==Mode::Pmode3{32}else{match width{8=>32,6=>40,_=>51}};
        let fb=if matches!(mode,Mode::Pmode3|Mode::Pmode4){
            let Ok(font)=Font::new(&glyph,b'A',width,8)else{return 1;};
            Framebuffer::bitmap(mode,memory,font,columns)
        }else{Framebuffer::native(mode,memory)};
        let Ok(fb)=fb else{return 2;};
        let Ok(mut d)=(unsafe{HdbDisplay::claim(fb,VideoState::BASIC,Machine::Coco12,false)})else{return 3;};
        if unsafe{core::ptr::read_volatile(0xff22 as *const u8)}&0xf8!=mode.pia_bits(){return 4;}
        if d.draw_cell(Position::new(1,1),Cell::new(b'A',Style::DEFAULT)).is_err(){return 5;}
        if d.cursor(Some(Position::new(1,1))).is_err()||d.cursor(None).is_err(){return 6;}
        if d.close().is_err(){return 7;}
        if unsafe{core::ptr::read_volatile(0xff22 as *const u8)}&0xf8!=previous&0xf8{return 8;}
    }
    let _=(a,b);0x48444243
}
