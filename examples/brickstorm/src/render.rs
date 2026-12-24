//! Two independent page histories; restore complete SG24 bytes in dirty rectangles.
use crate::engine::*;
const INK:[u8;8]=[0,5,1,7,3,6,2,4];
#[derive(Clone,Copy,Default,Debug,PartialEq,Eq)]
struct Rect{x:i16,y:i16,w:i16,h:i16}
impl Rect{const EMPTY:Self=Self{x:0,y:0,w:0,h:0};fn new(x:i16,y:i16,w:i16,h:i16)->Self{Self{x,y,w,h}} fn touches(self,b:Self)->bool{self.w>0&&self.h>0&&b.w>0&&b.h>0&&(self.x&!7)<((b.x+b.w+7)&!7)&&((self.x+self.w+7)&!7)>(b.x&!7)&&self.y<b.y+b.h&&self.y+self.h>b.y}}
pub struct Page{revision:u16,old:[u8;168],objects:[Rect;8],hud:(u32,u32,u8,u8),phase:Phase,level:u32,initialized:bool,pub restored_bytes:u16}
impl Default for Page{fn default()->Self{Self::new()}}
impl Page{
 pub const fn new()->Self{Self{revision:0,old:[0;168],objects:[Rect::EMPTY;8],hud:(0,0,0,0),phase:Phase::Ready,level:0,initialized:false,restored_bytes:0}}
 #[cfg(not(target_os="decb"))]
 pub fn draw(&mut self,g:&Game,bytes:&mut[u8]){self.draw_with_assets(g,bytes,&mut crate::sprites::Assets::new());}
 pub(crate) fn draw_with_assets(&mut self,g:&Game,bytes:&mut[u8],assets:&mut crate::sprites::Assets){
 assert_eq!(bytes.len(),6144);self.restored_bytes=0;
 let mut objects=[Rect::EMPTY;8];objects[0]=Rect::new(g.paddle-g.width/2-4,174,g.width+8,13);
 for(i,b)in g.balls.iter().enumerate(){if b.live {objects[i+1]=ball_rect(b);}}
 for(i,d)in g.drops.iter().enumerate(){if d.live{objects[i+4]=Rect::new(d.x-4,d.y,12,10);}}
 let effects=(g.timers[0]>0)as u8|((g.timers[1]>0)as u8)<<1|((g.timers[2]>0)as u8)<<2;
 let hud=(g.score,g.level,g.lives,effects);
 if self.initialized&&self.level==g.level&&self.revision==g.revision&&self.hud==hud&&same_label(self.phase,g.phase)&&gate(self.phase)==gate(g.phase)&&self.objects==objects{return}
 let full=!self.initialized||g.level!=self.level;let dense=objects[0]!=self.objects[0]||objects[2].w!=0||objects[3].w!=0||objects[5].w!=0||objects[6].w!=0||objects[7].w!=0;let mut repaint=if dense{255u8}else{0u8};let mut overlaps=[0u8;8];if !dense{for i in 0..8{if objects[i].w==0{continue}for j in i+1..8{if objects[j].w!=0&&objects[i].touches(objects[j]){overlaps[i]|=1<<j;overlaps[j]|=1<<i;}}}}
 if full {repaint=255;
 bytes.fill(128);self.restored_bytes=6144;
 for y in 16..192{bytes[y*32]=background(g,0,y as i16);bytes[y*32+31]=background(g,31,y as i16);}
 for y in 16..20{for pair in 1..31{bytes[y*32+pair]=background(g,pair as i16,y as i16);}}
 for i in 0..168{draw_brick(g,i,bytes);}
 }else{
 for i in 0..8 {if self.objects[i]!=objects[i]{repaint|=1<<i;if !dense{for j in 0..8{if objects[j].touches(self.objects[i])||overlaps[i]&(1<<j)!=0{repaint|=1<<j;}}}self.restore(g,bytes,self.objects[i]);self.restore(g,bytes,objects[i]);}}
 if self.revision!=g.revision {for i in 0..168 {if self.old[i]!=brick_code(g,i){let r=Rect::new(16+(i%14)as i16*16,24+(i/14)as i16*8,16,8);if !dense{for j in 0..8{if objects[j].touches(r){repaint|=1<<j;}}}draw_brick(g,i,bytes);self.restored_bytes+=16;}}}
 if g.score!=self.hud.0{self.restore(g,bytes,Rect::new(0,0,96,10));}
 if g.lives!=self.hud.2{self.restore(g,bytes,Rect::new(104,0,16,10));}
 if g.level!=self.hud.1{self.restore(g,bytes,Rect::new(128,0,64,10));}
 if effects!=self.hud.3{self.restore(g,bytes,Rect::new(208,0,48,10));}
 if !same_label(self.phase,g.phase){let r=Rect::new(40,132,176,22);if !dense{for j in 0..8{if objects[j].touches(r){repaint|=1<<j;}}}self.restore(g,bytes,r);}
 if gate(self.phase)!=gate(g.phase){self.restore(g,bytes,Rect::new(0,174,8,12));self.restore(g,bytes,Rect::new(248,174,8,12));for j in 0..8{if objects[j].x<8||objects[j].x+objects[j].w>248{repaint|=1<<j;}}}
 }
 // Close overlapping color-pair dependencies before repainting in stable order.
 if !dense{loop{let old=repaint;for i in 0..8{if repaint&(1<<i)!=0{repaint|=overlaps[i];}}if old==repaint{break}}}

 #[cfg(feature="procedural-sprites")]
 {let _=assets; if repaint&1!=0{paddle(bytes,g.paddle,g.width);}
 for(i,b)in g.balls.iter().enumerate(){if b.live&&repaint&(1<<(i+1))!=0{let r=ball_rect(b);ball(bytes,r.x,r.y);}}}
 #[cfg(not(feature="procedural-sprites"))]
 {
 let direct=cfg!(feature="direct-sprites")&&!cfg!(any(feature="asm-sprites",feature="compiled-sprites",feature="rust-sprites",feature="hybrid-sprites"));
 if direct{if repaint&1!=0{crate::compiled_sprites::draw_paddle(bytes,g.paddle,g.width);}for(i,b)in g.balls.iter().enumerate(){if b.live&&repaint&(1<<(i+1))!=0{let r=ball_rect(b);crate::compiled_sprites::draw_ball(bytes,r.x,r.y);}}}else{
 let hybrid=cfg!(feature="hybrid-sprites")&&!cfg!(any(feature="asm-sprites",feature="compiled-sprites",feature="rust-sprites"));
 let backend=if cfg!(feature="asm-sprites"){crate::bitmap::Backend::InlineAsm}else if cfg!(feature="compiled-sprites"){crate::bitmap::Backend::CompiledRust}else{crate::bitmap::Backend::Rust};
 let mut surface=crate::bitmap::Surface::new(bytes,32,192,32).unwrap();
 if repaint&1!=0{if hybrid{assets.paddle_adaptive(&mut surface,g.paddle,g.width);}else{assets.paddle(&mut surface,g.paddle,g.width,backend);}}
 for(i,b)in g.balls.iter().enumerate(){if b.live&&repaint&(1<<(i+1))!=0{let r=ball_rect(b);if hybrid{crate::sprites::Assets::ball_compiled(&mut surface,r.x,r.y);}else{crate::sprites::Assets::ball(&mut surface,r.x,r.y,backend);}}}
 }}

 for(i,d)in g.drops.iter().enumerate(){if d.live&&repaint&(1<<(i+4))!=0{text(bytes,d.x-4,d.y,&[b"MCLES"[d.kind as usize]],[7,6,1,5,2][d.kind as usize]);}}
 if full||g.score!=self.hud.0{text(bytes,0,0,&number(g.score),5);}if full||g.lives!=self.hud.2{text(bytes,104,0,&[b'0'+g.lives],6);}if full||g.level!=self.hud.1{text(bytes,128,0,&number(g.level)[2..],2);}if full||effects!=self.hud.3||g.level!=self.hud.1{for(i,c)in b"CLS".iter().enumerate(){if effects&(1<<i)!=0{text(bytes,208+i as i16*16,0,&[*c],6);}}}
 // Labels can be crossed by balls and drops, so reapply their sparse pixels.
 if matches!(g.phase,Phase::Stage(_)){text(bytes,88,132,b"STAGE",5);let digits=number(g.level);let start=digits.iter().position(|&d|d!=b'0').unwrap_or(5);text(bytes,128-(6-start)as i16*8,144,&digits[start..],5);}
 if g.phase==Phase::Ready{text(bytes,88,132,b"READY",5);text(bytes,48,144,b"PLAYER ONE",5);}
 if g.phase==Phase::Over{text(bytes,56,138,b"GAME OVER",5);}
 if !self.initialized||self.revision!=g.revision{for i in 0..168{self.old[i]=brick_code(g,i);}}self.revision=g.revision;
 self.objects=objects;self.hud=hud;self.phase=g.phase;self.level=g.level;self.initialized=true;
 }
 fn restore(&mut self,g:&Game,b:&mut[u8],r:Rect){
  if r.w<=0||r.h<=0{return}
  let x0=r.x.max(0)/8;let x1=((r.x+r.w+7)/8).clamp(0,32);
  // Restore the complete sixteen-scanline ball footprint in byte spans.
  if r.w==16&&r.h==16&&r.y>=120&&r.y<=176&&x0>=1&&x1<=31&&x1-x0<=3{
   let at=r.y as usize*32+x0 as usize;
   let dst=&mut b[at..at+483];
   macro_rules! clear{($i:expr)=>{dst[$i]=128;dst[$i+1]=128;}}
   clear!(0);
   clear!(32);
   clear!(64);
   clear!(96);
   clear!(128);
   clear!(160);
   clear!(192);
   clear!(224);
   clear!(256);
   clear!(288);
   clear!(320);
   clear!(352);
   clear!(384);
   clear!(416);
   clear!(448);
   clear!(480);
   if x1-x0==3{dst[2]=128;dst[34]=128;dst[66]=128;dst[98]=128;dst[130]=128;dst[162]=128;dst[194]=128;dst[226]=128;dst[258]=128;dst[290]=128;dst[322]=128;dst[354]=128;dst[386]=128;dst[418]=128;dst[450]=128;dst[482]=128;}
   self.restored_bytes+=16*(x1-x0)as u16;return
  }
  for y in r.y.max(0)..(r.y+r.h).min(192){
   if x0>=1&&x1<=31&&y>=120{
    let start=y as usize*32+x0 as usize;let end=y as usize*32+x1 as usize;
    match &mut b[start..end]{[one]=>*one=128,[one,two]=>{*one=128;*two=128;},row=>row.fill(128)}
    self.restored_bytes+=(x1-x0)as u16;
   }else{for x in x0..x1{b[y as usize*32+x as usize]=background(g,x,y);self.restored_bytes+=1;}}
  }
 }

}
// Four SG24 columns by sixteen scanlines, independent of subpixel phase.
fn same_label(a:Phase,b:Phase)->bool{a==b||matches!((a,b),(Phase::Stage(_),Phase::Stage(_))|(Phase::Gate(_),Phase::Gate(_)))}
fn gate(p:Phase)->u8{match p{Phase::Gate(n)=>n/2,Phase::Exit=>12,_=>0}}
fn ball_rect(b:&Ball)->Rect{
 // Live ball coordinates are bounded to 0..256 physical pixels. Q8 integer
 // parts are byte 2, avoiding signed 32-bit divides/shifts on the 6809.
 let x=b.x.to_be_bytes()[2]as i16;let y=b.y.to_be_bytes()[2]as i16;
 // Quantize only presentation; swept collision checks retain Q8 precision.
 // Anchor the grid to the ready pose (128,166), rounding to the nearest cell.
 // Clamp to complete cells inside the walls so quantization cannot cover them.
 let center_x=((x+2)&!3).clamp(16,240);
 let center_y=((y&!3)+2).max(30);
 Rect::new(center_x-8,center_y-8,16,16)
}
fn brick_code(g:&Game,i:usize)->u8{g.board[i].kind<<4|g.board[i].hp|if g.bonus[i]!=0{128}else{0}}

