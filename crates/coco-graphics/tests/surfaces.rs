use coco_graphics::*;
use coco_graphics::font::Font;
use ColorConflictPolicy::*;

fn storage<M:VideoMode>(){
    let mut bytes=vec![0x5a;M::BUFFER_BYTES+2];
    {let mut s=Surface::<M>::new(&mut bytes[1..M::BUFFER_BYTES+1]).unwrap();
     assert_eq!(s.bytes().len(),M::BUFFER_BYTES);
     assert_eq!(s.set_probe(),());
     assert!(matches!(s.pixel(M::WIDTH,0),Err(Error::InvalidInput)));}
    assert_eq!(bytes[0],0x5a);assert_eq!(bytes[M::BUFFER_BYTES+1],0x5a);
    assert!(matches!(Surface::<M>::new(&mut bytes[..M::BUFFER_BYTES-1]),Err(Error::BufferTooSmall)));
}
trait Probe{fn set_probe(&mut self);}
impl<M:VideoMode>Probe for Surface<'_,M>{fn set_probe(&mut self){
    for y in 0..M::HEIGHT{for x in 0..M::WIDTH{
        let n=if M::KIND==0{((x+y)&1)as u8}else if M::KIND==1{((x+y)&3)as u8}else{8|((y/2)&7)as u8};
        self.write_pixel(x,y,M::Color::from_code(n),RecolorGroup).unwrap();
    }}
    for y in 0..M::HEIGHT{for x in 0..M::WIDTH{
        let n=if M::KIND==0{((x+y)&1)as u8}else if M::KIND==1{((x+y)&3)as u8}else{8|((y/2)&7)as u8};
        assert_eq!(self.pixel(x,y).unwrap().code(),n);
    }}
}}
#[test]fn nine_native_modes_are_bounded(){
 storage::<Pmode0>();storage::<Pmode1>();storage::<Pmode2>();storage::<Pmode3>();storage::<Pmode4>();storage::<Sg4>();storage::<Sg8>();storage::<Sg12>();storage::<Sg24>();
}
#[test]fn independent_bitmap_byte_oracles(){
 fn check<M:BitmapMode>(){let mut b=vec![0;M::BUFFER_BYTES];let mut s=Surface::<M>::new(&mut b).unwrap();let mut expected=vec![0;M::BUFFER_BYTES];
  for y in 0..M::HEIGHT{for x in 0..M::WIDTH{let v=((x*3+y*5)&if M::KIND==0{1}else{3})as u8;s.set_pixel(x,y,M::Color::from_code(v)).unwrap();
   let ppb=if M::KIND==0{8}else{4};let bits=if M::KIND==0{1}else{2};let shift=(ppb-1-x%ppb)*bits;let o=y as usize*(M::WIDTH/ppb)as usize+(x/ppb)as usize;expected[o]|=v<<shift;
  }}assert_eq!(s.bytes(),expected);}
 check::<Pmode0>();check::<Pmode1>();check::<Pmode2>();check::<Pmode3>();check::<Pmode4>();
}
#[test]fn every_sg24_pair_and_scanline_phase_is_canonical(){
 let mut b=[0;6144];let mut s=Surface::<Sg24>::new(&mut b).unwrap();
 for y in 0..192{for mask in 0..4{for ink in 0..8{
  s.write_pair(31,y,Ink::new(ink).unwrap(),mask&2!=0,mask&1!=0).unwrap();
  let byte=0x80|(ink<<4)|(if mask&2!=0{10}else{0})|(if mask&1!=0{5}else{0});
  assert_eq!(s.bytes()[y as usize*32+31],byte);
  // Independent VDG decoder selects upper or lower SG4 pair by scanline phase.
  let visible=if y%12<6{(byte>>2)&3}else{byte&3};assert_eq!(visible,mask);
 }}}
}
#[test]fn sg4_and_extended_groups_have_different_vertical_attributes(){
 let mut b=[0;512];let mut s=Surface::<Sg4>::new(&mut b).unwrap();s.write_group(0,0,15,Ink::Red).unwrap();
 let before=s.bytes().to_vec();assert_eq!(s.try_set_pixel(0,0,SgColor::Ink(Ink::Blue)),Err(Error::ColorConflict));assert_eq!(s.bytes(),before);
 s.write_pixel(0,0,SgColor::Ink(Ink::Blue),PreserveGroupColor).unwrap();assert_eq!(s.pixel(0,0),Ok(SgColor::Ink(Ink::Red)));
 s.write_pixel(0,0,SgColor::Ink(Ink::Blue),RecolorGroup).unwrap();assert_eq!(s.pixel(1,1),Ok(SgColor::Ink(Ink::Blue)));
 s.try_set_pixel(0,0,SgColor::Black).unwrap();assert_eq!(s.pixel(1,1),Ok(SgColor::Ink(Ink::Blue)));
 let mut b=[0;6144];let mut s=Surface::<Sg24>::new(&mut b).unwrap();
 s.write_pair(0,0,Ink::Red,true,true).unwrap();s.write_pair(0,1,Ink::Blue,true,true).unwrap();assert_eq!(s.pixel(0,0),Ok(SgColor::Ink(Ink::Red)));assert_eq!(s.pixel(0,1),Ok(SgColor::Ink(Ink::Blue)));
}
#[test]fn native_group_masks_and_raw_import_are_validated(){
 let mut b=[0;6144];let mut s=Surface::<Sg24>::new(&mut b).unwrap();assert_eq!(s.write_group(32,0,3,Ink::Red),Err(Error::InvalidInput));assert_eq!(s.write_group(0,0,4,Ink::Red),Err(Error::InvalidInput));
 let mut raw=s.into_raw();raw.bytes_mut()[0]=0x88;assert!(matches!(raw.surface::<Sg24>(),Err(Error::NonCanonical)));
 raw.bytes_mut()[0]=0x8a;assert!(raw.surface::<Sg24>().is_ok());
 let mut sg4=[0;512];let mut s=Surface::<Sg4>::new(&mut sg4).unwrap();for mask in 0..16{s.write_group(31,15,mask,Ink::Orange).unwrap();assert_eq!(s.bytes()[511],0xf0|mask);}
}
#[test]fn overlap_matches_snapshot_for_independent_pixels(){
 fn check<M:VideoMode>(){let mut b=vec![0;M::BUFFER_BYTES];let mut s=Surface::<M>::new(&mut b).unwrap();
  let ink=M::Color::from_code(if M::KIND>=2{11}else{1});
  for y in 0..20{for x in 0..40{if (x+y)%3==0{s.write_pixel(x,y,ink,RecolorGroup).unwrap();}}}
  for (from,to)in [((0,0),(8,2)),((8,2),(0,0)),((0,0),(1,1)),((1,1),(0,0))]{
   let expected:Vec<_>=(0..8).flat_map(|y|(0..16).map(move|x|(x,y))).map(|(x,y)|s.pixel(from.0+x,from.1+y).unwrap().code()).collect();
   s.copy_within(from,(16,8),to,RecolorGroup).unwrap();
   for y in 0..8{for x in 0..16{assert_eq!(s.pixel(to.0+x,to.1+y).unwrap().code(),expected[y as usize*16+x as usize]);}}
  }}
 check::<Pmode0>();check::<Pmode1>();check::<Pmode2>();check::<Pmode3>();check::<Pmode4>();check::<Sg4>();check::<Sg8>();check::<Sg12>();check::<Sg24>();
}
fn aspect<M:VideoMode>(){
 let mut b=vec![0;M::BUFFER_BYTES];let mut s=Surface::<M>::new(&mut b).unwrap();let color=M::Color::from_code(if M::KIND>=2{11}else{1});
 s.canvas(RecolorGroup).circle(Point::new(128,96),48,color,true).unwrap();
 let mut bounds=(M::WIDTH,M::HEIGHT,0,0);
 for y in 0..M::HEIGHT{for x in 0..M::WIDTH{if s.pixel(x,y).unwrap().code()!=0{bounds.0=bounds.0.min(x);bounds.1=bounds.1.min(y);bounds.2=bounds.2.max(x);bounds.3=bounds.3.max(y);}}}
 let physical_width=(bounds.2-bounds.0+1)as i32*256/M::WIDTH as i32;
 let physical_height=(bounds.3-bounds.1+1)as i32*192/M::HEIGHT as i32;
 assert!((physical_width-physical_height).abs()<=6,"{} vs {}",physical_width,physical_height);
 s.clear(M::Color::from_code(0));s.canvas(RecolorGroup).fill_rect(Rect::new(64,64,64,64),color).unwrap();
 let w=64*M::WIDTH/256;let h=64*M::HEIGHT/192;
 assert!(s.pixel(64*M::WIDTH/256+w-1,64*M::HEIGHT/192+h-1).unwrap().code()!=0);
}
#[test]fn circles_and_squares_keep_physical_aspect_in_all_modes(){aspect::<Pmode0>();aspect::<Pmode1>();aspect::<Pmode2>();aspect::<Pmode3>();aspect::<Pmode4>();aspect::<Sg4>();aspect::<Sg8>();aspect::<Sg12>();aspect::<Sg24>();}
#[test]fn font_scaling_is_uniform_in_logical_space(){
 let mut b=[0;6144];let mut s=Surface::<Sg24>::new(&mut b).unwrap();let font=Font::new(&[0xc0,0xc0],b'A',2,2).unwrap();
 assert_eq!(s.canvas(RecolorGroup).minimum_text_zoom(),4);
 s.canvas(RecolorGroup).text(Point::new(0,0),"A",&font,SgColor::Ink(Ink::Red),None,None).unwrap();
 for y in 0..8{assert_eq!(s.pixel(0,y),Ok(SgColor::Ink(Ink::Red)));assert_eq!(s.pixel(1,y),Ok(SgColor::Ink(Ink::Red)));assert_eq!(s.pixel(2,y),Ok(SgColor::Black));}
 assert_eq!(s.canvas(RecolorGroup).text(Point::new(0,0),"A",&font,SgColor::Ink(Ink::Red),None,Some(1)),Err(Error::InvalidInput));
}
#[test]fn clipped_shapes_and_bitmap_do_not_touch_guards(){
 let mut b=[0x55;6146];{let mut s=Surface::<Pmode4>::new(&mut b[1..6145]).unwrap();let mut c=s.canvas(RejectConflict);
 c.fill_rect(Rect::new(-10,-10,20,20),BinaryColor::On).unwrap();c.line(Point::new(-200,-200),Point::new(400,300),BinaryColor::On).unwrap();c.circle(Point::new(0,0),10,BinaryColor::On,false).unwrap();
 c.bitmap(Point::new(-1,-1),(8,2),1,&[0xff,0x81],BinaryColor::On,None).unwrap();}
 assert_eq!(b[0],0x55);assert_eq!(b[6145],0x55);
}
#[cfg(feature="embedded-graphics")]
#[test]fn embedded_clipping_consumes_offscreen_colors_and_respects_policy(){
 use embedded_graphics_core::{draw_target::DrawTarget,geometry::{Point as EgPoint,Size},primitives::Rectangle};
 let mut b=[0;6144];let mut s=Surface::<Pmode4>::new(&mut b).unwrap();
 s.fill_contiguous(&Rectangle::new(EgPoint::new(-1,0),Size::new(3,1)),[BinaryColor::Off,BinaryColor::On,BinaryColor::Off]).unwrap();
 assert_eq!(s.pixel(0,0),Ok(BinaryColor::On));assert_eq!(s.pixel(1,0),Ok(BinaryColor::Off));
 let mut b=[0;6144];let mut s=Surface::<Sg24>::new(&mut b).unwrap();s.write_pair(0,0,Ink::Red,true,true).unwrap();
 let mut canvas=s.native_canvas(RejectConflict);
 assert_eq!(canvas.fill_solid(&Rectangle::new(EgPoint::new(0,0),Size::new(1,1)),SgColor::Ink(Ink::Blue)),Err(Error::ColorConflict));
}

