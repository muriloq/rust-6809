use core::{alloc::Layout,ptr::NonNull};
use coco_runtime::arena::Arena;
#[repr(C)]struct Guarded{before:[u16;8],arena:Arena<512,32>,after:[u16;8]}
#[inline(never)]fn exercise(a:u16,b:u16,c:u16)->u32{
 // A const initializer avoids an O0 temporary arena. Keep the pool on stack.
 #[cfg(debug_assertions)]
 let mut g=const{Guarded{before:[0xa55a;8],arena:Arena::new(),after:[0x5aa5;8]}};
 // Optimized builds already eliminate the constructor temporary and can
 // zero-fill the pool without materializing a 624-byte read-only image.
 #[cfg(not(debug_assertions))]
 let mut g=Guarded{before:[0xa55a;8],arena:Arena::new(),after:[0x5aa5;8]};
 if let Some(error)=holes(&mut g.arena,a,b){return error;}
 rounds(&mut g,a,b,c)
}
#[cfg_attr(debug_assertions,inline(never))]
#[cfg_attr(not(debug_assertions),inline(always))]
fn holes(arena:&mut Arena<512,32>,a:u16,b:u16)->Option<u32>{
 let layout=Layout::from_size_align(32,16).unwrap();let mut p=[NonNull::<u8>::dangling();16];
 for i in 0..16{p[i]=match arena.allocate(layout){Some(p)=>p,None=>return Some(0xbad55001)};unsafe{core::ptr::write_bytes(p[i].as_ptr(),i as u8^a as u8,32);}}
 for i in(0..16).step_by(2){unsafe{arena.deallocate(p[i]);}}
 // 256 bytes are free, in isolated 32-byte holes. A 48-byte run cannot fit.
 if arena.allocate(Layout::from_size_align(48,16).unwrap()).is_some(){return Some(0xbad55002);}
 unsafe{arena.deallocate(p[1]);}let merged=match arena.allocate(Layout::from_size_align(80,16).unwrap()){Some(p)=>p,None=>return Some(0xbad55003)};
 if merged!=p[0]{return Some(0xbad55004);}unsafe{core::ptr::write_bytes(merged.as_ptr(),b as u8,80);}
 for i in(3..16).step_by(2){for j in 0..32{if unsafe{p[i].as_ptr().add(j).read()}!=(i as u8^a as u8){return Some(0xbad55005);}}unsafe{arena.deallocate(p[i]);}}
 unsafe{arena.deallocate(merged);}
 None
}
#[cfg_attr(debug_assertions,inline(never))]
#[cfg_attr(not(debug_assertions),inline(always))]
fn rounds(g:&mut Guarded,a:u16,b:u16,c:u16)->u32{
 let mut digest=0u32;
 for round in 0..(128+(c&3)*64){
  let mut pointers=[NonNull::<u8>::dangling();8];let mut sizes=[0usize;8];let mut live=[true;8];
  for i in 0..8{let size=3+(((a&15)as usize+i+(round&15)as usize)&15);let align=1usize<<((i+round as usize)%7);sizes[i]=size;
   let layout=Layout::from_size_align(size,align).unwrap();let ptr=match g.arena.allocate(layout){Some(p)=>p,None=>return 0xbad55006};
   if ptr.as_ptr()as usize%align!=0{return 0xbad55007;}pointers[i]=ptr;
   for j in 0..size{let value=if j==0{0xa5}else if j+1==size{0x5a}else{(b as u8).wrapping_add(round as u8)^(i as u8).wrapping_add(j as u8)};unsafe{ptr.as_ptr().add(j).write(value);}}
  }
  for step in 0..8{let index=(step*3+(round as usize&7))&7;
   for i in 0..8{if live[i]{for j in 0..sizes[i]{let expected=if j==0{0xa5}else if j+1==sizes[i]{0x5a}else{(b as u8).wrapping_add(round as u8)^(i as u8).wrapping_add(j as u8)};
    if unsafe{pointers[i].as_ptr().add(j).read()}!=expected{return 0xbad55008;}}}}
   digest=digest.wrapping_mul(33).wrapping_add((index as u32)^round as u32);
   unsafe{g.arena.deallocate(pointers[index]);}live[index]=false;
  }
  if g.before!=[0xa55a;8]||g.after!=[0x5aa5;8]{return 0xbad55009;}
 }
 let whole=match g.arena.allocate(Layout::from_size_align(512,16).unwrap()){Some(p)=>p,None=>return 0xbad5500a};unsafe{g.arena.deallocate(whole);}
 digest^a as u32^((b as u32)<<16)
}
pub fn run(a:u16,b:u16,c:u16)->u32{if !api_verifier::begin(){return 0xbad55f01;}let result=exercise(a,b,c);if !api_verifier::end(){return 0xbad55f02;}result}
