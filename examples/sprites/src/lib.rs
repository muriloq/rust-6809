#![no_std]
use coco_graphics::{*,sprite::*};
use coco_runtime::basic::Firmware;
use coco_video::{DisplayConfig,VideoMemory,hdb::{DoubleBuffer,VideoState,Machine}};
use core::ptr::{write_volatile,read_volatile};
#[cfg(not(feature="transparent"))]
mod opaque;
include!(concat!(env!("OUT_DIR"),"/mode.rs"));
fn put(i:usize,b:u8){unsafe{write_volatile((0x4c00+i)as *mut u8,b)}}
fn background(_:usize)->u8{if Active::KIND==3{0x80}else{0}}
#[unsafe(no_mangle)]#[inline(never)]pub extern "C" fn sprites_draw_begin(){put(29,1);}
#[unsafe(no_mangle)]#[inline(never)]pub extern "C" fn sprites_draw_end(){put(29,2);}
#[unsafe(no_mangle)]#[inline(never)]pub extern "C" fn sprites_present(){put(29,3);}
#[cfg(not(feature="reference-renderer"))]
fn draw_actor(actor:&Sprite<'_,Active>,surface:&mut Surface<'_,Active>)->coco_graphics::Result<()>{actor.draw(surface)}
#[cfg(feature="reference-renderer")]
fn draw_actor(actor:&Sprite<'_,Active>,surface:&mut Surface<'_,Active>)->coco_graphics::Result<()>{
 let(x,y)=actor.position();let frame=actor.frame();let(w,h)=frame.size();
 for sy in 0..h{for sx in 0..w{if let Some(color)=frame.pixel(sx,sy){surface.write_pixel(x as u16+sx,y as u16+sy,color,ColorConflictPolicy::RecolorGroup)?;}}}Ok(())
}
fn run()->core::result::Result<(),()>{
 let mut keys=unsafe{Firmware::claim()}.map_err(|_|())?;
 let front=unsafe{core::slice::from_raw_parts_mut(0xe00 as *mut u8,6144)};let back=unsafe{core::slice::from_raw_parts_mut(0x2600 as *mut u8,6144)};
 drop(Surface::<Active>::new(front).map_err(|_|())?);drop(Surface::<Active>::new(back).map_err(|_|())?);
 let mut video=unsafe{DoubleBuffer::claim(Active::MODE,front,back,VideoState::BASIC,Machine::Coco12,DisplayConfig::default())}.map_err(|_|())?;
 let frames=frames();let dragon=Animation::new(&frames,&[0,1,2],4,true).unwrap();let spider=Animation::new(&frames,&[3,4,5,6],3,true).unwrap();let wasp=Animation::new(&frames,&[7,8,9,10],2,true).unwrap();
 let mut actors=[Sprite::new(&dragon),Sprite::new(&spider),Sprite::new(&wasp)];for(i,s)in actors.iter_mut().enumerate(){s.x=if i==0{4*256}else{(Active::WIDTH as i32-20)*256};s.y=[24,12,116][i]*256;s.vx=if i==1{-128}else{128};}
 let mut count=0u16;let mut step=0u16;
 put(30,0);for(i,b)in b"SPRT".iter().enumerate(){put(i,*b);}put(4,MODE_INDEX);
 loop{
  if let Some(k)=keys.poll_key(){match k{b' '=>{put(6,1);break},b'm'|b'M'=>{put(6,2);break},3|27|b'q'|b'Q'=>{put(6,0);break},_=>{}}}
  let page=video.back_index();put(5,page as u8);put(7,(count>>8)as u8);put(8,count as u8);
  for(i,s)in actors.iter().enumerate(){let(x,y)=s.position();put(9+i*3,x as u8);put(10+i*3,y as u8);put(11+i*3,if i==0{((step/4)%3)as u8}else if i==1{3+((step/3)%4)as u8}else{7+((step/2)%4)as u8});}
  put(18,actors[0].collides(&actors[1],false)as u8);put(19,actors[0].collides(&actors[1],true)as u8);
  let memory=video.memory_mut().map_err(|_|())?;let address=memory.as_ptr()as u16;put(21,(address>>8)as u8);put(22,address as u8);
  sprites_draw_begin();
  // Clearing the whole hidden page uses the native burst-fill kernel and is
  // faster here than scalar rectangle restoration plus SG revalidation.
  let drawn={let mut surface=Surface::<Active>::new(memory).map_err(|_|())?;
   let result=actors.iter().try_for_each(|s|draw_actor(s,&mut surface));
   let mut raw=surface.into_raw();let bytes=raw.bytes_mut();
   bytes[0]=if actors[0].collides(&actors[1],true){255}else{background(0)};
   bytes[1]=if actors[0].collides(&actors[1],false){255}else{background(1)};result};
  sprites_draw_end();
  if drawn.is_err(){continue}
  let forced=unsafe{read_volatile(0x4c1e as *const u8)}!=0;if forced{put(30,0);put(31,1);}else if video.present().is_ok(){put(31,0);count=count.wrapping_add(1);sprites_present();}else{put(31,1);continue}
  if forced{continue}
  for(i,s)in actors.iter_mut().enumerate(){let low=if i==0{4}else{Active::WIDTH as i32-20};if s.x<=low*256{s.vx=128}if s.x>=(low+4)*256{s.vx=-128}s.tick();}step=step.wrapping_add(1);
 }
 video.close().map_err(|_|())
}
#[unsafe(no_mangle)]pub extern "C" fn coco_main()->u16{{#[cfg(feature="transparent")]let result=run();#[cfg(not(feature="transparent"))]let result=opaque::run();if result.is_ok(){0}else{1}}}
#[panic_handler]fn panic(_: &core::panic::PanicInfo)->!{loop{core::hint::spin_loop()}}
