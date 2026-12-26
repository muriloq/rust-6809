//! Two independent page histories; restore complete SG24 bytes in dirty rectangles.
use crate::engine::*;
const BITS:[u8;8]=[1,2,4,8,16,32,64,128];
const LABEL:Rect=Rect{x:40,y:132,w:176,h:22};
const INK:[u8;8]=[0,5,1,7,3,6,2,4];
#[derive(Clone,Copy,Default,Debug,PartialEq,Eq)]
struct Rect{x:i16,y:i16,w:i16,h:i16}
impl Rect{const EMPTY:Self=Self{x:0,y:0,w:0,h:0};fn new(x:i16,y:i16,w:i16,h:i16)->Self{Self{x,y,w,h}} fn touches(self,b:Self)->bool{self.w>0&&self.h>0&&b.w>0&&b.h>0&&(self.x&!7)<((b.x+b.w+7)&!7)&&((self.x+self.w+7)&!7)>(b.x&!7)&&self.y<b.y+b.h&&self.y+self.h>b.y}}
pub struct Page{revision:u16,old:[u8;168],objects:[Rect;8],digits:[u8;6],hud:(u32,u32,u8,u8),phase:Phase,level:u32,initialized:bool,pub restored_bytes:u16}
impl Default for Page{fn default()->Self{Self::new()}}
impl Page{
 pub const fn new()->Self{Self{revision:0,old:[0;168],objects:[Rect::EMPTY;8],digits:[b'0';6],hud:(0,0,0,0),phase:Phase::Ready,level:0,initialized:false,restored_bytes:0}}
 #[cfg(not(target_os="decb"))]
 pub fn draw(&mut self,g:&Game,bytes:&mut[u8]){self.draw_with_assets(g,bytes,&mut crate::sprites::Assets::new());}
 pub(crate) fn draw_with_assets(&mut self,g:&Game,bytes:&mut[u8],assets:&mut crate::sprites::Assets){
 assert_eq!(bytes.len(),6144);self.restored_bytes=0;
 let mut objects=[Rect::EMPTY;8];objects[0]=Rect::new(g.paddle-g.width/2-4,174,g.width+8,13);
 for(i,b)in g.balls.iter().enumerate(){if b.live {objects[i+1]=ball_rect(b);}}
 for(i,d)in g.drops.iter().enumerate(){if d.live{objects[i+4]=Rect::new(d.x-4,d.y,12,10);}}
 let effects=(g.timers[0]>0)as u8|((g.timers[1]>0)as u8)<<1;
 let hud=(g.score,g.level,g.lives,effects);
 if self.initialized&&self.level==g.level&&self.revision==g.revision&&self.hud==hud&&same_label(self.phase,g.phase)&&gate(self.phase)==gate(g.phase)&&self.objects==objects{return}
 let full=!self.initialized||g.level!=self.level;let dense=objects[0]!=self.objects[0]||objects[2].w!=0||objects[3].w!=0||objects[5].w!=0||objects[6].w!=0||objects[7].w!=0;let mut repaint=if dense{255u8}else{0u8};let mut label_dirty=full||!same_label(self.phase,g.phase);let label_visible=matches!(g.phase,Phase::Stage(_)|Phase::Ready|Phase::Over);let mut overlaps=[0u8;8];if !dense{for i in 0..8{if objects[i].w==0{continue}for j in i+1..8{if objects[j].w!=0&&objects[i].touches(objects[j]){overlaps[i]|=BITS[j];overlaps[j]|=BITS[i];}}}}
 let digits=if full||g.score!=self.hud.0{number(g.score)}else{self.digits};
 let first_digit=if full{0}else if g.score==self.hud.0{6}else{self.digits.iter().zip(digits.iter()).position(|(a,b)|a!=b).unwrap_or(6)};
 if full {repaint=255;
 bytes.fill(128);self.restored_bytes=6144;
 for y in 16..192{bytes[y*32]=background(g,0,y as i16);bytes[y*32+31]=background(g,31,y as i16);}
 for y in 16..20{for pair in 1..31{bytes[y*32+pair]=background(g,pair as i16,y as i16);}}
 for i in 0..168{draw_brick(g,i,bytes);self.old[i]=brick_code(g,i);}
 }else{
 for i in 0..8 {if self.objects[i]!=objects[i]{if label_visible&&(self.objects[i].touches(LABEL)||objects[i].touches(LABEL)){label_dirty=true}repaint|=BITS[i];if !dense{for j in 0..8{if objects[j].touches(self.objects[i])||overlaps[i]&(BITS[j])!=0{repaint|=BITS[j];}}}if cfg!(feature="direct-sprites")
     &&!cfg!(any(feature="asm-sprites",feature="compiled-sprites",feature="rust-sprites",feature="hybrid-sprites",feature="procedural-sprites"))
     &&(1..=3).contains(&i)&&objects[i].w==16&&objects[i].y<=182
     &&(objects[i].x&7==0||
        dense&&g.phase==Phase::Play&&objects[i].y>=120&&objects[i].x>=8&&objects[i].x<=232){
     // Aligned balls replace complete pairs. In dense play the blank
     // interior also needs no preclear: old moving spans are restored
     // and all overlapping layers are repainted in order.
     self.restore(g,bytes,self.objects[i]);
    }else{self.restore_moved(g,bytes,self.objects[i],objects[i]);}}}
 if self.revision!=g.revision {
  let mut start=0;
  while let Some(i)=changed_brick(g,&mut self.old,start){
   start=i+1;
   if !dense{
    let rect=Rect::new(16+(i%14)as i16*16,24+(i/14)as i16*8,16,8);
    for j in 0..8{if objects[j].touches(rect){repaint|=BITS[j];}}
   }
   draw_brick(g,i,bytes);
   self.restored_bytes+=16;
  }
 }
 if first_digit<6{self.restore(g,bytes,Rect::new(first_digit as i16*16,0,(6-first_digit)as i16*16,10));}
 if g.lives!=self.hud.2{self.restore(g,bytes,Rect::new(104,0,16,10));}
 if g.level!=self.hud.1{self.restore(g,bytes,Rect::new(128,0,64,10));}
 if effects!=self.hud.3{self.restore(g,bytes,Rect::new(208,0,48,10));}
 if !same_label(self.phase,g.phase){let r=Rect::new(40,132,176,22);if !dense{for j in 0..8{if objects[j].touches(r){repaint|=BITS[j];}}}self.restore(g,bytes,r);}
 if gate(self.phase)!=gate(g.phase){self.restore(g,bytes,Rect::new(0,174,8,12));self.restore(g,bytes,Rect::new(248,174,8,12));for j in 0..8{if objects[j].x<8||objects[j].x+objects[j].w>248{repaint|=BITS[j];}}}
 }
 // Close overlapping color-pair dependencies before repainting in stable order.
 if !dense{loop{let old=repaint;for i in 0..8{if repaint&(BITS[i])!=0{repaint|=overlaps[i];}}if old==repaint{break}}}

 // Repainting a stationary dependency can also touch a label, even when
 // the moved object's own restored bytes lie outside the label rectangle.
 if label_visible&&!label_dirty{for i in 0..8{if repaint&BITS[i]!=0&&objects[i].touches(LABEL){label_dirty=true;break}}}

 // Dense scenes conservatively repaint every moving layer, but a stationary
 // paddle needs no redraw when none of the restored spans reaches its bytes.
 if dense&&!full&&objects[0]==self.objects[0]&&gate(self.phase)==gate(g.phase){
  if !paddle_touched(&self.objects,&objects){repaint&=!1;}
 }
 #[cfg(feature="procedural-sprites")]
 {let _=assets; if repaint&1!=0{paddle(bytes,g.paddle,g.width);}
 for(i,b)in g.balls.iter().enumerate(){if b.live&&repaint&(BITS[i+1])!=0{let r=ball_rect(b);ball(bytes,r.x,r.y);}}}
 #[cfg(not(feature="procedural-sprites"))]
 {
 let direct=cfg!(feature="direct-sprites")&&!cfg!(any(feature="asm-sprites",feature="compiled-sprites",feature="rust-sprites",feature="hybrid-sprites"));
 if direct{if repaint&1!=0{crate::compiled_sprites::draw_paddle(bytes,g.paddle,g.width);}for(i,b)in g.balls.iter().enumerate(){if b.live&&repaint&(BITS[i+1])!=0{let r=ball_rect(b);crate::compiled_sprites::draw_ball(bytes,r.x,r.y);}}}else{
 let hybrid=cfg!(feature="hybrid-sprites")&&!cfg!(any(feature="asm-sprites",feature="compiled-sprites",feature="rust-sprites"));
 let backend=if cfg!(feature="asm-sprites"){crate::bitmap::Backend::InlineAsm}else if cfg!(feature="compiled-sprites"){crate::bitmap::Backend::CompiledRust}else{crate::bitmap::Backend::Rust};
 let mut surface=crate::bitmap::Surface::new(bytes,32,192,32).unwrap();
 if repaint&1!=0{if hybrid{assets.paddle_adaptive(&mut surface,g.paddle,g.width);}else{assets.paddle(&mut surface,g.paddle,g.width,backend);}}
 for(i,b)in g.balls.iter().enumerate(){if b.live&&repaint&(BITS[i+1])!=0{let r=ball_rect(b);if hybrid{crate::sprites::Assets::ball_compiled(&mut surface,r.x,r.y);}else{crate::sprites::Assets::ball(&mut surface,r.x,r.y,backend);}}}
 }}

 for(i,d)in g.drops.iter().enumerate(){if d.live&&d.kind<4&&repaint&(BITS[i+4])!=0{text(bytes,d.x-4,d.y,&[b"MCLE"[d.kind as usize]],[7,6,1,5][d.kind as usize]);}}
 if first_digit<6{text(bytes,first_digit as i16*16,0,&digits[first_digit..],5);}if full||g.lives!=self.hud.2{text(bytes,104,0,&[b'0'+g.lives],6);}if full||g.level!=self.hud.1{text(bytes,128,0,&number(g.level)[2..],2);}if full||effects!=self.hud.3||g.level!=self.hud.1{for(i,c)in b"CL".iter().enumerate(){if effects&(BITS[i])!=0{text(bytes,208+i as i16*16,0,&[*c],6);}}}
 // Reapply labels only when a restored object span intersects their pixels.
 if label_dirty{
 if matches!(g.phase,Phase::Stage(_)){text(bytes,88,132,b"STAGE",5);let digits=number(g.level);let start=digits.iter().position(|&d|d!=b'0').unwrap_or(5);text(bytes,128-(6-start)as i16*8,144,&digits[start..],5);}
 if g.phase==Phase::Ready{text(bytes,88,132,b"READY",5);text(bytes,48,144,b"PLAYER ONE",5);}
 if g.phase==Phase::Over{text(bytes,56,138,b"GAME OVER",5);}
 }
 self.revision=g.revision;
 self.objects=objects;self.digits=digits;self.hud=hud;self.phase=g.phase;self.level=g.level;self.initialized=true;
 }
 // Merge only exact rectangular unions. Keep the unrolled 16x10 ball
 // restore; its constant stores are faster than a variable-height loop.
 fn restore_moved(&mut self,g:&Game,b:&mut[u8],a:Rect,c:Rect){
  if !(a.w==16&&a.h==10)&&a.touches(c){
   if a.y==c.y&&a.h==c.h{let x=a.x.min(c.x);self.restore(g,b,Rect::new(x,a.y,(a.x+a.w).max(c.x+c.w)-x,a.h));return}
   if a.x==c.x&&a.w==c.w{let y=a.y.min(c.y);self.restore(g,b,Rect::new(a.x,y,a.w,(a.y+a.h).max(c.y+c.h)-y));return}
  }
  self.restore(g,b,a);self.restore(g,b,c);
 }
 fn restore(&mut self,g:&Game,b:&mut[u8],r:Rect){
  if r.w<=0||r.h<=0{return}
  let x0=r.x.max(0)/8;let x1=((r.x+r.w+7)/8).clamp(0,32);
  // Restore the complete ten-scanline ball footprint in byte spans.
  if r.w==16&&r.h==10&&r.y>=120&&r.y<=182&&x0>=1&&x1<=31&&x1-x0<=3{
   let at=r.y as usize*32+x0 as usize;
   #[cfg(target_os="decb")]
   {
    let packet=[unsafe{b.as_mut_ptr().add(at)}as u16,((x1-x0)as u16)<<8];
    unsafe{brickstorm_ball_clear(packet.as_ptr());}
   }
   #[cfg(not(target_os="decb"))]
   for row in 0..10{
    b[at+row*32..at+row*32+(x1-x0)as usize].fill(128);
   }
   self.restored_bytes+=10*(x1-x0)as u16;return
  }
  let y0=r.y.max(0);let y1=(r.y+r.h).min(192);
  if (y1<=16||(x0>=1&&x1<=31&&y0>=120))&&y1>y0&&x1>x0{
   clear_blank(b,y0 as usize*32+x0 as usize,(x1-x0)as u16,(y1-y0)as u16);
   self.restored_bytes+=((x1-x0)*(y1-y0))as u16;return
  }
  if x0>=2&&x1<=30&&y0>=24&&y1<=120&&y1>y0{
   restore_bricks(g,b,x0 as usize,x1 as usize,y0 as usize,y1 as usize);
   self.restored_bytes+=((x1-x0)*(y1-y0))as u16;return
  }
  for y in y0..y1{
   for x in x0..x1{b[y as usize*32+x as usize]=background(g,x,y);self.restored_bytes+=1;}
  }
 }

}
// Restore a clipped blank span with a 32-byte stride.
#[inline(never)]
fn clear_blank(b:&mut[u8],at:usize,width:u16,height:u16){
 assert!(width>0&&width<=30&&height>0&&at+(height as usize-1)*32+width as usize<=b.len());
 #[cfg(target_os="decb")]
 {
  let packet=[unsafe{b.as_mut_ptr().add(at)}as u16,width,height];
  unsafe{brickstorm_blank_words(packet.as_ptr());}
 }
 #[cfg(not(target_os="decb"))]
 for row in 0..height as usize{b[at+row*32..at+row*32+width as usize].fill(128);}
}
#[cfg(target_os="decb")]
unsafe extern "C"{fn brickstorm_blank_words(packet:*const u16);}
// Hoist brick lookup, damage and color selection out of the scanline loop.
// Clipping is to the original byte rectangle so other dirty objects keep
// exactly the same repaint dependencies and stable layering.
#[inline(never)]
fn restore_bricks(g:&Game,b:&mut[u8],x0:usize,x1:usize,y0:usize,y1:usize){
 for x in x0..x1{
  let mut y=y0;
  while y<y1{
   let end=((y&!7)+8).min(y1);let i=((y-24)>>3)*14+((x-2)>>1);
   let brick=g.board[i];let bonus=g.bonus[i]!=0;
   let damage=if brick.hp==0{0}else{(HP[brick.kind as usize]-brick.hp)as usize};
   for scan in y..end{
    b[scan*32+x]=if brick.hp==0||(scan&7==7&&!bonus){128}else{
     let ink=if bonus{scan&7}else{INK[brick.kind as usize]as usize};
     BRICK[ink][damage][MOD7[x*2+scan]as usize]
    };
   }
   y=end;
  }
 }
}
fn paddle_touched(old:&[Rect;8],new:&[Rect;8])->bool{
 for i in 1..8{if old[i]!=new[i]&&(old[i].touches(new[0])||new[i].touches(new[0])){return true}}
 false
}
// Four SG24 columns by ten scanlines, independent of subpixel phase.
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
 Rect::new(center_x-8,center_y-5,16,10)
}
#[cfg(target_os="decb")]
#[inline(never)]
fn changed_brick(game:&Game,old:&mut[u8;168],start:usize)->Option<usize>{
 if start==168{return None}
 let packet=[
  unsafe{old.as_mut_ptr().add(start)}as u16,
  unsafe{game.board.as_ptr().add(start)}as u16,
  unsafe{game.bonus.as_ptr().add(start)}as u16,
  ((168-start)as u16)<<8,
 ];
 let remaining=unsafe{brickstorm_changed_brick(packet.as_ptr())};
 (remaining!=0).then(||168-remaining as usize)
}
#[cfg(target_os="decb")]
unsafe extern "C"{fn brickstorm_changed_brick(packet:*const u16)->u8;}
#[cfg(not(target_os="decb"))]
fn changed_brick(game:&Game,old:&mut[u8;168],start:usize)->Option<usize>{
 for i in start..168{
  let code=brick_code(game,i);
  if old[i]!=code{old[i]=code;return Some(i)}
 }
 None
}
fn brick_code(g:&Game,i:usize)->u8{g.board[i].kind<<4|g.board[i].hp|if g.bonus[i]!=0{128}else{0}}

