//! Deterministic fixed-point physical-pixel simulation. No heap or firmware.
pub const Q:i32=256;
// Nearest whole field count to 15 seconds at 59.922743 NTSC fields/s.
pub const CATCH_FIELDS:u16=899;
// Sixteen-physical-pixel ball; swept collisions use radius eight.
pub const BALL_RADIUS:i32=8;
pub const BALL_HALF_WIDTH:i32=8;
const BALL_STRETCH:i32=BALL_HALF_WIDTH-BALL_RADIUS;
const HIT_BITS:[u8;8]=[1,2,4,8,16,32,64,128];
const PADDLE_STEP:i16=8; // Two SG24 pixels, measured in physical pixels.
// Half the original resistance, rounded down, with at least one hit.
const fn resistance()->[u8;8]{let original=[1,1,2,2,3,3,4,4];let mut hp=[1;8];let mut i=0;while i<8{let half=original[i]/2;hp[i]=if half<1{1}else{half};i+=1;}hp}
pub const HP:[u8;8]=resistance();
pub const CHANCE:[u8;8]=[8,10,12,15,18,22,25,30];
#[derive(Clone,Copy,Default)]
pub struct Input {pub left:bool,pub right:bool,pub fire:bool}
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub enum Phase {Stage(u8),Ready,Play,Gate(u8),Exit,Over}
#[repr(C)]
#[derive(Clone,Copy,Default)]
pub struct Brick {pub kind:u8,pub hp:u8}
#[derive(Clone,Copy,Default)]
pub struct Ball {pub x:i32,pub y:i32,pub vx:i32,pub vy:i32,pub live:bool,pub attached:bool}
#[derive(Clone,Copy,Default)]
pub struct Drop {pub x:i16,pub y:i16,pub kind:u8,pub live:bool}
// Bonus glyphs occupy [x-4,x+8] x [y,y+10]. Inclusive contact with the
// swept radius-six paddle capsule collects them, including its rounded ends.
fn touches_paddle(d:Drop,old:i16,new:i16,width:i16)->bool{
 let half=width/2-6;
 let dx=(old.min(new)-half-(d.x+8)).max(d.x-4-(old.max(new)+half)).max(0);
 let dy=(180-(d.y+10)).max(d.y-2-180).max(0);
 dx<=6&&dy<=6&&dx*dx+dy*dy<=36
}
// Contact math narrows to Q4 positions and Q8 velocities for the 16-bit CPU.
#[derive(Clone,Copy)]
struct Contact{x:i16,y:i16,vx:i16,vy:i16}
impl Contact{
 fn from_ball(b:&Ball)->Self{Self{x:((b.x as u16)>>4)as i16,y:((b.y as u16)>>4)as i16,vx:b.vx as i16,vy:b.vy as i16}}
 fn store(self,b:&mut Ball){b.x=self.x as i32*16;b.y=self.y as i32*16;b.vx=self.vx as i32;b.vy=self.vy as i32;}
}
#[inline(never)]
fn relative_dot(a:&Contact,b:&Contact)->i32{
 (a.vx-b.vx)as i32*(a.x-b.x)as i32+(a.vy-b.vy)as i32*(a.y-b.y)as i32
}
#[inline(never)]
fn contact(a:&mut Contact,b:&mut Contact,speed:i16)->bool{
 let dx=a.x-b.x;let dy=a.y-b.y;
 if dx.unsigned_abs()>=256||dy.unsigned_abs()>=256{return false}
 let nx=dx/16;let ny=dy/16;
 if nx*nx+ny*ny>=256{return false}
 let tx=(nx.unsigned_abs()*7/8)as usize;let ty=(ny.unsigned_abs()*7/8)as usize;
 let (tx,ty)=crate::motion::CONTACT[tx][14-ty];
 let ux=(tx+16)/32;let uy=(-ty+16)/32;
 let (ux,uy)=if ux==0&&uy==0{
  if a.vx!=b.vx{(if a.vx>b.vx{8}else{-8},0)}else{(0,if a.vy>=b.vy{8}else{-8})}
 }else{(if dx<0{-ux}else{ux},if dy<0{-uy}else{uy})};
 let dot=(a.vx-b.vx)/16*ux+(a.vy-b.vy)/16*uy;
 let impact=relative_dot(a,b)<0;
 let before=(a.vx,a.vy,b.vx,b.vy);
 if impact{
  let ix=dot*ux/4;let iy=dot*uy/4;
  (a.vx,a.vy)=crate::motion::normalize16(a.vx-ix,a.vy-iy,speed);
  (b.vx,b.vy)=crate::motion::normalize16(b.vx+ix,b.vy+iy,speed);
 }
 let push=(18-(nx*ux+ny*uy)/8)/2;
 let sx=ux*push*2;let sy=uy*push*2;
 a.x+=sx;a.y+=sy;b.x-=sx;b.y-=sy;
 for ball in [&mut *a,&mut *b]{
  if ball.x<256{ball.x=256;ball.vx=ball.vx.abs();}
  if ball.x>3840{ball.x=3840;ball.vx=-ball.vx.abs();}
  if ball.y<384{ball.y=384;ball.vy=ball.vy.abs();}
 }
 // Direction quantization can erase a grazing impulse. Fall back to the
 // incoming directions ordered to separate, preserving their stage speeds.
 if impact&&relative_dot(a,b)<=0{
  a.vx=before.0;a.vy=before.1;b.vx=before.2;b.vy=before.3;
  if relative_dot(a,b)<0{
   core::mem::swap(&mut a.vx,&mut b.vx);core::mem::swap(&mut a.vy,&mut b.vy);
  }
 }
 impact
}
#[inline(never)]
fn ball_contact_flags(a:&mut Ball,b:&mut Ball,speed:i32)->u8{
 if !a.live||!b.live||a.attached||b.attached{return 0}
 // Reject distant pairs before constructing the contact packets.
 if ((a.x as u16)>>4).wrapping_sub((b.x as u16)>>4).wrapping_add(255)>=511{return 0}
 if ((a.y as u16)>>4).wrapping_sub((b.y as u16)>>4).wrapping_add(255)>=511{return 0}
 // Within the broad phase even a non-impact may quantize positions or
 // separate the pair. Keep the original second pass in those cases.
 2|u8::from(resolve_ball_contact(a,b,speed as i16))
}
#[cfg(any(test,feature="physics-check"))]
fn ball_contact(a:&mut Ball,b:&mut Ball,speed:i32)->bool{
 ball_contact_flags(a,b,speed)&1!=0
}
#[inline(always)]
fn resolve_ball_contact(a:&mut Ball,b:&mut Ball,speed:i16)->bool{
 let mut pa=Contact::from_ball(a);let mut pb=Contact::from_ball(b);
 let result=contact(&mut pa,&mut pb,speed);
 pa.store(a);pb.store(b);result
}
fn advance_open_field(b:&mut Ball)->bool{
 const LEFT:i32=16*Q;const RIGHT:i32=240*Q;
 const TOP:i32=(120+BALL_RADIUS)*Q;const BOTTOM:i32=(180-crate::motion::CONTACT_RADIUS)*Q;
 if b.x<LEFT||b.x>RIGHT||b.y<TOP||b.y>=BOTTOM{return false}
 // Plans accept i16 velocities. Retain that narrowing even for synthetic
 // externally constructed balls with a wider public velocity field.
 let x=b.x+b.vx as i16 as i32;let y=b.y+b.vy as i16 as i32;
 if x<LEFT||x>RIGHT||y<TOP||y>=BOTTOM{return false}
 b.x=x;b.y=y;true
}
// Reduce the four base-256 digits modulo N before taking the remainder.
// The largest weighted sum is 27,795. Keep the original PRNG and rolls.
#[inline(never)]
fn roll100(value:u32)->u32{
 let [a,b,c,d]=value.to_be_bytes();
 u32::from((u16::from(a)*16+u16::from(b)*36+u16::from(c)*56+u16::from(d))%100)
}
#[inline(never)]
fn roll80(value:u32)->u32{
 let [a,b,c,d]=value.to_be_bytes();
 u32::from(((u16::from(a)+u16::from(b)+u16::from(c))*16+u16::from(d))%80)
}
pub fn random(s:&mut u32)->u32 { *s=s.wrapping_mul(1664525).wrapping_add(1013904223);*s }
pub fn sqrt(n:u32)->i32 {let mut x=0u32;let mut bit=1u32<<30;let mut rem=n;while bit>rem {bit>>=2;}while bit!=0 {if rem>=x+bit {rem-=x+bit;x=(x>>1)+bit;}else{x>>=1;}bit>>=2;}x as i32}
pub use crate::motion::normalize;
pub struct Game {plans:[crate::stepper::Plan;3],pub revision:u16,pub board:[Brick;168],pub bonus:[u8;168],pub balls:[Ball;3],pub drops:[Drop;4],pub phase:Phase,pub score:u32,pub lives:u8,pub level:u32,pub paddle:i16,pub width:i16,pub timers:[u16;2],pub notes:u8,pub last_note:u8,pub tick:u16,fire:bool,loot:u32}
impl Default for Game {fn default()->Self {Self::new()}}
impl Game {
 pub const fn empty()->Self{Self{plans:[crate::stepper::Plan::EMPTY;3],revision:0,board:[Brick{kind:0,hp:0};168],bonus:[0;168],balls:[Ball{x:0,y:0,vx:0,vy:0,live:false,attached:false};3],drops:[Drop{x:0,y:0,kind:0,live:false};4],phase:Phase::Ready,score:0,lives:3,level:1,paddle:128,width:48,timers:[0;2],notes:0,last_note:0,tick:0,fire:false,loot:0}}
 pub fn new()->Self{let mut g=Self::empty();g.reset();g}
 pub fn reset(&mut self){self.score=0;self.lives=3;self.level=1;self.notes=0;self.last_note=0;self.tick=0;self.fire=false;self.plans.fill(crate::stepper::Plan::EMPTY);self.generate();self.ready();}

