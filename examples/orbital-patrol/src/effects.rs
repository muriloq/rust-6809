//! Distinct four-frame, two-field-tall destruction and departure sprites.
use crate::game::EffectKind;

const fn pixel_code(value:u8)->u8 { match value { b'Y'=>1, b'B'=>2, b'R'=>3, _=>0 } }

const fn pack(rows: [&[u8;8];8]) -> [u8;16] {
    let mut result=[0;16];
    let mut y=0;
    while y<8 {
        let mut x=0;
        while x<8 {
            let code=pixel_code(rows[y][x]);
            if crate::screen::SG {
                let next=pixel_code(rows[y][x+1]);
                let index=y*2+x/4;
                let color=crate::screen::sprite_sg_ink(if code>next {code}else{next});
                let pair=(if code!=0 {10}else{0}) | if next!=0 {5}else{0};
                if x&2==0 {
                    result[index]=0x80|(color<<4)|pair;
                } else {
                    let old=result[index];
                    let ink=if pair!=0 {color<<4}else{old&0x70};
                    result[index]=0x80|ink|(old&15)|pair;
                }
                x+=2;
            } else {
                result[y*2+x/4] |= crate::screen::sprite_ink(code) << (6-2*(x&3));
                x+=1;
            }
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

#[cfg(test)]
mod tests{
 use super::*;
 #[test]fn all_effect_frames_use_expected_inks_and_remain_distinct(){
  for frames in [&BLAST,&ESCAPE]{
   for image in frames{
    if crate::screen::SG{for &byte in image{assert_eq!(byte&0xf0,if byte&15==0{0x80}else{0xc0});}}
    else if !crate::screen::PMODE3 {
     for &byte in image { for shift in [6,4,2,0] { assert!(matches!((byte>>shift)&3, 0|3)); } }
    }
    assert!(image.iter().any(|&b| b != crate::screen::BACKGROUND));
   }
   for i in 0..4{for j in i+1..4{assert_ne!(frames[i],frames[j]);}}
  }
 }
}