#[cfg(feature="fonts")]
#[test]
fn every_bitmap_preset_contains_lowercase_and_portuguese_glyphs(){
 use coco_graphics::font::*;
 let presets:[(&[u8],u8,u8);10]=[(&FONT_3X8,3,8),(&FONT_2X6,2,6),(&FONT_4X8,4,8),(&FONT_5X8,5,8),(&FONT_6X8,6,8),(&FONT_8X8,8,8),(&FONT_4X12,4,12),(&FONT_5X12,5,12),(&FONT_6X12,6,12),(&FONT_8X12,8,12)];
 for(data,w,h)in presets{
  let f=Font::new(data,FONT_FIRST,w,h).unwrap();assert_eq!(f.glyph_count(),224);
  for ch in "áàâãéêíóôõúüçÁÀÂÃÉÊÍÓÔÕÚÜÇ".chars(){
   let rows:Vec<_>=(0..h).map(|y|f.row(ch as u8,y)).collect();
   assert!(rows.iter().any(|&r|r!=0),"{w}x{h} {ch}");
   assert_ne!(rows,(0..h).map(|y|f.row(b'?',y)).collect::<Vec<_>>(),"fallback {w}x{h} {ch}");
   assert!(rows.iter().all(|r|r&((1u16<<(8-w))-1)as u8==0));
  }
  assert_ne!((0..h).map(|y|f.row(b'A',y)).collect::<Vec<_>>(),(0..h).map(|y|f.row(b'a',y)).collect::<Vec<_>>());
 }
}
#[cfg(feature="fonts")]
#[test]
fn editable_accents_and_mark_shapes_are_distinct(){
 use coco_graphics::font::*;
 let f=Font::new(&FONT_5X8,32,5,8).unwrap();
 assert_eq!((f.row(0xe1,0),f.row(0xe1,1)),(0x10,0x20));
 assert_eq!((f.row(0xe0,0),f.row(0xe0,1)),(0x40,0x20));
 assert_eq!((f.row(0xe2,0),f.row(0xe2,1)),(0x20,0x50));
 assert_eq!((f.row(0xe3,0),f.row(0xe3,1)),(0x50,0xa0));
 assert_eq!((f.row(0xe7,6),f.row(0xe7,7)),(0x20,0x40));
 let mut data=FONT_6X8;let mut f=Font::from_mut(&mut data,32,6,8).unwrap();
 f.set_glyph(0xe3,&[0x84;8]).unwrap();for y in 0..8{assert_eq!(f.row(0xe3,y),0x84);}
}

