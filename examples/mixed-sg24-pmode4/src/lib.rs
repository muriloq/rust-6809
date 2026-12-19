//! NTSC CoCo 1/2 raster prototype: 144 SG24 lines + 48 PMODE 4 lines.
#![no_std]
use coco_graphics::{Surface,Pmode4,BinaryColor,ColorConflictPolicy,font::Font};
const LINES:[&str;4]=[
 "Você está diante de uma caverna escura.",
 "Há goblins lá dentro. A aventura começa!",
 "Imagem SG24 + texto PMODE 4/40 colunas.",
 "Q: voltar ao BASIC",
];
unsafe extern "C"{fn mixed_raster_run()->u16;}
fn prepare()->Result<(),u16>{
 let memory=unsafe{core::slice::from_raw_parts_mut(0x0e00 as*mut u8,6144)};
 let mut bitmap=Surface::<Pmode4>::from_bytes(memory).map_err(|_|1u16)?;
 for y in 144..192{bitmap.span(0,y,256,BinaryColor::On,ColorConflictPolicy::RecolorGroup).map_err(|_|2u16)?;}
 let font=Font::console_standard();
 for (line,text) in LINES.iter().enumerate(){
  for (column,ch) in text.chars().take(40).enumerate(){
   let glyph=font.glyph_rows(ch as u8).ok_or(3u16)?;
   for (row,&bits) in glyph.iter().enumerate(){for x in 0..5{
    if bits&(128>>x)!=0{bitmap.write_pixel(8+column as u16*6+x,148+line as u16*10+row as u16,BinaryColor::Off,ColorConflictPolicy::RecolorGroup).map_err(|_|4u16)?;}
   }}
  }
 }
 Ok(())
}
#[unsafe(no_mangle)]
pub extern "C" fn coco_main()->u16{
 if let Err(code)=prepare(){return code;}
 unsafe{mixed_raster_run()}
}
#[panic_handler]
fn panic(_: &core::panic::PanicInfo)->!{loop{core::hint::spin_loop();}}
