//! Monophonic bells: select the newest impact's precomputed waveform.
const STEP:[u16;8]=[8573,9624,10802,11444,12846,14419,16185,17146];
const fn triangle(p:u16)->i16{let a=(p>>10)as i16;if a<32{a-16}else{47-a}}
const fn waves()->[[u8;48];8]{let mut out=[[32;48];8];let mut n=0;while n<8{let mut i=0;while i<48{let p=STEP[n].wrapping_mul(i as u16);let v=triangle(p)+triangle(p.wrapping_mul(7)/5)/3;out[n][i]=(32+v*(48-i as i16)/48)as u8;i+=1;}n+=1;}out}
const WAVES:[[u8;48];8]=waves();
/// Notes are 1..=8; zero means silence and is handled by the caller.
pub fn samples(note:u8)->&'static [u8;48]{&WAVES[(note-1)as usize]}
/// Existing round-start phrase transposed down an octave and retimed to 66 BPM.
/// D4, E4, C4, C3 last one beat each; G3 lasts four beats.
/// Each descriptor holds the sample delay and a big-endian period count.
pub const ROUND_START_BPM:u16=66;
pub const ROUND_START:[[u8;3];5]=[
 [68,1,10],[59,1,46],[77,0,238],[162,0,119],[106,2,198],
];
#[cfg(test)]mod tests{use super::*;
#[test]fn all_notes_match_reference_exactly(){for n in 0..8{for i in 0..48{let p=STEP[n].wrapping_mul(i as u16);let v=triangle(p)+triangle(p.wrapping_mul(7)/5)/3;assert_eq!(samples(n as u8+1)[i],(32+v*(48-i as i16)/48)as u8);assert!(samples(n as u8+1)[i]<64);}if n>0{assert_ne!(samples(n as u8+1),samples(n as u8));}}}
}
