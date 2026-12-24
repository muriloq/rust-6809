//! Typed, borrowed SG24 sprite assets. Two lazy cached paddle poses cover the
//! alternating byte alignments without storing every expanded animation frame.
use crate::bitmap::{Backend,Bitmap,Surface};
const STRIDE:usize=12;
const ROWS:usize=13;
const RADIUS:[i16;ROWS]=[0,3,4,5,5,5,6,5,5,5,4,3,0];
struct PaddlePose {
    pixels:[u8;STRIDE*ROWS],
    preserve:[u8;STRIDE*ROWS],
    width:u8,
    phase:u8,
    columns:u8,
}
impl PaddlePose {
    const EMPTY:Self=Self{pixels:[0;STRIDE*ROWS],preserve:[0;STRIDE*ROWS],width:0,phase:0,columns:0};
    fn prepare(&mut self,width:u8,phase:u8){
        self.pixels.fill(0);self.preserve.fill(255);
        for(row,radius)in RADIUS.iter().enumerate(){
            let left=phase as i16+7-radius;
            let right=phase as i16+width as i16-7+radius;
            let first=((left+3)/4)as usize;let last=(right/4)as usize;
            let start=row*STRIDE+first/2;let end=row*STRIDE+last/2;
            self.pixels[start..=end].fill(0xdf);self.preserve[start..=end].fill(0);
            let left_bits=if first&1==0{15}else{5};let right_bits=if last&1==0{10}else{15};
            self.pixels[start]=0xd0|left_bits;self.preserve[start]=15&!left_bits;
            self.pixels[end]=0xd0|right_bits;self.preserve[end]=15&!right_bits;
        }
        self.width=width;self.phase=phase;self.columns=((phase as u16+width as u16+7)/8)as u8;
    }
    fn bitmap(&self)->Bitmap<'_>{Bitmap::new(&self.pixels,self.columns as u16,ROWS as u16,STRIDE as u16).unwrap_or_else(|_|panic!("invalid generated sprite")).with_mask(&self.preserve).unwrap_or_else(|_|panic!("invalid generated sprite"))}
}
pub struct Assets {paddles:[PaddlePose;2],next:usize,last_width:u8,repeats:u8}
impl Default for Assets{fn default()->Self{Self::new()}}
impl Assets{
    pub const fn new()->Self{Self{paddles:[PaddlePose::EMPTY,PaddlePose::EMPTY],next:0,last_width:0,repeats:0}}
    pub fn paddle(&mut self,surface:&mut Surface<'_>,center:i16,width:i16,backend:Backend){
        assert!((48..=80).contains(&width));
        let left=center-width/2;let phase=left.rem_euclid(8)as u8;
        let slot=if let Some(i)=self.paddles.iter().position(|p|p.width==width as u8&&p.phase==phase){i}else{let i=self.next;self.next^=1;self.paddles[i].prepare(width as u8,phase);i};
        self.paddles[slot].bitmap().blit(surface,left.div_euclid(8),174,backend);
    }
    pub fn paddle_adaptive(&mut self,surface:&mut Surface<'_>,center:i16,width:i16){
        if self.last_width==width as u8{self.repeats=self.repeats.saturating_add(1);}else{self.last_width=width as u8;self.repeats=1;}
        let phase=(center-width/2).rem_euclid(8)as u8;
        let cached=self.paddles.iter().any(|p|p.width==width as u8&&p.phase==phase);
        if center-width/2<0||center+width/2>=256||(!cached&&self.repeats<3){
            crate::render::paddle(surface.bytes_mut(),center,width);
        }else{self.paddle(surface,center,width,Backend::InlineAsm);}
    }
    pub fn ball_compiled(surface:&mut Surface<'_>,left:i16,top:i16){
        Self::ball(surface,left,top,Backend::CompiledRust);
    }
    pub fn ball(surface:&mut Surface<'_>,left:i16,top:i16,backend:Backend){
        const fn split()->[u8;48]{
            let mut out=[0;48];let mut row=0;
            while row<16{let bits=crate::render::BALL_ROWS[row];
                out[row*3]=0xc0|((bits>>3)&1)*5;
                out[row*3+1]=0xc0|((bits>>2)&1)*10|((bits>>1)&1)*5;
                out[row*3+2]=0xc0|(bits&1)*10;row+=1;
            }out
        }
        const fn preserve()->[u8;48]{let mut out=[0;48];let mut row=0;while row<16{out[row*3]=10;out[row*3+2]=5;row+=1;}out}
        const SPLIT:[u8;48]=split();
        const PRESERVE:[u8;48]=preserve();
        if left&4==0{
            Bitmap::new(crate::render::BALL_PACKED.as_flattened(),2,16,2).unwrap_or_else(|_|panic!("invalid generated sprite"))
                .blit(surface,left.div_euclid(8),top,backend);
        }else{
            Bitmap::new(&SPLIT,3,16,3).unwrap_or_else(|_|panic!("invalid generated sprite"))
                .with_mask(&PRESERVE).unwrap_or_else(|_|panic!("invalid generated sprite"))
                .blit(surface,left.div_euclid(8),top,backend);
        }
    }
}
