//! Fixed-width decimal fields for the game's bounded six-digit values.

#[inline(never)]
#[cfg(not(target_arch = "mc6809"))]
pub fn decimal(mut number: u32, out: &mut [u8]) {
    debug_assert!(number <= 999_999 && out.len() <= 6);
    const PLACES: [u32; 6] = [100_000, 10_000, 1_000, 100, 10, 1];
    let skip = 6 - out.len();
    for (column, place) in PLACES.into_iter().enumerate() {
        let mut digit = b'0';
        while number >= place {
            number -= place;
            digit += 1;
        }
        if column >= skip {
            out[column - skip] = digit;
        }
    }
}

#[cfg(target_arch = "mc6809")]
pub fn decimal(number: u32, out: &mut [u8]) {
    debug_assert!(number <= 999_999 && out.len() <= 6);
    unsafe extern "C" { fn orbital_decimal(packet: *mut u8); }
    let [d0, d1] = (out.as_mut_ptr() as u16).to_be_bytes();
    let [_, n0, n1, n2] = number.to_be_bytes();
    let mut packet = [d0, d1, n0, n1, n2, out.len() as u8];
    // The kernel consumes the local 24-bit value, writes only the trailing
    // field width, and restores the callee-saved registers.
    unsafe { orbital_decimal(packet.as_mut_ptr()); }
}

#[cfg(test)]
mod tests {
    use super::decimal;

    #[test]
    fn every_game_value_matches_fixed_width_division() {
        for number in 0..=999_999u32 {
            for width in [0, 2, 3, 5, 6] {
                let mut expected = [b'!'; 8];
                let mut actual = expected;
                let mut rest = number;
                for byte in expected[1..1 + width].iter_mut().rev() {
                    *byte = b'0' + (rest % 10) as u8;
                    rest /= 10;
                }
                decimal(number, &mut actual[1..1 + width]);
                assert_eq!(actual, expected, "number={number}, width={width}");
            }
        }
    }
}
