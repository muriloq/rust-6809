#[repr(C)] pub struct Triple { x: u8, y: u8, z: u8 }
unsafe extern "C" {
 fn combinations_many(a:u8,b:u16,c:u32,p:*const u16,t:Triple,d:u8,e:u32,f:u16,g:u8,h:u16)->u32;
 fn combinations_words(a:u16,b:u16,c:u16,d:u16,e:u16,f:u16,g:u16,h:u16,witness:*mut u8)->u16;
}
pub fn run(a:u16,b:u16,c:u16)->u32 {
 let value=a^b^c;
 let triple=Triple{x:a as u8,y:(b>>8) as u8,z:c as u8};
 let mixed=unsafe { combinations_many(a as u8,b,((a as u32)<<16)|c as u32,&value,triple,(b>>8) as u8,((c as u32)<<16)|b as u32,a^c,c as u8,a.wrapping_add(b)) };
 let mut witness=0xa5u8;
 // The native probe checks each derived argument position before folding.
 let words=unsafe { combinations_words(a,b,c,a^b,b^c,a^c,a.wrapping_add(c),b.wrapping_sub(c),&mut witness) };
 assert!(witness==0,"native argument placement check failed");
 mixed ^ ((words as u32)<<8)
}