const fn mods(n:u8)->[u8;256]{let mut a=[0;256];let mut i=0;while i<256{a[i]=(i%n as usize)as u8;i+=1;}a}
const MOD5:[u8;256]=mods(5);const MOD7:[u8;256]=mods(7);
const fn templates()->[[[u8;7];5];8]{let mut a=[[[0;7];5];8];let mut ink=0;while ink<8{let mut damage=0;while damage<5{let mut phase=0;while phase<7{a[ink][damage][phase]=0x80|((ink as u8)<<4)|if phase<damage{0}else{10}|if (phase+1)%7<damage{0}else{5};phase+=1;}damage+=1;}ink+=1;}a}
const BRICK:[[[u8;7];5];8]=templates();
fn draw_brick(g:&Game,i:usize,b:&mut[u8]){
 let top=24+(i/14)*8;let pair=2+(i%14)*2;
 restore_bricks(g,b,pair,pair+2,top,top+8);
}

fn background(g:&Game,pair:i16,y:i16)->u8{
 if (16..20).contains(&y)||(y>=16&&(pair==0||pair==31)){
 let gate=match g.phase{Phase::Gate(n)=>n as i16/2,Phase::Exit=>12,_=>0};
 if y>=174&&y<174+gate&&((g.level&1==1&&pair==31)||(g.level&1==0&&pair==0)){return 128}
 let phase=MOD5[(pair*2+y)as usize];return 0xa0|if phase==0{0}else{10}|if phase==4{0}else{5};
 }
 if (24..120).contains(&y)&&(2..30).contains(&pair){
 let i=(((y as u16-24)>>3)*14+((pair as u16-2)>>1))as usize;let b=g.board[i];let bonus=g.bonus[i]!=0;if b.hp!=0&&(y%8!=7||bonus){let damage=HP[b.kind as usize]-b.hp;let ink=if bonus{(y&7)as usize}else{INK[b.kind as usize]as usize};return BRICK[ink][damage as usize][MOD7[(pair*2+y)as usize]as usize];}}

 128
}
// Rounded white ball: four SG24 columns by ten physical scanlines.
pub(crate) const BALL_ROWS:[u8;10]=[6,15,15,15,15,15,15,15,15,6];
pub(crate) const BALL_PACKED:[[u8;2];10]=[
 [0xc5,0xca],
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
 if left<0||left>240||top<0||top>182{ball(bytes,left,top);return}
 let at=top as usize*32+(left as usize>>3);
 #[cfg(target_os="decb")]
 {
  let packet=[unsafe{bytes.as_mut_ptr().add(at)}as u16,((left&4)as u16)<<8];
  unsafe{brickstorm_ball_draw(packet.as_ptr());}
 }
 #[cfg(not(target_os="decb"))]
 { if left&4==0{
  let dst=&mut bytes[at..at+290];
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
  row!(288,0xc5,0xca);
 }else{
  let dst=&mut bytes[at..at+291];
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
  row!(288,0xc0,0xcf,0xc0);
 }
 }
}

