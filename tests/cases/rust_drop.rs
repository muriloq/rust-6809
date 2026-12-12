struct Guard<'a>(&'a mut u16,u16);impl Drop for Guard<'_> {fn drop(&mut self) {*self.0=self.0.wrapping_add(self.1);}}
pub fn run(a:u16,b:u16,_:u16)->u32 {let mut x=a;{let _g=Guard(&mut x,b);}x as u32}