 pub fn speed(&self)->i32 {
  // Clamp before narrowing: even a saturated u32 level maps to stage eight.
  let stage=(self.level.saturating_sub(1).min(64)as u16)>>3;
  let normal=1024+stage*64;
  normal as i32
 }
 pub fn sound(&mut self,ink:u8){self.notes|=1<<ink;self.last_note=ink+1;}
 pub fn add_score(&mut self,n:u32){self.score=(self.score+n).min(999999);}
 pub fn generate(&mut self){self.revision=self.revision.wrapping_add(1);
  let mut seed=0x42524943u32^self.level.wrapping_mul(0x9e3779b9);let motif=(self.level.wrapping_sub(1)%32)as usize;
  self.loot=0x4c4f4f54^self.level.wrapping_mul(0x9e3779b9);
  for r in 0..12 {for c in 0..14 {let x=if self.level&1==0{13-c}else{c};let mask=MOTIFS[motif][r/2];let on=mask&(1<<(6-x/2))!=0;let extra=motif>=24&&roll100(random(&mut seed))<(30+self.level.min(60));let kind=((random(&mut seed)>>24)&7)as u8;self.board[r*14+c]=Brick{kind,hp:if on||extra{HP[kind as usize]}else{0}};let roll=roll100(random(&mut self.loot));let pick=roll80(random(&mut self.loot));self.bonus[r*14+c]=if roll<CHANCE[kind as usize]as u32 {if pick<25{1}else if pick<45{2}else if pick<70{3}else{4}}else{0};}}
 }
 fn clear_effects(&mut self){self.timers=[0;2];self.width=48;self.drops=[Drop::default();4];}
 fn ready(&mut self){self.phase=Phase::Stage(30);self.clear_effects();self.paddle=128;self.balls=[Ball::default();3];self.balls[0]=Ball{x:128*Q,y:(174-BALL_RADIUS)*Q,vx:2*Q,vy:-3*Q,live:true,attached:true};}
 #[inline(never)]
 pub fn pickup(&mut self,kind:u8){match kind {0=>{let source=self.balls.iter().copied().find(|b|b.live);if let Some(b)=source {let speed=self.speed();let mut angle=0;for ball in &mut self.balls {if !ball.live {angle+=1;let(vx,vy)=normalize(if angle==1{-3*Q}else{3*Q},-2*Q,speed);*ball=Ball{vx,vy,..b};}}}},1=>self.timers[0]=CATCH_FIELDS,2=>self.timers[1]=900,3=>if self.lives<9 {self.lives+=1}else{self.add_score(500)},_=>{}}}

