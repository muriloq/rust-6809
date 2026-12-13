// MC6809 core decimal adapter. Avoid pulling a full native 128-bit divider
// and reciprocal multiplier into every integer-printing cartridge.
use crate::fmt;

fn decimal(mut bytes:[u8;16],non_negative:bool,f:&mut fmt::Formatter<'_>)->fmt::Result {
    let mut digits=[0u8;39];let mut start=39;
    loop {
        let mut remainder=0u16;
        for byte in &mut bytes {
            let value=(remainder<<8)|*byte as u16;
            *byte=(value/10) as u8;remainder=value%10;
        }
        start-=1;digits[start]=b'0'+remainder as u8;
        if bytes.iter().all(|&b|b==0){break;}
    }
    // Every initialized byte in this suffix is an ASCII decimal digit.
    let text=unsafe{crate::str::from_utf8_unchecked(&digits[start..])};
    f.pad_integral(non_negative,"",text)
}
#[stable(feature="i128",since="1.26.0")]
impl fmt::Display for u128 {
    fn fmt(&self,f:&mut fmt::Formatter<'_>)->fmt::Result {decimal(self.to_be_bytes(),true,f)}
}
#[stable(feature="i128",since="1.26.0")]
impl fmt::Display for i128 {
    fn fmt(&self,f:&mut fmt::Formatter<'_>)->fmt::Result {
        let mut bytes=self.to_be_bytes();let negative=bytes[0]&128!=0;
        if negative {
            let mut carry=1u16;
            for byte in bytes.iter_mut().rev(){let value=(!*byte) as u16+carry;*byte=value as u8;carry=value>>8;}
        }
        decimal(bytes,!negative,f)
    }
}
