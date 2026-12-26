//! 60 Hz all-RAM field counter, restored before returning to BASIC.
unsafe extern "C"{fn brickstorm_clock_start();fn brickstorm_clock_stop();fn brickstorm_field_count()->u16;}
pub struct Clock{last:u16,sampled:u16}
impl Clock{
 pub unsafe fn start()->Self{unsafe{brickstorm_clock_start();}Self{last:0,sampled:0}}
 fn count()->u16{unsafe{brickstorm_field_count()}}
 pub fn elapsed_fields(&mut self)->u16{let now=Self::count();let elapsed=now.wrapping_sub(self.sampled);self.sampled=now;elapsed}
 pub fn wait(&mut self)->Result<(),()>{let now=Self::count();let target=if now.wrapping_sub(self.last)<2{self.last.wrapping_add(2)}else{now.wrapping_add(1)};for _ in 0..65535u16{if Self::count()==target{self.last=target;return Ok(())}}Err(())}
}
impl Drop for Clock{fn drop(&mut self){unsafe{brickstorm_clock_stop();}}}