 pub fn damage(&mut self,i:usize){if self.board[i].hp==0{return}self.revision=self.revision.wrapping_add(1);let kind=self.board[i].kind as usize;self.sound(kind as u8);self.board[i].hp-=1;self.add_score(10);if self.board[i].hp==0 {self.add_score(50*HP[kind]as u32);if (1..=4).contains(&self.bonus[i]) {let kind=self.bonus[i]-1;if let Some(d)=self.drops.iter_mut().find(|d|!d.live){*d=Drop{x:24+(i%14)as i16*16,y:28+(i/14)as i16*8,kind,live:true};}}}}
 #[inline(never)]
 fn restart(&mut self){self.reset();self.fire=true;}
 /// Advance one nominal two-field update (host simulations/tests).
 pub fn step(&mut self,input:Input){self.step_timed(input,2);}
 /// Catch uses elapsed video fields; Long retains its existing update timer.
 pub fn step_timed(&mut self,input:Input,elapsed_fields:u16){
  if self.timers[0]>0{self.timers[0]=self.timers[0].saturating_sub(elapsed_fields);if self.timers[0]==0{for b in &mut self.balls{b.attached=false;}}}
  self.notes=0;self.last_note=0;self.tick=self.tick.wrapping_add(1);let edge=input.fire&&!self.fire;self.fire=input.fire;
  match self.phase {Phase::Stage(n)=>{
   self.phase=if n<=1{Phase::Ready}else{Phase::Stage(n-1)};return},Phase::Over=>{if edge{self.restart();}return},Phase::Gate(n)=>{self.phase=if n==24{Phase::Exit}else{Phase::Gate(n+1)};return},Phase::Exit=>{self.paddle+=if self.level&1==1{4}else{-4};if self.paddle>288||self.paddle< -32 {self.level=self.level.saturating_add(1);self.generate();self.ready();}return},_=>{}}
  let old=self.paddle;let old_width=self.width;self.paddle=(self.paddle+PADDLE_STEP*(input.right as i16-input.left as i16)).clamp(8+self.width/2,248-self.width/2);let movement=self.paddle-old;
  if self.timers[1]>0{self.timers[1]-=1;}
  if self.tick&1==0 {let goal=if self.timers[1]>0{80}else{48};self.width+=(goal-self.width).clamp(-8,8);self.paddle=self.paddle.clamp(8+self.width/2,248-self.width/2);}
  let speed=self.speed();// Speed is 1024..1536 Q8 units and movement is -8..8 pixels.
  // Relative substep products fit i16 (at most 8*256*6=12288).
  let steps=((speed as u16+255)>>8)as usize;
  for index in 0..3 {let mut b=self.balls[index];if !b.live{continue}if b.attached {b.x=self.paddle as i32*Q;b.y=(174-BALL_RADIUS)*Q;if edge {b.attached=false;(b.vx,b.vy)=normalize(b.vx,b.vy,speed);self.phase=Phase::Play;}self.balls[index]=b;continue;}
   // The DDA prefix stays between its endpoints on each axis. In this
   // open band the entire swept ball misses bricks, walls and paddle, so
   // the exact substep sum can be applied once. Ball-pair contacts still run
   // at the original point after all balls move; cached plans revalidate
   // their velocity/count before the next collision-aware update.
   if advance_open_field(&mut b){self.balls[index]=b;continue}
   let mut hit=[0u8;21];self.plans[index].prepare(b.vx as i16,b.vy as i16,steps as u8);let mut velocity=(b.vx,b.vy);let mut error=(0,0);
   for sub in 0..steps {if velocity!=(b.vx,b.vy){velocity=(b.vx,b.vy);self.plans[index].prepare(b.vx as i16,b.vy as i16,steps as u8);error=(0,0);}let prevx=b.x;let prevy=b.y;let delta=self.plans[index].step(&mut error);b.x+=delta.0 as i32;b.y+=delta.1 as i32;
    if b.x<(8+BALL_HALF_WIDTH)*Q {b.x=(8+BALL_HALF_WIDTH)*Q;b.vx=b.vx.abs();self.sound(7);}if b.x>(248-BALL_HALF_WIDTH)*Q {b.x=(248-BALL_HALF_WIDTH)*Q;b.vx= -b.vx.abs();self.sound(7);}if b.y<(16+BALL_RADIUS)*Q {b.y=(16+BALL_RADIUS)*Q;b.vy=b.vy.abs();self.sound(7);}
    let radius=crate::motion::CONTACT_RADIUS;
    if b.y>=(180-radius)*Q&&b.y<=180*Q {
    let relative=if movement==0{0}else{movement*256*(sub+1)as i16/steps as i16};
    let px=old as i32*Q+relative as i32;let half=(self.width as i32/2-6+BALL_STRETCH)*Q;let nearest=b.x.clamp(px-half,px+half);let nx=b.x-nearest;let ny=b.y-180*Q;let dist=if ny>= -radius*Q&&ny<=0&&nx.abs()<radius*Q {nx*nx+ny*ny}else{radius*radius*Q*Q};
    if ny<=0&&dist<radius*radius*Q*Q {let left=nx<0;let (nx,ny)=crate::motion::CONTACT[(nx/Q).abs().min(radius)as usize][((ny/Q).clamp(-radius,0)+radius)as usize];let nx=if left{-(nx as i32)}else{nx as i32};let ny=ny as i32;let rvx=b.vx-movement as i32*Q;let dot=(rvx*nx+b.vy*ny)/Q;if dot<0 {let vx=rvx-2*dot*nx/Q+(movement*1728/5)as i32;let vy=b.vy-2*dot*ny/Q;(b.vx,b.vy)=normalize(vx,vy,speed);b.x=nearest+nx*radius;b.y=180*Q+ny*radius;self.sound(1);if self.timers[0]>0 {b.attached=true;break}}}
    }
    if b.y>(24-BALL_RADIUS)*Q&&b.y<(120+BALL_RADIUS)*Q {let bx=((b.x as u32>>8)&255)as i16;let by=((b.y as u32>>8)&255)as i16;for r in ((by-(24+BALL_RADIUS as i16))>>3).max(0)..=((by-(24-BALL_RADIUS as i16))>>3).min(11) {for c in ((bx-(16+BALL_HALF_WIDTH as i16))>>4).max(0)..=((bx-(16-BALL_HALF_WIDTH as i16))>>4).min(13) {let i=(r*14+c)as usize;if self.board[i].hp==0{continue}let mask=HIT_BITS[i&7];if hit[i>>3]&mask!=0{continue}let left=(16+c as i32*16)*Q;let top=(24+r as i32*8)*Q;let cx=b.x.clamp(left-BALL_STRETCH*Q,left+(16+BALL_STRETCH)*Q);let cy=b.y.clamp(top,top+8*Q);let dx=b.x-cx;let dy=b.y-cy;if dx*dx+dy*dy<BALL_RADIUS*BALL_RADIUS*Q*Q {hit[i>>3]|=mask;self.damage(i);if prevy+BALL_RADIUS*Q<=top||prevy-BALL_RADIUS*Q>=top+8*Q {b.vy= -b.vy;b.y=prevy;}else{b.vx= -b.vx;b.x=prevx;}}}}
    }
    if b.y>(192+BALL_RADIUS)*Q {b.live=false;break}
   }self.balls[index]=b;
  }
  if self.balls[1].live||self.balls[2].live {
   // Two passes settle the three possible pairs without allocating memory.
   for _ in 0..2{
    let [a,b,c]=&mut self.balls;
    let flags=ball_contact_flags(a,b,speed)|ball_contact_flags(a,c,speed)|ball_contact_flags(b,c,speed);
    if flags&1!=0{self.sound(7);}
    if flags==0{break}
   }
  }
  for i in 0..4 {if !self.drops[i].live{continue}self.drops[i].y+=2;let d=self.drops[i];if touches_paddle(d,old,self.paddle,old_width.max(self.width)) {self.drops[i].live=false;self.pickup(d.kind);}else if d.y>192 {self.drops[i].live=false;}}
  if self.board.iter().all(|b|b.hp==0){self.phase=Phase::Gate(0);self.balls=[Ball::default();3];self.drops=[Drop::default();4];}else if self.balls.iter().all(|b|!b.live){self.lives-=1;if self.lives==0{self.phase=Phase::Over;}else{self.ready();}}
 }
}
// Native-only acceptance: exercise the same game step and contact code
// compiled for the CoCo rather than relying solely on the host arithmetic.
#[cfg(feature="physics-check")]
pub fn native_self_check()->u16{
 if !unsafe{crate::render::native_span_check()}{return 20}

 let mut a=Ball{x:100*Q,y:140*Q,vx:4*Q,vy:Q,live:true,attached:false};
 let mut b=Ball{x:112*Q,vx:-4*Q,..a};
 if !ball_contact(&mut a,&mut b,4*Q)||a.vx>=0||b.vx<=0||b.x-a.x<16*Q{return 1}
 if ball_contact(&mut a,&mut b,4*Q){return 2}
 b.x=a.x;b.vx=-a.vx;
 if ball_contact(&mut a,&mut b,4*Q)||b.x-a.x<16*Q{return 3}
 b.x=a.x;b.attached=true;let previous=a.x;
 if ball_contact(&mut a,&mut b,4*Q)||a.x!=previous{return 4}
 let mut game=Game::new();game.phase=Phase::Play;
 game.balls[0]=Ball{x:100*Q,y:140*Q,vx:4*Q,vy:Q,live:true,attached:false};
 game.balls[1]=Ball{x:120*Q,vx:-4*Q,..game.balls[0]};
 game.step(Input::default());
 if game.balls[0].vx>=0||game.balls[1].vx<=0{return 5}
 if HP!=[1,1,1,1,1,1,2,2]{return 6}
 a=Ball{x:128*Q,y:140*Q,vx:1010,vy:168,live:true,attached:false};
 b=Ball{x:113*Q,y:135*Q,vx:993,vy:249,live:true,attached:false};
 if !ball_contact(&mut a,&mut b,4*Q){return 7}
 let mut previous=0;
 for _ in 0..8{
  let dx=a.x-b.x;let dy=a.y-b.y;let distance=dx*dx+dy*dy;
  if distance<=previous{return 8}previous=distance;
  a.x+=a.vx;a.y+=a.vy;b.x+=b.vx;b.y+=b.vy;
 }
 #[cfg(target_os="decb")]
 if !unsafe{crate::compiled_sprites::native_self_check()}{return 9}
 game.reset();game.phase=Phase::Play;game.pickup(1);
 game.step_timed(Input::default(),CATCH_FIELDS-1);
 if game.timers[0]!=1||!game.balls[0].attached{return 10}
 game.step_timed(Input::default(),1);
 if game.timers[0]!=0||game.balls[0].attached{return 11}
 let speed=game.speed();game.pickup(4);if game.speed()!=speed{return 12}
 0
}
// Seven-bit, six-row masks: walls, arches, pyramids, corridors and silhouettes.
pub const MOTIFS:[[u8;6];32]=[
[127,65,65,65,65,127],[127,65,65,65,65,65],[8,28,62,127,65,65],[127,127,0,127,127,0],
[8,28,62,127,62,28],[127,62,28,8,28,62],[65,99,119,127,119,99],[127,1,127,64,127,1],
[28,62,107,127,85,34],[28,62,85,127,127,85],[8,28,62,127,28,54],[34,20,62,85,127,85],
[127,65,93,85,93,65],[8,8,127,8,28,62],[65,34,20,8,20,34],[85,42,85,42,85,42],
[127,64,94,82,94,64],[127,1,61,37,61,1],[62,65,73,65,62,8],[8,28,54,99,65,127],
[65,65,65,65,65,127],[127,8,8,8,8,127],[127,65,65,127,65,65],[62,65,64,64,65,62],
[127,0,85,0,42,0],[8,20,34,65,34,20],[65,34,127,8,127,34],[127,65,127,65,127,65],
[28,34,73,85,65,62],[127,73,73,127,73,127],[34,127,85,127,62,20],[8,28,127,62,28,8]];
#[cfg(test)]mod tests {
use super::*;
fn game()->Game{let mut g=Game::new();g.phase=Phase::Ready;g}