#[cfg(feature="fonts")]
#[test]
fn tiny_uppercase_keeps_letters_distinct_without_resampling(){
 use coco_graphics::font::FONT_3X3_UPPER;
 let font=Font::new(&FONT_3X3_UPPER,32,3,3).unwrap();
 let mut letters=Vec::new();
 for code in b'A'..=b'Z'{
  let rows=[font.row(code,0),font.row(code,1),font.row(code,2)];
  assert!(rows.iter().any(|&row|row!=0));
  assert!(rows.iter().all(|&row|row&31==0));
  assert!(!letters.contains(&rows),"merged uppercase glyph: {}",code as char);
  letters.push(rows);
 }
 assert_eq!([font.row(b' ',0),font.row(b' ',1),font.row(b' ',2)],[0;3]);
 assert_eq!(font.row(b'a',0),font.row(b'?',0));
 assert_ne!([font.row(b'!',0),font.row(b'!',1),font.row(b'!',2)],[0;3]);
}

#[cfg(feature="fonts")]
#[test]
fn five_row_uppercase_has_distinct_letters_and_narrow_punctuation(){
 use coco_graphics::font::FONT_3X5_UPPER;
 let font=Font::new(&FONT_3X5_UPPER,32,3,5).unwrap();let mut shapes=Vec::new();
 for code in b'A'..=b'Z'{
  let rows:Vec<_>=(0..5).map(|y|font.row(code,y)).collect();
  assert_ne!(rows[0],0);assert_ne!(rows[4],0);
  assert!(rows.iter().all(|&row|row&31==0));
  assert!(!shapes.contains(&rows),"merged uppercase glyph: {}",code as char);shapes.push(rows);
 }
 let columns=|code|{let bits=(0..5).fold(0,|v,y|v|font.row(code,y));bits.count_ones()};
 assert_eq!(columns(b'I'),1);assert_eq!(columns(b'!'),1);assert_eq!(columns(b'H'),3);
 assert_eq!(columns(b' '),0);
}

