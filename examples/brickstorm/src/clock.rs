//! 60 Hz all-RAM field counter, restored before returning to BASIC.
unsafe extern "C"{fn brickstorm_clock_start();fn brickstorm_clock_stop();static brickstorm_fields:u16;}
pub struct Clock{last:u16}
impl Clock{
 pub unsafe fn start()->Self{unsafe{brickstorm_clock_start();}Self{last:0}}
 fn count()->u16{coco_runtime::critical::with(|_|unsafe{core::ptr::read_volatile(core::ptr::addr_of!(brickstorm_fields))})}
 pub fn wait(&mut self)->Result<(),()>{let now=Self::count();let target=if now.wrapping_sub(self.last)<2{self.last.wrapping_add(2)}else{now.wrapping_add(1)};for _ in 0..65535u16{if Self::count()==target{self.last=target;return Ok(())}}Err(())}
}
impl Drop for Clock{fn drop(&mut self){unsafe{brickstorm_clock_stop();}}}