#[test]fn generation(){let mut g=game();let mut previous=[0;168];for level in 1..=10000 {g.level=level;g.generate();let a=g.board.map(|b|b.hp);assert!(a.iter().any(|&x|x>0));assert_ne!(a,previous);g.generate();assert_eq!(a,g.board.map(|b|b.hp));assert!(g.board.iter().all(|b|b.hp<=HP[b.kind as usize]));previous=a;}for level in [u32::MAX,1000000]{g.level=level;g.generate();assert!(g.board.iter().any(|b|b.hp>0));}}
#[test]fn ready_edges(){let mut g=game();g.step(Input{fire:true,..Input::default()});assert_eq!(g.phase,Phase::Play);g.ready();g.phase=Phase::Ready;g.step(Input{fire:true,..Input::default()});assert_eq!(g.phase,Phase::Ready);g.step(Input::default());g.step(Input{fire:true,..Input::default()});assert_eq!(g.phase,Phase::Play);}
#[test]fn resistance(){for kind in 0..8 {let mut g=game();g.board[0]=Brick{kind,hp:HP[kind as usize]};for _ in 0..HP[kind as usize]{g.damage(0);}assert_eq!(g.score,HP[kind as usize]as u32*60);}}
#[test]fn effects(){let mut g=game();for k in [1,2]{g.pickup(k);}assert_eq!(g.timers,[CATCH_FIELDS,900]);g.pickup(0);assert_eq!(g.balls.iter().filter(|b|b.live&&b.attached).count(),3);g.lives=9;g.pickup(3);assert_eq!(g.score,500);for _ in 0..16 {g.step(Input::default());}assert_eq!(g.width,80);g.timers[0]=1;g.step(Input::default());assert!(g.balls.iter().all(|b|!b.attached));}
#[test]fn slow_bonus_is_never_generated_or_applied(){
 let mut g=game();for level in 1..=1000{g.level=level;g.generate();assert!(g.bonus.iter().all(|&bonus|bonus<=4));}
 let speed=g.speed();let timers=g.timers;g.pickup(4);assert_eq!(g.speed(),speed);assert_eq!(g.timers,timers);
 g.board[0]=Brick{kind:0,hp:1};g.bonus[0]=5;g.damage(0);assert!(g.drops.iter().all(|d|!d.live));
}
#[test]fn catch_expires_after_fifteen_seconds_even_with_slow_frames(){
 for fields_per_update in [2,3,7,31]{
  let mut g=game();g.phase=Phase::Play;g.pickup(1);let mut elapsed=0;
  while elapsed+fields_per_update<CATCH_FIELDS{g.step_timed(Input::default(),fields_per_update);elapsed+=fields_per_update;assert!(g.balls[0].attached);}
  g.step_timed(Input::default(),CATCH_FIELDS-elapsed-1);assert_eq!(g.timers[0],1);assert!(g.balls[0].attached);
  g.step_timed(Input::default(),1);assert_eq!(g.timers[0],0);assert!(!g.balls[0].attached);
 }
}
#[test]fn speed_normal(){for x in -10..=10 {for y in -10..=10 {if x==0&&y==0{continue}let(a,b)=normalize(x*Q,y*Q,6*Q);assert!((sqrt((a*a+b*b)as u32)-6*Q).abs()<5);}}}
#[test]fn gates(){for level in [1,2] {let mut g=game();g.level=level;g.phase=Phase::Gate(0);for _ in 0..120 {g.step(Input::default());if g.level!=level{break}}assert_eq!(g.level,level+1);assert_eq!(g.phase,Phase::Stage(30));}}
#[test]fn paddle_impacts(){for offset in [-24,-20,-12,0,12,20,24] {for direction in [-1,0,1] {if direction!=0&&offset!=0{continue}let mut g=game();g.phase=Phase::Play;g.balls[0]=Ball{x:(128+offset)*Q,y:170*Q,vx:if offset>0{-Q/2}else{Q/2},vy:4*Q,live:true,attached:false};for _ in 0..5 {g.step(Input{left:direction<0,right:direction>0,fire:false});if g.balls[0].vy<0{break}}let b=g.balls[0];assert!(b.vy<0,"offset {offset} direction {direction}");assert!((sqrt((b.vx*b.vx+b.vy*b.vy)as u32)-g.speed()).abs()<6);}}}
#[test]fn final_ball_only(){let mut g=game();g.phase=Phase::Play;g.pickup(0);g.balls[0].attached=false;g.balls[0].y=(193+BALL_RADIUS)*Q;g.step(Input::default());assert_eq!(g.lives,3);for b in &mut g.balls {b.attached=false;b.y=(193+BALL_RADIUS)*Q;}g.step(Input::default());assert_eq!(g.lives,2);assert_eq!(g.phase,Phase::Stage(30));}
#[test]fn bonuses_collect_on_top_and_side_contact(){
 for (x,y)in [(128,162),(96,176),(156,176)]{
  let mut g=game();g.drops[0]=Drop{x,y,kind:3,live:true};
  g.step(Input::default());assert!(!g.drops[0].live,"contact {x},{y}");assert_eq!(g.lives,4);
 }
}
#[test]fn bonus_near_misses_stay_outside_the_rounded_paddle(){
 for (x,y)in [(128,161),(95,176),(157,176),(96,164)]{
  let mut g=game();g.drops[0]=Drop{x,y,kind:3,live:true};
  g.step(Input::default());assert!(g.drops[0].live,"near miss {x},{y}");assert_eq!(g.lives,3);
 }
}
#[test]fn moving_paddle_collects_a_bonus_touched_at_the_start_of_the_step(){
 let mut g=game();g.drops[0]=Drop{x:96,y:176,kind:3,live:true};
 g.step(Input{right:true,..Input::default()});assert!(!g.drops[0].live);assert_eq!(g.lives,4);
}
#[test]fn stage_keeps_normal_paddle_width(){
 let mut g=Game::new();
 for _ in 0..30{g.step(Input::default());assert_eq!(g.width,48);assert_eq!(g.paddle,128);}
 assert_eq!(g.phase,Phase::Ready);
}
#[test]fn long_pickup_grows_from_the_center_and_restores_after_expiry(){
 let mut g=game();g.pickup(2);let mut previous=48;
 for _ in 0..8 {g.step(Input::default());assert_eq!(g.paddle,128);assert!(g.width==previous||g.width==previous+8);previous=g.width;}
 assert_eq!(g.width,80);g.timers[1]=1;
 for _ in 0..8 {g.step(Input::default());assert_eq!(g.paddle,128);}
 assert_eq!(g.width,48);
}
#[test]fn timer_refresh(){let mut g=game();g.pickup(1);g.step(Input::default());assert_eq!(g.timers[0],CATCH_FIELDS-2);g.pickup(1);assert_eq!(g.timers[0],CATCH_FIELDS);}
#[test]fn ball_hits_brick_seven_pixels_beyond_its_edge(){
 let mut g=game();g.phase=Phase::Play;g.board.fill(Brick::default());
 g.board[0]=Brick{kind:0,hp:1};g.board[167]=Brick{kind:0,hp:1};
 g.balls[0]=Ball{x:39*Q,y:28*Q,vx:-Q,vy:-Q,live:true,attached:false};
 g.step(Input::default());assert_eq!(g.board[0].hp,0);assert!(g.balls[0].vx>0);
 assert_eq!(crate::motion::CONTACT_RADIUS,6+BALL_RADIUS);
}
#[test]fn round_ball_clears_brick_nine_pixels_below_until_it_moves_closer(){
 let mut g=game();g.phase=Phase::Play;g.board.fill(Brick::default());
 g.board[0]=Brick{kind:0,hp:1};g.board[167]=Brick{kind:0,hp:1};
 g.balls[0]=Ball{x:24*Q,y:41*Q,vx:0,vy:-Q,live:true,attached:false};
 g.step(Input::default());assert_eq!(g.board[0].hp,1);
 g.step(Input::default());assert_eq!(g.board[0].hp,0);assert!(g.balls[0].vy>0);
}
#[test]fn maximum_wall_speed(){let mut g=game();g.level=1000;g.phase=Phase::Play;g.balls[0]=Ball{x:243*Q,y:150*Q,vx:6*Q,vy:-Q,live:true,attached:false};g.step(Input::default());assert!(g.balls[0].vx<0);assert!(g.balls[0].x<=(248-BALL_HALF_WIDTH)*Q);}