const fn mods(n:u8)->[u8;256]{let mut a=[0;256];let mut i=0;while i<256{a[i]=(i%n as usize)as u8;i+=1;}a}
const MOD5:[u8;256]=mods(5);const MOD7:[u8;256]=mods(7);
const fn templates()->[[[u8;7];5];8]{let mut a=[[[0;7];5];8];let mut ink=0;while ink<8{let mut damage=0;while damage<5{let mut phase=0;while phase<7{a[ink][damage][phase]=0x80|((ink as u8)<<4)|if phase<damage{0}else{10}|if (phase+1)%7<damage{0}else{5};phase+=1;}damage+=1;}ink+=1;}a}
const BRICK:[[[u8;7];5];8]=templates();
fn draw_brick(g:&Game,i:usize,b:&mut[u8]){let brick=g.board[i];let top=24+(i/14)*8;let pair=2+(i%14)*2;let damage=if brick.hp==0{0}else{(HP[brick.kind as usize]-brick.hp)as usize};for y in top..top+8{let ink=if g.bonus[i]!=0{y&7}else{INK[brick.kind as usize]as usize};for x in pair..pair+2{b[y*32+x]=if brick.hp==0||(y&7==7&&g.bonus[i]==0){128}else{BRICK[ink][damage][MOD7[x*2+y]as usize]};}}}

