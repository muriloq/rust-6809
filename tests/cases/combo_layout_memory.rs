#[repr(C,packed)]struct Wire{tag:u8,value:u32,tail:u16}
#[repr(C)]struct Pair{left:u16,right:u16}
#[repr(align(16))]struct Frame([u8;288]);
#[inline(never)]fn step(p:Pair,x:u16)->Pair{if x&1==0{Pair{left:p.right,right:p.left.wrapping_add(x)}}else{Pair{left:p.left^x,right:p.right.rotate_left(3)}}}
#[inline(never)]fn exercise(a:u16,b:u16,c:u16)->u32{
 let mut frame=Frame([0xa5;288]);let mut wire=Wire{tag:0x5a,value:((a as u32)<<16)|b as u32,tail:c};
 let mut p=Pair{left:a,right:b};
 for i in 0..(c&7){
  let word=unsafe{core::ptr::read_unaligned(&raw const wire.value)};
  p=step(p,(word as u16)^i);
  unsafe{core::ptr::write_unaligned(&raw mut wire.value,((p.left as u32)<<16)|p.right as u32);}
 }
 let word=unsafe{core::ptr::read_unaligned(&raw const wire.value)};
 let bytes=word.to_be_bytes();frame.0[126..130].copy_from_slice(&bytes);
 unsafe{core::ptr::copy(frame.0.as_ptr().add(126),frame.0.as_mut_ptr().add(127),4);}
 for i in 0..4{if unsafe{core::ptr::read_volatile(frame.0.as_ptr().add(127+i))}!=bytes[i]{return 0xbad20001;}}
 if unsafe{core::ptr::read_volatile(frame.0.as_ptr().add(125))}!=0xa5||unsafe{core::ptr::read_volatile(frame.0.as_ptr().add(131))}!=0xa5{return 0xbad20002;}
 if core::mem::size_of::<Wire>()!=7||core::mem::size_of::<Pair>()!=4{return 0xbad20003;}
 word^((wire.tag as u32)<<24)^wire.tail as u32
}
pub fn run(a:u16,b:u16,c:u16)->u32{exercise(a,b,c)}
