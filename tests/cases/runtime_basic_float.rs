extern crate coco_runtime;

pub fn run(a: u16, b: u16, _c: u16) -> u32 {
    let left = a as i16;
    let right = b as i16;
    if left == 0 || right == 0 || right % left != 0 {
        return 0xbad3_0001;
    }

    #[cfg(target_arch = "mc6809")]
    let (sum, difference, product, quotient) = {
        use coco_runtime::basic::{BasicFloat, Error, Firmware};
        let mut firmware = match unsafe { Firmware::claim() } {
            Ok(value) => value,
            Err(_) => return 0xbad3_0002,
        };
        let mut fp = match firmware.float_math() {
            Ok(value) => value,
            Err(_) => return 0xbad3_0003,
        };

        let x = fp.from_i16(left);
        let y = fp.from_i16(right);
        let sum = match fp.add(&x, &y).and_then(|value| fp.to_i16(value)) {
            Ok(value) => value,
            Err(_) => return 0xbad3_0004,
        };
        let difference = match fp.sub(&x, &y).and_then(|value| fp.to_i16(value)) {
            Ok(value) => value,
            Err(_) => return 0xbad3_0005,
        };
        let product = match fp.mul(&x, &y).and_then(|value| fp.to_i16(value)) {
            Ok(value) => value,
            Err(_) => return 0xbad3_0006,
        };
        let quotient_value = match fp.div(&y, &x) {
            Ok(value) => value,
            Err(Error::FloatOutOfRange) => return 0xbad3_0071,
            Err(Error::FloatDivisionByZero) => return 0xbad3_0072,
            Err(_) => return 0xbad3_0073,
        };
        let quotient = match fp.to_i16(quotient_value) {
            Ok(value) => value,
            Err(Error::FloatOutOfRange) => return 0xbad3_0074,
            Err(_) => return 0xbad3_0075,
        };
        if fp.div(&x, &BasicFloat::ZERO) != Err(Error::FloatDivisionByZero) {
            return 0xbad3_0009;
        }
        (sum, difference, product, quotient)
    };
    #[cfg(not(target_arch = "mc6809"))]
    let (sum, difference, product, quotient) = (
        left + right,
        left - right,
        left * right,
        right / left,
    );

    ((sum as u8 as u32) << 24)
        | ((difference as u8 as u32) << 16)
        | ((product as u8 as u32) << 8)
        | quotient as u8 as u32
}
