//! Distinct four-frame, two-field-tall destruction and departure sprites.
use crate::game::EffectKind;

const fn pack(rows: [&[u8;8];8]) -> [u8;16] {
    let mut result=[0;16];
    let mut y=0;
    while y<8 {
        let mut x=0;
        while x<8 {
            let code= match rows[y][x] { b'Y'=>1, b'B'=>2, b'R'=>3, _=>0 };
            result[y*2+x/4] |= code << (6-2*(x&3));
            x+=1;
        }
        y+=1;
    }
    result
}

static BLAST: [[u8;16];4] = [
    pack([b"........",b"........",b"...RR...",b"..RYYR..",b"..RYYR..",b"...RR...",b"........",b"........"]),
    pack([b"...RR...",b".R.YY.R.",b"..YYYY..",b"RYYYRYYR",b"RYYRYYYR",b"..YYYY..",b".R.YY.R.",b"...RR..."]),
    pack([b"Y..RR..Y",b".R....R.",b"..R..R..",b"R......R",b"R......R",b"..R..R..",b".R....R.",b"Y..RR..Y"]),
    pack([b"R......R",b"........",b"...Y....",b"........",b"........",b"....Y...",b"........",b"R......R"]),
];
static ESCAPE: [[u8;16];4] = [
    pack([b"..BBBB..",b".B....B.",b"B......B",b"B..YY..B",b"B..YY..B",b"B......B",b".B....B.",b"..BBBB.."]),
    pack([b"........",b"..BBBB..",b".B....B.",b".B.YY.B.",b".B.YY.B.",b".B....B.",b"..BBBB..",b"........"]),
    pack([b"........",b"........",b"........",b"..BBBB..",b"..BYYB..",b"..BBBB..",b"........",b"........"]),
    pack([b"........",b"........",b"........",b"........",b"...BB...",b"........",b"........",b"........"]),
];
pub fn frame(kind: EffectKind, phase: u8) -> &'static [u8;16] {
    let frames=match kind { EffectKind::Blast=>&BLAST, EffectKind::Escape=>&ESCAPE };
    &frames[usize::from(phase)]
}
