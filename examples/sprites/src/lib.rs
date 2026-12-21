#![no_std]
use coco_graphics::{*,sprite::*};
use coco_runtime::basic::Firmware;
use coco_video::{DisplayConfig,VideoMemory,hdb::{DoubleBuffer,VideoState,Machine}};
use core::ptr::{write_volatile,read_volatile};
include!(concat!(env!("OUT_DIR"),"/mode.rs"));
fn put(i:usize,b:u8){unsafe{write_volatile((0x4c00+i)as *mut u8,b)}}
fn background(offset:usize)->u8{let y=offset/32;let x=offset%32;let alternate=(y/8+x/2)%2!=0;if Active::KIND==3{if alternate{0xaf}else{0x80}}else if alternate{0x55}else{0xaa}}
#[derive(Clone,Copy)]struct Region{l:u16,t:u16,r:u16,b:u16}
impl Region{fn union(self,o:Self)->Self{Self{l:self.l.min(o.l),t:self.t.min(o.t),r:self.r.max(o.r),b:self.b.max(o.b)}}}
fn bounds(s:&Sprite<'_,Active>)->Region{let(x,y)=s.position();let(w,h)=s.frame().size();Region{l:x.max(0)as u16,t:y.max(0)as u16,r:(x as i32+w as i32).clamp(0,Active::WIDTH as i32)as u16,b:(y as i32+h as i32).clamp(0,192)as u16}}
#[unsafe(no_mangle)]#[inline(never)]pub extern "C" fn sprites_draw_begin(){put(29,1);}
#[unsafe(no_mangle)]#[inline(never)]pub extern "C" fn sprites_draw_end(){put(29,2);}
#[unsafe(no_mangle)]#[inline(never)]pub extern "C" fn sprites_present(){put(29,3);}
fn run()->core::result::Result<(),()>{
 let mut keys=unsafe{Firmware::claim()}.map_err(|_|())?;
 let front=unsafe{core::slice::from_raw_parts_mut(0xe00 as *mut u8,6144)};let back=unsafe{core::slice::from_raw_parts_mut(0x2600 as *mut u8,6144)};
 for i in 0..6144{front[i]=background(i);back[i]=background(i);}
 let mut video=unsafe{DoubleBuffer::claim(Active::MODE,front,back,VideoState::BASIC,Machine::Coco12,DisplayConfig::default())}.map_err(|_|())?;
 let frames=frames();let dragon=Animation::new(&frames,&[0,1,2],4,true).unwrap();let spider=Animation::new(&frames,&[3,4,5,6],3,true).unwrap();let wasp=Animation::new(&frames,&[7,8,9,10],2,true).unwrap();
 let mut actors=[Sprite::new(&dragon),Sprite::new(&spider),Sprite::new(&wasp)];for(i,s)in actors.iter_mut().enumerate(){s.x=(2+i as i32*12)*256;s.y=(64+i as i32*10)*256;s.vx=if i==1{-128}else{128};}
 let mut dirty=[None::<Region>;2];let mut count=0u16;let mut step=0u16;
 for(i,b)in b"SPRT".iter().enumerate(){put(i,*b);}put(4,MODE_INDEX);
 loop{
  if let Some(k)=keys.poll_key(){match k{b' '=>{put(6,1);break},b'm'|b'M'=>{put(6,2);break},3|27|b'q'|b'Q'=>{put(6,0);break},_=>{}}}
  let page=video.back_index();let current=actors.iter().map(bounds).reduce(|a,b|a.union(b)).unwrap();let restore=dirty[page].map_or(current,|old|old.union(current));
  // Mark BEFORE drawing so a failed draw or presentation is restored on retry.
  dirty[page]=Some(current);put(5,page as u8);put(7,(count>>8)as u8);put(8,count as u8);
  for(i,s)in actors.iter().enumerate(){let(x,y)=s.position();put(9+i*3,x as u8);put(10+i*3,y as u8);put(11+i*3,if i==0{((step/4)%3)as u8}else if i==1{3+((step/3)%4)as u8}else{7+((step/2)%4)as u8});}
  put(18,actors[0].collides(&actors[1],false)as u8);put(19,actors[0].collides(&actors[1],true)as u8);
  let memory=video.memory_mut().map_err(|_|())?;let address=memory.as_ptr()as u16;put(21,(address>>8)as u8);put(22,address as u8);
  sprites_draw_begin();memory[0]=if actors[0].collides(&actors[1],true){255}else{background(0)};memory[1]=if actors[0].collides(&actors[1],false){255}else{background(1)};let unit=if Active::KIND==0{8}else if Active::KIND==1{4}else{2};
  for y in restore.t..restore.b{for x in restore.l/unit..(restore.r+unit-1)/unit{let offset=y as usize*32+x as usize;memory[offset]=background(offset);}}
  let drawn={let mut surface=Surface::<Active>::from_bytes(memory).map_err(|_|())?;actors.iter().try_for_each(|s|s.draw(&mut surface))};sprites_draw_end();
  if drawn.is_err(){continue}
  let forced=unsafe{read_volatile(0x4c1e as *const u8)}!=0;if forced{put(30,0);put(31,1);}else if video.present().is_ok(){put(31,0);count=count.wrapping_add(1);sprites_present();}else{put(31,1);continue}
  if forced{continue}
  for s in &mut actors{if s.x<=0{s.vx=128}if s.x/256+s.frame().size().0 as i32>=Active::WIDTH as i32{s.vx=-128}s.tick();}step=step.wrapping_add(1);
 }
 video.close().map_err(|_|())
}
#[unsafe(no_mangle)]pub extern "C" fn coco_main()->u16{if run().is_ok(){0}else{1}}
#[panic_handler]fn panic(_: &core::panic::PanicInfo)->!{loop{core::hint::spin_loop()}}
