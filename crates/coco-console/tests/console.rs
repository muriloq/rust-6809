use coco_console::{*, display::CellDisplay};
use coco_console::CellRenderer as Display;
#[cfg(feature="bitmap")]use coco_console::{display::{Framebuffer,Mode},font::Font};
#[cfg(feature="bitmap")]use coco_graphics::ColorConflictPolicy;
use std::collections::VecDeque;

fn row<B: Display>(t: &Terminal<'_, B>, y: u16) -> Vec<u8> {
    (0..t.logical_size().columns).map(|x| t.cell(x,y).unwrap().glyph).collect()
}
#[test]
fn rectangle_methods_match_fragmented_ansi() {
    let mut screen1 = [Cell::BLANK; 80]; let mut screen2 = screen1;
    let mut canvas1 = screen1; let mut canvas2 = screen1;
    let mut a = Terminal::with_canvas(CellDisplay::new(&mut screen1,Size::new(10,8)).unwrap(),10,&mut canvas1).unwrap();
    let mut b = Terminal::with_canvas(CellDisplay::new(&mut screen2,Size::new(10,8)).unwrap(),10,&mut canvas2).unwrap();
    a.batch().at(2,2).text("+---+").down(1).left(5).text("|   |").down(1).left(5).text("+---+").finish().unwrap();
    for byte in b"\x1b[3;3H+---+\x1b[B\x1b[5D|   |\x1b[1B\x1b[5D+---+" { b.write_bytes(&[*byte]).unwrap(); }
    for y in 0..8 { assert_eq!(row(&a,y),row(&b,y)); }
    assert_eq!(&row(&a,2)[2..7],b"+---+");
    assert_eq!(&row(&a,3)[2..7],b"|   |");
    assert_eq!(a.cursor_position(),b.cursor_position());
}
#[test]
fn wrap_is_deferred_and_optional() {
    let mut screen = [Cell::BLANK; 8]; let mut canvas = screen;
    let mut t = Terminal::with_canvas(CellDisplay::new(&mut screen,Size::new(4,2)).unwrap(),4,&mut canvas).unwrap();
    t.write_str("12345678").unwrap();
    assert_eq!(row(&t,0),b"1234"); assert_eq!(row(&t,1),b"5678");
    t.write_str("9").unwrap(); assert_eq!(row(&t,0),b"5678"); assert_eq!(row(&t,1),b"9   ");
    t.reset().unwrap(); t.write_str("1234\nX").unwrap();
    assert_eq!(row(&t,0),b"1234"); assert_eq!(row(&t,1),b"X   ");
    t.reset().unwrap(); t.write_str("\x1b[?7l123456\rZ").unwrap();
    assert_eq!(row(&t,0),b"Z234"); assert_eq!(row(&t,1),b"    ");
    assert!(!t.line_wrap());
}
#[test]
fn auto_scroll_and_wrap_are_independent() {
    for wrap in [false,true] { for scroll in [false,true] {
        let mut screen=[Cell::BLANK;8]; let mut canvas=screen;
        let mut t=Terminal::with_canvas(CellDisplay::new(&mut screen,Size::new(4,2)).unwrap(),4,&mut canvas).unwrap();
        t.set_line_wrap(wrap).unwrap(); t.set_auto_scroll(scroll).unwrap();
        t.write_str("AAAA\nBBBB\nC").unwrap();
        assert_eq!(row(&t,0),if scroll { b"BBBB" } else { b"AAAA" });
        assert_eq!(row(&t,1),if scroll { b"C   " } else { b"CBBB" });
        t.scroll_up(1).unwrap(); assert_eq!(row(&t,1),b"    ");
    }}
}
#[test]
fn manual_panning_retains_long_lines_and_cursor() {
    let mut screen=[Cell::BLANK;8]; let mut canvas=[Cell::BLANK;24];
    let mut t=Terminal::with_canvas(CellDisplay::new(&mut screen,Size::new(4,2)).unwrap(),12,&mut canvas).unwrap();
    t.set_line_wrap(false).unwrap(); t.write_str("abcdefghijklmnop").unwrap();
    assert_eq!(row(&t,0),b"abcdefghijkl"); assert_eq!(t.viewport_column(),0);
    assert_eq!(t.display().cells().iter().take(4).map(|c|c.glyph).collect::<Vec<_>>(),b"abcd");
    let p=t.cursor_position(); t.pan_right(5).unwrap(); assert_eq!(t.viewport_column(),5); assert_eq!(t.cursor_position(),p);
    assert_eq!(t.display().cells().iter().take(4).map(|c|c.glyph).collect::<Vec<_>>(),b"fghi");
    t.pan_right(u16::MAX).unwrap(); assert_eq!(t.viewport_column(),8);
    t.pan_left(u16::MAX).unwrap(); assert_eq!(t.viewport_column(),0);
    assert_eq!(t.display().cursor_position(),None);
}
#[test]
fn region_keeps_header_footer_and_offscreen_columns() {
    let mut screen=[Cell::BLANK;20]; let mut canvas=[Cell::BLANK;40];
    let mut t=Terminal::with_canvas(CellDisplay::new(&mut screen,Size::new(4,5)).unwrap(),8,&mut canvas).unwrap();
    t.set_line_wrap(false).unwrap();
    for (y,line) in ["HEADER!!","AAAAAAAA","BBBBBBBB","CCCCCCCC","FOOTER!!"].iter().enumerate() { t.move_to(0,y as u16).unwrap(); t.write_str(line).unwrap(); }
    t.set_scroll_region(1..4).unwrap(); t.move_to(0,3).unwrap(); t.newline().unwrap();
    assert_eq!(row(&t,0),b"HEADER!!"); assert_eq!(row(&t,1),b"BBBBBBBB"); assert_eq!(row(&t,2),b"CCCCCCCC"); assert_eq!(row(&t,3),b"        "); assert_eq!(row(&t,4),b"FOOTER!!");
    t.pan_right(4).unwrap(); assert_eq!(t.display().cells()[0].glyph,b'E');
}
#[test]
fn cursor_moves_clamp_without_scrolling() {
    let mut screen=[Cell::BLANK;20]; let mut canvas=screen;
    let mut t=Terminal::with_canvas(CellDisplay::new(&mut screen,Size::new(4,5)).unwrap(),4,&mut canvas).unwrap();
    t.write_str("X").unwrap(); t.set_scroll_region(1..4).unwrap(); t.move_to(1,2).unwrap();
    t.move_up(u16::MAX).unwrap(); assert_eq!(t.cursor_position(),Position::new(1,1));
    t.move_down(u16::MAX).unwrap(); assert_eq!(t.cursor_position(),Position::new(1,3));
    t.move_right(u16::MAX).unwrap(); assert_eq!(t.cursor_position(),Position::new(3,3));
    assert_eq!(t.cell(0,0).unwrap().glyph,b'X');
}
#[test]
fn edit_and_erase_inclusive_ranges() {
    let mut screen=[Cell::BLANK;18]; let mut canvas=screen;
    let mut t=Terminal::with_canvas(CellDisplay::new(&mut screen,Size::new(6,3)).unwrap(),6,&mut canvas).unwrap();
    t.write_str("abcdef").unwrap(); t.move_to(2,0).unwrap(); t.insert_chars(2).unwrap(); assert_eq!(row(&t,0),b"ab  cd");
    t.delete_chars(1).unwrap(); assert_eq!(row(&t,0),b"ab cd ");
    t.erase_line(Erase::ToStart).unwrap(); assert_eq!(row(&t,0),b"   cd ");
    t.move_to(0,1).unwrap(); t.write_str("123456").unwrap(); t.move_to(0,2).unwrap(); t.write_str("ABCDEF").unwrap();
    t.move_to(0,1).unwrap(); t.insert_lines(1).unwrap(); assert_eq!(row(&t,1),b"      "); assert_eq!(row(&t,2),b"123456");
    t.delete_lines(1).unwrap(); assert_eq!(row(&t,1),b"123456");
    t.move_to(2,1).unwrap(); t.erase_screen(Erase::ToEnd).unwrap(); assert_eq!(row(&t,1),b"12    "); assert_eq!(row(&t,2),b"      ");
}
#[test]
fn unbuffered_editing_matches_retained_canvas() {
    let mut a_screen=[Cell::BLANK;32]; let mut b_screen=a_screen; let mut canvas=a_screen;
    let mut a=Terminal::new(CellDisplay::new(&mut a_screen,Size::new(8,4)).unwrap()).unwrap();
    let mut b=Terminal::with_canvas(CellDisplay::new(&mut b_screen,Size::new(8,4)).unwrap(),8,&mut canvas).unwrap();
    for op in ["12345678abcdefghABCDEFGH87654321", "\x1b[2;3H\x1b[2@xy", "\x1b[P", "\x1b[S", "\x1b[T", "\x1b[L", "\x1b[M", "\x1b[1K", "\x1b[1J"] {
        a.write_str(op).unwrap(); b.write_str(op).unwrap(); assert_eq!(a.display().cells(),b.display().cells(),"{op:?}");
    }
    assert_eq!(a.pan_right(1),Err(Error::Unsupported));
}
#[test]
fn attributes_save_restore_and_parser_strings() {
    let mut screen=[Cell::BLANK;20]; let mut canvas=screen;
    let mut t=Terminal::with_canvas(CellDisplay::new(&mut screen,Size::new(10,2)).unwrap(),10,&mut canvas).unwrap();
    t.write_str("\x1b[1;4;7;31;44mA\x1b7\x1b[0mX\x1b8B").unwrap();
    let a=t.cell(0,0).unwrap(); let b=t.cell(1,0).unwrap(); assert_eq!(a.style,b.style);
    assert!(a.style.bold()&&a.style.underline()&&a.style.inverse()); assert_eq!(a.style.foreground(),1); assert_eq!(a.style.background(),4);
    t.write_str("\x1b]ignored title\x07C\x1bPignored data\x1b\\D").unwrap(); assert_eq!(&row(&t,0)[..4],b"ABCD");
    t.write_str("\x1b[?25l").unwrap(); assert_eq!(t.display().cursor_position(),None);
}
#[test]
fn overflow_and_unsupported_sequences_do_not_print_payload() {
    let mut screen=[Cell::BLANK;20]; let mut canvas=screen;
    let mut t=Terminal::with_canvas(CellDisplay::new(&mut screen,Size::new(10,2)).unwrap(),10,&mut canvas).unwrap();
    t.write_str("A\x1b[999999999999999999999999CB\x1b[1;2;3;4;5;6;7;8;9mC\x1b(BD").unwrap();
    assert_eq!(&row(&t,0)[..4],b"ABCD");
}
#[test]
fn validation_and_close() {
    let mut screen=[Cell::BLANK;8]; let mut canvas=[Cell::BLANK;7];
    assert!(matches!(Terminal::with_canvas(CellDisplay::new(&mut screen,Size::new(4,2)).unwrap(),4,&mut canvas),Err(Error::BufferTooSmall)));
    let mut t=Terminal::new(CellDisplay::new(&mut screen,Size::new(4,2)).unwrap()).unwrap();
    assert_eq!(t.set_scroll_region(1..1),Err(Error::InvalidInput));
    t.close().unwrap(); t.close().unwrap(); assert_eq!(t.write_str("X"),Err(Error::Closed));
    assert_eq!(core::mem::size_of::<Cell>(),3);
}
#[test]
fn batch_stops_after_first_failure() {
    let mut screen=[Cell::BLANK;8];
    let mut t=Terminal::new(CellDisplay::new(&mut screen,Size::new(4,2)).unwrap()).unwrap();
    t.close().unwrap(); assert_eq!(t.batch().text("A").at(3,1).text("B").finish(),Err(Error::Closed));
    assert_eq!(t.cursor_position(),Position::new(0,0));
}
#[test]
#[cfg(feature="bitmap")]
fn native_sg_glyphs_repeat_for_each_scanline_fetch() {
    for (mode,repeats) in [(Mode::Vdg,1),(Mode::Sg12,6),(Mode::Sg24,12)] {
        let mut bytes=vec![0;mode.bytes()+2];
        {
            let mut d=Framebuffer::native(mode,&mut bytes[1..mode.bytes()+1]).unwrap();
            d.draw_cell(Position::new(3,2),Cell::new(b'a',Style::DEFAULT)).unwrap();
            for line in 0..repeats { assert_eq!(d.memory().unwrap()[(2*repeats+line)*32+3],0x41); }
        }
        assert_eq!(bytes[0],0); assert_eq!(bytes[mode.bytes()+1],0);
    }
}
#[test]
#[cfg(feature="bitmap")]
fn pmode4_unaligned_fonts_preserve_neighbors_and_copy_overlap() {
    for (width,columns) in [(5,51),(6,40),(8,32)] {
        let mut memory=vec![0;6146]; let glyph=[0xf8,0x88,0xa8,0x88,0xf8,0x80,0x80,0];
        {
            let f=Font::new(&glyph,b'A',width,8).unwrap();
            let mut d=Framebuffer::bitmap(Mode::Pmode4,&mut memory[1..6145],f,columns,ColorConflictPolicy::RecolorGroup).unwrap();
            d.draw_cell(Position::new(1,0),Cell::new(b'A',Style::DEFAULT)).unwrap();
            for y in 0..8 { for x in 0..256 {
                let expected=x>=width as usize && x<(width*2) as usize && glyph[y]&(0x80>>(x-width as usize))!=0;
                let actual=d.memory().unwrap()[y*32+x/8]&(0x80>>(x%8))!=0;
                assert_eq!(actual,expected,"width={width} x={x} y={y}");
            }}
            d.copy_cells(Position::new(1,0),Size::new(1,1),Position::new(2,0)).unwrap();
            for y in 0..8 { for x in 0..width as usize { let px=width as usize*2+x; assert_eq!(d.memory().unwrap()[y*32+px/8]&(0x80>>(px%8))!=0,glyph[y]&(0x80>>x)!=0); }}
        }
        assert_eq!(memory[0],0); assert_eq!(memory[6145],0);
    }
}
#[test]
#[cfg(feature="bitmap")]
fn pmode3_color_packing_and_font_editing() {
    let mut data=[0x90;8]; let mut bytes=[0;6144];
    let mut f=Font::from_mut(&mut data,b'A',4,8).unwrap(); f.set_glyph(b'A',&[0xa0;8]).unwrap();
    let mut d=Framebuffer::bitmap(Mode::Pmode3,&mut bytes,f,32,ColorConflictPolicy::RecolorGroup).unwrap();
    d.draw_cell(Position::new(0,0),Cell::new(b'A',Style::new(2,1))).unwrap();
    assert_eq!(d.memory().unwrap()[0],0b10_01_10_01);
    d.font_mut().unwrap().set_glyph(b'A',&[0x50;8]).unwrap();
    d.draw_cell(Position::new(0,0),Cell::new(b'A',Style::new(2,1))).unwrap(); assert_eq!(d.memory().unwrap()[0],0b01_10_01_10);
}
#[test]
#[cfg(feature="bitmap")]
fn sg_bitmap_uses_both_vdg_half_cell_phases() {
    for mode in [Mode::Sg12,Mode::Sg24] {
        let mut bytes=vec![0;mode.bytes()]; let glyph=[0x80;6];
        let mut d=Framebuffer::bitmap(mode,&mut bytes,Font::new(&glyph,b'A',2,6).unwrap(),32,ColorConflictPolicy::RecolorGroup).unwrap();
        d.draw_cell(Position::new(0,0),Cell::new(b'A',Style::new(3,0))).unwrap();
        let rows=if mode==Mode::Sg12{12}else{24};
        for y in 0..rows { assert_eq!(d.memory().unwrap()[y*32],0x9a); }
    }
}
#[test]
#[cfg(feature="bitmap")]
fn cursor_is_reversible_and_removed_before_drawing_or_copying() {
    let mut bytes=[0;6144]; let glyph=[0xf8;8];
    let mut d=Framebuffer::bitmap(Mode::Pmode4,&mut bytes,Font::new(&glyph,b'A',5,8).unwrap(),51,ColorConflictPolicy::RecolorGroup).unwrap();
    d.draw_cell(Position::new(1,0),Cell::new(b'A',Style::DEFAULT)).unwrap(); let original=d.memory().unwrap().to_vec();
    d.cursor(Some(Position::new(1,0))).unwrap(); assert_ne!(d.memory().unwrap(),original);
    d.cursor(None).unwrap(); assert_eq!(d.memory().unwrap(),original);
    d.cursor(Some(Position::new(1,0))).unwrap();
    d.draw_cell(Position::new(1,0),Cell::new(b'A',Style::DEFAULT)).unwrap(); assert_eq!(d.memory().unwrap(),original);
}
struct Feed { bytes: VecDeque<Option<u8>> }
impl Feed { fn new(bytes:&[u8])->Self { Self{bytes:bytes.iter().copied().map(Some).collect()} } }
impl Input for Feed { fn try_read_byte(&mut self)->Result<Option<u8>> { Ok(self.bytes.pop_front().flatten()) } }
#[test]
fn nonblocking_keyboard_retains_partial_sequences() {
    let mut k=Keyboard::new(Feed{bytes:VecDeque::from([Some(27),None,Some(b'['),None,Some(b'D'),Some(b'a'),Some(13)])});
    assert_eq!(k.try_read_key(),Ok(None)); assert_eq!(k.try_read_key(),Ok(None)); assert_eq!(k.try_read_key(),Ok(Some(Key::Left)));
    assert_eq!(k.read_key(),Ok(Key::Char(b'a'))); assert_eq!(k.read_key(),Ok(Key::Enter));
    let mut k=Keyboard::new(Feed::new(&[27])); assert_eq!(k.read_key(),Ok(Key::Escape));
}
#[test]
fn keyboard_special_keys_and_line_editor() {
    let mut k=Keyboard::new(Feed::new(b"\x1b[3~\x1bOH\x1b[6~"));
    assert_eq!(k.read_key(),Ok(Key::Delete)); assert_eq!(k.read_key(),Ok(Key::Home)); assert_eq!(k.read_key(),Ok(Key::PageDown));
    let mut k=Keyboard::new(Feed::new(b"ab\x08cd\r\nnext\n")); let mut b=[0;10];
    assert_eq!(k.read_line(&mut b),Ok(LineRead{length:3,end:LineEnd::Enter})); assert_eq!(&b[..3],b"acd");
    assert_eq!(k.read_line(&mut b),Ok(LineRead{length:4,end:LineEnd::Enter})); assert_eq!(&b[..4],b"next");
}
#[cfg(feature="fonts")]
#[test]
#[cfg(feature="bitmap")]
fn font_presets_fit_the_advertised_modes() {
    use coco_console::font::*;
    for (data,width,columns) in [(&FONT_8X8,8,32),(&FONT_6X8,6,40),(&FONT_5X8,5,51)] {
        let f=Font::new(data,32,width,8).unwrap();
        assert_ne!(f.row(b'A',0),0); assert_eq!(f.row(b' ',0),0);
        assert!(Framebuffer::bitmap(Mode::Pmode4,&mut [0;6144],f,columns,ColorConflictPolicy::RecolorGroup).is_ok());
    }
    assert!(Framebuffer::native(Mode::Pmode4,&mut [0;6144]).is_err());
}

