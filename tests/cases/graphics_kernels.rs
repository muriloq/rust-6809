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
fn packed_runs()->u32{
 let bytes=unsafe{&mut *core::ptr::addr_of_mut!(MEMORY)};
 for count in [0usize,1,2,3,4,5,6,7,11,12,13,31,32,33,254,255,256,6144]{
  bytes.fill(0xa7);let mut runs=[0u8;50];let mut used=0;let mut remaining=count;
  while remaining>0{let n=remaining.min(255);runs[used]=n as u8;runs[used+1]=if used&2==0{0x35}else{0xca};used+=2;remaining-=n;}
  if packed::paint_mask_runs(&mut bytes[1..count+1],&runs[..used],0xcf,0xc0).is_err(){return 10;}
  for n in 0..count{let mask=if (n/255)&1==0{0x35}else{0xca};if bytes[n+1]!=(mask&0xcf)|(!mask&0xc0){return 11;}}
  if bytes[0]!=0xa7||bytes[count+1]!=0xa7{return 12;}
 }
 for (runs,error)in [(&[1u8][..],Error::InvalidInput),(&[0,255][..],Error::InvalidInput),(&[1,255][..],Error::BufferTooSmall),(&[3,255][..],Error::BufferTooSmall)]{
  let mut destination=[0x37;2];
  if packed::paint_mask_runs(&mut destination,runs,255,0)!=Err(error)||destination!=[0x37;2]{return 13;}
 }
 0x47584658
}
pub fn run(a:u16,_:u16,_:u16)->u32{match a{0=>check::<Pmode4>(false),1=>check::<Sg24>(true),_=>packed_runs()}}
