use coco_console::{Cell,CellRenderer,Position,Style,native::NativeVdgRenderer};

#[test]
fn bulk_native_fill_matches_individual_cells_for_all_glyphs(){
    let mut actual=[0x39;514];let mut expected=[0;512];
    {
        let mut bulk=NativeVdgRenderer::new(&mut actual[1..513]).unwrap();
        let mut cells=NativeVdgRenderer::new(&mut expected[..]).unwrap();
        for reverse in [false,true]{
            bulk.set_reverse_video(reverse).unwrap();cells.set_reverse_video(reverse).unwrap();
            for inverse in [false,true]{for glyph in 0..=255{
                let mut style=Style::DEFAULT;style.set_inverse(inverse);let cell=Cell::new(glyph,style);
                bulk.cursor(Some(Position::new(31,15))).unwrap();
                cells.cursor(Some(Position::new(31,15))).unwrap();
                bulk.fill(cell).unwrap();
                for row in 0..16{for column in 0..32{cells.draw_cell(Position::new(column,row),cell).unwrap();}}
                assert_eq!(bulk.memory().unwrap(),cells.memory().unwrap(),"glyph {glyph}, reverse {reverse}, inverse {inverse}");
            }}
        }
        bulk.close().unwrap();assert_eq!(bulk.fill(Cell::BLANK),Err(coco_console::Error::Closed));
    }
    assert_eq!(actual[0],0x39);assert_eq!(actual[513],0x39);
}

#[cfg(feature="bitmap")]
#[test]
fn sg_small_map_preserves_the_old_transform_for_every_raw_byte(){
    use coco_graphics::{Ink,RawSurface};
    for ink in 0..8{for invert in [false,true]{
        let mut bytes:Vec<u8>=(0..=255).collect();
        let expected:Vec<u8>=bytes.iter().map(|byte|{
            let bits=(byte&15)^if invert{15}else{0};
            if bits==0{0x80}else{0x80|(ink<<4)|bits}
        }).collect();
        RawSurface::new(&mut bytes).recolor_sg(Ink::new(ink).unwrap(),invert);
        assert_eq!(bytes,expected,"ink {ink}, invert {invert}");
    }}
}
