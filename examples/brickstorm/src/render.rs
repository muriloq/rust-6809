//! SG24 byte compositor. Each page remembers its own previous byte values via
//! dirty rows, rebuilding from game state without a third framebuffer.
use crate::engine::*;
const INK:[u8;8]=[0,5,1,7,3,6,2,4];
pub struct Page {dirty:[bool;192], old:[u8;168], dynamic:[bool;192], initialized:bool}
impl Default for Page {fn default()->Self {Self{dirty:[true;192],old:[0;168],dynamic:[false;192],initialized:false}}}
impl Page {
 pub const fn new()->Self {Self{dirty:[true;192],old:[0;168],dynamic:[false;192],initialized:false}}
 pub fn draw(&mut self,g:&Game,bytes:&mut[u8]) {assert_eq!(bytes.len(),6144);
 let mut active=[false;192];
 for y in 0..16 {active[y]=true;}
 for y in 128..192 {active[y]=true;}
 for b in &g.balls {if b.live {let y=(b.y/Q)as i16;for row in (y-3).max(0)..=(y+3).min(191) {active[row as usize]=true;}}}
 for d in &g.drops {if d.live {for row in d.y.max(0)..=(d.y+10).min(191) {active[row as usize]=true;}}}
 for i in 0..168 {if self.old[i]!=g.board[i].hp {for y in 24+i/14*8..32+i/14*8 {active[y]=true;}self.old[i]=g.board[i].hp;}}
 for y in 0..192 {self.dirty[y]=!self.initialized||active[y]||self.dynamic[y];}
 self.dynamic=active;self.initialized=true;
 for y in 0..192 {if !self.dirty[y]{continue}for pair in 0..32 {let a=pixel(g,pair*8,y as i16);let b=pixel(g,pair*8+4,y as i16);let color=if b!=0{b}else{a};bytes[y as usize*32+pair as usize]=0x80|((color.saturating_sub(1)&7)<<4)|if a!=0{10}else{0}|if b!=0{5}else{0};}}// Background is cheap to reconstruct row-by-row, including both page histories.
 self.dirty.fill(false);
 }
}
fn glyph(c:u8)->[u8;5] {match c {
b'A'=>[2,5,7,5,5],b'B'=>[6,5,6,5,6],b'C'=>[3,4,4,4,3],b'D'=>[6,5,5,5,6],b'E'=>[7,4,6,4,7],b'F'=>[7,4,6,4,4],b'G'=>[3,4,5,5,3],b'H'=>[5,5,7,5,5],b'I'=>[7,2,2,2,7],b'K'=>[5,5,6,5,5],b'L'=>[4,4,4,4,7],b'M'=>[5,7,7,5,5],b'N'=>[5,7,7,7,5],b'O'=>[2,5,5,5,2],b'P'=>[6,5,6,4,4],b'R'=>[6,5,6,5,5],b'S'=>[3,4,2,1,6],b'T'=>[7,2,2,2,2],b'U'=>[5,5,5,5,7],b'V'=>[5,5,5,5,2],b'Y'=>[5,5,2,2,2],b'0'=>[7,5,5,5,7],b'1'=>[2,6,2,2,7],b'2'=>[6,1,7,4,7],b'3'=>[6,1,3,1,6],b'4'=>[5,5,7,1,1],b'5'=>[7,4,6,1,6],b'6'=>[3,4,7,5,7],b'7'=>[7,1,2,2,2],b'8'=>[7,5,7,5,7],b'9'=>[7,5,7,1,6],_=>[0;5]}}
fn text(x:i16,y:i16,ox:i16,oy:i16,s:&[u8])->bool {let x=x-ox;let y=y-oy;if x<0||y<0||y>=10{return false}let c=(x/16)as usize;c<s.len()&&x%16<12&&glyph(s[c])[(y/2)as usize]&(4>>(x%16/4))!=0}
fn number(mut n:u32)->[u8;6] {let mut out=[b'0';6];for d in out.iter_mut().rev(){*d+= (n%10)as u8;n/=10;}out}
fn pixel(g:&Game,x:i16,y:i16)->u8 {
 let gate=match g.phase{Phase::Gate(n)=>n as i16/2,Phase::Exit=>12,_=>0};
 if (x<8||x>=248)&&y>=16&&!(y>=174&&y<174+gate&&((g.level&1==1&&x>=248)||(g.level&1==0&&x<8))){return if (x/4+y)%5==0{0}else{5};}
 if (16..20).contains(&y) {return if (x/4+y)%5==0{0}else{5};}
 if y<10 {if text(x,y,0,0,&number(g.score)){return 5}if text(x,y,104,0,&[b'0'+g.lives]){return 6}if text(x,y,128,0,&number(g.level)){return 2}for (i,c) in [b'C',b'L',b'S'].iter().enumerate(){if g.timers[i]>0&&text(x,y,208+i as i16*16,0,&[*c]){return 6}}}
 if (24..120).contains(&y)&&(16..240).contains(&x){let c=((x-16)/16)as usize;let r=((y-24)/8)as usize;let b=g.board[r*14+c];if b.hp>0&&y%8!=7 {let damage=HP[b.kind as usize]-b.hp;if damage>0&&((x/4+y)%7)<damage as i16{return 0}return INK[b.kind as usize]+1;}}
 let dx=(x-g.paddle).abs()as i32;let dy=(y-180)as i32;let end=(dx-(g.width as i32/2-6)).max(0);if end*end+dy*dy<=36{return 6}
 for b in &g.balls {if b.live {let bx=(b.x/Q)as i16;let by=(b.y/Q)as i16;if (x-bx).abs()<=2&&(y-by).abs()<=2{return 5}}}
 for d in &g.drops {if d.live&&text(x,y,d.x-4,d.y,b"MCLES".get(d.kind as usize..d.kind as usize+1).unwrap_or(b"S")){return [7,6,1,5,2][d.kind as usize]}}
 if g.phase==Phase::Ready {if text(x,y,88,132,b"READY")||text(x,y,48,144,b"PLAYER ONE"){return 5}}
 if g.phase==Phase::Over&&text(x,y,56,138,b"GAME OVER"){return 5}0
}
#[cfg(test)]mod tests{use super::*;#[test]fn pages(){let mut g=Game::new();let mut a=[0;6144];let mut b=[0;6144];let mut p=Page::default();let mut q=Page::default();p.draw(&g,&mut a);q.draw(&g,&mut b);assert_eq!(a,b);g.damage(0);p.draw(&g,&mut a);q.draw(&g,&mut b);assert_eq!(a,b);assert!(a.iter().all(|b|b&128!=0&&(b&3)==((b>>2)&3)));}#[test]fn capsule(){let g=Game::new();assert_eq!(pixel(&g,104,174),0);assert_eq!(pixel(&g,128,174),6);}}
