use coco_graphics::*;
static mut MEMORY:[u8;6146]=[0;6146];
fn check<M:VideoMode>(sg:bool)->u32{
 let bytes=unsafe{&mut *core::ptr::addr_of_mut!(MEMORY)};
 bytes[0]=0xa5;bytes[6145]=0x5a;
 {let Ok(s)=Surface::<M>::new(&mut bytes[1..6145])else{return 1;};
  if s.bytes().iter().any(|&b|b!=if sg{0x80}else{0}){return 2;}}
 let data=&mut bytes[1..6145];let mut expected=[0u8;192];
 for i in 0..192{let value=if sg{0x80|(((i as u8)&7)<<4)|if i&1==0{0x0a}else{0x05}}else{(i as u8).wrapping_mul(37)^0x5a};data[i]=value;expected[i]=value;}
 let Ok(mut s)=Surface::<M>::from_bytes(data)else{return 3;};
 let color=M::Color::from_code(if sg{8|3}else{1});
 if s.span(0,5,M::WIDTH,color,ColorConflictPolicy::RecolorGroup).is_err(){return 4;}
 for i in 160..192{expected[i]=if sg{0xbf}else{0xff};}
 // Downward overlap must use the original source row in every iteration.
 if s.copy_within((0,0),(M::WIDTH,5),(0,1),ColorConflictPolicy::RejectConflict).is_err(){return 5;}
 for row in (0..5).rev(){for x in 0..32{expected[(row+1)*32+x]=expected[row*32+x];}}
 let step=if sg{2}else{8};
 // Both horizontal overlap directions, aligned to the native byte/group.
 if s.copy_within((0,1),(M::WIDTH-step,4),(step,1),ColorConflictPolicy::RejectConflict).is_err(){return 6;}
 for row in 1..5{for x in (0..31).rev(){expected[row*32+x+1]=expected[row*32+x];}}
 if s.copy_within((step,1),(M::WIDTH-step,4),(0,1),ColorConflictPolicy::RejectConflict).is_err(){return 7;}
 for row in 1..5{for x in 0..31{expected[row*32+x]=expected[row*32+x+1];}}
 if s.bytes()[..192]!=expected{return 8;}
 drop(s);if bytes[0]!=0xa5||bytes[6145]!=0x5a{return 9;}0x47584658
}
pub fn run(a:u16,_:u16,_:u16)->u32{if a==0{check::<Pmode4>(false)}else{check::<Sg24>(true)}}
