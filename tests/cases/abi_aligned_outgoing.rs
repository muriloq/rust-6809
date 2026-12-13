#[repr(align(16))]
struct Aligned([u8;32]);
unsafe extern "C" {fn native_fill(p:*mut u8,byte:u8,count:u16)->*mut u8;}
pub fn run(a:u16,b:u16,c:u16)->u32 {
 let mut bytes=Aligned([0xa5;32]);let count=4+(c&12);
 let pointer=unsafe{native_fill(bytes.0.as_mut_ptr().add(8),a as u8,count)};
 for i in 0..32 {let expected=if i>=8&&i<8+count as usize{(a as u8)^((i-8) as u8)}else{0xa5};if bytes.0[i]!=expected{return 0xbad00000|i as u32;}}
 let mut result=0u32;for i in 0..4 {result=(result<<8)|unsafe{pointer.add(i).read_volatile()} as u32;}
 result^((b as u32)<<16|b as u32)
}
