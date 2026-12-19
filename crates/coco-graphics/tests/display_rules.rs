use coco_graphics::{Mode,PixelGeometry,VideoMode,Surface,ColorConflictPolicy as Policy};
use coco_graphics::font::{Font,ConsoleMetrics};
#[test]
fn mode_geometry_keeps_pixel_shape_and_logical_units_explicit(){
 for(mode,native,dots,logical,scale)in[
  (Mode::Pmode0,(128,96),(2,2),(128,96),(1,1)),
  (Mode::Pmode1,(128,96),(2,2),(128,96),(1,1)),
  (Mode::Pmode2,(128,192),(2,1),(256,192),(1,2)),
  (Mode::Pmode3,(128,192),(2,1),(256,192),(1,2)),
  (Mode::Pmode4,(256,192),(1,1),(256,192),(1,1)),
  (Mode::Sg4,(64,32),(4,6),(256,192),(3,2)),
  (Mode::Sg8,(64,64),(4,3),(256,192),(3,4)),
  (Mode::Sg12,(64,96),(4,2),(256,192),(1,2)),
  (Mode::Sg24,(64,192),(4,1),(256,192),(1,4))]{
  let g=PixelGeometry::for_mode(mode);assert_eq!(g.native_size(),native);assert_eq!(g.pixel_dots(),dots);assert_eq!(g.logical_size(),logical);assert_eq!(g.square_dot_scale(),scale);
  let data=[0;7];let font=Font::new(&data,b'A',5,7).unwrap().for_console();let m=ConsoleMetrics::new(&font,g,6).unwrap();
  assert!(m.width>=5*scale.0 as u16+1);assert_eq!(m.underline_y,7*scale.1 as u16+1);assert_eq!(m.bottom_y,m.underline_y+1);assert_eq!(m.height,m.bottom_y+1);
  assert_eq!(scale.0 as u16*dots.0,scale.1 as u16*dots.1);
 }
}
fn display<M:VideoMode>(){let mut bytes=vec![0;M::BUFFER_BYTES];let mut s=Surface::<M>::new(&mut bytes).unwrap();assert_eq!(s.display_canvas(Policy::RecolorGroup).dimensions(),M::GEOMETRY.logical_size());}
#[test]
fn display_canvas_selects_units_for_every_backend(){
 use coco_graphics::*;display::<Pmode0>();display::<Pmode1>();display::<Pmode2>();display::<Pmode3>();display::<Pmode4>();display::<Sg4>();display::<Sg8>();display::<Sg12>();display::<Sg24>();
}
#[cfg(feature="fonts")]
#[test]
fn console_presets_keep_portuguese_and_restrict_small_font_attributes(){
 let small=Font::console_small();let large=Font::console_standard();
 assert!(!small.supports_bold()&&!small.supports_lowercase());assert!(large.supports_bold()&&large.supports_lowercase());
 for(low,high)in[(b'a',b'A'),(0xe1,0xc1),(0xe3,0xc3),(0xe7,0xc7)]{for y in 0..small.height(){assert_eq!(small.row(low,y),small.row(high,y));}}
 let disabled=large.with_capabilities(false,false).for_console();assert!(!disabled.supports_bold()&&!disabled.supports_lowercase());
 let other=Font::new(&[0;8],b'A',5,8).unwrap().for_console();assert!(!other.supports_bold()&&!other.supports_lowercase());
 assert!(ConsoleMetrics::new(&Font::console_standard(),PixelGeometry::for_mode(Mode::Pmode4),4).is_err());
}
