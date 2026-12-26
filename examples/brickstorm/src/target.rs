use crate::{engine::*,render::Page};
use coco_runtime::hardware::Hardware;
unsafe extern "C"{fn brickstorm_audio_start();fn brickstorm_audio_stop();fn brickstorm_joystick()->u16;fn brickstorm_pcm_play(samples:*const u8);fn brickstorm_round_tone(parameters:*const u8);}
// The guard borrows Hardware for the entire native playback interval.
struct AudioGuard<'a>{_owner:&'a mut Hardware}
impl<'a> AudioGuard<'a>{fn new(hw:&'a mut Hardware)->Self{unsafe{brickstorm_audio_start();}Self{_owner:hw}}}
impl core::ops::Drop for AudioGuard<'_>{fn drop(&mut self){unsafe{brickstorm_audio_stop();}}}
use coco_video::{hdb::{HdbDisplay,VideoState,Machine},DisplayConfig,VideoMemory};
#[unsafe(no_mangle)]
pub extern "C" fn coco_main()->u16 {
 #[cfg(feature="physics-check")]
 {let status=crate::engine::native_self_check();unsafe{core::ptr::write_volatile(0x4c70 as *mut u16,status);}brickstorm_physics_check_done();status}
 #[cfg(all(feature="blitter-check",not(feature="physics-check")))]
 {brickstorm_clock();let ok=unsafe{crate::bitmap::native_self_check()};unsafe{core::ptr::write_volatile(0x4c70 as *mut u8,ok as u8);}brickstorm_blit_check_done();if ok{0}else{1}}
 #[cfg(not(any(feature="blitter-check",feature="physics-check")))]
 {if run().is_ok(){0}else{1}}
}
#[cfg(feature="physics-check")]
#[unsafe(no_mangle)]
#[inline(never)]
pub extern "C" fn brickstorm_physics_check_done(){unsafe{core::ptr::write_volatile(0x4c8f as *mut u8,6);}}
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
#[cfg(any(feature="benchmark",feature="blitter-check"))]
#[unsafe(no_mangle)]
#[inline(never)]
pub extern "C" fn brickstorm_clock(){core::sync::atomic::compiler_fence(core::sync::atomic::Ordering::SeqCst);}
// The graphics profile already reserves $4400..$4bff independently of
// linked application RAM. Reuse its unused tail for live game/page metadata:
// Assets $4400..$467f, Game $4700..$499f, pages $49a0..$4bff. The opening
// module has returned before this memory is claimed; BASIC's stack is below.
const _:()=assert!(core::mem::size_of::<crate::sprites::Assets>()<=0x280);
const _:()=assert!(core::mem::size_of::<Game>()<=0x2a0);
const _:()=assert!(core::mem::size_of::<[Page;2]>()<=0x260);
#[unsafe(no_mangle)]
pub static BRICKSTORM_GAME_ADDRESS:u16=0x4700;
#[inline(never)]
fn initialize_game()->&'static mut Game {unsafe{
 let p=core::ptr::read_volatile(&BRICKSTORM_GAME_ADDRESS)as *mut Game;
 // Every field is an integer, bool, integer-only plan or Phase enum with a
 // valid zero discriminant. reset initializes all gameplay state before use.
 core::ptr::write_bytes(p,0,1);let g=&mut *p;g.reset();g
}}
#[cfg(feature="blitter-check")]
#[unsafe(no_mangle)]
#[inline(never)]
pub extern "C" fn brickstorm_blit_check_done(){unsafe{core::ptr::write_volatile(0x4c8f as *mut u8,5);}}
#[cfg(not(feature="blitter-check"))]
fn run()->Result<(),()> {
 let mut hw=unsafe{Hardware::new()};
 let front=unsafe{core::slice::from_raw_parts_mut(0xe00 as *mut u8,6144)};
 let mut back=unsafe{core::slice::from_raw_parts_mut(0x2600 as *mut u8,6144)};
 let g=initialize_game();
 let sprites=unsafe{let p=0x4400 as *mut crate::sprites::Assets;core::ptr::write_bytes(p,0,1);&mut *p};
 // The opening leaves a visible black handoff page at $4a00. Prepare the
 // first complete frame with a temporary history before reusing that memory.
 let mut initial_page=Page::new();initial_page.draw_with_assets(&g,front,sprites);
 let mut display=unsafe{HdbDisplay::claim(coco_graphics::Mode::Sg24,front,VideoState::BASIC,Machine::Coco12,DisplayConfig::default())}.map_err(|_|())?;
 // A zeroed page is valid and uninitialized. Its first full draw installs
 // every history field. The old handoff page is no longer visible here.
 let pages=unsafe{let p=0x49a0 as *mut [Page;2];core::ptr::write_bytes(p,0,1);&mut *p};
 pages[0]=initial_page;pages[1].draw_with_assets(&g,back,sprites);
 #[cfg(feature="benchmark")]
 brickstorm_clock();
 let mut clock=unsafe{crate::clock::Clock::start()};let mut index=1usize;
 loop {
  #[cfg(feature="benchmark")]
  benchmark_fixture(g);
  brickstorm_frame();
  let k=hw.keyboard_matrix();
  // Matrix rows: @..G, H..O, P..W, X..left arrow, digits, punctuation, controls.
  if k[1]&4!=0 {break} // Q
  // Hardware is exclusively owned here; the sampler restores the shared
  // DAC, multiplexer and interrupt state before returning.
  let joystick=unsafe{brickstorm_joystick()};
  let left=k[2]&8!=0||k[5]&8!=0;let right=k[0]&8!=0||k[6]&8!=0;
  let keyboard=left||right;
  let input=Input{left:left||!keyboard&&joystick&1!=0,right:right||!keyboard&&joystick&2!=0,fire:k[7]&8!=0||joystick&4!=0};
  #[cfg(feature="benchmark")]
  let input=Input{right:input.right||unsafe{core::ptr::read_volatile(0x4c82 as *const u8)}!=0,..input};
  let ready=g.phase==Phase::Ready;
  let elapsed_fields=clock.elapsed_fields();
  g.step_timed(input,elapsed_fields);
  let round_started=ready&&g.phase==Phase::Play;
  #[cfg(feature="benchmark")]
  unsafe{let p=0x4c90 as *mut u8;core::ptr::write_volatile(p,g.balls.iter().filter(|b|b.live).count()as u8);core::ptr::write_volatile(p.add(1),g.drops.iter().filter(|d|d.live).count()as u8);core::ptr::write_volatile(p.add(2),g.notes);core::ptr::write_volatile(p.add(3),g.width as u8);let catch=g.timers[0].to_be_bytes();let elapsed=elapsed_fields.to_be_bytes();core::ptr::write_volatile(p.add(6),catch[0]);core::ptr::write_volatile(p.add(7),catch[1]);core::ptr::write_volatile(p.add(8),elapsed[0]);core::ptr::write_volatile(p.add(9),elapsed[1]);core::ptr::write_volatile(p.add(10),g.balls.iter().filter(|b|b.live&&b.attached).count()as u8);}

  brickstorm_simulated();
  let notes=if k[4]&4!=0 {((g.tick/15)%8)as u8+1}else{g.last_note}; // T: color-note test
  #[cfg(feature="benchmark")]
  let notes=if unsafe{core::ptr::read_volatile(0x4c81 as *const u8)}!=0{8}else{notes};
  if round_started||notes!=0 {
   let _dac=AudioGuard::new(&mut hw);
   if round_started {for tone in &crate::audio::ROUND_START {unsafe{brickstorm_round_tone(tone.as_ptr());}}}
   else {unsafe{brickstorm_pcm_play(crate::audio::samples(notes).as_ptr());}}
  }

  #[cfg(feature="benchmark")]
  brickstorm_audio_done();
  pages[index].draw_with_assets(&g,back,sprites);
  #[cfg(feature="benchmark")]
  unsafe{let n=pages[index].restored_bytes.to_be_bytes();core::ptr::write_volatile(0x4c94 as *mut u8,n[0]);core::ptr::write_volatile(0x4c95 as *mut u8,n[1]);}
  brickstorm_drawn();
  clock.wait()?;
  back=unsafe{display.swap_buffer(back)}.map_err(|_|())?;index^=1;
 }
 drop(clock);display.close().map_err(|_|())
}

