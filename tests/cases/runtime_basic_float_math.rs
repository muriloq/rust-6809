extern crate coco_runtime;

#[cfg(not(target_arch = "mc6809"))]
fn pack(value: f64) -> [u8; 5] {
    if value == 0.0 { return [0; 5]; }
    let negative = value.is_sign_negative();
    let mag = value.abs();
    let mut exponent = mag.log2().floor() as i16;
    let mut significand = (mag / 2.0f64.powi(exponent as i32) * 2_147_483_648.0).round() as u64;
    if significand == 4_294_967_296 { significand >>= 1; exponent += 1; }
    let fraction = (significand - 2_147_483_648) as u32;
    [(exponent + 129) as u8, ((negative as u8) << 7) | ((fraction >> 24) as u8 & 0x7f),
     (fraction >> 16) as u8, (fraction >> 8) as u8, fraction as u8]
}

pub fn run(op: u16, input: u16, part: u16) -> u32 {
    #[cfg(target_arch = "mc6809")]
    let bytes = {
        use coco_runtime::basic::{BasicFloat, Error, Firmware};
        let mut firmware = match unsafe { Firmware::claim() } { Ok(f) => f, Err(_) => return 0xbad6_0001 };
        let mut fp = match firmware.extended_float_math() { Ok(f) => f, Err(_) => return 0xbad6_0002 };
        let x = match op { 8 => BasicFloat::PI, 9 => BasicFloat::E, _ => fp.from_i16(input as i16) };
        let result = match op {
            0 => fp.sin(&x), 1 => fp.cos(&x), 2 => fp.tan(&x), 3 => fp.atan(&x),
            4 => fp.exp(&x), 5 => fp.log(&x), 6 => fp.sqrt(&x), 7 => fp.fix(&x),
            8 | 9 => Ok(x), 10 => fp.log(&BasicFloat::ZERO),
            11 => fp.sqrt(&x), 12 => fp.exp(&x), _ => return 0xbad6_0003,
        };
        let bytes = match result { Ok(v) => v.packed_bytes(), Err(Error::FloatDomain) => return 0xbad6_0004,
            Err(_) => return 0xbad6_0005 };
        bytes
    };
    #[cfg(not(target_arch = "mc6809"))]
    let bytes = {
        if op == 10 || op == 11 || op == 12 {
            let invalid_domain = op == 10 || (op == 11 && (input as i16) < 0);
            if invalid_domain { return 0xbad6_0004; }
            if op == 12 && (input as i16).unsigned_abs() > 87 { return 0xbad6_0005; }
            return 0xbad6_0003;
        }
        let x = input as i16 as f64;
        let value = match op { 0 => x.sin(), 1 => x.cos(), 2 => x.tan(), 3 => x.atan(),
            4 => x.exp(), 5 => x.ln(), 6 => x.sqrt(), 7 => x.trunc(),
            8 => core::f64::consts::PI, 9 => core::f64::consts::E, _ => return 0xbad6_0003 };
        pack(value)
    };
    if part == 0 { u32::from_be_bytes([bytes[0], bytes[1], bytes[2], bytes[3]]) }
    else { bytes[4] as u32 }
}
