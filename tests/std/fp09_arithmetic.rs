#[macro_use] mod support;
#[cfg(target_arch="mc6809")] extern crate coco_runtime;

fn main() {
    // Runtime input controls an exact 0.5..255.5 test vector.
    // ASCII transport avoids control characters that a CoCo keyboard adapter
    // cannot inject as key presses; map them to the boundary matrix here.
    let n = match support::input() { b'0'=>0, b'1'=>1, b'K'=>75, b'P'=>127, b'Z'=>255, _=>panic!("unknown vector tag") };
    let x = n as f32 + 0.5;
    let y = (n as f32) * 2.0 + 1.0;
    let divisor = if n & 1 == 0 { 4.0 } else { 2.0 };
    let (sum32,quot32,sum64,quot64)=match n {
        0=>(0x3f80_0000,0x3e00_0000,0x3ff0_0000_0000_0000,0x0000_0000_0000_0000),
        1=>(0x4040_0000,0x3f40_0000,0x4000_0000_0000_0000,0x3fe0_0000_0000_0000),
        75=>(0x4317_0000,0x4217_0000,0x4053_0000_0000_0000,0x4042_c000_0000_0000),
        127=>(0x437f_0000,0x427f_0000,0x4060_0000_0000_0000,0x404f_c000_0000_0000),
        255=>(0x43ff_8000,0x42ff_8000,0x4070_0000_0000_0000,0x405f_e000_0000_0000),
        _=>panic!("vector missing expected value"),
    };
    #[cfg(target_arch="mc6809")]
    {
        use coco_runtime::fp09::{Fp32, Fp64};
        let a=Fp32::new(x); let b=Fp32::new(y);
        assert_eq!((a+a).get().to_bits(),sum32);
        assert_eq!((a/Fp32::new(divisor)).get().to_bits(),quot32);
        assert_eq!((b%Fp32::new(divisor)).get(),1.0);
        assert_eq!((-a).get().to_bits(),x.to_bits()^0x8000_0000);
        assert_eq!((Fp64::new(n as f64)+Fp64::ONE).get().to_bits(),sum64);
        assert_eq!((Fp64::new(n as f64)/Fp64::new(divisor as f64)).get().to_bits(),quot64);
        assert_eq!((Fp64::new(n as f64*3.0)-Fp64::new(n as f64)).get(),n as f64*2.0);
        assert_eq!((Fp64::new(n as f64*3.0)%Fp64::new(divisor as f64)).get(),if n%2==0 {0.0} else {1.0});
        assert!(Fp32::new(x).partial_cmp(Fp32::new(y)).is_some());
    }
    #[cfg(not(target_arch="mc6809"))]
    {
        assert_eq!((x+x).to_bits(),sum32);
        assert_eq!((x/divisor).to_bits(),quot32);
        assert_eq!(y%divisor,1.0);
        assert_eq!((-x).to_bits(),x.to_bits()^0x8000_0000);
        assert_eq!((n as f64+1.0).to_bits(),sum64);
        assert_eq!((n as f64/divisor as f64).to_bits(),quot64);
        assert_eq!((n as f64*3.0-n as f64),n as f64*2.0);
        assert_eq!(n as f64*3.0%divisor as f64,if n%2==0 {0.0} else {1.0});
    }
    support::done("fp09_arithmetic");
}
