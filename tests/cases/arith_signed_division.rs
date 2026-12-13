pub fn run(a:u16,b:u16,_:u16)->u32 {
 let x=a as i16;let y=b as i16;
 if y==0 || (x==i16::MIN&&y== -1) {return 0xffffffff;}
 (((x/y) as u16 as u32)<<16)|(x%y) as u16 as u32
}
