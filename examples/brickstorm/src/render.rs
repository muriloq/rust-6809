//! Two independent page histories; restore complete SG24 bytes in dirty rectangles.
use crate::engine::*;
const INK:[u8;8]=[0,5,1,7,3,6,2,4];
#[derive(Clone,Copy,Default,Debug,PartialEq,Eq)]
struct Rect{x:i16,y:i16,w:i16,h:i16}
impl Rect{const EMPTY:Self=Self{x:0,y:0,w:0,h:0};fn new(x:i16,y:i16,w:i16,h:i16)->Self{Self{x,y,w,h}}}
pub struct Page{revision:u16,old:[u8;168],objects:[Rect;8],hud:(u32,u32,u8,u8),phase:Phase,level:u32,initialized:bool,pub restored_bytes:u16}
impl Default for Page{fn default()->Self{Self::new()}}
impl Page{
 pub const fn new()->Self{Self{revision:0,old:[0;168],objects:[Rect::EMPTY;8],hud:(0,0,0,0),phase:Phase::Ready,level:0,initialized:false,restored_bytes:0}}
 pub fn draw(&mut self,g:&Game,bytes:&mut[u8]){
 assert_eq!(bytes.len(),6144);self.restored_bytes=0;
 let mut objects=[Rect::EMPTY;8];objects[0]=Rect::new(g.paddle-g.width/2-4,174,g.width+8,13);
 for(i,b)in g.balls.iter().enumerate(){if b.live {objects[i+1]=ball_rect(b);}}
 for(i,d)in g.drops.iter().enumerate(){if d.live{objects[i+4]=Rect::new(d.x-4,d.y,12,10);}}
 let effects=(g.timers[0]>0)as u8|((g.timers[1]>0)as u8)<<1|((g.timers[2]>0)as u8)<<2;
 let hud=(g.score,g.level,g.lives,effects);
 if self.initialized&&self.level==g.level&&self.revision==g.revision&&self.hud==hud&&same_label(self.phase,g.phase)&&self.objects==objects{return}
 if !self.initialized||g.level!=self.level {
 self.restore(g,bytes,Rect::new(0,0,256,192));
 }else{
 for i in 0..8 {if self.objects[i]!=objects[i]{self.restore(g,bytes,self.objects[i]);self.restore(g,bytes,objects[i]);}}
 if self.revision!=g.revision {for i in 0..168 {if self.old[i]!=brick_code(g,i){self.restore(g,bytes,Rect::new(16+(i%14)as i16*16,24+(i/14)as i16*8,16,8));}}}
 if hud!=self.hud {self.restore(g,bytes,Rect::new(0,0,256,10));}
 if !same_label(self.phase,g.phase) {self.restore(g,bytes,Rect::new(40,132,176,22));self.restore(g,bytes,Rect::new(0,174,8,12));self.restore(g,bytes,Rect::new(248,174,8,12));}
 }
 // All moving objects are redrawn, including unchanged objects crossed by a restore.
 paddle(bytes,g.paddle,g.width);
 for b in &g.balls{if b.live{let r=ball_rect(b);for y in r.y..r.y+4{dot(bytes,r.x,y,5);}}}
 for d in &g.drops{if d.live{text(bytes,d.x-4,d.y,&[b"MCLES"[d.kind as usize]],[7,6,1,5,2][d.kind as usize]);}}
 if !self.initialized||hud!=self.hud {text(bytes,0,0,&number(g.score),5);text(bytes,104,0,&[b'0'+g.lives],6);text(bytes,128,0,&number(g.level),2);for(i,c)in b"CLS".iter().enumerate(){if effects&(1<<i)!=0{text(bytes,208+i as i16*16,0,&[*c],6);}}}
 // Labels can be crossed by balls and drops, so reapply their sparse pixels.
 if matches!(g.phase,Phase::Stage(_)){text(bytes,88,132,b"STAGE",5);let digits=number(g.level);let start=digits.iter().position(|&d|d!=b'0').unwrap_or(5);text(bytes,128-(6-start)as i16*8,144,&digits[start..],5);}
 if g.phase==Phase::Ready{text(bytes,88,132,b"READY",5);text(bytes,48,144,b"PLAYER ONE",5);}
 if g.phase==Phase::Over{text(bytes,56,138,b"GAME OVER",5);}
 if !self.initialized||self.revision!=g.revision{for i in 0..168{self.old[i]=brick_code(g,i);}}self.revision=g.revision;
 self.objects=objects;self.hud=hud;self.phase=g.phase;self.level=g.level;self.initialized=true;
 }
 fn restore(&mut self,g:&Game,b:&mut[u8],r:Rect){if r.w<=0||r.h<=0{return}let x0=r.x.max(0)/8;let x1=((r.x+r.w+7)/8).clamp(0,32);for y in r.y.max(0)..(r.y+r.h).min(192){if x0>=1&&x1<=31&&y>=120 {let start=y as usize*32+x0 as usize;let end=y as usize*32+x1 as usize;b[start..end].fill(128);self.restored_bytes+=(x1-x0)as u16;}else{for x in x0..x1{b[y as usize*32+x as usize]=background(g,x,y);self.restored_bytes+=1;}}}}
}
// One SG24 column, exactly four scanlines, independent of the center's subpixel phase.
fn same_label(a:Phase,b:Phase)->bool{a==b||matches!((a,b),(Phase::Stage(_),Phase::Stage(_)))}
fn ball_rect(b:&Ball)->Rect{Rect::new((((b.x/Q)as i16-2)/4)*4,(b.y/Q)as i16-2,4,4)}
fn brick_code(g:&Game,i:usize)->u8{g.board[i].kind<<4|g.board[i].hp|if g.bonus[i]!=0{128}else{0}}
fn background(g:&Game,pair:i16,y:i16)->u8{
 if (16..20).contains(&y)||(y>=16&&(pair==0||pair==31)){
 let gate=match g.phase{Phase::Gate(n)=>n as i16/2,Phase::Exit=>12,_=>0};
 if y>=174&&y<174+gate&&((g.level&1==1&&pair==31)||(g.level&1==0&&pair==0)){return 128}
 let phase=(pair*2+y)%5;return 0xc0|if phase==0{0}else{10}|if phase==4{0}else{5};
 }
 if (24..120).contains(&y)&&(2..30).contains(&pair){
 let i=((y-24)/8*14+(pair-2)/2)as usize;let b=g.board[i];let bonus=g.bonus[i]!=0;if b.hp!=0&&(y%8!=7||bonus) {let damage=HP[b.kind as usize]-b.hp;let phase=(pair*2+y)%7;return 0x80|((if bonus{(y&7)as u8}else{INK[b.kind as usize]})<<4)|if phase<damage as i16{0}else{10}|if (phase+1)%7<damage as i16{0}else{5};}}
 128
}
fn dot(b:&mut[u8],x:i16,y:i16,color:u8){if !(0..256).contains(&x)||!(0..192).contains(&y){return}let off=y as usize*32+(x/8)as usize;let mask=if x&4==0{10}else{5};b[off]=0x80|((color-1)<<4)|(b[off]&15)|mask;}
fn span(b:&mut[u8],left:i16,right:i16,y:i16,color:u8){
 if !(0..192).contains(&y){return}let first=(left.max(0)+3)/4;let last=right.min(255)/4;if first>last||right<0{return}
 let row=y as usize*32;let start=(first/2)as usize;let end=(last/2)as usize;let ink=0x80|((color-1)<<4);
 if start==end{let mask=(if first&1==0{10}else{0})|(if last&1!=0{5}else{0});let mask=if first==last{if first&1==0{10}else{5}}else{mask};b[row+start]=ink|(b[row+start]&15)|mask;return}
 b[row+start]=ink|(b[row+start]&15)|if first&1==0{15}else{5};
 for byte in &mut b[row+start+1..row+end]{*byte=ink|15;}
 b[row+end]=ink|(b[row+end]&15)|if last&1==0{10}else{15};
}
// Radius-six circle scanline extents, no per-pixel squared distance.
const CAPSULE:[i16;13]=[0,3,4,5,5,5,6,5,5,5,4,3,0];
fn paddle(b:&mut[u8],x:i16,width:i16){for(row,radius)in CAPSULE.iter().enumerate(){let extent=width/2-6+radius;span(b,x-extent+1,x+extent-1,174+row as i16,6);}}
fn text(b:&mut[u8],x:i16,y:i16,s:&[u8],color:u8){for(i,&c)in s.iter().enumerate(){let glyph=glyph(c);for(row,&bits)in glyph.iter().enumerate(){for col in 0..3{if bits&(4>>col)!=0{dot(b,x+i as i16*16+col*4,y+row as i16*2,color);dot(b,x+i as i16*16+col*4,y+row as i16*2+1,color);}}}}}
fn glyph(c:u8)->[u8;5] {match c {
b'A'=>[2,5,7,5,5],b'B'=>[6,5,6,5,6],b'C'=>[3,4,4,4,3],b'D'=>[6,5,5,5,6],b'E'=>[7,4,6,4,7],b'F'=>[7,4,6,4,4],b'G'=>[3,4,5,5,3],b'H'=>[5,5,7,5,5],b'I'=>[7,2,2,2,7],b'K'=>[5,5,6,5,5],b'L'=>[4,4,4,4,7],b'M'=>[5,7,7,5,5],b'N'=>[5,7,7,7,5],b'O'=>[2,5,5,5,2],b'P'=>[6,5,6,4,4],b'R'=>[6,5,6,5,5],b'S'=>[3,4,2,1,6],b'T'=>[7,2,2,2,2],b'U'=>[5,5,5,5,7],b'V'=>[5,5,5,5,2],b'Y'=>[5,5,2,2,2],b'0'=>[7,5,5,5,7],b'1'=>[2,6,2,2,7],b'2'=>[6,1,7,4,7],b'3'=>[6,1,3,1,6],b'4'=>[5,5,7,1,1],b'5'=>[7,4,6,1,6],b'6'=>[3,4,7,5,7],b'7'=>[7,1,2,2,2],b'8'=>[7,5,7,5,7],b'9'=>[7,5,7,1,6],_=>[0;5]}}
fn number(mut n:u32)->[u8;6] {let mut out=[b'0';6];for d in out.iter_mut().rev(){*d+= (n%10)as u8;n/=10;}out}
#[cfg(test)]mod tests{
use super::*;
fn full(g:&Game)->[u8;6144]{let mut b=[0;6144];Page::new().draw(g,&mut b);b}
#[test]fn alternating_pages_match_full_redraw(){let mut g=Game::new();let mut pages=[Page::new(),Page::new()];let mut buffers=[[0;6144];2];for tick in 0..240 {if tick==2{g.pickup(0)}if tick==5{g.pickup(2)}if tick==9{g.damage(0)}if tick==15{g.pickup(1)}if tick==30{g.phase=Phase::Gate(0)}if tick==90{g.phase=Phase::Over}g.step(Input{left:tick%20<10,right:tick%20>=10,fire:tick==1});let i=tick%2;pages[i].draw(&g,&mut buffers[i]);assert_eq!(buffers[i],full(&g),"frame {tick}");assert!(buffers[i].iter().all(|b|b&128!=0&&(b&3)==((b>>2)&3)));}}
#[test]fn stationary_frame_restores_nothing(){let g=Game::new();let mut p=Page::new();let mut b=[0;6144];p.draw(&g,&mut b);p.draw(&g,&mut b);assert_eq!(p.restored_bytes,0);}
#[test]fn damage_both_pages(){let mut g=Game::new();let mut p=[Page::new(),Page::new()];let mut b=[[0;6144];2];for i in 0..2{p[i].draw(&g,&mut b[i]);}for i in 0..168 {g.damage(i);}for i in 0..2{p[i].draw(&g,&mut b[i]);assert_eq!(b[i],full(&g));}}
#[test]fn ball_is_one_column_four_scanlines_at_every_phase(){for x in 16*Q..24*Q {let b=Ball{x,y:150*Q+127,live:true,..Ball::default()};let r=ball_rect(&b);let mut pixels=[128;6144];for y in r.y..r.y+4{dot(&mut pixels,r.x,y,5);}let mut count=0;for y in 0..192{for col in 0..64{let byte=pixels[y*32+col/2];let on=byte&if col&1==0{8}else{4}!=0;if on{count+=1;assert!((r.y..r.y+4).contains(&(y as i16)));assert_eq!(col as i16,r.x/4);}}}assert_eq!(count,4);}}
#[test]fn paddle_has_no_single_pixel_tips(){let mut b=[128;6144];paddle(&mut b,128,48);for x in [104,152]{assert_eq!(b[180*32+x/8]&if x&4==0{10}else{5},0);}assert_ne!(b[180*32+108/8]&5,0);}

#[test]fn rainbow_bonus_has_eight_distinct_scanline_colors(){let mut g=Game::new();g.board[0]=Brick{kind:0,hp:1};g.bonus[0]=1;let b=full(&g);let mut colors=0u16;for y in 24..32 {let v=b[y*32+2];assert_ne!(v&15,0);colors|=1<<((v>>4)&7);}assert_eq!(colors,255);}

}
