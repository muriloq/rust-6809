use coco_runtime::fs::{self,File,OpenOptions,SeekFrom};
use coco_runtime::io::{Error,Read,Write};
pub fn run(a:u16,b:u16,_:u16)->u32{
 #[cfg(not(any(target_os="os9",target_os="decb")))]{let _=(a,b);return matches!(File::open("SHARED.BIN"),Err(Error::Unsupported))as u32;}
 #[cfg(any(target_os="os9",target_os="decb"))]{
 let path="SHARED.BIN";let data=[a as u8,(a>>8)as u8,b as u8,(b>>8)as u8];
 let Ok(mut f)=OpenOptions::new().read(true).write(true).create_new(true).open(path)else{return 2;};
 if f.write_all(&data).is_err()||f.flush().is_err(){return 3;}
 let Ok(mut clone)=f.try_clone()else{return 4;};
 if clone.seek(SeekFrom::Start(1))!=Ok(1)||f.position()!=Ok(1){return 5;}
 let mut byte=[0];if f.read_exact(&mut byte).is_err()||byte[0]!=data[1]||clone.position()!=Ok(2){return 6;}
 drop(f);if clone.seek(SeekFrom::End(-1))!=Ok(3)||clone.read_exact(&mut byte).is_err()||byte[0]!=data[3]{return 7;}
 if clone.seek(SeekFrom::Current(-5))!=Err(Error::InvalidInput)||clone.position()!=Ok(4){return 8;}
 if clone.set_len(8).is_err()||clone.metadata().map(|m|m.len())!=Ok(8)||clone.seek(SeekFrom::Start(4))!=Ok(4){return 9;}
 let mut zero=[255;4];if clone.read_exact(&mut zero).is_err()||zero!=[0;4]{return 10;}
 let fd=clone.into_raw_fd();let owned=unsafe{File::from_raw_fd(fd)};if owned.close().is_err(){return 11;}
 if fs::remove_file(path).is_err(){return 15;}
 1
 }
}