#[test]
fn escape_followed_by_text_preserves_both_keys() {
    let mut k=Keyboard::new(Feed::new(b"\x1bx"));
    assert_eq!(k.try_read_key(),Ok(Some(Key::Escape)));
    assert_eq!(k.try_read_key(),Ok(Some(Key::Char(b'x'))));
}
#[test]
fn native_arrow_encodings_do_not_change_raw_bytes() {
    for (encoding,up) in [(KeyEncoding::ColorBasic,94),(KeyEncoding::Os9,12)] {
        let mut k=Keyboard::with_encoding(Feed::new(&[8,9,10,up,13,8]),encoding);
        for key in [Key::Left,Key::Right,Key::Down,Key::Up,Key::Enter] {assert_eq!(k.read_key(),Ok(key));}
        assert_eq!(k.read_byte(),Ok(8));
    }
}
#[test]
fn redirected_input_preserves_nul_and_eof_is_distinct() {
    struct Reader<'a>(&'a[u8]);
    impl coco_runtime::io::Read for Reader<'_> {
        fn read(&mut self,b:&mut[u8])->coco_runtime::io::Result<usize>{
            if b.is_empty()||self.0.is_empty(){return Ok(0);}
            b[0]=self.0[0];self.0=&self.0[1..];Ok(1)
        }
    }
    let mut k=Keyboard::new(ReaderInput(Reader(&[0,255])));
    assert_eq!(k.try_read_byte(),Err(Error::Unsupported));
    assert_eq!(k.read_byte(),Ok(0));assert_eq!(k.read_char(),Ok('\u{ff}'));
    assert_eq!(k.read_byte(),Err(Error::UnexpectedEof));
    let mut b=[0;1];assert_eq!(k.read_line(&mut b),Ok(LineRead{length:0,end:LineEnd::Eof}));
}

