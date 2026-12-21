//! Opaque, bounded-lane renderer experiments. Scratch cache owns $4400..$4BFF.
//! Safety: the fixed 32x32/16x16 sources are validated by Frame constructors;
//! cache slots total <=1984 bytes. Integer positions stay inside disjoint lanes,
//! all byte rectangles fit the 32x192 page, and no source aliases video or cache.
//! Repeats are 1/2/4; native packets are synchronous and S remains the real stack.
use super::*;
const UNIT:u16=if Active::KIND==3{2}else if Active::KIND==1{4}else{8};
const REPEAT:u16=if Active::KIND==3{4}else if Active::KIND==1{2}else{1};
unsafe extern "C"{fn sprite_copy_generic(p:*const u8);fn sprite_clear_rect(p:*const u8);fn sprite_clear_rect_stack(p:*const u8);}
macro_rules! marker{($name:ident,$n:expr)=>{#[unsafe(no_mangle)]#[inline(never)]pub extern "C" fn $name(){put(26,$n);}}}
marker!(sprites_cache_begin,1);marker!(sprites_cache_end,2);
marker!(sprites_clear_begin,3);marker!(sprites_clear_end,4);
marker!(sprites_blit_begin,5);marker!(sprites_blit_end,6);
#[derive(Clone,Copy)]struct Rect{x:u8,y:u8,w:u8,h:u8}
#[derive(Clone,Copy)]struct State{rect:Rect,pose:u8,x:u8}
#[inline(never)]
fn length(actor:usize)->usize{let size=if actor==0{32}else{16};let stride=size/UNIT as usize;size*(stride+(UNIT as usize-1)*(stride+1))}
#[inline(never)]
fn cache_address(actor:usize,alignment:u16)->u16{let mut base=0x4400usize;for i in 0..actor{base+=length(i)}let size=if actor==0{32}else{16};let stride=size/UNIT as usize;if alignment!=0{base+=size*(stride+(alignment as usize-1)*(stride+1));}base as u16}
#[inline(never)]
fn prepare_rust(frame:&Frame<'_,Active>,actor:usize,alignment:u16){
 let source=frame.native_bytes();let width=frame.size().0;let rows=frame.size().1/REPEAT;let stride=width/UNIT;let output=stride+if alignment==0{0}else{1};
 let cache=unsafe{core::slice::from_raw_parts_mut(cache_address(actor,alignment)as *mut u8,output as usize*rows as usize)};
 for row in 0..rows as usize{for col in 0..output as usize{
  let curr=if col<stride as usize{source[row*stride as usize+col]}else{0x80u8.wrapping_mul((Active::KIND==3)as u8)};
  let prev=if col>0{source[row*stride as usize+col-1]}else{0x80u8.wrapping_mul((Active::KIND==3)as u8)};
  cache[row*output as usize+col]=if alignment==0{curr}else if Active::KIND==3{
   let left=prev&5!=0;let right=curr&10!=0;let ink=if right{curr&0x70}else if left{prev&0x70}else{0};0x80|ink|if left{10}else{0}|if right{5}else{0}
  }else{let shift=alignment*(8/UNIT);(curr>>shift)|(prev<<(8-shift))};
 }}
}
#[inline(never)]
fn prepare(frame:&Frame<'_,Active>,actor:usize,alignment:u16){
 let d=cache_address(actor,alignment).to_be_bytes();let s=(frame.native_bytes().as_ptr()as u16).to_be_bytes();let(w,h)=frame.size();
 generated_prepare(&[d[0],d[1],s[0],s[1],(w/UNIT)as u8,(h/REPEAT)as u8],alignment);
}
#[inline(never)]
fn clear(memory:&mut[u8],r:Rect,stack:bool){if r.w==0||r.h==0{return}let address=unsafe{memory.as_mut_ptr().add(r.y as usize*32+r.x as usize)}as u16;let a=address.to_be_bytes();unsafe{let p=[a[0],a[1],r.w,r.h,background(0)];if stack{sprite_clear_rect_stack(p.as_ptr())}else{sprite_clear_rect(p.as_ptr())}}}
#[inline(never)]
fn erase(memory:&mut[u8],old:Rect,new:Rect,strips:bool,stack:bool){
 if !strips{clear(memory,old,stack);return}
 // Lanes keep y/height fixed. Clear only the old columns outside the new box.
 if old.y!=new.y||old.h!=new.h{clear(memory,old,stack);return}
 let right=old.x+old.w;let end=new.x+new.w;
 if old.x<new.x{clear(memory,Rect{w:right.min(new.x)-old.x,..old},stack);}
 if right>end{let left=old.x.max(end);clear(memory,Rect{x:left,w:right-left,..old},stack);}
}
#[inline(never)]
fn copy(memory:&mut[u8],state:State,actor:usize,route:u8){
 let r=state.rect;let address=unsafe{memory.as_mut_ptr().add(r.y as usize*32+r.x as usize)}as u16;let d=address.to_be_bytes();let s=cache_address(actor,state.x as u16%UNIT).to_be_bytes();
 let packet=[d[0],d[1],s[0],s[1],r.h/(REPEAT as u8),r.w,REPEAT as u8];
 if route==0{unsafe{sprite_copy_generic(packet.as_ptr())}}else{generated_copy(&packet,route==2)}
}
#[cfg(not(feature="reference-renderer"))]
fn pixels(_memory:&mut[u8],_actor:&Sprite<'_,Active>){unreachable!("build --reference for the pixel baseline")}
#[cfg(feature="reference-renderer")]
fn pixels(memory:&mut[u8],actor:&Sprite<'_,Active>){
 let(x,y)=actor.position();let frame=actor.frame();let(w,h)=frame.size();
 for sy in 0..h{for sx in 0..w{let color=frame.pixel(sx,sy).unwrap().code();let dx=x as usize+sx as usize;let offset=(y as usize+sy as usize)*32+dx/UNIT as usize;
  let old=memory[offset];memory[offset]=if Active::KIND==3{let mask=if dx%2==0{10}else{5};if color==0{let bits=(old&15)&!mask;if bits==0{0x80}else{(old&0xf0)|bits}}else{0x80|((color&7)<<4)|(old&15)|mask}}
  else{let shift=(UNIT as usize-1-dx%UNIT as usize)*(8/UNIT as usize);let mask=((1u8<<(8/UNIT))-1)<<shift;(old&!mask)|(color<<shift)};
 }}
}
#[inline(never)]
pub(super) fn run()->core::result::Result<(),()>{
 let mut keys=unsafe{Firmware::claim()}.map_err(|_|())?;
 let front=unsafe{core::slice::from_raw_parts_mut(0xe00 as *mut u8,6144)};let back=unsafe{core::slice::from_raw_parts_mut(0x2600 as *mut u8,6144)};
 drop(Surface::<Active>::new(front).map_err(|_|())?);drop(Surface::<Active>::new(back).map_err(|_|())?);
 let mut video=unsafe{DoubleBuffer::claim(Active::MODE,front,back,VideoState::BASIC,Machine::Coco12,DisplayConfig::default())}.map_err(|_|())?;
 let frames=frames();let dragon=Animation::new(&frames,&[0,1,2],4,true).unwrap();let spider=Animation::new(&frames,&[3,4,5,6],3,true).unwrap();let wasp=Animation::new(&frames,&[7,8,9,10],2,true).unwrap();
 let mut actors=[Sprite::new(&dragon),Sprite::new(&spider),Sprite::new(&wasp)];for(i,s)in actors.iter_mut().enumerate(){s.x=if i==0{4*256}else{(Active::WIDTH as i32-20)*256};s.y=[24,12,116][i]*256;s.vx=128;}
 #[cfg(feature="reference-renderer")]let strategy=12;
 #[cfg(all(not(feature="reference-renderer"),not(feature="benchmarks")))]let strategy=8;
 #[cfg(all(not(feature="reference-renderer"),feature="benchmarks"))]
 let strategy=core::hint::black_box(unsafe{if read_volatile(0x4c30 as *const u8)==0xa5{read_volatile(0x4c31 as *const u8).min(14)}else{8}});
 // Volatile byte tables avoid LLVM-6809's unsupported i11 bitset lowering.
 static ROUTES:[u8;15]=[0,0,1,2,1,1,2,2,1,2,2,1,3,1,1];
 static SKIPS:[u8;15]=[0,0,0,0,0,0,0,1,0,0,1,0,0,0,0];
 #[cfg(feature="reference-renderer")]let route=3;
 #[cfg(all(not(feature="reference-renderer"),not(feature="benchmarks")))]let route=1;
 #[cfg(all(not(feature="reference-renderer"),feature="benchmarks"))]
 let route=unsafe{read_volatile(ROUTES.as_ptr().add(strategy as usize))};
 #[cfg(feature="reference-renderer")]let skip_enabled=false;
 #[cfg(all(not(feature="reference-renderer"),not(feature="benchmarks")))]let skip_enabled=false;
 #[cfg(all(not(feature="reference-renderer"),feature="benchmarks"))]
 let skip_enabled=unsafe{read_volatile(SKIPS.as_ptr().add(strategy as usize))}!=0;
 let mut previous=[[None::<State>;3];2];let mut lazy=[[255u8;8];3];let mut cached=[255u8;3];let mut step=0u16;
 put(30,0);for(i,b)in b"SPRT".iter().enumerate(){put(i,*b)}put(4,MODE_INDEX);put(23,strategy);
 loop{
  if let Some(key)=keys.poll_key(){match key{b' '=>{put(6,1);break},b'm'|b'M'=>{put(6,2);break},3|27|b'q'|b'Q'=>{put(6,0);break},_=>{}}}
  let page=video.back_index();let poses=[((step/4)%3)as u8,3+((step/3)%4)as u8,7+((step/2)%4)as u8];
  let states=core::array::from_fn::<_,3,_>(|i|{let(x,y)=actors[i].position();let(w,h)=actors[i].frame().size();State{rect:Rect{x:(x as u16/UNIT)as u8,y:y as u8,w:(w/UNIT+if x as u16%UNIT!=0{1}else{0})as u8,h:h as u8},pose:poses[i],x:x as u8}});
  let skip=core::array::from_fn::<_,3,_>(|i|skip_enabled&&previous[page][i].is_some_and(|old|old.x==states[i].x&&old.pose==states[i].pose));
  for(i,state)in states.iter().enumerate(){put(9+i*3,state.x);put(10+i*3,state.rect.y);put(11+i*3,state.pose)}put(5,page as u8);put(7,(step>>8)as u8);put(8,step as u8);put(18,0);put(19,0);
  let memory=video.memory_mut().map_err(|_|())?;let address=memory.as_ptr()as u16;put(21,(address>>8)as u8);put(22,address as u8);
  sprites_draw_begin();sprites_cache_begin();let mut rebuilt=0;
  for i in 0..3{if strategy==12{}else if strategy>=8&&strategy<=10{let phase=states[i].x as u16%UNIT;if lazy[i][phase as usize]!=poses[i]{prepare(actors[i].frame(),i,phase);lazy[i][phase as usize]=poses[i];rebuilt|=1<<i}}else if strategy==11{if cached[i]!=poses[i]{for phase in 0..UNIT{prepare_rust(actors[i].frame(),i,phase)}cached[i]=poses[i];rebuilt|=1<<i}}else if strategy==0{prepare(actors[i].frame(),i,states[i].x as u16%UNIT);rebuilt|=1<<i}else if cached[i]!=poses[i]{for alignment in 0..UNIT{prepare(actors[i].frame(),i,alignment)}cached[i]=poses[i];rebuilt|=1<<i}}
  put(24,rebuilt);sprites_cache_end();sprites_clear_begin();
  if strategy<4||strategy==12{drop(Surface::<Active>::new(memory).map_err(|_|())?);}else{for i in 0..3{if !skip[i]{if let Some(old)=previous[page][i]{erase(memory,old.rect,states[i].rect,strategy>=5&&strategy!=13,strategy>=13)}}}}
  sprites_clear_end();sprites_blit_begin();let mut skipped=0;
  for i in 0..3{if skip[i]{skipped|=1<<i}else if route==3{pixels(memory,&actors[i])}else{copy(memory,states[i],i,route)}previous[page][i]=Some(states[i]);}
  put(25,skipped);sprites_blit_end();sprites_draw_end();
  if video.present().is_ok(){put(31,0);sprites_present();}else{put(31,1);continue}
  for(i,s)in actors.iter_mut().enumerate(){let low=if i==0{4}else{Active::WIDTH as i32-20};if s.x<=low*256{s.vx=128}if s.x>=(low+4)*256{s.vx=-128}s.tick()}step=step.wrapping_add(1);
 }
 video.close().map_err(|_|())
}
