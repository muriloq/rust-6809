use core::{num::NonZeroU16,mem::{size_of,transmute}};
#[repr(u8)]enum Message{Empty,Byte(u8),Word(u16),Pair{left:u16,right:u32}}
#[repr(align(16))]struct Frame([u16;16]);
#[inline(never)]fn step(value:Message,seed:u16)->Message{match value{
 Message::Empty=>Message::Word(seed),Message::Byte(v)=>Message::Pair{left:v as u16,right:(seed as u32)*257},
 Message::Word(v)=>Message::Pair{left:seed,right:(v as u32)<<16|seed as u32},
 Message::Pair{left,right}=>Message::Word(left^right as u16^seed),}}
#[inline(never)]fn exercise(a:u16,b:u16,c:u16)->u32{
 let mut frame=Frame([a;16]);unsafe{core::ptr::write_volatile(frame.0.as_mut_ptr(),c);}
 let option=NonZeroU16::new(a);if size_of::<Option<NonZeroU16>>()!=2||unsafe{transmute::<Option<NonZeroU16>,u16>(option)}!=a{return 0xbad47001;}
 let reference=if b&1==0{Some(&frame.0[1])}else{None};
 if size_of::<Option<&u16>>()!=size_of::<*const u16>(){return 0xbad47002;}
 let bits:usize=unsafe{transmute(reference)};if bits!=reference.map_or(0,|p|p as *const u16 as usize){return 0xbad47003;}
 let mut message=match c&3{0=>Message::Empty,1=>Message::Byte(a as u8),2=>Message::Word(b),_=>Message::Pair{left:a,right:(b as u32)<<16|c as u32}};
 for i in 0..(c&7){message=step(message,a.wrapping_add(i));}
 let value=match message{Message::Empty=>0,Message::Byte(v)=>0x10000|v as u32,Message::Word(v)=>0x20000|v as u32,Message::Pair{left,right}=>right^((left as u32)<<16)^0x30000};
 if unsafe{core::ptr::read_volatile(frame.0.as_ptr())}!=c{return 0xbad47004;}
 value^option.map_or(b,NonZeroU16::get)as u32^reference.copied().unwrap_or(c)as u32
}
pub fn run(a:u16,b:u16,c:u16)->u32{exercise(a,b,c)}