#[test]fn stage_precedes_ready_and_held_fire_cannot_launch(){let mut g=Game::new();assert_eq!(g.phase,Phase::Stage(30));for _ in 0..30{g.step(Input{fire:true,..Input::default()});}assert_eq!(g.phase,Phase::Ready);g.step(Input{fire:true,..Input::default()});assert_eq!(g.phase,Phase::Ready);g.step(Input::default());g.step(Input{fire:true,..Input::default()});assert_eq!(g.phase,Phase::Play);}

#[test]fn bonus_is_predetermined_and_released_only_on_destruction(){let mut g=game();let saved=g.bonus;g.generate();assert_eq!(saved,g.bonus);g.board[0]=Brick{kind:6,hp:2};g.bonus[0]=4;g.damage(0);assert!(g.drops.iter().all(|d|!d.live));g.damage(0);assert_eq!(g.drops.iter().find(|d|d.live).unwrap().kind,3);}

#[test]fn newest_impact_replaces_prior_notes_even_when_lower_pitch(){let mut g=game();g.sound(7);g.sound(1);assert_eq!(g.last_note,2);assert_eq!(g.notes,130);g.sound(0);assert_eq!(g.last_note,1);g.step(Input::default());assert_eq!(g.last_note,0);}

#[test]fn brick_resistance_is_halved_with_minimum_one(){assert_eq!(HP,[1,1,1,1,1,1,2,2]);}
fn free_ball(x:i32,y:i32,vx:i32,vy:i32)->Ball{Ball{x:x*Q,y:y*Q,vx:vx*Q,vy:vy*Q,live:true,attached:false}}
#[test]fn approaching_balls_exchange_horizontal_impulse_and_separate(){
 let mut a=free_ball(100,140,4,1);let mut b=free_ball(112,140,-4,1);
 assert!(ball_contact(&mut a,&mut b,4*Q));assert!(a.vx<0&&b.vx>0);
 assert!(b.x-a.x>=16*Q);assert!(a.vy>0&&b.vy>0);
 let velocities=(a.vx,a.vy,b.vx,b.vy);
 assert!(!ball_contact(&mut a,&mut b,4*Q));assert_eq!((a.vx,a.vy,b.vx,b.vy),velocities);
}
#[test]fn separating_overlapping_balls_do_not_bounce_again(){
 let mut a=free_ball(100,140,-4,1);let mut b=free_ball(112,140,4,1);
 assert!(!ball_contact(&mut a,&mut b,4*Q));assert!(b.x-a.x>=16*Q);
 assert_eq!((a.vx,b.vx),(-4*Q,4*Q));
}
#[test]fn attached_and_inactive_balls_do_not_collide(){
 for attached in [false,true]{let mut a=free_ball(100,140,4,1);let mut b=free_ball(112,140,-4,1);
  b.attached=attached;b.live=attached;let before=(a.x,a.vx,b.x,b.vx);
  assert!(!ball_contact(&mut a,&mut b,4*Q));assert_eq!((a.x,a.vx,b.x,b.vx),before);
 }
}
#[test]fn coincident_spawns_separate_without_reversing_divergence(){
 let mut a=free_ball(128,140,-3,-2);let mut b=free_ball(128,140,3,-2);
 assert!(!ball_contact(&mut a,&mut b,4*Q));assert!(b.x-a.x>=16*Q);
 assert_eq!((a.vx,b.vx),(-3*Q,3*Q));
}
#[test]fn multiball_frame_bounces_two_approaching_balls(){
 let mut g=game();g.phase=Phase::Play;
 g.balls[0]=free_ball(100,140,4,1);g.balls[1]=free_ball(120,140,-4,1);
 g.step(Input::default());assert!(g.balls[0].vx<0&&g.balls[1].vx>0);
 assert!(g.balls[1].x-g.balls[0].x>=16*Q);
}
#[test]fn glancing_contacts_stay_at_the_speed_cap_and_inside_walls(){
 for y in 0..15{let mut a=free_ball(16,140,6,0);let mut b=free_ball(28,140+y,-6,0);
  if ball_contact(&mut a,&mut b,6*Q){for ball in [a,b]{assert!((16*Q..=240*Q).contains(&ball.x));
   assert!((sqrt((ball.vx*ball.vx+ball.vy*ball.vy)as u32)-6*Q).abs()<6);}}
 }
}

