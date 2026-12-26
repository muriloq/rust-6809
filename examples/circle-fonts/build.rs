// PT: Cena fixa gerada com coco-graphics no host, pintada por máscaras no CoCo.
// EN: Fixed scene generated with coco-graphics on the host, painted by masks on CoCo.
use std::{env,fs,path::PathBuf};
use coco_graphics::{Surface,Pmode4,Point,BinaryColor,ColorConflictPolicy,font::{another_tiny as small,FONT_5X7}};
fn main(){
 println!("cargo:rerun-if-changed=build.rs");
 const RADIUS:u16=(192*4+5)/10;
 let phrase="Olá, Crustáceos!";let mut memory=vec![0u8;6144];
 let mut surface=Surface::<Pmode4>::new(&mut memory).unwrap();
 surface.canvas(ColorConflictPolicy::RejectConflict).circle(Point::new(128,96),RADIUS,BinaryColor::On,false).unwrap();
 let mut fonts=Vec::new();
 for (index,(columns,width,height))in [(32,7,7),(40,5,7),(41,5,7),(51,3,small::PT_BR_HEIGHT as usize)].into_iter().enumerate(){
  let label=format!("{columns} COL");let label_y=48+index*26;let text_y=60+index*26;
  let advance=width+1;let text_width=phrase.chars().count()*advance-1;let x=((256-text_width)/2)&!1;
  let label_x=((256-(label.len()*6-1))/2)&!1;
  let glyph=|code:char|->Vec<u8>{
   let data:&[u8]=if width==3{&small::PT_BR_BITMAP}else{&FONT_5X7};
   data[(code as usize-32)*height..(code as usize-32)*height+height].to_vec()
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
   let rows=&FONT_5X7[(code as usize-32)*7..(code as usize-32)*7+7];
   draw(code,label_x+i*6,label_y,5,rows,true);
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
