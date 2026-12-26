//! Find the changed suffix of a fixed-width score without another division.
#[cfg(not(target_arch="mc6809"))]
use crate::decimal::decimal;

pub fn first_changed(previous: u32, current: &[u8]) -> u8 {
    #[cfg(target_arch="mc6809")]
    {
        unsafe extern "C" {fn orbital_score_change(packet:*const u8)->u8;}
        let [p0,p1]=(current.as_ptr() as u16).to_be_bytes();
        let [_,n0,n1,n2]=previous.to_be_bytes();
        return unsafe {orbital_score_change([p0,p1,n0,n1,n2].as_ptr())};
    }
    #[cfg(not(target_arch="mc6809"))]
    {
    let mut before = [0;6];
    decimal(previous, &mut before);
    for i in 0..6 {
        if before[i] != current[i] { return i as u8; }
    }
    6
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn score_suffix_handles_carries_and_saturation() {
        for (old,new) in [(0,100),(9900,10000),(99999,100000),(999900,999999),(999999,999999),(1200,1150)] {
            let mut after=[0;6];decimal(new,&mut after);
            let first=first_changed(old,&after) as usize;
            let mut before=[0;6];decimal(old,&mut before);
            before[first..].copy_from_slice(&after[first..]);
            assert_eq!(before,after);
            if first<6 {let mut old_bytes=[0;6];decimal(old,&mut old_bytes);assert_ne!(old_bytes[first],after[first]);}
        }
    }
}