#[test]fn every_impact_has_outgoing_separating_velocity(){
 let directions=[(1024,0),(1024,256),(1024,512),(1024,1024),(512,1024),(256,1024),(0,1024),(-256,1024),(-512,1024),(-1024,1024),(-1024,512),(-1024,256),(-1024,0),(-1024,-512),(-512,-1024),(0,-1024),(512,-1024),(1024,-512)];
 for dx in -15..=15 {for dy in -15..=15{
  if dx*dx+dy*dy>=256||dx==0&&dy==0{continue}
  for &(avx,avy)in &directions{for &(bvx,bvy)in &directions{
   let mut a=free_ball(128,140,0,0);let mut b=free_ball(128+dx,140+dy,0,0);
   (a.vx,a.vy)=normalize(avx,avy,4*Q);(b.vx,b.vy)=normalize(bvx,bvy,4*Q);
   let before=(a.vx,a.vy,b.vx,b.vy);
   if ball_contact(&mut a,&mut b,4*Q){
    let dot=(a.vx-b.vx)*((a.x-b.x)/16)+(a.vy-b.vy)*((a.y-b.y)/16);
    assert!(dot>=0&&((a.vx,a.vy)!=(b.vx,b.vy)),"pair offset {dx},{dy}, incoming {before:?}, outgoing {:?}, dot {dot}",(a.vx,a.vy,b.vx,b.vy));
    let mut distance=0i64;
    for _ in 0..8{
     let x=(a.x-b.x)as i64;let y=(a.y-b.y)as i64;let next=x*x+y*y;
     assert!(next>distance,"balls approach again at offset {dx},{dy}");distance=next;
     a.x+=a.vx;a.y+=a.vy;b.x+=b.vx;b.y+=b.vy;
    }
   }
  }}
 }}
}