#[cfg(target_os="decb")]
unsafe extern "C"{
 fn brickstorm_ball_draw(packet:*const u16);
 fn brickstorm_ball_clear(packet:*const u16);
}
#[cfg(any(test,feature="physics-check"))]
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
#[cfg(any(test,feature="physics-check"))]
fn text_scalar(b:&mut[u8],x:i16,y:i16,s:&[u8],color:u8){for(i,&c)in s.iter().enumerate(){let glyph=glyph(c);for(row,&bits)in glyph.iter().enumerate(){for col in 0..3{if bits&(4>>col)!=0{dot(b,x+i as i16*16+col*4,y+row as i16*2,color);dot(b,x+i as i16*16+col*4,y+row as i16*2+1,color);}}}}}
// Paint a whole SG byte once per scanline. A zero mask must leave its old
// color untouched; each nonzero mask sets the shared color exactly as dot.
#[cfg(target_os="decb")]
#[inline(never)]
fn text(bytes:&mut[u8],x:i16,y:i16,text:&[u8],color:u8){
 let ink=0x80|((color-1)<<4);
 // All native text starts on a visible scanline. The bottom and either
 // side can be clipped independently for every glyph.
 if !(0..192).contains(&y){return}
 let mut pair=x>>3;
 let phase=(x&4)as u8;
 let lines=(192-y).min(10)as u8;
 for &letter in text{
  if (-1..32).contains(&pair){
   let glyph=glyph(letter);
   let dest=(bytes.as_mut_ptr()as u16).wrapping_add((y*32+pair)as u16);
   let clip=if pair<0{1}else if pair==31{2}else{0};
   let packet=[dest,glyph.as_ptr()as u16,u16::from_be_bytes([ink,phase|clip]),u16::from_be_bytes([lines,0])];
   unsafe{brickstorm_text_pair(packet.as_ptr());}
  }
  pair+=2;
 }
}
#[cfg(target_os="decb")]
unsafe extern "C"{fn brickstorm_text_pair(packet:*const u16);}
#[cfg(not(target_os="decb"))]
fn text(b:&mut[u8],x:i16,y:i16,s:&[u8],color:u8){
 let ink=0x80|((color-1)<<4);let odd=x&4!=0;let first=x.div_euclid(8);
 for(i,&c)in s.iter().enumerate(){
  for(row,bits)in glyph(c).into_iter().enumerate(){
   let masks=if odd{[(bits>>2)*5,(bits&3)*5]}else{[(bits>>1)*5,(bits&1)*10]};
   for(col,mask)in masks.into_iter().enumerate(){
    let pair=first+i as i16*2+col as i16;
    if mask==0||!(0..32).contains(&pair){continue}
    let top=y+row as i16*2;
    for scan in top.max(0)..(top+2).min(192){let at=scan as usize*32+pair as usize;b[at]=ink|(b[at]&15)|mask;}
   }
  }
 }
}
const GLYPHS:[[u8;5];36]=[
 [7,5,5,5,7],
 [2,6,2,2,7],
 [6,1,7,4,7],
 [6,1,3,1,6],
 [5,5,7,1,1],
 [7,4,6,1,6],
 [3,4,7,5,7],
 [7,1,2,2,2],
 [7,5,7,5,7],
 [7,5,7,1,6],
 [2,5,7,5,5],
 [6,5,6,5,6],
 [3,4,4,4,3],
 [6,5,5,5,6],
 [7,4,6,4,7],
 [7,4,6,4,4],
 [3,4,5,5,3],
 [5,5,7,5,5],
 [7,2,2,2,7],
 [0,0,0,0,0],
 [5,5,6,5,5],
 [4,4,4,4,7],
 [5,7,7,5,5],
 [5,7,7,7,5],
 [2,5,5,5,2],
 [6,5,6,4,4],
 [0,0,0,0,0],
 [6,5,6,5,5],
 [3,4,2,1,6],
 [7,2,2,2,2],
 [5,5,5,5,7],
 [5,5,5,5,2],
 [0,0,0,0,0],
 [0,0,0,0,0],
 [5,5,2,2,2],
 [0,0,0,0,0]
];
fn glyph(c:u8)->&'static [u8;5]{
 &GLYPHS[glyph_index(c)]
}
fn glyph_index(c:u8)->usize{
 if c.is_ascii_digit(){(c-b'0')as usize}
 else if c.is_ascii_uppercase(){(c-b'A'+10)as usize}
 else{19}
}
fn number(mut n:u32)->[u8;6]{if n>=1_000_000{n%=1_000_000;}let mut out=[b'0';6];for(i,power)in [100000,10000,1000,100,10,1].into_iter().enumerate(){while n>=power{n-=power;out[i]+=1;}}out}
#[cfg(test)]mod tests{
use super::*;
fn full(g:&Game)->[u8;6144]{let mut b=[0;6144];Page::new().draw(g,&mut b);b}
#[test]fn alternating_pages_match_full_redraw(){let mut g=Game::new();let mut pages=[Page::new(),Page::new()];let mut buffers=[[0;6144];2];for tick in 0..240 {if tick==2{g.pickup(0)}if tick==5{g.pickup(2)}if tick==9{g.damage(0)}if tick==15{g.pickup(1)}if tick==30{g.phase=Phase::Gate(0)}if tick==90{g.phase=Phase::Over}g.step(Input{left:tick%20<10,right:tick%20>=10,fire:tick==1});let i=tick%2;pages[i].draw(&g,&mut buffers[i]);let expected=full(&g);assert!(buffers[i]==expected,"frame {tick} first difference {:?}",buffers[i].iter().zip(expected.iter()).position(|(a,b)|a!=b));assert!(buffers[i].iter().all(|b|b&128!=0&&(b&3)==((b>>2)&3)));}}
#[test]fn labels_survive_dirty_objects_and_moving_ready_paddle(){
 for phase in [Phase::Ready,Phase::Over]{
  let mut g=Game::new();g.phase=phase;let mut pages=[Page::new(),Page::new()];let mut buffers=[[128;6144];2];
  for frame in 0..32{g.paddle=96+(frame%8)*8;g.balls[0]=Ball{x:(40+frame*4)as i32*Q,y:(130+frame%16)as i32*Q,live:true,..Ball::default()};g.drops[0]=Drop{x:112,y:128+frame%24,kind:0,live:true};let page=frame as usize%2;pages[page].draw(&g,&mut buffers[page]);assert_eq!(buffers[page],full(&g),"label phase {phase:?} frame {frame}");}
 }
}
#[test]fn stationary_label_object_repainted_by_moving_paddle_matches_full(){
 let mut g=Game::new();g.phase=Phase::Ready;g.drops[0]=Drop{x:112,y:140,kind:0,live:true};
 let mut pages=[Page::new(),Page::new()];let mut buffers=[[128;6144];2];
 for frame in 0..8{g.paddle=96+frame*8;let page=frame as usize%2;pages[page].draw(&g,&mut buffers[page]);assert_eq!(buffers[page],full(&g),"stationary label object frame {frame}");}
}
#[test]fn stationary_frame_restores_nothing(){let g=Game::new();let mut p=Page::new();let mut b=[0;6144];p.draw(&g,&mut b);p.draw(&g,&mut b);assert_eq!(p.restored_bytes,0);}
#[test]fn damage_both_pages(){let mut g=Game::new();let mut p=[Page::new(),Page::new()];let mut b=[[0;6144];2];for i in 0..2{p[i].draw(&g,&mut b[i]);}for i in 0..168 {g.damage(i);}for i in 0..2{p[i].draw(&g,&mut b[i]);assert_eq!(b[i],full(&g));}}
#[test]fn ball_has_rounded_caps_at_four_by_ten_logical_pixels(){
 for x in 16*Q..24*Q{
  let b=Ball{x,y:150*Q+127,live:true,..Ball::default()};let r=ball_rect(&b);
  assert_eq!((r.w,r.h),(16,10));let mut pixels=[128;6144];ball(&mut pixels,r.x,r.y);
  let mut count=0;
  for y in 0..192{for col in 0..64{
   let byte=pixels[y*32+col/2];let on=byte&if col&1==0{8}else{4}!=0;
   let local_x=col as i16-r.x/4;let local_y=y as i16-r.y;
   let inside=(0..4).contains(&local_x)&&(0..10).contains(&local_y);
   let expected=inside&&if local_y==0||local_y==9{local_x==1||local_x==2}else{true};
   assert_eq!(on,expected,"center {x}, cell {col},{y}");count+=on as usize;
  }}assert_eq!(count,36);
 }
}
#[test]fn displayed_ball_moves_on_a_four_by_four_physical_pixel_grid(){
 let mut previous=ball_rect(&Ball{x:12*Q+127,y:12*Q+127,live:true,..Ball::default()});
 for pixel in 13..=244 {
  let current=ball_rect(&Ball{x:pixel*Q+127,y:pixel*Q+127,live:true,..Ball::default()});
  assert!(matches!(current.x-previous.x,0|4));
  assert!(matches!(current.y-previous.y,0|4));
  assert_eq!((current.x-120).rem_euclid(4),0);
  assert_eq!((current.y-161).rem_euclid(4),0);
  assert!((8..=232).contains(&current.x));assert!(current.y>=22);
  previous=current;
 }
 let ready=ball_rect(&Ball{x:128*Q,y:166*Q,live:true,..Ball::default()});
 assert_eq!(ready,Rect::new(120,161,16,10));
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

