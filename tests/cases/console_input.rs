#[cfg(target_os="os9")]
unsafe extern "C" {fn coco_test_input_phase(phase:u16);fn coco_console_os9_options(packet:*mut u8)->u16;}
#[cfg(target_os="os9")]
fn exercise(keys:[u8;3])->Result<(),u32>{
    use coco_runtime::{fs::File,io::{Read,Stdin}};
    use coco_console::{Key,KeyEncoding,Keyboard,platform::Os9Input};
    let file=File::open("/term").map_err(|_|1u32)?;
    let observer=file.try_clone().map_err(|_|2u32)?;
    let mut options=[0u8;34];options[0]=observer.as_raw_fd()as u8;
    if unsafe{coco_console_os9_options(options.as_mut_ptr())}!=0{return Err(3);}
    let input=unsafe{Os9Input::claim(file)}.map_err(|_|4u32)?;
    let mut keyboard=Keyboard::with_encoding(input,KeyEncoding::Os9);
    if keyboard.input_ready()!=Ok(false)||keyboard.try_read_byte()!=Ok(None){return Err(5);}
    for i in 0..3 {
        unsafe{coco_test_input_phase(1+2*i as u16);}
        let mut ready=false;
        for _ in 0..120 {if keyboard.input_ready().map_err(|_|6u32)?{ready=true;break;}let _=coco_runtime::os9::sleep_ticks(1);}
        if !ready{return Err(7);}
        unsafe{coco_test_input_phase(2+2*i as u16);}
        let _=coco_runtime::os9::sleep_ticks(8);
        if keyboard.input_ready()!=Ok(true){return Err(8);}
        let actual=match i {
            0=>keyboard.try_read_char().map_err(|_|9u32)?.ok_or(10u32)? as u8,
            1=>keyboard.read_char().map_err(|_|11u32)? as u8,
            _=>match keyboard.read_key().map_err(|_|12u32)?{Key::Char(c)=>c,_=>return Err(13)},
        };
        if actual!=keys[i]{return Err(0x100|actual as u32);}
        if keyboard.input_ready()!=Ok(false){return Err(14);}
    }
    keyboard.close().map_err(|_|15u32)?;
    let mut restored=[0u8;34];restored[0]=observer.as_raw_fd()as u8;
    if unsafe{coco_console_os9_options(restored.as_mut_ptr())}!=0||restored[2..]!=options[2..]{return Err(16);}
    let mut tail=[0;4];if Stdin.read_exact(&mut tail).is_err()||tail!=[0x52,0,0xff,13]{return Err(17);}
    Ok(())
}
pub fn run(a:u16,b:u16,c:u16)->u32{
    #[cfg(target_os="os9")]
    {
        let result=exercise([a as u8,b as u8,c as u8]);
        unsafe{coco_test_input_phase(7);}
        if let Err(e)=result{return e;}
    }
    let _=(a,b,c);0x494e5054
}
