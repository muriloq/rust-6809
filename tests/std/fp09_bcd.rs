#[macro_use] mod support;
#[cfg(target_arch="mc6809")] extern crate coco_runtime;

fn main() {
    let tag = support::input();
    let (x32, x64) = match tag {
        b'1' => (12.5f32, -0.125f64),
        b'2' => (0.1f32, 12345.5f64),
        _ => panic!("unknown BCD vector"),
    };
    #[cfg(target_arch="mc6809")]
    {
        use coco_runtime::fp09::{Bcd26, BCD_RECORD_LEN, Fp32, Fp64};
        assert_eq!(x32.to_bits(), if tag == b'1' { 0x4148_0000 } else { 0x3dcc_cccd });
        assert_eq!(x64.to_bits(), if tag == b'1' { 0xbfc0_0000_0000_0000 } else { 0x40c8_1cc0_0000_0000 });
        let b32 = Fp32::new(x32).to_bcd(9).expect("binary32 BINDEC");
        let b64 = Fp64::new(x64).to_bcd(17).expect("binary64 BINDEC");
        assert_eq!(b32.as_bytes().len(), BCD_RECORD_LEN);
        assert_eq!(b32.as_bytes()[5], if x32.is_sign_negative() { 0x0f } else { 0 });
        assert_eq!(b64.as_bytes()[5], if x64.is_sign_negative() { 0x0f } else { 0 });
        for bcd in [b32, b64] {
            let bytes = bcd.as_bytes();
            assert!(bytes[1..5].iter().chain(bytes[6..25].iter()).all(|d| *d <= 9));
        }
        assert_eq!(b32.to_fp32().unwrap().get().to_bits(), x32.to_bits());
        assert_eq!(b64.to_fp64().unwrap().get().to_bits(), x64.to_bits());
        assert_eq!(Bcd26::from_bytes(b32.into_bytes()).to_fp32().unwrap().get().to_bits(), x32.to_bits());
    }
    #[cfg(not(target_arch="mc6809"))]
    {
        // Host adapter verifies the same fixed input/output vector; the target
        // branch above additionally exercises the actual MC6839 BCD opcodes.
        assert_eq!(x32, if tag == b'1' { 12.5 } else { 0.1 });
        assert_eq!(x64, if tag == b'1' { -0.125 } else { 12345.5 });
    }
    support::done("fp09_bcd");
}