#[test]
fn full_redraw_refreshes_brick_cache_even_with_unchanged_revision(){
 let mut g=Game::new();let mut page=Page::new();let mut pixels=[0u8;6144];
 page.draw(&g,&mut pixels);
 g.board[167].hp=0;g.level+=1;
 page.draw(&g,&mut pixels);
 for i in 0..168{assert_eq!(page.old[i],brick_code(&g,i));}
 let mut expected=[0u8;6144];Page::new().draw(&g,&mut expected);
 assert_eq!(pixels,expected);
}

#[cfg(test)]mod span_tests{
 use super::*;
 #[test]fn packed_text_matches_scalar_for_all_glyphs_colors_alignments_and_clipping(){
  for color in 1..=8{for x in [-5,-1,0,1,4,7,8,244,248,252,255,256]{for y in [-3,0,17,130,181,182,183,189,191,192]{
   for ch in 0..=255u8{let mut a=[0u8;6144];for(i,v)in a.iter_mut().enumerate(){*v=0x80|((i*37)&127)as u8;}let mut b=a;
    text_scalar(&mut a,x,y,&[ch],color);text(&mut b,x,y,&[ch],color);assert_eq!(a,b,"glyph {ch} at {x},{y}, ink {color}");
   }
  }}}
 }
 #[test]fn clipped_brick_spans_match_independent_background_per_byte(){
  let mut g=Game::new();
  for i in 0..168{g.board[i]=Brick{kind:(i&7)as u8,hp:(i%3).min(HP[i&7]as usize)as u8};g.bonus[i]=(i%5==0)as u8;}
  for y0 in 24..120{for height in [1,2,7,8,10,19]{let y1=(y0+height).min(120);
   for x0 in 2..30{for width in [1,2,3,7]{let x1=(x0+width).min(30);let mut a=[0xa5;6144];let mut b=a;
    for y in y0..y1{for x in x0..x1{a[y*32+x]=background(&g,x as i16,y as i16);}}
    restore_bricks(&g,&mut b,x0,x1,y0,y1);assert_eq!(a,b,"span {x0}..{x1}, {y0}..{y1}");
   }}
  }}
 }
 #[test]fn blank_spans_preserve_neighboring_bytes_and_scanlines(){
  for width in 1..=30{for height in [1,2,10,13,22,72]{let mut a=[0xa5;6144];let mut b=a;let at=120*32+1;
   for y in 0..height as usize{a[at+y*32..at+y*32+width as usize].fill(128);}
   clear_blank(&mut b,at,width,height);assert_eq!(a,b,"blank {width}x{height}");
  }}
 }
}

