use crate::{engine::*,render::Page};
use coco_runtime::hardware::Hardware;
use coco_video::{hdb::{DoubleBuffer,VideoState,Machine},DisplayConfig,VideoMemory};
#[unsafe(no_mangle)]
pub extern "C" fn coco_main()->u16 {if run().is_ok(){0}else{1}}
#[unsafe(no_mangle)]
#[inline(never)]
pub extern "C" fn brickstorm_frame(){unsafe{core::ptr::write_volatile(0x4c8f as *mut u8,1);}}
#[unsafe(no_mangle)]
#[inline(never)]
pub extern "C" fn brickstorm_simulated(){unsafe{core::ptr::write_volatile(0x4c8f as *mut u8,2);}}
#[unsafe(no_mangle)]
#[inline(never)]
pub extern "C" fn brickstorm_drawn(){unsafe{core::ptr::write_volatile(0x4c8f as *mut u8,4);}}
#[cfg(feature="benchmark")]
#[unsafe(no_mangle)]
#[inline(never)]
pub extern "C" fn brickstorm_audio_done(){unsafe{core::ptr::write_volatile(0x4c8f as *mut u8,3);}}
#[cfg(feature="benchmark")]
#[unsafe(no_mangle)]
#[inline(never)]
pub extern "C" fn brickstorm_clock(){core::sync::atomic::compiler_fence(core::sync::atomic::Ordering::SeqCst);}
static mut GAME:core::mem::MaybeUninit<Game>=core::mem::MaybeUninit::uninit();
static mut PAGES:[Page;2]=[Page::new(),Page::new()];
#[inline(never)]
fn initialize_game()->&'static mut Game {unsafe{let p=core::ptr::addr_of_mut!(GAME).cast::<Game>();p.write(Game::new());&mut *p}}
fn run()->Result<(),()> {
 let mut hw=unsafe{Hardware::new()};
 let front=unsafe{core::slice::from_raw_parts_mut(0xe00 as *mut u8,6144)};
 let back=unsafe{core::slice::from_raw_parts_mut(0x2600 as *mut u8,6144)};
 let g=initialize_game();let pages=unsafe{&mut *core::ptr::addr_of_mut!(PAGES)};pages[0]=Page::new();pages[1]=Page::new();pages[0].draw(&g,front);pages[1].draw(&g,back);
 let mut display=unsafe{DoubleBuffer::claim(coco_graphics::Mode::Sg24,front,back,VideoState::BASIC,Machine::Coco12,DisplayConfig::default())}.map_err(|_|())?;
 #[cfg(feature="benchmark")]
 brickstorm_clock();
 loop {
  #[cfg(feature="benchmark")]
  benchmark_fixture(g);
  brickstorm_frame();
  let k=hw.keyboard_matrix();
  // Matrix rows: @..G, H..O, P..W, X..left arrow, digits, punctuation, controls.
  if k[1]&4!=0 {break} // Q
  let input=Input{left:k[2]&8!=0||k[5]&8!=0,right:k[0]&8!=0||k[6]&8!=0,fire:k[7]&8!=0||unsafe{core::ptr::read_volatile(0xff00 as *const u8)}&1==0};
  #[cfg(feature="benchmark")]
  let input=Input{right:input.right||unsafe{core::ptr::read_volatile(0x4c82 as *const u8)}!=0,..input};
  g.step(input);
  #[cfg(feature="benchmark")]
  unsafe{let p=0x4c90 as *mut u8;core::ptr::write_volatile(p,g.balls.iter().filter(|b|b.live).count()as u8);core::ptr::write_volatile(p.add(1),g.drops.iter().filter(|d|d.live).count()as u8);core::ptr::write_volatile(p.add(2),g.notes);core::ptr::write_volatile(p.add(3),g.width as u8);}

  brickstorm_simulated();
  let notes=if k[4]&4!=0 {1<<((g.tick/15)%8)}else{g.notes}; // T: color-note test
  #[cfg(feature="benchmark")]
  let notes=notes|unsafe{core::ptr::read_volatile(0x4c81 as *const u8)};
  if notes!=0 {let samples=crate::audio::mix(notes);let mut dac=hw.audio();for sample in samples {dac.sample(sample)?;for _ in 0..12 {unsafe{core::ptr::read_volatile(0xff00 as *const u8);}}}}

  #[cfg(feature="benchmark")]
  brickstorm_audio_done();
  let index=display.back_index();let (_,bytes)=display.pages().map_err(|_|())?;pages[index].draw(&g,bytes);
  #[cfg(feature="benchmark")]
  unsafe{let n=pages[index].restored_bytes.to_be_bytes();core::ptr::write_volatile(0x4c94 as *mut u8,n[0]);core::ptr::write_volatile(0x4c95 as *mut u8,n[1]);}
  brickstorm_drawn();
  // Two NTSC fields per simulation update. Presentation is at the second edge.
  if !unsafe{coco_runtime::hardware::wait_for_vsync()}{return Err(())}
  display.present().map_err(|_|())?;
 }
 display.close().map_err(|_|())
}

// Benchmark-only fixtures are installed before the timed frame boundary.
#[cfg(feature="benchmark")]
#[inline(never)]
fn benchmark_fixture(g:&mut Game){
 let command=unsafe{core::ptr::read_volatile(0x4c80 as *const u8)};
 if command==0{return}
 unsafe{core::ptr::write_volatile(0x4c80 as *mut u8,0);}
 let revision=g.revision.wrapping_add(1);*g=Game::new();g.revision=revision;
 if command==7{g.phase=Phase::Gate(0);g.balls=[Ball::default();3];return}
 if command==1{g.phase=Phase::Ready;return}
 g.phase=Phase::Play;g.balls=[Ball::default();3];
 g.balls[0]=Ball{x:100*Q,y:140*Q,vx:1010,vy:-168,live:true,attached:false};
 if command==3||command>=5{
  g.board.fill(Brick{kind:7,hp:4});g.revision=g.revision.wrapping_add(1);
  g.balls[0]=Ball{x:24*Q,y:122*Q,vx:168,vy:-1010,live:true,attached:false};
 }
 if command==4{g.balls[0]=Ball{x:128*Q,y:171*Q,vx:168,vy:1010,live:true,attached:false};}
 if command>=5{
  g.balls[1]=Ball{x:100*Q,y:144*Q,vx:738,vy:-709,live:true,attached:false};
  g.balls[2]=Ball{x:198*Q,y:160*Q,vx:-738,vy:-709,live:true,attached:false};
  for i in 0..4{g.drops[i]=Drop{x:40+i as i16*48,y:130+i as i16*5,kind:i as u8,live:true};}
  g.timers[1]=900;
 }
}
