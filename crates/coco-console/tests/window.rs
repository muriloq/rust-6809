use coco_console::{*,document::{DocumentView,TextLine},display::CellDisplay};
fn glyphs(t:&CellDisplay<'_>)->Vec<u8>{t.cells().iter().map(|c|c.glyph).collect()}
#[test]
fn document_centers_text_and_skips_unchanged_cells(){
 let mut screen=[Cell::BLANK;30];let mut display=CellDisplay::new(&mut screen,Size::new(10,3)).unwrap();let mut style=Style::DEFAULT;style.set_underline(true);
 let lines=[TextLine::new("AB",style)];let view=DocumentView::new(&lines,display.size()).unwrap();let mut cache=[0;30];let mut rows=[coco_console::document::LineState::EMPTY;3];
 assert_eq!(view.draw(&mut display,&mut cache,&mut rows).unwrap(),30);assert_eq!(view.draw(&mut display,&mut cache,&mut rows).unwrap(),0);
 assert_eq!(&glyphs(&display)[10..20],b"    AB    ");assert!(!display.cells()[13].style.underline());assert!(display.cells()[14].style.underline());assert!(!display.cells()[16].style.underline());
}
#[test]
fn wrap_retains_long_utf8_source_anchor_and_literal_box(){
 let long="ação café português ".repeat(12);let original=long.clone();
 let lines=[TextLine::new("header",Style::DEFAULT),TextLine::new(&long,Style::DEFAULT),TextLine::verbatim("+--------+",Style::DEFAULT),TextLine::verbatim("|  CoCo  |",Style::DEFAULT),TextLine::verbatim("+--------+",Style::DEFAULT),TextLine::new("END",Style::DEFAULT)];
 let mut view=DocumentView::new(&lines,Size::new(12,2)).unwrap();view.pan(48,1);let before=view.span(view.position().row).unwrap();assert_eq!(before.line,1);
 view.set_word_wrap(true);let anchor=view.span(view.position().row).unwrap();assert_eq!(anchor.line,1);assert!(anchor.column<=48&&anchor.column+anchor.text.chars().count()as u16>=40);
 assert!(view.rows()>20);let literal:Vec<_>=(0..view.rows()).filter_map(|i|view.span(i)).filter(|s|s.line>=2&&s.line<=4).map(|s|s.text).collect();assert_eq!(literal,vec!["+--------+","|  CoCo  |","+--------+"]);
 view.pan(0,i16::MAX);assert_eq!(view.span(view.rows()-1).unwrap().text,"END");view.set_word_wrap(false);assert_eq!(view.position().column,48);assert_eq!(long,original);
}
#[test]
fn dashed_underline_has_its_own_ansi_attribute(){
 let mut screen=[Cell::BLANK;20];let mut cache=screen;let mut t=Terminal::with_canvas(CellDisplay::new(&mut screen,Size::new(10,2)).unwrap(),10,&mut cache).unwrap();
 t.write_str("\x1b[4mA\x1b[4:5mB\x1b[4:1mC\x1b[24mD").unwrap();
 assert!(t.cell(0,0).unwrap().style.underline());assert!(!t.cell(0,0).unwrap().style.dashed_underline());assert!(t.cell(1,0).unwrap().style.dashed_underline());assert!(!t.cell(1,0).unwrap().style.underline());assert!(t.cell(2,0).unwrap().style.underline());assert!(!t.cell(3,0).unwrap().style.underline());assert!(!t.cell(3,0).unwrap().style.dashed_underline());
}
#[cfg(feature="bitmap")]
mod raster{
 use super::*;use coco_graphics::{*,font::Font,mode::ModeColor};use coco_video::MemoryBuffer;use coco_console::display::RasterRenderer;
 fn check<M:VideoMode>(pitch:u8,columns:u16,width:u8,height:u8){
  let data:Vec<_>=(0..height).map(|y|if y&1==0{0xa8}else{0x70}).collect();
  for flags in 0..16{
   let mut actual=vec![0;M::BUFFER_BYTES];let mut expected=actual.clone();
   let font=||Font::new(&data,b'A',width,height).unwrap().with_capabilities(width==5,width==5);
   let mut render=RasterRenderer::<M,_>::new(MemoryBuffer::new(M::MODE,&mut actual).unwrap(),font(),pitch,columns).unwrap();
   let(fg,bg)=if flags&8==0{(if M::KIND==3{10}else{1},0)}else{(0,if M::KIND==3{10}else{1})};render.set_text_colors(M::Color::from_code(fg),M::Color::from_code(bg)).unwrap();render.clear_screen().unwrap();
   let capabilities=render.capabilities();
   assert_eq!(capabilities.lowercase,width==5);
   assert_eq!(capabilities.bold,width==5);
   assert!(capabilities.underline&&capabilities.dashed_underline&&capabilities.inverse);
   let g=render.geometry();assert_eq!(g.scale_x as u16*(256/M::WIDTH),g.scale_y as u16*(192/M::HEIGHT));assert!(g.x>g.frame_x&&g.y>g.frame_y);assert_eq!(g.frame_x*2+g.frame_width,M::WIDTH);
   let mut style=Style::DEFAULT;style.set_bold(flags&1!=0);if flags&2!=0{style.set_underline(true);}if flags&4!=0{style.set_dashed_underline(true);}
   let mut s=Surface::<M>::new(&mut expected).unwrap();s.clear(M::Color::from_code(bg));
   for column in 0..g.columns.min(3){
    let pos=Position::new(column,0);render.draw_cell(pos,Cell::new(b'A',style)).unwrap();let x0=g.x+column*g.cell_width;let left=if g.cell_width>=8&&g.scale_x==1{(g.cell_width-width as u16-1)/2}else{0};
    for y in 0..g.cell_height{for x in 0..g.cell_width{
     let mut on=false;
     if y<height as u16*g.scale_y as u16&&x>=left&&x<left+width as u16*g.scale_x as u16{
      let mut bits=data[(y/g.scale_y as u16)as usize];if style.bold()&&width==5{bits|=bits>>1;}
      on=bits&(128>>((x-left)/g.scale_x as u16))!=0;
     }
     if y==height as u16*g.scale_y as u16+1{on=style.underline()||style.dashed_underline()&&(x0+x)&3!=3;}
     s.write_pixel(x0+x,g.y+y,M::Color::from_code(if on{fg}else{bg}),ColorConflictPolicy::RecolorGroup).unwrap();
    }}
   }
   let mut actual=render.memory().unwrap().to_vec();if M::KIND==3{for b in &mut actual{if *b&15==0{*b=0x80;}}for b in &mut expected{if *b&15==0{*b=0x80;}}}
   assert_eq!(actual,expected,"mode {:?}, flags {flags}, pitch {pitch}",M::MODE);
  }
 }
 #[test]fn packed_rows_match_pixel_oracle_all_modes_attributes_and_phases(){
  check::<Pmode4>(8,32,5,7);check::<Pmode4>(6,40,5,7);check::<Pmode4>(6,42,5,7);check::<Pmode4>(4,51,3,8);
  check::<Pmode2>(4,32,3,8);check::<Pmode2>(6,21,5,7);check::<Pmode3>(4,32,3,8);check::<Pmode3>(6,21,5,7);
  check::<Sg8>(4,6,3,8);check::<Sg8>(6,3,5,7);check::<Sg12>(4,16,3,8);check::<Sg12>(6,10,5,7);check::<Sg24>(4,16,3,8);check::<Sg24>(6,10,5,7);
 }
 #[test]fn full_clear_recolors_margins_and_partial_scanlines(){
  fn clear<M:VideoMode>(){
   let bytes=vec![0xff;M::BUFFER_BYTES];let mut a=bytes.clone();let data=[0;8];let font=Font::new(&data,b' ',3,8).unwrap();
   let mut r=RasterRenderer::<M,_>::new(MemoryBuffer::new(M::MODE,&mut a).unwrap(),font,4,16).unwrap();let bg=if M::KIND==3{11}else{1};r.set_text_colors(M::Color::from_code(0),M::Color::from_code(bg)).unwrap();r.clear_screen().unwrap();
   let expected=if M::KIND==3{0xbf}else if M::KIND==1{0x55}else{255};assert!(r.memory().unwrap().iter().all(|&b|b==expected));
  }clear::<Pmode4>();clear::<Pmode3>();clear::<Pmode2>();clear::<Sg8>();clear::<Sg12>();clear::<Sg24>();
 }
}

