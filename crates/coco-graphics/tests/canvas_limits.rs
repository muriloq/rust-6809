use coco_graphics::{ColorConflictPolicy::*, Error, Ink, Sg8, SgColor, Surface};
use coco_graphics::font::Font;

#[test]
fn large_logical_canvas_keeps_the_full_minimum_font_zoom() {
    let mut bytes = [0; 2048];
    let mut surface = Surface::<Sg8>::new(&mut bytes).unwrap();
    let mut canvas = surface.canvas(RecolorGroup).with_logical_size(16_448, 192).unwrap();
    let font = Font::new(&[0x80], b'A', 1, 1).unwrap();
    let ink = SgColor::Ink(Ink::Red);
    assert_eq!(canvas.minimum_text_zoom(), 257);
    assert_eq!(canvas.text(coco_graphics::Point::new(0, 0), "A", &font, ink, None, Some(255)), Err(Error::InvalidInput));
    canvas.text(coco_graphics::Point::new(0, 0), "A", &font, ink, None, None).unwrap();
    assert_eq!(surface.pixel(0, 0), Ok(ink));
}

#[test]
fn conflicting_span_does_not_paint_earlier_groups() {
    let mut bytes = [0; 2048];
    let mut surface = Surface::<Sg8>::new(&mut bytes).unwrap();
    let blue = SgColor::Ink(Ink::Blue);
    let red = SgColor::Ink(Ink::Red);
    surface.write_pixel(3, 0, red, RecolorGroup).unwrap();
    assert_eq!(surface.span(1, 0, 2, blue, RejectConflict), Err(Error::ColorConflict));
    assert_eq!(surface.pixel(1, 0), Ok(SgColor::Black));
    assert_eq!(surface.pixel(3, 0), Ok(red));
}

#[test]
fn aligned_sg_copy_honors_preserve_group_color() {
    let mut bytes = [0; 2048];
    let mut surface = Surface::<Sg8>::new(&mut bytes).unwrap();
    let blue = SgColor::Ink(Ink::Blue);
    let red = SgColor::Ink(Ink::Red);
    surface.write_pixel(0, 0, blue, RecolorGroup).unwrap();
    surface.write_pixel(2, 1, red, RecolorGroup).unwrap();
    surface.copy_within((0, 0), (2, 1), (2, 1), PreserveGroupColor).unwrap();
    assert_eq!(surface.pixel(2, 1), Ok(red));
    assert_eq!(surface.pixel(3, 1), Ok(SgColor::Black));
}