fn background(g:&Game,pair:i16,y:i16)->u8{
 if (16..20).contains(&y)||(y>=16&&(pair==0||pair==31)){
 let gate=match g.phase{Phase::Gate(n)=>n as i16/2,Phase::Exit=>12,_=>0};
 if y>=174&&y<174+gate&&((g.level&1==1&&pair==31)||(g.level&1==0&&pair==0)){return 128}
 let phase=MOD5[(pair*2+y)as usize];return 0xc0|if phase==0{0}else{10}|if phase==4{0}else{5};
 }
 if (24..120).contains(&y)&&(2..30).contains(&pair){
 let i=(((y as u16-24)>>3)*14+((pair as u16-2)>>1))as usize;let b=g.board[i];let bonus=g.bonus[i]!=0;if b.hp!=0&&(y%8!=7||bonus){let damage=HP[b.kind as usize]-b.hp;let ink=if bonus{(y&7)as usize}else{INK[b.kind as usize]as usize};return BRICK[ink][damage as usize][MOD7[(pair*2+y)as usize]as usize];}}

 128
}
// Rounded white ball: four SG24 columns by sixteen physical scanlines.
pub(crate) const BALL_ROWS:[u8;16]=[6,15,15,15,15,15,15,15,15,15,15,15,15,15,15,6];
pub(crate) const BALL_PACKED:[[u8;2];16]=[
 [0xc5,0xca],
 [0xcf,0xcf],
 [0xcf,0xcf],
 [0xcf,0xcf],
 [0xcf,0xcf],
 [0xcf,0xcf],
 [0xcf,0xcf],
 [0xcf,0xcf],
 [0xcf,0xcf],
 [0xcf,0xcf],
 [0xcf,0xcf],
 [0xcf,0xcf],
 [0xcf,0xcf],
 [0xcf,0xcf],
 [0xcf,0xcf],
 [0xc5,0xca],
];
fn ball(bytes:&mut[u8],left:i16,top:i16){
 for(row,&bits)in BALL_ROWS.iter().enumerate(){for column in 0..4{
  let x=left+column*4;let y=top+row as i16;
  if !(0..256).contains(&x)||!(0..192).contains(&y){continue}
  let at=y as usize*32+x as usize/8;let mask=if x&4==0{10}else{5};
  let pixel=if bits&(8>>column)!=0{mask}else{0};
  bytes[at]=0xc0|(bytes[at]&15&!mask)|pixel;
 }}
}
pub(crate) fn compiled_ball(bytes:&mut[u8],left:i16,top:i16){
 if left<0||left>240||top<0||top>176{ball(bytes,left,top);return}
 let at=top as usize*32+(left as usize>>3);
 if left&4==0{
  let dst=&mut bytes[at..at+482];
  macro_rules! row{($i:expr,$a:expr,$b:expr)=>{dst[$i]=$a;dst[$i+1]=$b;}}
  row!(0,0xc5,0xca);
  row!(32,0xcf,0xcf);
  row!(64,0xcf,0xcf);
  row!(96,0xcf,0xcf);
  row!(128,0xcf,0xcf);
  row!(160,0xcf,0xcf);
  row!(192,0xcf,0xcf);
  row!(224,0xcf,0xcf);
  row!(256,0xcf,0xcf);
  row!(288,0xcf,0xcf);
  row!(320,0xcf,0xcf);
  row!(352,0xcf,0xcf);
  row!(384,0xcf,0xcf);
  row!(416,0xcf,0xcf);
  row!(448,0xcf,0xcf);
  row!(480,0xc5,0xca);
 }else{
  let dst=&mut bytes[at..at+483];
  macro_rules! row{($i:expr,$a:expr,$b:expr,$c:expr)=>{dst[$i]=(dst[$i]&10)|$a;dst[$i+1]=$b;dst[$i+2]=(dst[$i+2]&5)|$c;}}
  row!(0,0xc0,0xcf,0xc0);
  row!(32,0xc5,0xcf,0xca);
  row!(64,0xc5,0xcf,0xca);
  row!(96,0xc5,0xcf,0xca);
  row!(128,0xc5,0xcf,0xca);
  row!(160,0xc5,0xcf,0xca);
  row!(192,0xc5,0xcf,0xca);
  row!(224,0xc5,0xcf,0xca);
  row!(256,0xc5,0xcf,0xca);
  row!(288,0xc5,0xcf,0xca);
  row!(320,0xc5,0xcf,0xca);
  row!(352,0xc5,0xcf,0xca);
  row!(384,0xc5,0xcf,0xca);
  row!(416,0xc5,0xcf,0xca);
  row!(448,0xc5,0xcf,0xca);
  row!(480,0xc0,0xcf,0xc0);
 }
}

