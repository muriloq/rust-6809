pub fn run(a:u16,b:u16,_:u16)->u32 {
    #[cfg(target_os="os9")]
    {
        use coco_runtime::{fs::{File,OpenOptions},console::{Cell,Display,Position,Style,display::Mode,font::Font,platform::{Os9Display,Os9Level}}};
        fn open(path:&str)->Option<File>{OpenOptions::new().read(true).write(true).open(path).ok()}
        let (file,level)=match open("/v1"){Some(f)=>(f,Os9Level::Two),None=>match open("/term"){Some(f)=>(f,Os9Level::One),None=>return 1}};
        let mode=match a%5{0=>Mode::Vdg,1=>Mode::Sg12,2=>Mode::Sg24,3=>Mode::Pmode3,_=>Mode::Pmode4};
        let glyph=[0xf8;8];
        let width=if mode==Mode::Pmode3{4}else{match b%3{0=>8,1=>6,_=>5}};
        let columns=if mode==Mode::Pmode3{32}else{match width{8=>32,6=>40,_=>51}};
        let display=if matches!(mode,Mode::Pmode3|Mode::Pmode4){
            let Ok(f)=Font::new(&glyph,b'A',width,8)else{return 2;};
            unsafe{Os9Display::bitmap(file,mode,f,columns,false,level)}
        }else{unsafe{Os9Display::native(file,mode,level)}};
        let mut d=match display{Ok(d)=>d,Err(coco_runtime::console::Error::Io(coco_runtime::io::Error::Os(e)))=>return 0xdd000000|e as u32,Err(_)=>return 3};
        if d.draw_cell(Position::new(1,1),Cell::new(b'A',Style::DEFAULT)).is_err(){return 4;}
        if mode==Mode::Vdg||mode==Mode::Sg12||mode==Mode::Sg24 {
            let repeats=match mode{Mode::Sg12=>6,Mode::Sg24=>12,_=>1};
            for y in 0..repeats {if d.framebuffer().unwrap().memory()[(repeats+y)*32+1]!=0x41{return 5;}}
        }else{
            let x=width as usize;
            if mode==Mode::Pmode4&&d.framebuffer().unwrap().memory()[8*32+x/8]&(0x80>>(x%8))==0{return 6;}
            if mode==Mode::Pmode3&&d.framebuffer().unwrap().memory()[8*32+1]!=0xff{return 7;}
        }
        if d.close().is_err()||d.close().is_err(){return 8;}
    }
    let _=(a,b);0x4f533943
}
