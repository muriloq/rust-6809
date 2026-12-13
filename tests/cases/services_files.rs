use coco_runtime::{fs::File,io::{Error,Read,Write}};
pub fn run(a:u16,b:u16,_:u16)->u32 {
 if !matches!(File::open("bad\0path"),Err(Error::InvalidInput)) {return 0;}
 #[cfg(not(any(target_os="os9",target_os="decb")))]
 {let _=(a,b);return (matches!(File::open("/dd/services"),Err(Error::Unsupported)) && coco_runtime::time::calendar()==Err(Error::Unsupported) && coco_runtime::time::sleep_ticks(1)==Err(Error::Unsupported) && coco_runtime::time::sleep_ticks(0)==Err(Error::InvalidInput)) as u32;}
 #[cfg(any(target_os="os9",target_os="decb"))]
 {
  let path=if cfg!(target_os="decb"){"SERVICES.DAT"}else{"/dd/services"};
  let mut data=[0;33];for i in 0..33 {data[i]=(a as u8).wrapping_add((i as u8).wrapping_mul(b as u8));}
  let Ok(mut f)=File::create(path) else{return 2;};
  if f.write(&[])!=Ok(0)||f.write_all(&data).is_err() || f.close().is_err(){return 3;}
  let Ok(mut f)=File::open(path) else{return 4;};let mut read=[0;34];
  if f.read(&mut[])!=Ok(0)||f.read_exact(&mut read[..33]).is_err(){return 5;}
  for i in 0..33 {if read[i]!=data[i]{return 6;}}
  if f.read(&mut read[33..])!=Ok(0) || f.close().is_err(){return 7;}
  // Truncation, best-effort Drop close, read_exact EOF, deletion and errors.
  {let Ok(mut f)=File::create(path) else{return 8;};if f.write_all(&data[..1]).is_err(){return 9;}}
  let Ok(mut f)=File::open(path) else{return 10;};
  if f.read_exact(&mut read[..2])!=Err(Error::UnexpectedEof)||f.close().is_err(){return 11;}
  if coco_runtime::fs::remove_file(path).is_err() || !matches!(File::open(path),Err(Error::Os(_))){return 12;}
  if coco_runtime::time::sleep_ticks(0)!=Err(Error::InvalidInput){return 13;}
  #[cfg(target_os="os9")]
  if coco_runtime::time::sleep_ticks(1).is_err() || coco_runtime::time::calendar().is_err(){return 14;}
  1
 }
}
