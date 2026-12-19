// Rasterize the constant sample on the host; only native run masks reach CoCo RAM.
use std::{env,fs,path::PathBuf};
use coco_graphics::font::*;
fn gcd(mut a:usize,mut b:usize)->usize{while b!=0{let r=a%b;a=b;b=r;}a}
fn even(n:usize,align:bool)->usize{if align{(n+1)&!1}else{n}}
fn main(){
 println!("cargo:rerun-if-changed=build.rs");
 let names=["PMODE0","PMODE1","PMODE2","PMODE3","PMODE4","SG4","SG8","SG12","SG24"];
 let selected:Vec<_>=names.iter().enumerate().filter(|(_,n)|env::var_os(format!("CARGO_FEATURE_{n}")).is_some()).collect();
 assert_eq!(selected.len(),1,"select exactly one graphics mode");let index=selected[0].0;
 let (w,h,kind)=[(128,96,1),(128,96,2),(128,192,1),(128,192,2),(256,192,1),(64,32,3),(64,64,4),(64,96,4),(64,192,4)][index];
 // Keep the 16/32 presets visibly larger with square dots and fixed-width cells.
 // Build a 7×11 bitmap from the 5×8 design; output dots remain square pixels.
 let mut wide=vec![0u8;224*11];
 if index==4{for glyph in 0..224{for y in 0..11{for x in 0..7{
  if FONT_5X8[glyph*8+y*8/11]&(128>>(x*5/7))!=0{wide[glyph*11+y]|=128>>x;}
 }}}}
 let fonts:Vec<(usize,usize,&[u8],usize,usize)>=if index==4{
  vec![(7,11,&wide,2,16),(7,11,&wide,1,32),(5,8,&FONT_5X8,1,40),(5,8,&FONT_5X8,1,41),(3,8,&FONT_3X8,1,51)]
 }else if index==5||index==6{vec![(5,5,&FONT_5X5_UPPER,1,0)]}else if index>=7{vec![(3,5,&FONT_3X5_UPPER,1,0)]}else{vec![(5,8,&FONT_5X8,1,0)]};
 let phrase=if index>=5{"HELLO CRUSTACEOS!"}else{"Hello Crustáceos!"};
 let mut rust=String::new();let mut metadata=Vec::new();let mut total=0;
 for (fw,fh,data,zoom,columns) in fonts{
  let px=256/w;let py=192/h;let unit=gcd(px,py);let sx=py/unit*zoom;let sy=px/unit*zoom;let dh=fh*sy;
  let raw=|c:char,y:usize|data[(c as usize-32)*fh+y];
  let row=raw;
  let advance=even((fw+1)*sx,index==4);
  let layout=|line:&[char]|{
   let positions=(0..line.len()).map(|i|i*advance).collect::<Vec<_>>();
   let width=if line.is_empty(){0}else{(line.len()-1)*advance+fw*sx};
   (positions,width)
  };
  let viewport=if columns==0{w}else{(columns*advance).min(w)};
  let mut lines:Vec<Vec<char>>=Vec::new();let mut pending:Vec<char>=phrase.chars().collect();
  while !pending.is_empty(){
   let mut n=1;while n<pending.len()&&(columns==0||n<columns)&&layout(&pending[..n+1]).1<=viewport{n+=1;}
   assert!(layout(&pending[..n]).1<=viewport);
   if n<pending.len(){if let Some(space)=pending[..n].iter().rposition(|&c|c==' '){if space>0{n=space;}}}
   lines.push(pending.drain(..n).collect());while pending.first()==Some(&' '){pending.remove(0);}
  }
  let header_fits=h>=dh+sy+lines.len()*dh+(lines.len()-1)*sy;
  let body_height=if header_fits{h-dh-sy}else{h};let per_page=(body_height+sy)/(dh+sy);assert!(per_page>0);
  let parts=(lines.len()+per_page-1)/per_page;
  let mut chunks:Vec<Option<&[Vec<char>]>>=Vec::new();if !header_fits{chunks.push(None);}chunks.extend(lines.chunks(per_page).map(Some));
  for (part,chunk)in chunks.iter().enumerate(){
   let mut image=vec![false;w*h];let mut placements:Vec<Vec<usize>>=Vec::new();
   let mut draw=|c:char,x:usize,y:usize,header:bool|{
    let cw=fw;placements.push(vec![c as usize,x,y,cw,fh,sx,dh,header as usize]);
    for yy in 0..dh{let bits=row(c,yy/sy);for xx in 0..cw*sx{if bits&(128>>(xx/sx))!=0{
     assert!(x+xx<w&&y+yy<h,"clipped ink");let offset=(y+yy)*w+x+xx;assert!(!image[offset],"overlapping ink");image[offset]=true;
    }}}
   };
   let label=if index==4{format!("PM4 {columns}")}else{names[index].to_string()};let label_chars:Vec<_>=label.chars().collect();
   if header_fits||chunk.is_none(){
    let (offsets,width)=layout(&label_chars);let mut left=(w-width)/2;if index==4{left&=!1;}
    let top=if chunk.is_none(){(h-dh)/2}else{0};
    for (&c,x)in label_chars.iter().zip(offsets){draw(c,left+x,top,true);}
   }
   if let Some(chunk)=chunk{
    let start=if header_fits{dh+sy}else{0};let top=start+(body_height-(chunk.len()*dh+(chunk.len()-1)*sy))/2;
    for (line_no,line)in chunk.iter().enumerate(){let (offsets,width)=layout(line);let mut left=(w-viewport)/2+(viewport-width)/2;if index==4{left&=!1;}
     for (&c,x)in line.iter().zip(offsets){draw(c,left+x,top+line_no*(dh+sy),false);}
    }
   }
   let bytes=match kind{1=>w*h/8,2=>w*h/4,3=>512,_=>w*h/2};let mut packed=vec![0u8;bytes];
   for y in 0..h{for x in 0..w{if image[y*w+x]{match kind{
    1=>packed[y*(w/8)+x/8]|=128>>(x%8),2=>packed[y*(w/4)+x/4]|=3<<((3-x%4)*2),
    3=>packed[(y/2)*32+x/2]|=1<<(3-((y%2)*2+x%2)),_=>packed[y*32+x/2]|=if x%2==0{10}else{5},
   }}}}
   let mut runs=Vec::new();let mut pos=0;while pos<packed.len(){let mask=packed[pos];let mut n=1;while n<255&&pos+n<packed.len()&&packed[pos+n]==mask{n+=1;}runs.extend([n as u8,mask]);pos+=n;}
   let number=metadata.len();total+=runs.len();rust+=&format!("static PAGE{number}:[u8;{}]={runs:?};\n",runs.len());
   let glyphs:Vec<Vec<usize>>=phrase.chars().chain(label.chars()).map(|c|{let mut g=vec![c as usize];g.extend((0..fh).map(|y|row(c,y)as usize));g}).collect();
   metadata.push(format!("{{\"columns\":{columns},\"width\":{fw},\"height\":{fh},\"scale_x\":{sx},\"scale_y\":{sy},\"proportional\":false,\"advance\":{advance},\"even_x\":{},\"title\":{},\"draw_height\":{dh},\"part\":{part},\"parts\":{parts},\"placements\":{placements:?},\"glyphs\":{glyphs:?},\"label_glyphs\":{glyphs:?},\"runs\":{runs:?}}}",index==4,chunk.is_none()));
  }
 }
 rust+=&format!("pub static PAGES:[&[u8];{}]=[{}];\n",metadata.len(),(0..metadata.len()).map(|n|format!("&PAGE{n}")).collect::<Vec<_>>().join(","));
 let out=PathBuf::from(env::var_os("OUT_DIR").unwrap());fs::write(out.join("fonts.rs"),rust).unwrap();
 fs::write(out.join("font-subsets.json"),format!("{{\"font_bytes\":{total},\"pages\":[{}]}}",metadata.join(","))).unwrap();
}
