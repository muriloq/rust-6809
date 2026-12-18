extern crate coco_runtime;

#[cfg(not(target_arch = "mc6809"))]
fn pack_reference(value: f64) -> [u8; 5] {
    if value == 0.0 {
        return [0; 5];
    }
    let negative = value.is_sign_negative();
    let magnitude = value.abs();
    let mut exponent = magnitude.log2().floor() as i16;
    let mut significand = (magnitude / 2.0f64.powi(exponent as i32) * 2_147_483_648.0).round() as u64;
    if significand == 4_294_967_296 {
        significand >>= 1;
        exponent += 1;
    }
    let fraction = (significand - 2_147_483_648) as u32;
    [
        (exponent + 129) as u8,
        ((negative as u8) << 7) | ((fraction >> 24) as u8 & 0x7f),
        (fraction >> 16) as u8,
        (fraction >> 8) as u8,
        fraction as u8,
    ]
}

pub fn run(numerator: u16, denominator: u16, part: u16) -> u32 {
    #[cfg(target_arch = "mc6809")]
    let packed = {
        use coco_runtime::basic::{Error, Firmware};
        let mut firmware = match unsafe { Firmware::claim() } {
            Ok(value) => value,
            Err(_) => return 0xbad5_0001,
        };
        let mut fp = match firmware.float_math() {
            Ok(value) => value,
            Err(_) => return 0xbad5_0002,
        };
        let lhs = fp.from_i16(numerator as i16);
        let rhs = fp.from_i16(denominator as i16);
        if part >= 2 && part <= 11 {
            let a = lhs.packed_bytes();
            let b = rhs.packed_bytes();
            return match part {
                2 => a[0] as u32,
                3 => a[1] as u32,
                4 => a[2] as u32,
                5 => a[3] as u32,
                6 => a[4] as u32,
                7 => b[0] as u32,
                8 => b[1] as u32,
                9 => b[2] as u32,
                10 => b[3] as u32,
                _ => b[4] as u32,
            };
        }
        match fp.div(&lhs, &rhs) {
            Ok(value) => value.packed_bytes(),
            Err(Error::FloatDivisionByZero) => return 0xbad5_0003,
            Err(Error::FloatOutOfRange) => return 0xbad5_0004,
            Err(_) => return 0xbad5_0005,
        }
    };
    #[cfg(not(target_arch = "mc6809"))]
    let packed = {
        let lhs = pack_reference((numerator as i16) as f64);
        let rhs = pack_reference((denominator as i16) as f64);
        if part >= 2 && part <= 11 {
            return match part {
                2 => lhs[0] as u32,
                3 => lhs[1] as u32,
                4 => lhs[2] as u32,
                5 => lhs[3] as u32,
                6 => lhs[4] as u32,
                7 => rhs[0] as u32,
                8 => rhs[1] as u32,
                9 => rhs[2] as u32,
                10 => rhs[3] as u32,
                _ => rhs[4] as u32,
            };
        }
        pack_reference((numerator as i16) as f64 / (denominator as i16) as f64)
    };

    if part == 0 {
        u32::from_be_bytes([packed[0], packed[1], packed[2], packed[3]])
    } else {
        packed[4] as u32
    }
}
