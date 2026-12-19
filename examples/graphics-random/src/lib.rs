//! PT: Linhas e círculos aleatórios; Espaço modo, Enter paleta, M menu, Q/Esc BASIC.
//! EN: Random lines and circles; Space mode, Enter palette, M menu, Q/Esc BASIC.
#![no_std]
#[cfg(not(target_os="decb"))]
compile_error!("This launcher targets Disk BASIC/HDB-DOS");
use core::ptr::{write_volatile};
use coco_graphics::{Surface,VideoMode,ModeColor,ColorConflictPolicy,Point};
use coco_runtime::basic::Firmware;
use coco_video::{DisplayConfig,ColorSet,VideoMemory,hdb::{HdbDisplay,VideoState,Machine}};
include!(concat!(env!("OUT_DIR"),"/mode.rs"));
const LOGICAL_WIDTH:u16=Active::GEOMETRY.logical_size().0;
const LOGICAL_HEIGHT:u16=Active::GEOMETRY.logical_size().1;
fn put(offset:usize,value:u8){unsafe{write_volatile((0x4c00+offset)as*mut u8,value);}}
fn next(state:&mut u16)->u16{
 let bit=(*state^(*state>>2)^(*state>>3)^(*state>>5))&1;
 *state=(*state>>1)|(bit<<15);*state
}
fn choose(state:&mut u16,limit:u16)->u16{next(state)%limit}
#[unsafe(no_mangle)]
#[inline(never)]
pub extern "C" fn random_draw_begin(){put(29,1);core::sync::atomic::compiler_fence(core::sync::atomic::Ordering::SeqCst);}
#[unsafe(no_mangle)]
#[inline(never)]
pub extern "C" fn random_draw_end(){put(29,2);core::sync::atomic::compiler_fence(core::sync::atomic::Ordering::SeqCst);}
static VSYNC:coco_runtime::critical::Mutex<core::cell::Cell<u8>>=coco_runtime::critical::Mutex::new(core::cell::Cell::new(0));
unsafe extern "C" fn tick(){coco_runtime::critical::with(|cs|{let v=VSYNC.borrow(cs);v.set(v.get().wrapping_add(1));});}
fn wait_frame()->Result<(),()>{
 let first=coco_runtime::critical::with(|cs|VSYNC.borrow(cs).get());
 for _ in 0..65535u16{if coco_runtime::critical::with(|cs|VSYNC.borrow(cs).get())!=first{return Ok(());}}
 Err(())
}
#[unsafe(no_mangle)]
#[inline(never)]
pub extern "C" fn random_present(){put(29,3);core::sync::atomic::compiler_fence(core::sync::atomic::Ordering::SeqCst);}
#[inline(never)]
fn command(keys:&mut Firmware)->Option<u8>{keys.poll_key().filter(|b|matches!(b,3|27|13|b' '|b'm'|b'M'|b'q'|b'Q'))}
fn run()->Result<(),()>{
 let mut keys=unsafe{Firmware::claim()}.map_err(|_|())?;
 let _hook=unsafe{keys.vsync(tick)}.map_err(|_|())?;
 // PCLEAR 8 reserves two banks; firmware workspace remains below $0E00.
 let front=unsafe{core::slice::from_raw_parts_mut(0x0e00 as*mut u8,Active::BUFFER_BYTES)};
 let mut back=unsafe{core::slice::from_raw_parts_mut(0x2600 as*mut u8,Active::BUFFER_BYTES)};
 drop(Surface::<Active>::new(front).map_err(|_|())?);
 let mut display=unsafe{HdbDisplay::claim(Active::MODE,front,VideoState::BASIC,Machine::Coco12,DisplayConfig::default())}.map_err(|_|())?;
 let mut state=0xace1u16;let mut count=0u16;let mut palette=0u8;let mut pending=None;
 for(i,b)in b"RAND".iter().enumerate(){put(i,*b);}put(4,MODE_INDEX);put(5,0);put(25,1);
 loop{
  let palette_frame=match pending.take().or_else(||command(&mut keys)){
   Some(b' ')=>{put(6,1);break;},
   Some(b'm'|b'M')=>{put(6,2);break;},
   Some(3|27|b'q'|b'Q')=>{put(6,0);break;},
   Some(13)=>{palette=(palette+1)&if Active::KIND<2{1}else{7};put(5,palette);true},
   _=>false
  };
  let kind=if palette_frame{2}else{(count&1)as u8};
  let (x,y,a,b,color)=if palette_frame{(0,0,0,0,0)}else{
   let x=choose(&mut state,LOGICAL_WIDTH);let y=choose(&mut state,LOGICAL_HEIGHT);
   let a=choose(&mut state,if kind==0{LOGICAL_WIDTH}else{LOGICAL_HEIGHT*40/192})+if kind==0{0}else{1};
   let b=if kind==0{choose(&mut state,LOGICAL_HEIGHT)}else{0};
   let color=if Active::KIND==0{choose(&mut state,2)as u8}else if Active::KIND==1{choose(&mut state,4)as u8}else{8|((choose(&mut state,8)as u8+palette)&7)};
   (x,y,a,b,color)
  };
  // Mailbox describes the actual library call for an independent framebuffer oracle.
  put(7,kind);for(i,value)in[x,y,a,b,state,count].iter().enumerate(){let bytes=value.to_be_bytes();put(8+i*2,bytes[0]);put(9+i*2,bytes[1]);}put(20,color);
  for(dest,source)in back.chunks_mut(256).zip(display.memory().map_err(|_|())?.chunks(256)){
   dest.copy_from_slice(source);
   if palette_frame&&Active::KIND>=2{for b in dest.iter_mut(){*b=(*b&0x8f)|(((*b>>4).wrapping_add(1)&7)<<4);}}
   if let Some(key)=command(&mut keys){pending=Some(key);break;}
  }
  if pending.is_some(){continue;}
  for(i,value)in[display.memory().map_err(|_|())?.as_ptr()as u16,back.as_ptr()as u16].iter().enumerate(){let v=value.to_be_bytes();put(21+i*2,v[0]);put(22+i*2,v[1]);}
  put(28,0);random_draw_begin();
  let mut surface=Surface::<Active>::from_bytes(back).map_err(|_|())?;
  let mut canvas=surface.display_canvas(ColorConflictPolicy::RecolorGroup);
  let ink=<Active as VideoMode>::Color::from_code(color);
  let mut cancel=||{pending=command(&mut keys);pending.is_some()};
  let complete=if kind==0{canvas.line_with_poll(Point::new(x as i16,y as i16),Point::new(a as i16,b as i16),ink,&mut cancel)}else if kind==1{canvas.circle_with_poll(Point::new(x as i16,y as i16),a,ink,false,&mut cancel)}else{Ok(true)}.map_err(|_|())?;
  if !complete{put(28,1);}random_draw_end();
  if !complete{continue;}
  put(26,coco_runtime::critical::with(|cs|VSYNC.borrow(cs).get()));
  wait_frame()?;
  put(27,coco_runtime::critical::with(|cs|VSYNC.borrow(cs).get()));
  if palette_frame&&Active::KIND<2{display.set_color_set(if palette==0{ColorSet::Primary}else{ColorSet::Alternate}).map_err(|_|())?;}
  back=unsafe{display.swap_buffer(back)}.map_err(|_|())?;
  random_present();if !palette_frame{count=count.wrapping_add(1);}
 }
 display.close().map_err(|_|())
}
#[unsafe(no_mangle)]
pub extern "C" fn coco_main()->u16{put(6,255);if run().is_ok(){0}else{put(6,255);1}}
#[panic_handler]
fn panic(_: &core::panic::PanicInfo)->!{loop{core::hint::spin_loop();}}