fn dot(b:&mut[u8],x:i16,y:i16,color:u8){if !(0..256).contains(&x)||!(0..192).contains(&y){return}let off=y as usize*32+(x/8)as usize;let mask=if x&4==0{10}else{5};b[off]=0x80|((color-1)<<4)|(b[off]&15)|mask;}
// Reference colors: orange/red caps, cyan tips, a white highlight, and
// white/black dithering for silver (SG24 has no gray color).
const CAPSULE:[i16;13]=[0,3,4,5,5,5,6,5,5,5,4,3,0];
const CAP_INK:[u8;13]=[3,7,7,4,7,7,3,3,3,7,3,3,3];
const METAL:[u8;13]=[0,15,15,15,10,5,10,5,10,5,10,0,0];
pub(crate) fn paddle_paint(row:usize,relative:i16,width:i16,shape:u8)->(u8,u8){
 let mut bits=0;let mut ink=CAP_INK[row];
 for column in 0..2{
  let mask=if column==0{10}else{5};if shape&mask==0{continue}
  let sample=relative+column*4+2;let distance=sample.min(width-sample);
  if (12..16).contains(&distance){continue}
  if distance>=16{
   ink=4;let phase=if distance&4==0{10}else{5};if METAL[row]&phase!=0{bits|=mask;}
  }else{ink=if row==6{5}else{CAP_INK[row]};bits|=mask;}
 }
 (0x80|(ink<<4)|bits,15&!shape)
}
pub(crate) fn paddle(b:&mut[u8],x:i16,width:i16){
 let left=x-width/2;
 for(row,radius)in CAPSULE.iter().enumerate(){
  let extent=width/2-6+radius;
  let first=((x-extent-1).max(0)+3)/4;let last=(x+extent-3).min(255)/4;
  if first>last||x+extent-3<0{continue}
  for pair in first/2..=last/2{
   let shape=if pair*2>=first&&pair*2<=last{10}else{0}|if pair*2+1>=first&&pair*2+1<=last{5}else{0};
   let(pixel,preserve)=paddle_paint(row,pair*8-left,width,shape);
   let at=(174+row)*32+pair as usize;b[at]=(b[at]&preserve)|pixel;
  }
 }
}
fn text(b:&mut[u8],x:i16,y:i16,s:&[u8],color:u8){for(i,&c)in s.iter().enumerate(){let glyph=glyph(c);for(row,&bits)in glyph.iter().enumerate(){for col in 0..3{if bits&(4>>col)!=0{dot(b,x+i as i16*16+col*4,y+row as i16*2,color);dot(b,x+i as i16*16+col*4,y+row as i16*2+1,color);}}}}}
fn glyph(c:u8)->[u8;5] {match c {
b'A'=>[2,5,7,5,5],b'B'=>[6,5,6,5,6],b'C'=>[3,4,4,4,3],b'D'=>[6,5,5,5,6],b'E'=>[7,4,6,4,7],b'F'=>[7,4,6,4,4],b'G'=>[3,4,5,5,3],b'H'=>[5,5,7,5,5],b'I'=>[7,2,2,2,7],b'K'=>[5,5,6,5,5],b'L'=>[4,4,4,4,7],b'M'=>[5,7,7,5,5],b'N'=>[5,7,7,7,5],b'O'=>[2,5,5,5,2],b'P'=>[6,5,6,4,4],b'R'=>[6,5,6,5,5],b'S'=>[3,4,2,1,6],b'T'=>[7,2,2,2,2],b'U'=>[5,5,5,5,7],b'V'=>[5,5,5,5,2],b'Y'=>[5,5,2,2,2],b'0'=>[7,5,5,5,7],b'1'=>[2,6,2,2,7],b'2'=>[6,1,7,4,7],b'3'=>[6,1,3,1,6],b'4'=>[5,5,7,1,1],b'5'=>[7,4,6,1,6],b'6'=>[3,4,7,5,7],b'7'=>[7,1,2,2,2],b'8'=>[7,5,7,5,7],b'9'=>[7,5,7,1,6],_=>[0;5]}}
fn number(mut n:u32)->[u8;6]{if n>=1_000_000{n%=1_000_000;}let mut out=[b'0';6];for(i,power)in [100000,10000,1000,100,10,1].into_iter().enumerate(){while n>=power{n-=power;out[i]+=1;}}out}
#[cfg(test)]mod tests{
use super::*;
fn full(g:&Game)->[u8;6144]{let mut b=[0;6144];Page::new().draw(g,&mut b);b}
#[test]fn alternating_pages_match_full_redraw(){let mut g=Game::new();let mut pages=[Page::new(),Page::new()];let mut buffers=[[0;6144];2];for tick in 0..240 {if tick==2{g.pickup(0)}if tick==5{g.pickup(2)}if tick==9{g.damage(0)}if tick==15{g.pickup(1)}if tick==30{g.phase=Phase::Gate(0)}if tick==90{g.phase=Phase::Over}g.step(Input{left:tick%20<10,right:tick%20>=10,fire:tick==1});let i=tick%2;pages[i].draw(&g,&mut buffers[i]);let expected=full(&g);assert!(buffers[i]==expected,"frame {tick} first difference {:?}",buffers[i].iter().zip(expected.iter()).position(|(a,b)|a!=b));assert!(buffers[i].iter().all(|b|b&128!=0&&(b&3)==((b>>2)&3)));}}
#[test]fn stationary_frame_restores_nothing(){let g=Game::new();let mut p=Page::new();let mut b=[0;6144];p.draw(&g,&mut b);p.draw(&g,&mut b);assert_eq!(p.restored_bytes,0);}
#[test]fn damage_both_pages(){let mut g=Game::new();let mut p=[Page::new(),Page::new()];let mut b=[[0;6144];2];for i in 0..2{p[i].draw(&g,&mut b[i]);}for i in 0..168 {g.damage(i);}for i in 0..2{p[i].draw(&g,&mut b[i]);assert_eq!(b[i],full(&g));}}
#[test]fn ball_has_rounded_caps_at_four_by_sixteen_logical_pixels(){
 for x in 16*Q..24*Q{
  let b=Ball{x,y:150*Q+127,live:true,..Ball::default()};let r=ball_rect(&b);
  assert_eq!((r.w,r.h),(16,16));let mut pixels=[128;6144];ball(&mut pixels,r.x,r.y);
  let mut count=0;
  for y in 0..192{for col in 0..64{
   let byte=pixels[y*32+col/2];let on=byte&if col&1==0{8}else{4}!=0;
   let local_x=col as i16-r.x/4;let local_y=y as i16-r.y;
   let inside=(0..4).contains(&local_x)&&(0..16).contains(&local_y);
   let expected=inside&&if local_y==0||local_y==15{local_x==1||local_x==2}else{true};
   assert_eq!(on,expected,"center {x}, cell {col},{y}");count+=on as usize;
  }}assert_eq!(count,60);
 }
}
#[test]fn displayed_ball_moves_on_a_four_by_four_physical_pixel_grid(){
 let mut previous=ball_rect(&Ball{x:12*Q+127,y:12*Q+127,live:true,..Ball::default()});
 for pixel in 13..=244 {
  let current=ball_rect(&Ball{x:pixel*Q+127,y:pixel*Q+127,live:true,..Ball::default()});
  assert!(matches!(current.x-previous.x,0|4));
  assert!(matches!(current.y-previous.y,0|4));
  assert_eq!((current.x-120).rem_euclid(4),0);
  assert_eq!((current.y-158).rem_euclid(4),0);
  assert!((8..=232).contains(&current.x));assert!(current.y>=22);
  previous=current;
 }
 let ready=ball_rect(&Ball{x:128*Q,y:166*Q,live:true,..Ball::default()});
 assert_eq!(ready,Rect::new(120,158,16,16));
}

