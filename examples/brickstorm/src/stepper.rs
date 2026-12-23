//! Cached integer Bresenham/DDA plans. Division runs only when velocity or
//! substep count changes; steady movement uses additions and comparisons.
#[derive(Clone,Copy,Default)]
struct Axis {whole:i16,remainder:u8,sign:i16}
impl Axis {
 fn new(value:i16,steps:u8)->Self {let magnitude=value.unsigned_abs();Self{whole:value/steps as i16,remainder:(magnitude%steps as u16)as u8,sign:if value<0{-1}else{1}}}
 fn advance(self,error:&mut u8,steps:u8)->i16 {*error+=self.remainder;if *error>=steps{*error-=steps;self.whole+self.sign}else{self.whole}}
}
#[derive(Clone,Copy,Default)]
pub struct Plan {velocity:(i16,i16),steps:u8,x:Axis,y:Axis}
impl Plan {
 pub const EMPTY:Self=Self{velocity:(0,0),steps:0,x:Axis{whole:0,remainder:0,sign:0},y:Axis{whole:0,remainder:0,sign:0}};
 pub fn prepare(&mut self,vx:i16,vy:i16,steps:u8) {if self.steps!=steps||self.velocity!=(vx,vy){self.velocity=(vx,vy);self.steps=steps;self.x=Axis::new(vx,steps);self.y=Axis::new(vy,steps);}}
 pub fn step(&self,error:&mut(u8,u8))->(i16,i16){(self.x.advance(&mut error.0,self.steps),self.y.advance(&mut error.1,self.steps))}
}
#[cfg(test)]mod tests {use super::*;
#[test]fn every_velocity_has_exact_endpoint_and_bounded_prefix_error(){for steps in 3..=6u8{for value in -1536..=1536i16{let mut plan=Plan::default();plan.prepare(value,-value,steps);let mut error=(0,0);let(mut x,mut y)=(0i16,0i16);for sub in 1..=steps {let(dx,dy)=plan.step(&mut error);x+=dx;y+=dy;assert_eq!(x as i32,value as i32*sub as i32/steps as i32);assert_eq!(y,-x);}assert_eq!(x,value);assert_eq!(y,-value);}}}
#[test]fn reflection_and_speed_changes_invalidate_cached_plan(){let mut p=Plan::default();for(vx,vy,n)in[(1010,-168,4),(-1010,-168,4),(-766,679,4),(-1136,189,5),(1010,-168,6)]{p.prepare(vx,vy,n);let mut error=(0,0);let mut sum=(0,0);for _ in 0..n {let d=p.step(&mut error);sum.0+=d.0;sum.1+=d.1;}assert_eq!(sum,(vx,vy));}}
}