#[cfg(feature="fonts")]
#[test]
fn five_by_five_uppercase_preserves_full_cells_and_letter_detail(){
 use coco_graphics::font::FONT_5X5_UPPER;
 let font=Font::new(&FONT_5X5_UPPER,32,5,5).unwrap();let mut shapes=Vec::new();
 assert_eq!((font.width(),font.height()),(5,5));
 for code in b'A'..=b'Z'{
  let rows:Vec<_>=(0..5).map(|y|font.row(code,y)).collect();
  assert_ne!(rows[0],0);assert_ne!(rows[4],0);
  assert!(rows.iter().all(|&row|row&7==0));
  assert!(!shapes.contains(&rows),"merged uppercase glyph: {}",code as char);shapes.push(rows);
 }
 assert_eq!(font.row(b'A',2),0xf8);assert_eq!(font.row(b'I',0),0x70);
 assert_eq!((0..5).map(|y|font.row(b' ',y)).sum::<u8>(),0);
}

#[cfg(feature="fonts")]
#[test]
fn compact_latin1_retains_every_original_glyph_row(){
 use coco_graphics::font::{Font,FONT_6X8};
 let mut bytes=Vec::new();bytes.extend_from_slice(&FONT_6X8[..96*8]);bytes.extend_from_slice(&FONT_6X8[160*8..]);
 let original=Font::new(&FONT_6X8,32,6,8).unwrap();let compact=Font::compact_latin1(&bytes,6,8).unwrap();
 assert_eq!(compact.glyph_count(),224);assert_eq!(compact.data().len(),1280);
 for code in 0u8..=255{for row in 0..=8{assert_eq!(original.row(code,row),compact.row(code,row),"code={code} row={row}");}}
 assert!(Font::compact_latin1(&bytes[..100],6,8).is_err());
}

#[test]
fn editable_font_reserves_margins_without_changing_cell_metrics() {
    use coco_graphics::font::Font;
    let mut rows=[255;9];
    let mut font=Font::from_mut(&mut rows,b'A',6,9).unwrap().with_margins(1,1).unwrap();
    assert_eq!((font.width(),font.height(),font.ink_width(),font.ink_height()),(6,9,5,8));
    assert_eq!(font.row(b'A',0),0xf8);assert_eq!(font.row(b'A',8),0);
    font.set_glyph(b'A',&[255;9]).unwrap();assert_eq!(font.row(b'A',7),0xf8);assert_eq!(font.row(b'A',8),0);
    assert!(Font::new(&rows,b'A',6,9).unwrap().with_margins(6,0).is_err());
    assert!(Font::new(&rows,b'A',6,9).unwrap().with_margins(0,9).is_err());
}