#[test]fn paddle_tips_span_multiple_scanlines(){let mut b=[128;6144];paddle(&mut b,128,48);for x in [104,148]{for y in [179,180,181]{assert_ne!(b[y*32+x/8]&if x&4==0{10}else{5},0);}}}

#[test]fn paddle_matches_reference_color_regions_and_metal_dither(){
 let mut b=[128;6144];paddle(&mut b,128,48);
 let pixel=|x:usize,y:usize|{let byte=b[y*32+x/8];if byte&if x&4==0{8}else{4}!=0{Some((byte>>4)&7)}else{None}};
 assert_eq!(pixel(112,175),Some(7));assert_eq!(pixel(112,180),Some(5));
 assert_eq!(pixel(112,177),Some(4));assert_eq!(pixel(104,180),Some(5));assert_eq!(pixel(148,180),Some(5));
 assert_eq!(pixel(120,175),Some(4));assert_eq!(pixel(116,180),None);assert_eq!(pixel(136,180),None);
 assert_eq!(pixel(120,178),Some(4));assert_eq!(pixel(124,178),None);
 assert_eq!(pixel(120,179),None);assert_eq!(pixel(124,179),Some(4));
}

#[test]fn paddle_colors_are_mirrored_and_expansion_keeps_the_endcaps(){
 for center in [80i16,84,128,132,176]{
  let normal={let mut b=[128;6144];paddle(&mut b,center,48);b};
  let color=|b:&[u8],x:i16,y:usize|{let v=b[y*32+x as usize/8];if v&if x&4==0{8}else{4}!=0{8|((v>>4)&7)}else{0}};
  for width in [48i16,56,64,72,80]{
   let mut b=[128;6144];paddle(&mut b,center,width);let left=center-width/2;
   for y in 174..187{for col in 0..width/4{
    assert_eq!(color(&b,left+col*4,y),color(&b,left+width-4-col*4,y),"mirror {center} {width} {col} {y}");
   }for edge in 0..4{
    assert_eq!(color(&b,left+edge*4,y),color(&normal,center-24+edge*4,y),"left edge {width} {edge} {y}");
    assert_eq!(color(&b,left+width-4-edge*4,y),color(&normal,center+20-edge*4,y),"right edge {width} {edge} {y}");
   }}
  }
 }
}