#[test]
fn terminal_reports_native_vdg_attributes(){
 let mut memory=[0x60;512];
 let display=coco_console::native::NativeVdgRenderer::new(&mut memory[..]).unwrap();
 let caps=Terminal::new(display).unwrap().capabilities();
 assert!(caps.inverse);
 assert!(!caps.lowercase&&!caps.bold&&!caps.underline&&!caps.dashed_underline);
}

#[test]
fn native_inverse_inverts_semigraphics_mask_without_changing_ink(){
 let mut memory=[0x60;512];let mut r=coco_console::native::NativeVdgRenderer::new(&mut memory[..]).unwrap();r.write_raw_cell(Position::new(0,0),0xa5).unwrap();r.set_reverse_video(true).unwrap();r.close().unwrap();drop(r);assert_eq!(memory[0],0xaa);assert_eq!(memory[1],0x20);
}
#[cfg(feature="bitmap")]
#[test]
fn recoloring_the_complete_buffer_matches_fresh_rendering(){
 use coco_graphics::{*,font::Font,mode::ModeColor};use coco_video::MemoryBuffer;use coco_console::display::RasterRenderer;
 fn check<M:VideoMode>(){
  let data=[0x70,0x88,0xa8,0xf8,0x88,0x88,0];let font=||Font::new(&data,b'A',5,7).unwrap();let mut memory=vec![0;M::BUFFER_BYTES];
  let mut r=RasterRenderer::<M,_>::new(MemoryBuffer::new(M::MODE,&mut memory).unwrap(),font(),6,16).unwrap();
  let pairs:Vec<_>=if M::KIND==3{vec![(8,0),(0,8),(10,0),(0,14),(15,0)]}else if M::KIND==1{vec![(3,0),(0,3),(0,1),(1,0),(1,2),(2,1),(3,2)]}else{vec![(1,0),(0,1),(1,0)]};
  for (index,&(fg,bg))in pairs.iter().enumerate(){
   if index==0{r.set_text_colors(M::Color::from_code(fg),M::Color::from_code(bg)).unwrap();r.clear_screen().unwrap();r.frame(true).unwrap();for col in 0..r.size().columns.min(3){let mut s=Style::DEFAULT;s.set_underline(col==1);s.set_dashed_underline(col==2);r.draw_cell(Position::new(col,0),Cell::new(b'A',s)).unwrap();}}
   else{r.recolor(M::Color::from_code(fg),M::Color::from_code(bg)).unwrap();}
   let mut expected=vec![0;M::BUFFER_BYTES];let mut fresh=RasterRenderer::<M,_>::new(MemoryBuffer::new(M::MODE,&mut expected).unwrap(),font(),6,16).unwrap();fresh.set_text_colors(M::Color::from_code(fg),M::Color::from_code(bg)).unwrap();fresh.clear_screen().unwrap();fresh.frame(true).unwrap();for col in 0..fresh.size().columns.min(3){let mut s=Style::DEFAULT;s.set_underline(col==1);s.set_dashed_underline(col==2);fresh.draw_cell(Position::new(col,0),Cell::new(b'A',s)).unwrap();}
   assert_eq!(r.memory().unwrap(),fresh.memory().unwrap(),"mode {:?} phase {index}",M::MODE);
  }
 }
 check::<Pmode4>();check::<Pmode2>();check::<Pmode3>();check::<Sg8>();check::<Sg12>();check::<Sg24>();
}

