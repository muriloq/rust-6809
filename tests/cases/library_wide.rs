extern crate coco_runtime;
use coco_runtime::wide::Wide;
fn value(a:u16,b:u16,second:bool,full:bool)->Wide {
 if full {let mut bytes=if second {[0u8;16]}else{[255u8;16]};let n=if second {b}else{a};bytes[14]=(n>>8) as u8;bytes[15]=n as u8;return Wide(bytes);}
 let mut bytes=[0u8;16];
 if second {bytes[2]=(b>>8) as u8;bytes[3]=b as u8;bytes[12]=(a>>8) as u8;bytes[13]=a as u8;bytes[15]=1;}
 else {bytes[0]=(a>>8) as u8;bytes[1]=a as u8;bytes[6]=(b>>8) as u8;bytes[7]=b as u8;
 bytes[8]=0xff;bytes[9]=0xff;bytes[10]=0xff;bytes[11]=0xff;bytes[12]=0xff;bytes[13]=0xff;bytes[14]=0xff;bytes[15]=0xff;}
 Wide(bytes)
}
pub fn run(a:u16,b:u16,c:u16)->u32 {
 let x=value(a,b,false,c&256!=0);let y=value(a,b,true,c&256!=0);
 if c&7==5{return (x.add(y).1 as u32)|((x.sub(y).1 as u32)<<1);}
 let z=match c&7 {0=>x.add(y).0,1=>x.sub(y).0,2=>x.mul(y),3=>x.div_rem(y).unwrap().0,_=>x.div_rem(y).unwrap().1};
 let i=((c>>3)&3) as usize*4;u32::from_be_bytes([z.0[i],z.0[i+1],z.0[i+2],z.0[i+3]])
}