#[test]fn rainbow_bonus_has_eight_distinct_scanline_colors(){let mut g=Game::new();g.board[0]=Brick{kind:0,hp:1};g.bonus[0]=1;let b=full(&g);let mut colors=0u16;for y in 24..32 {let v=b[y*32+2];assert_ne!(v&15,0);colors|=1<<((v>>4)&7);}assert_eq!(colors,255);}

#[test]fn templates_match_independent_sg24_reference(){let mut g=Game::new();for kind in 0..8{for hp in 1..=HP[kind as usize]{for bonus in [0,1]{g.board[0]=Brick{kind,hp};g.bonus[0]=bonus;let image=full(&g);for y in 24..32{for x in 2..4{let damage=HP[kind as usize]-hp;let phase=(x*2+y)%7;let ink=if bonus!=0{(y%8)as u8}else{[0,5,1,7,3,6,2,4][kind as usize]};let expected=if y%8==7&&bonus==0{128}else{0x80|(ink<<4)|if phase<damage as usize{0}else{10}|if (phase+1)%7<damage as usize{0}else{5}};assert_eq!(image[y*32+x],expected);}}}}}}
#[test]fn overlapping_objects_match_fresh_pages(){let mut g=Game::new();g.phase=Phase::Play;let mut pages=[Page::new(),Page::new()];let mut b=[[0;6144];2];for t in 0..100{g.width=if t%12<6{48}else{80};g.paddle=128+(t%5)as i16*4;g.score=t as u32*10;for i in 0..3{g.balls[i]=Ball{x:(110+(t+i)%20)as i32*Q,y:(172+(t+i)%10)as i32*Q,vx:Q,vy:-Q,live:true,attached:false};}for i in 0..4{g.drops[i]=Drop{x:112+((t+i)%20)as i16,y:170+((t+i)%5)as i16,kind:i as u8,live:true};}let p=t%2;pages[p].draw(&g,&mut b[p]);let expected=full(&g);assert!(b[p]==expected,"overlap frame {t}");}}