#[test]
fn cleared_cache_does_not_repaint_empty_margins_or_leave_old_underlines(){
 let mut screen=[Cell::BLANK;30];let mut display=CellDisplay::new(&mut screen,Size::new(10,3)).unwrap();let mut style=Style::DEFAULT;style.set_underline(true);
 let lines=[TextLine::new("AB",style),TextLine::new("",Style::DEFAULT),TextLine::new("END",Style::DEFAULT),TextLine::new("",Style::DEFAULT)];let mut view=DocumentView::new(&lines,display.size()).unwrap();let mut glyphs=[0;30];let mut rows=[coco_console::document::LineState::EMPTY;3];
 view.reset_cache_after_clear(&mut glyphs,&mut rows).unwrap();assert_eq!(view.draw(&mut display,&mut glyphs,&mut rows).unwrap(),5);view.pan(0,1);view.draw(&mut display,&mut glyphs,&mut rows).unwrap();assert!(display.cells()[..10].iter().all(|c|c.glyph==b' '&&!c.style.underline()));
}

#[test]
fn native_renderer_transliterates_portuguese_without_graphics(){
 let mut memory=[0;512];let mut display=coco_console::native::NativeVdgRenderer::new(&mut memory[..]).unwrap();
 for(i,ch)in "Olá, ação!".chars().enumerate(){display.draw_cell(Position::new(i as u16,0),Cell::new(ch as u8,Style::DEFAULT)).unwrap();}
 let expected=b"OLA, ACAO!";for(i,&ch)in expected.iter().enumerate(){assert_eq!(display.memory().unwrap()[i],(ch&63)|0x40);}
}

