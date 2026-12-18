extern crate coco_runtime;

pub fn run(min_bits: u16, max_bits: u16, _c: u16) -> u32 {
    #[cfg(target_arch = "mc6809")]
    let (minimum, maximum) = {
        use coco_runtime::basic::Firmware;
        let mut firmware = match unsafe { Firmware::claim() } {
            Ok(value) => value,
            Err(_) => return 0xbad4_0001,
        };
        let mut fp = match firmware.float_math() {
            Ok(value) => value,
            Err(_) => return 0xbad4_0002,
        };
        let min_float = fp.from_i16(min_bits as i16);
        let max_float = fp.from_i16(max_bits as i16);
        let minimum = match fp.to_i16(min_float) {
            Ok(value) => value,
            Err(_) => return 0xbad4_0003,
        };
        let maximum = match fp.to_i16(max_float) {
            Ok(value) => value,
            Err(_) => return 0xbad4_0004,
        };
        (minimum, maximum)
    };
    #[cfg(not(target_arch = "mc6809"))]
    let (minimum, maximum) = (min_bits as i16, max_bits as i16);

    ((minimum as u16 as u32) << 16) | maximum as u16 as u32
}
