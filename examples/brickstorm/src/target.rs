use crate::{engine::*,render::Page};
use coco_runtime::hardware::Hardware;
use coco_video::{hdb::{DoubleBuffer,VideoState,Machine},DisplayConfig,VideoMemory};
#[unsafe(no_mangle)]
pub extern "C" fn coco_main()->u16 {if run().is_ok(){0}else{1}}
fn run()->Result<(),()> {
 let mut hw=unsafe{Hardware::new()};
 let front=unsafe{core::slice::from_raw_parts_mut(0xe00 as *mut u8,6144)};
 let back=unsafe{core::slice::from_raw_parts_mut(0x2600 as *mut u8,6144)};
 let mut g=Game::new();let mut pages=[Page::default(),Page::default()];pages[0].draw(&g,front);pages[1].draw(&g,back);
 let mut display=unsafe{DoubleBuffer::claim(coco_graphics::Mode::Sg24,front,back,VideoState::BASIC,Machine::Coco12,DisplayConfig::default())}.map_err(|_|())?;
 loop {
  let k=hw.keyboard_matrix();
  // Matrix rows: @..G, H..O, P..W, X..left arrow, digits, punctuation, controls.
  if k[1]&4!=0 {break} // Q
  let input=Input{left:k[2]&8!=0||k[5]&8!=0,right:k[0]&8!=0||k[6]&8!=0,fire:k[7]&8!=0||unsafe{core::ptr::read_volatile(0xff00 as *const u8)}&1==0};
  g.step(input);
  let index=display.back_index();let (_,bytes)=display.pages().map_err(|_|())?;pages[index].draw(&g,bytes);
  // Two NTSC fields per simulation update. Presentation is at the second edge.
  if !unsafe{coco_runtime::hardware::wait_for_vsync()}{return Err(())}
  display.present().map_err(|_|())?;
 }
 display.close().map_err(|_|())
}