#[test]
fn horizontal_pan_keeps_stationary_rows_and_both_sentence_tails() {
    let lines = [
        TextLine::stationary("Stationary row", Style::DEFAULT),
        TextLine::new("abcdefghij", Style::DEFAULT),
        TextLine::new("01234567", Style::DEFAULT),
    ];
    let mut cells = [Cell::BLANK; 15];
    let mut cache = [0; 15];
    let mut styles = [coco_console::document::LineState::EMPTY; 3];
    let size = Size::new(5, 3);
    let mut view = DocumentView::new(&lines, size).unwrap();
    let mut screen = CellDisplay::new(&mut cells, size).unwrap();
    view.draw(&mut screen, &mut cache, &mut styles).unwrap();
    view.seek_line(1, true);
    assert_eq!(view.position(), Position::new(5, 0));
    assert!(view.draw_horizontal(&mut screen, &mut cache, &mut styles).unwrap() <= 10);
    let bytes: Vec<_> = screen.cells().iter().map(|cell| cell.glyph).collect();
    assert_eq!(bytes, b"Statifghij34567");
    view.pan(-32, -32);
    assert_eq!(view.position(), Position::new(0, 0));
}

#[test]
fn subwindow_draws_a_wrapped_document_and_checks_its_local_bounds() {
    use coco_console::display::Subwindow;

    let sentinel = Cell::new(b'.', Style::DEFAULT);
    let mut bytes = [sentinel; 24];
    let mut display = CellDisplay::new(&mut bytes, Size::new(6, 4)).unwrap();
    let origin = Position::new(2, 1);
    assert!(Subwindow::new(&mut display, origin, Size::new(5, 2)).is_err());

    let mut pane = Subwindow::new(&mut display, origin, Size::new(3, 2)).unwrap();
    assert!(pane.capabilities().inverse);
    let lines = [TextLine::new("ABC DE", Style::DEFAULT)];
    let mut view = DocumentView::new(&lines, pane.size()).unwrap();
    view.set_word_wrap(true);
    view.draw(&mut pane, &mut [0; 6], &mut [coco_console::document::LineState::EMPTY; 2]).unwrap();

    assert!(pane.draw_cell(Position::new(3, 0), Cell::BLANK).is_err());
    assert!(pane.copy_cells(Position::new(2, 0), Size::new(2, 1), Position::new(0, 1)).is_err());
    pane.copy_cells(Position::new(0, 0), Size::new(2, 1), Position::new(1, 0)).unwrap();
    pane.cursor(Some(Position::new(1, 1))).unwrap();
    assert_eq!(glyphs(&display), b"........AAB...DE .......");
    assert_eq!(display.cursor_position(), Some(Position::new(3, 2)));
}

#[test]
fn key_repeat_uses_caller_ticks_and_can_suppress_repeating_actions() {
    let mut keys = KeyRepeat::new(3, 2);
    assert_eq!(keys.update(Some(1), || Some((b'A', true))), Some(KeyEvent::Press(b'A')));
    for _ in 0..2 {
        keys.tick();
        assert_eq!(keys.update(Some(1), || panic!("decoded the same held key")), None);
    }
    keys.tick();
    assert_eq!(keys.update(Some(1), || None), Some(KeyEvent::Repeat(b'A')));
    keys.tick();
    assert_eq!(keys.update(Some(1), || None), None);
    keys.tick();
    assert_eq!(keys.update(Some(1), || None), Some(KeyEvent::Repeat(b'A')));

    assert_eq!(keys.update(Some(2), || Some((b'B', false))), Some(KeyEvent::Press(b'B')));
    for _ in 0..6 {
        keys.tick();
        assert_eq!(keys.update(Some(2), || None), None);
    }
    assert_eq!(keys.update(None, || None), None);
    assert_eq!(keys.update(Some(2), || Some((b'B', false))), Some(KeyEvent::Press(b'B')));
}

#[test]
fn normalized_wrapping_preserves_latin1_and_left_aligned_rows() {
    use coco_console::document::wrap_normalized_rows;

    let mut rows = Vec::new();
    wrap_normalized_rows::<6, ()>(&["  um\tímã  ", "", "abcdefg  ok", "é 🙂"], |row| {
        rows.push(row);
        Ok(())
    }).unwrap();

    assert_eq!(rows, [*b"um \xedm\xe3", *b"abcdef", *b"g ok  ", *b"\xe9 ?   "]);
}