#[test]
fn chunking_arbitrary_input_never_changes_terminal_semantics() {
    for seed in 1..9u32 {
        let mut bytes=[0u8;512];let mut state=seed;
        for byte in &mut bytes {state=state.wrapping_mul(1664525).wrapping_add(1013904223);*byte=(state>>24)as u8;}
        let mut sa=[Cell::BLANK;20];let mut sb=sa;let mut ca=[Cell::BLANK;40];let mut cb=ca;
        let mut a=Terminal::with_canvas(CellDisplay::new(&mut sa,Size::new(5,4)).unwrap(),10,&mut ca).unwrap();
        let mut b=Terminal::with_canvas(CellDisplay::new(&mut sb,Size::new(5,4)).unwrap(),10,&mut cb).unwrap();
        a.write_bytes(&bytes).unwrap();for byte in bytes {b.write_bytes(&[byte]).unwrap();}
        for y in 0..4 {for x in 0..10 {assert_eq!(a.cell(x,y),b.cell(x,y));}}
        assert_eq!(a.cursor_position(),b.cursor_position());assert_eq!(a.style(),b.style());
    }
}

#[test]
#[cfg(feature="bitmap")]
fn replacing_font_metrics_cannot_escape_the_framebuffer_or_corrupt_cursor_cleanup() {
    let original=[0xf8;8];let replacement=[0xff;32];let mut bytes=[0x6d;6146];
    {
        let mut d=Framebuffer::bitmap(Mode::Pmode4,&mut bytes[1..6145],Font::new(&original,b'A',5,8).unwrap(),51,ColorConflictPolicy::RecolorGroup).unwrap();
        d.draw_cell(Position::new(50,23),Cell::new(b'A',Style::DEFAULT)).unwrap();
        let saved=d.memory().unwrap().to_vec();
        d.cursor(Some(Position::new(50,23))).unwrap();
        *d.font_mut().unwrap()=Font::new(&replacement,b'A',8,32).unwrap();
        assert_eq!(d.draw_cell(Position::new(50,23),Cell::new(b'A',Style::DEFAULT)),Err(Error::InvalidInput));
        d.cursor(None).unwrap();assert_eq!(d.memory().unwrap(),saved);
        d.copy_cells(Position::new(50,23),Size::new(1,1),Position::new(49,23)).unwrap();
    }
    assert_eq!(bytes[0],0x6d);assert_eq!(bytes[6145],0x6d);
}

#[test]
fn a_custom_memory_provider_cannot_shrink_into_unchecked_writes() {
    use coco_console::native::{NativeVdgRenderer,TextMemory};
    struct Shrinking { data:[u8;512], calls:usize }
    impl TextMemory for Shrinking {
        fn bytes(&self)->Result<&[u8]>{Ok(&self.data)}
        fn bytes_mut(&mut self)->Result<&mut[u8]>{self.calls+=1;if self.calls>1{Ok(&mut self.data[..0])}else{Ok(&mut self.data)}}
    }
    let mut renderer=NativeVdgRenderer::new(Shrinking{data:[0;512],calls:0}).unwrap();
    assert_eq!(renderer.draw_cell(Position::new(31,15),Cell::BLANK),Err(Error::BufferTooSmall));
}