#[test]fn packed_sprites_match_procedures_for_every_pose_alignment_and_exit(){let mut assets=crate::sprites::Assets::new();for width in (48..=80).step_by(4){for x in -48..=304{let mut expected=[0u8;6144];for(i,b)in expected.iter_mut().enumerate(){*b=0x80|((i as u8)&127);}paddle(&mut expected,x,width);for backend in [crate::bitmap::Backend::Rust,crate::bitmap::Backend::CompiledRust,crate::bitmap::Backend::InlineAsm]{let mut actual=[0;6144];for(i,b)in actual.iter_mut().enumerate(){*b=0x80|((i as u8)&127);}let mut surface=crate::bitmap::Surface::new(&mut actual,32,192,32).unwrap();assets.paddle(&mut surface,x,width,backend);assert!(actual==expected,"paddle x{x} width{width} {backend:?}");}}}}

#[test]fn ball_backends_match_pixel_reference_including_clipping(){
 for x in (-8..=264).step_by(4){for y in [-16,-8,-4,-1,0,17,158,176,177,184,185,189,190,191,192]{
  let mut original=[0u8;6144];for(i,b)in original.iter_mut().enumerate(){*b=0x80|(i as u8&127);}
  let mut expected=original;ball(&mut expected,x,y);
  let mut actual=original;compiled_ball(&mut actual,x,y);assert!(actual==expected,"direct ball {x},{y}");
  for backend in [crate::bitmap::Backend::Rust,crate::bitmap::Backend::CompiledRust,crate::bitmap::Backend::InlineAsm]{
   let mut actual=original;let mut surface=crate::bitmap::Surface::new(&mut actual,32,192,32).unwrap();
   crate::sprites::Assets::ball(&mut surface,x,y,backend);assert!(actual==expected,"ball {x},{y} {backend:?}");
  }
  let mut actual=original;crate::sprites::Assets::ball_compiled(&mut crate::bitmap::Surface::new(&mut actual,32,192,32).unwrap(),x,y);
  assert!(actual==expected,"hybrid ball {x},{y}");
 }}
}
#[test]fn adaptive_paddle_matches_reference_during_warmup_resize_and_exit(){let mut assets=crate::sprites::Assets::new();for width in (48..=80).step_by(4){for x in -48..=304{let mut expected=[128;6144];paddle(&mut expected,x,width);let mut actual=[128;6144];assets.paddle_adaptive(&mut crate::bitmap::Surface::new(&mut actual,32,192,32).unwrap(),x,width);assert!(actual==expected,"adaptive paddle x{x} width{width}");}}}

#[test]fn direct_compiled_paddles_match_reference_at_every_pose_and_alignment(){for width in (48..=80).step_by(4){for x in -48..=304{let mut expected=[0u8;6144];for(i,b)in expected.iter_mut().enumerate(){*b=0x80|(i as u8&127);}paddle(&mut expected,x,width);let mut actual=[0u8;6144];for(i,b)in actual.iter_mut().enumerate(){*b=0x80|(i as u8&127);}crate::compiled_sprites::draw_paddle(&mut actual,x,width);assert!(actual==expected,"compiled paddle x{x} width{width}");}}}

}
