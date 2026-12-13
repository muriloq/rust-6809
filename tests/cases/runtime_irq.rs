#[cfg(target_arch="mc6809")]
unsafe extern "C" {fn coco_irq_start();fn coco_irq_stop();}
#[cfg(target_arch="mc6809")]
static mut TICKS:u8=0;
#[cfg(target_arch="mc6809")]
static mut WITNESS:u32=0;
#[inline(never)]
fn mix(a:u32,b:u32)->u32 {a.wrapping_add(b).rotate_left(7)^0xa55a6809}
#[cfg(target_arch="mc6809")]
#[unsafe(no_mangle)]
pub extern "C" fn coco_irq_callback(){unsafe{
 let tick=core::ptr::read_volatile(&raw const TICKS).wrapping_add(1);
 let witness=mix(tick as u32,0x98765432);
 core::ptr::write_volatile(&raw mut WITNESS,witness);
 core::ptr::write_volatile(&raw mut TICKS,tick);
}}
pub fn run(a:u16,b:u16,c:u16)->u32 {
 #[cfg(target_arch="mc6809")]unsafe{coco_irq_start();}
 let mut x=((a as u32)<<16)|b as u32;
 for i in 0..(1024+(c&255)) {x=mix(x,(i^b) as u32);}
 #[cfg(target_arch="mc6809")]unsafe{
  coco_irq_stop();let ticks=core::ptr::read_volatile(&raw const TICKS);
  if ticks==0||core::ptr::read_volatile(&raw const WITNESS)!=mix(ticks as u32,0x98765432){return 0xbad16809;}
 }
 x
}
