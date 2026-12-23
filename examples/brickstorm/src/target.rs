use crate::{engine::*,render::Page};
use coco_runtime::hardware::Hardware;
use coco_video::{hdb::{DoubleBuffer,VideoState,Machine},DisplayConfig,VideoMemory};
#[unsafe(no_mangle)]
pub extern "C" fn coco_main()->u16 {if run().is_ok(){0}else{1}}
#[unsafe(no_mangle)]
#[inline(never)]
pub extern "C" fn brickstorm_frame(){core::sync::atomic::compiler_fence(core::sync::atomic::Ordering::SeqCst);}
#[unsafe(no_mangle)]
#[inline(never)]
pub extern "C" fn brickstorm_simulated(){core::sync::atomic::compiler_fence(core::sync::atomic::Ordering::SeqCst);}
#[unsafe(no_mangle)]
#[inline(never)]
pub extern "C" fn brickstorm_drawn(){core::sync::atomic::compiler_fence(core::sync::atomic::Ordering::SeqCst);}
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
 loop {
  brickstorm_frame();
  let k=hw.keyboard_matrix();
  // Matrix rows: @..G, H..O, P..W, X..left arrow, digits, punctuation, controls.
  if k[1]&4!=0 {break} // Q
  let input=Input{left:k[2]&8!=0||k[5]&8!=0,right:k[0]&8!=0||k[6]&8!=0,fire:k[7]&8!=0||unsafe{core::ptr::read_volatile(0xff00 as *const u8)}&1==0};
  g.step(input);
  brickstorm_simulated();
  let notes=if k[4]&4!=0 {1<<((g.tick/15)%8)}else{g.notes}; // T: color-note test
  if notes!=0 {let samples=crate::audio::mix(notes);let mut dac=hw.audio();for sample in samples {dac.sample(sample)?;for _ in 0..12 {unsafe{core::ptr::read_volatile(0xff00 as *const u8);}}}}

  let index=display.back_index();let (_,bytes)=display.pages().map_err(|_|())?;pages[index].draw(&g,bytes);
  brickstorm_drawn();
  // Two NTSC fields per simulation update. Presentation is at the second edge.
  if !unsafe{coco_runtime::hardware::wait_for_vsync()}{return Err(())}
  display.present().map_err(|_|())?;
 }
 display.close().map_err(|_|())
}
