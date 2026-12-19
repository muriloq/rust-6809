use coco_graphics::{compiled_font::{CompiledFont,CompiledGlyph,GlyphPacket},ColorConflictPolicy as Policy,Error};
unsafe extern "C" fn one(packet:*const GlyphPacket){
 let p=unsafe{&*packet};unsafe{let old=core::ptr::read_volatile(p.destination);core::ptr::write_volatile(p.destination,(old&127)|(p.foreground&128));}
}
static GLYPHS:[CompiledGlyph;1]=[CompiledGlyph{code:b'A',routines:&[one]}];
static FONT:CompiledFont=unsafe{CompiledFont::from_generated(8,1,1,0,1,1,8,&GLYPHS)};
#[test]
fn rejects_invalid_calls_without_touching_memory(){
 let mut memory=[0x55];
 for (x,y,code,fg,bg)in [(8,0,b'A',0,255),(0,1,b'A',0,255),(1,0,b'A',0,255),(0,0,b'B',0,255),(0,0,b'A',2,255),(u16::MAX,0,b'A',0,255)]{
  assert!(FONT.draw(&mut memory,x,y,code,fg,bg,Policy::RejectConflict).is_err());assert_eq!(memory,[0x55]);
 }
 assert_eq!(FONT.draw(&mut[],0,0,b'A',0,255,Policy::RejectConflict),Err(Error::BufferTooSmall));
 FONT.draw(&mut memory,0,0,b'A',255,0,Policy::RejectConflict).unwrap();assert_eq!(memory,[0xd5]);
 FONT.draw(&mut memory,0,0,b'A',0,255,Policy::RejectConflict).unwrap();assert_eq!(memory,[0x55]);
}
unsafe extern "C" fn pair(packet:*const GlyphPacket){let p=unsafe{&*packet};unsafe{core::ptr::write_volatile(p.destination,p.foreground);}}
static PAIRS:[CompiledGlyph;1]=[CompiledGlyph{code:b'A',routines:&[pair]}];
static SG:CompiledFont=unsafe{CompiledFont::from_generated(64,192,6144,3,2,1,2,&PAIRS)};
#[test]
fn semigraphics_requires_explicit_group_recoloring_and_shared_ink(){
 let mut memory=[0x80;6144];
 for policy in [Policy::RejectConflict,Policy::PreserveGroupColor]{assert_eq!(SG.draw(&mut memory,0,0,b'A',0x9f,0x90,policy),Err(Error::Unsupported));}
 assert_eq!(SG.draw(&mut memory,0,0,b'A',0x9f,0x80,Policy::RecolorGroup),Err(Error::InvalidInput));
 assert_eq!(memory,[0x80;6144]);SG.draw(&mut memory,62,191,b'A',0x9f,0x90,Policy::RecolorGroup).unwrap();assert_eq!(memory[6143],0x9f);assert!(memory[..6143].iter().all(|&v|v==0x80));
}
