// Runtime inputs modify the lowest significand bits; all four result words are transported.
#[inline(never)]
fn arithmetic(a:f128,b:f128)->f128 { a * b }
fn operand(value:u16)->f128 {
 let mut bytes=[0u8;16]; bytes[0]=0x3f;bytes[1]=0xff;
 bytes[14]=(value>>8) as u8;bytes[15]=value as u8;
 if cfg!(target_endian="little") {bytes.reverse();}
 unsafe {core::ptr::read_unaligned(bytes.as_ptr().cast::<f128>())}
}
pub fn run(a:u16,b:u16,c:u16)->u32 {
 let value=arithmetic(operand(a),operand(b));
 let mut bytes=[0u8;16];
 unsafe {core::ptr::write_unaligned(bytes.as_mut_ptr().cast::<f128>(),value);}
 if cfg!(target_endian="little") {bytes.reverse();}
 let i=((c&3)*4) as usize;
 u32::from_be_bytes([bytes[i],bytes[i+1],bytes[i+2],bytes[i+3]])
}