#[test]fn every_life_and_restart_begin_with_one_ball_and_multiball_is_a_bonus(){
 let mut g=Game::new();
 for expected in [3,2,1]{
  assert_eq!(g.lives,expected);assert_eq!(g.balls.iter().filter(|b|b.live&&b.attached).count(),1);
  g.phase=Phase::Play;g.balls.fill(Ball::default());g.step(Input::default());
 }
 assert_eq!(g.phase,Phase::Over);g.step(Input{fire:true,..Input::default()});
 assert_eq!(g.lives,3);assert_eq!(g.balls.iter().filter(|b|b.live&&b.attached).count(),1);
 g.pickup(0);assert_eq!(g.balls.iter().filter(|b|b.live&&b.attached).count(),3);
 g.ready();assert_eq!(g.balls.iter().filter(|b|b.live&&b.attached).count(),1);
}

}

#[cfg(test)]mod flight_tests{
 use super::*;
 #[test]fn accepted_open_field_advances_equal_every_original_dda_prefix_sum(){
  for steps in 4..=6u8{for vx in (-1536..=1536).step_by(7){for vy in (-1536..=1536).step_by(37){
   for (x,y)in [(16*Q,128*Q),(128*Q,145*Q),(240*Q,165*Q)]{
    let mut b=Ball{x,y,vx,vy,live:true,attached:false};let before=b;
    if advance_open_field(&mut b){let mut plan=crate::stepper::Plan::EMPTY;plan.prepare(vx as i16,vy as i16,steps);let mut error=(0,0);let(mut px,mut py)=(x,y);
     for _ in 0..steps{let(dx,dy)=plan.step(&mut error);px+=dx as i32;py+=dy as i32;assert!((16*Q..=240*Q).contains(&px));assert!((128*Q..166*Q).contains(&py));}
     assert_eq!((b.x,b.y,b.vx,b.vy),(px,py,before.vx,before.vy));
    }
   }
  }}}
 }
 #[test]fn swept_endpoints_reject_every_collision_boundary(){
  for (x,y,vx,vy)in [(16*Q,140*Q,-1,0),(240*Q,140*Q,1,0),(128*Q,128*Q,0,-1),(128*Q,166*Q-1,0,1),(128*Q,120*Q,1,0),(128*Q,170*Q,1,0)]{
   let mut b=Ball{x,y,vx,vy,live:true,attached:false};assert!(!advance_open_field(&mut b));assert_eq!((b.x,b.y),(x,y));
  }
 }
}