// Benchmark-only fixtures are installed before the timed frame boundary.
#[cfg(feature="benchmark")]
#[inline(never)]
fn benchmark_fixture(g:&mut Game){
 let command=unsafe{core::ptr::read_volatile(0x4c80 as *const u8)};
 if command==0{return}
 unsafe{core::ptr::write_volatile(0x4c80 as *mut u8,0);}
 let revision=g.revision.wrapping_add(1);g.reset();g.revision=revision;
 #[cfg(feature="benchmark-multiball")]
 {
 if (9..=11).contains(&command) {
  g.phase=Phase::Play;
  g.balls=[Ball{x:40*Q,y:132*Q,vx:4*Q,vy:0,live:true,attached:false},
           Ball{x:128*Q,y:148*Q,vx:-4*Q,vy:0,live:true,attached:false},
           Ball{x:212*Q,y:164*Q,vx:-4*Q,vy:0,live:true,attached:false}];
  if command==10 {
   // Two opposing balls and an approaching third. All three meet in
   // the open area, so their contacts are independent of board layout.
   g.balls[1].x=60*Q;g.balls[2].x=85*Q;
   for ball in &mut g.balls {ball.y=148*Q;}
  } else if command==11 {
   g.level=65;
   g.board.fill(Brick{kind:7,hp:HP[7]});
   g.bonus.fill(0);
   for (i,ball) in g.balls.iter_mut().enumerate() {
    ball.y=(120+2*i as i32)*Q;ball.vx=2*Q;ball.vy=-5*Q;
   }
  }
  return;
 }
 }
 #[cfg(not(feature="benchmark-multiball"))]
 {
 if command==8{
  g.phase=Phase::Play;g.timers[1]=900;
  g.drops[0]=Drop{x:128,y:162,kind:1,live:true};return
 }
 if command==7{g.phase=Phase::Gate(0);g.balls=[Ball::default();3];return}
 if command==1{g.phase=Phase::Ready;return}
 g.phase=Phase::Play;g.balls=[Ball::default();3];
 g.balls[0]=Ball{x:100*Q,y:140*Q,vx:1010,vy:-168,live:true,attached:false};
 if command==3||command>=5{
  g.board.fill(Brick{kind:7,hp:HP[7]});g.revision=g.revision.wrapping_add(1);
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
}