/// Native acceptance compares changed kernels and their untouched neighbors.
#[cfg(all(target_os="decb",feature="physics-check"))]
pub(crate) unsafe fn native_span_check()->bool{
 let expected=unsafe{core::slice::from_raw_parts_mut(0x0e00 as *mut u8,6144)};
 let actual=unsafe{core::slice::from_raw_parts_mut(0x2600 as *mut u8,6144)};
 for width in [1,2,3,7,10,30]{for height in [1,10,13,72]{
  expected.fill(0xa5);actual.fill(0xa5);let at=120*32+1;
  for row in 0..height as usize{expected[at+row*32..at+row*32+width as usize].fill(128);}
  clear_blank(actual,at,width,height);if actual!=expected{return false}
 }}
 for &ch in b"0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"{for x in [0,4,244,252]{for y in [0,130,185]{
  expected.fill(0xa5);actual.fill(0xa5);text_scalar(expected,x,y,&[ch],7);text(actual,x,y,&[ch],7);
  if actual!=expected{return false}
 }}}
 true
}

#[cfg(test)]mod hud_tests{
 use super::*;
 #[test]fn score_suffix_carries_and_wraps_match_full_pages(){
  let mut g=Game::new();g.phase=Phase::Play;let mut pages=[Page::new(),Page::new()];let mut pixels=[[0u8;6144];2];
  for value in [0,1,9,10,99,100,999,1000,99999,999999,1000000,0]{
   g.score=value;
   for page in 0..2{pages[page].draw(&g,&mut pixels[page]);let mut expected=[0u8;6144];Page::new().draw(&g,&mut expected);assert_eq!(pixels[page],expected,"score {value}, page {page}");
    if value==1{assert_eq!(pages[page].restored_bytes,20);}
   }
  }
 }
}
