// PT: Cena fixa gerada com coco-graphics no host, pintada por máscaras no CoCo.
// EN: Fixed scene generated with coco-graphics on the host, painted by masks on CoCo.
use std::{env,fs,path::PathBuf};
use coco_graphics::{Surface,Pmode4,Point,BinaryColor,ColorConflictPolicy,font::*};
fn main(){
 println!("cargo:rerun-if-changed=build.rs");
 const RADIUS:u16=(192*4+5)/10;
 let phrase="Olá, Crustáceos!";let mut memory=vec![0u8;6144];
 let mut surface=Surface::<Pmode4>::new(&mut memory).unwrap();
 surface.canvas(ColorConflictPolicy::RejectConflict).circle(Point::new(128,96),RADIUS,BinaryColor::On,false).unwrap();
 let mut fonts=Vec::new();
 for (index,(columns,width,height))in [(32,7,11),(40,5,8),(41,5,8),(51,3,8)].into_iter().enumerate(){
  let label=format!("{columns} COL");let label_y=52+index*24;let text_y=60+index*24;
  let advance=width+1;let text_width=phrase.chars().count()*advance-1;let x=((256-text_width)/2)&!1;
  let label_x=((256-(label.len()*4-1))/2)&!1;
  let glyph=|code:char|->Vec<u8>{
   if width==7{(0..11).map(|y|{let source=FONT_5X8[(code as usize-32)*8+y*8/11];let mut row=0;
    for x in 0..7{if source&(128>>(x*5/7))!=0{row|=128>>x;}}row
   }).collect()}else{
    let data:&[u8]=if width==3{&FONT_3X8}else{&FONT_5X8};
    data[(code as usize-32)*8..(code as usize-32)*8+8].to_vec()
   }
  };
  let mut placements:Vec<Vec<usize>>=Vec::new();let mut glyphs:Vec<Vec<usize>>=Vec::new();let mut label_glyphs:Vec<Vec<usize>>=Vec::new();
  let mut draw=|code:char,x:usize,y:usize,width:usize,rows:&[u8],header:bool|{
   placements.push(vec![code as usize,x,y,width,rows.len(),header as usize]);
   for (yy,&row)in rows.iter().enumerate(){for xx in 0..width{if row&(128>>xx)!=0{
    assert!(x+xx<256&&y+yy<192);
    assert_eq!(surface.pixel((x+xx)as u16,(y+yy)as u16).unwrap(),BinaryColor::Off,"ink overlaps another layer");
    surface.set_pixel((x+xx)as u16,(y+yy)as u16,BinaryColor::On).unwrap();
   }}}
  };
  for (i,code)in label.chars().enumerate(){
   let rows=&FONT_3X5_UPPER[(code as usize-32)*5..(code as usize-32)*5+5];
   draw(code,label_x+i*4,label_y,3,rows,true);
   let mut values=vec![code as usize];values.extend(rows.iter().map(|&b|b as usize));label_glyphs.push(values);
  }
  for (i,code)in phrase.chars().enumerate(){let rows=glyph(code);draw(code,x+i*advance,text_y,width,&rows,false);
   let mut values=vec![code as usize];values.extend(rows.iter().map(|&b|b as usize));glyphs.push(values);
  }
  fonts.push(format!("{{\"columns\":{columns},\"width\":{width},\"height\":{height},\"advance\":{advance},\"x\":{x},\"y\":{text_y},\"placements\":{placements:?},\"glyphs\":{glyphs:?},\"label_glyphs\":{label_glyphs:?}}}"));
 }
 let bytes=surface.bytes();let mut runs=Vec::new();let mut i=0;
 while i<bytes.len(){let value=bytes[i];let mut count=1;while count<255&&i+count<bytes.len()&&bytes[i+count]==value{count+=1;}runs.extend([count as u8,value]);i+=count;}
 let out=PathBuf::from(env::var_os("OUT_DIR").unwrap());
 fs::write(out.join("scene.rs"),format!("pub static RUNS:[u8;{}]={runs:?};\n",runs.len())).unwrap();
 fs::write(out.join("scene.json"),format!("{{\"phrase\":\"{phrase}\",\"width\":256,\"height\":192,\"center\":[128,96],\"radius\":{RADIUS},\"radius_requested\":76.8,\"fonts\":[{}],\"runs\":{runs:?}}}",fonts.join(","))).unwrap();
}
