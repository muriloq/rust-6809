#![cfg_attr(not(any(target_os="decb",target_os="os9")),allow(unused_imports,unused_variables,unused_mut,unreachable_code))]
//! Shared bounded descriptor API for HDB-DOS and OS-9, without Rust std.
use crate::io::{self,Error,Read,Result,Write};
use crate::platform::*;
macro_rules! native_call {($call:expr)=>{{
 #[cfg(any(target_os="os9",target_os="decb"))]{io::native::count(unsafe{$call})}
 #[cfg(not(any(target_os="os9",target_os="decb")))]{Err::<usize,Error>(Error::Unsupported)}
}};}
/// NUL-terminated native path, with the same RS-DOS drive translation as std.
#[derive(Debug)]pub struct PathBuffer{bytes:[u8;128],len:usize}
impl PathBuffer{
 pub fn new(input:&[u8])->Result<Self>{
  if input.is_empty()||input.len()>=128||input.iter().any(|&b|b<32||b>=127){return Err(Error::InvalidInput);}
  #[cfg(target_os="os9")]if input.contains(&32){return Err(Error::InvalidInput);}
  let mut out=Self{bytes:[0;128],len:0};
  #[cfg(target_os="decb")] {
   if input.len()>=3&&(b'0'..=b'3').contains(&input[0])&&input[1]==b':'&&input[2]==b'/'{
    if input.len()==3{out.bytes[..2].copy_from_slice(&input[..2]);out.len=2;}
    else{let n=input.len()-3;out.bytes[..n].copy_from_slice(&input[3..]);out.bytes[n]=b':';out.bytes[n+1]=input[0];out.len=n+2;}
   }else{let input=if input.starts_with(b"/")&&input.len()>1{&input[1..]}else{input};out.bytes[..input.len()].copy_from_slice(input);out.len=input.len();}
   if out.as_bytes()!=b"/"&&out.as_bytes().contains(&b'/'){return Err(Error::InvalidInput);}
  }
  #[cfg(not(target_os="decb"))]{out.bytes[..input.len()].copy_from_slice(input);out.len=input.len();}
  Ok(out)
 }
 pub fn to_str(&self)->core::result::Result<&str,core::str::Utf8Error>{core::str::from_utf8(self.as_bytes())}
 pub fn as_ptr(&self)->*const u8{self.bytes.as_ptr()}
 pub fn as_bytes(&self)->&[u8]{&self.bytes[..self.len]}
}
#[derive(Clone,Debug,Default)]pub struct OpenOptions{mode:i16}
impl OpenOptions{
 pub const fn new()->Self{Self{mode:0}}
 fn set(&mut self,bit:i16,on:bool)->&mut Self{if on{self.mode|=bit}else{self.mode&=!bit}self}
 pub fn read(&mut self,on:bool)->&mut Self{self.set(1,on)}pub fn write(&mut self,on:bool)->&mut Self{self.set(2,on)}
 pub fn append(&mut self,on:bool)->&mut Self{self.set(4,on)}pub fn create(&mut self,on:bool)->&mut Self{self.set(8,on)}
 pub fn truncate(&mut self,on:bool)->&mut Self{self.set(16,on)}pub fn create_new(&mut self,on:bool)->&mut Self{self.set(32,on)}
 pub fn open(&self,path:&str)->Result<File>{let p=PathBuffer::new(path.as_bytes())?;let fd=native_call!(coco_std_open(p.as_ptr(),self.mode))?;Ok(File{fd:fd as i16})}
}
#[derive(Clone,Copy,Debug,Eq,PartialEq)]pub enum SeekFrom{Start(u64),Current(i64),End(i64)}
fn offset(base:u32,delta:i64)->Result<u32>{(base as u64).checked_add_signed(delta).and_then(|n|u32::try_from(n).ok()).ok_or(Error::InvalidInput)}
#[derive(Clone,Copy,Debug)]pub struct Metadata{size:u32,kind:i16}
impl Metadata{pub fn len(&self)->u64{self.size as u64}pub fn is_file(&self)->bool{self.kind&3==1}pub fn is_dir(&self)->bool{self.kind&3==2}pub fn readonly(&self)->bool{self.kind&4!=0}}
#[derive(Debug)]pub struct File{pub(crate)fd:i16}
impl File{
 pub fn open(path:&str)->Result<Self>{OpenOptions::new().read(true).open(path)}
 pub fn create(path:&str)->Result<Self>{OpenOptions::new().write(true).create(true).truncate(true).open(path)}
 pub fn create_new(path:&str)->Result<Self>{OpenOptions::new().write(true).create_new(true).open(path)}
 pub const fn options()->OpenOptions{OpenOptions::new()}
 pub fn as_raw_fd(&self)->i16{self.fd}
 /// # Safety
 /// fd must be a valid, exclusively owned platform descriptor. No other owner
 /// may close it. On RS-DOS it must belong to the shared descriptor table.
 pub unsafe fn from_raw_fd(fd:i16)->Self{assert!(fd>=0);Self{fd}}
 pub fn into_raw_fd(self)->i16{let fd=self.fd;core::mem::forget(self);fd}
 pub fn close(mut self)->Result<()>{let fd=self.fd;self.fd=-1;native_call!(coco_std_close(fd))?;Ok(())}
 pub fn try_clone(&self)->Result<Self>{let fd=native_call!(coco_std_dup(self.fd))?;Ok(Self{fd:fd as i16})}
 pub fn read_bytes(&self,out:&mut[u8])->Result<usize>{native_call!(coco_std_read(self.fd,out.as_mut_ptr(),out.len().min(32767)as u16))}
 pub fn write_bytes(&self,data:&[u8])->Result<usize>{native_call!(coco_std_write(self.fd,data.as_ptr(),data.len().min(32767)as u16))}
 pub fn sync_all(&self)->Result<()>{native_call!(coco_std_sync(self.fd))?;Ok(())}
 pub fn flush(&self)->Result<()>{if cfg!(target_os="os9"){Ok(())}else{self.sync_all()}}
 pub fn set_len(&self,size:u64)->Result<()>{let size=u32::try_from(size).map_err(|_|Error::TooLarge)?;native_call!(coco_std_set_len(self.fd,size))?;Ok(())}
 pub fn metadata(&self)->Result<Metadata>{let mut size=0;native_call!(coco_std_file_size(self.fd,&mut size))?;let mut kind=1;
  #[cfg(target_os="os9")]native_call!(coco_std_file_kind(self.fd,&mut kind))?;
  Ok(Metadata{size,kind})
 }
 pub fn position(&self)->Result<u64>{let mut n=0;native_call!(coco_std_tell(self.fd,&mut n))?;Ok(n as u64)}
 pub fn seek(&self,from:SeekFrom)->Result<u64>{let n=match from{SeekFrom::Start(n)=>u32::try_from(n).map_err(|_|Error::InvalidInput)?,SeekFrom::Current(d)=>offset(self.position()?as u32,d)?,SeekFrom::End(d)=>offset(self.metadata()?.size,d)?};native_call!(coco_std_seek(self.fd,n))?;Ok(n as u64)}
 pub fn set_readonly(&self,value:bool)->Result<()>{
  #[cfg(target_os="os9")]{native_call!(coco_std_readonly(self.fd,value as i16))?;return Ok(());}
  #[allow(unreachable_code)]{if value{Err(Error::Unsupported)}else{self.metadata()?;Ok(())}}
 }
}
impl Drop for File{fn drop(&mut self){if self.fd>=0{let _=native_call!(coco_std_close(self.fd));}}}
impl Read for File{fn read(&mut self,b:&mut[u8])->Result<usize>{self.read_bytes(b)}}
impl Write for File{fn write(&mut self,b:&[u8])->Result<usize>{self.write_bytes(b)}}
pub fn metadata(path:&str)->Result<Metadata>{let p=PathBuffer::new(path.as_bytes())?;let mut size=0;let mut kind=0;native_call!(coco_std_stat(p.as_ptr(),&mut size,&mut kind))?;Ok(Metadata{size,kind})}
pub fn rename(from:&str,to:&str)->Result<()>{let a=PathBuffer::new(from.as_bytes())?;let b=PathBuffer::new(to.as_bytes())?;native_call!(coco_std_rename(a.as_ptr(),b.as_ptr()))?;Ok(())}
pub fn remove_file(path:&str)->Result<()>{let p=PathBuffer::new(path.as_bytes())?;native_call!(coco_std_remove(p.as_ptr()))?;Ok(())}
pub fn set_readonly(path:&str,value:bool)->Result<()>{
 #[cfg(target_os="os9")]{let p=PathBuffer::new(path.as_bytes())?;native_call!(coco_std_chmod(p.as_ptr(),value as i16))?;return Ok(());}
 #[allow(unreachable_code)]{metadata(path)?;if value{Err(Error::Unsupported)}else{Ok(())}}
}
pub fn create_dir(path:&str)->Result<()>{
 #[cfg(target_os="os9")]{let p=PathBuffer::new(path.as_bytes())?;native_call!(coco_std_mkdir(p.as_ptr()))?;return Ok(());}
 #[allow(unreachable_code)]{let _=path;Err(Error::Unsupported)}
}
pub fn remove_dir(path:&str)->Result<()>{
 #[cfg(target_os="os9")]{let p=PathBuffer::new(path.as_bytes())?;native_call!(coco_std_rmdir(p.as_ptr()))?;return Ok(());}
 #[allow(unreachable_code)]{let _=path;Err(Error::Unsupported)}
}
#[cfg(test)]mod tests{
 use super::*;
 #[test]fn path_bounds(){assert_eq!(PathBuffer::new(b"/dd/test").unwrap().as_bytes(),b"/dd/test");for p in [b"" as &[u8],b"a\0b",b"a\rb",b"a\nb",&[b'a';128]]{assert!(PathBuffer::new(p).is_err());}}
 #[test]fn checked_offsets(){assert_eq!(offset(0,-1),Err(Error::InvalidInput));assert_eq!(offset(u32::MAX,1),Err(Error::InvalidInput));assert_eq!(offset(u32::MAX,-2147483649),Ok(2147483646));assert_eq!(offset(0,i64::MIN),Err(Error::InvalidInput));}
 #[test]fn absent_filesystem(){assert!(matches!(File::open("/x"),Err(Error::Unsupported)));}
}
#[cfg(any(target_os="os9",target_os="decb"))]
unsafe extern "C" {
 fn coco_service_dir_close(fd:i16)->i16;
 fn coco_service_dir_open(path:*const u8)->i16;
 fn coco_service_dir_next(fd:i16,name:*mut u8)->i16;
}
/// Flat entry name. No metadata syscall or heap allocation is implicit.
pub struct DirEntry {name:[u8;128],len:usize}
impl DirEntry {pub fn file_name(&self)->&str {unsafe{core::str::from_utf8_unchecked(&self.name[..self.len])}}}
pub struct ReadDir {fd:i16,done:bool}
pub fn read_dir(path:&str)->Result<ReadDir>{
 let bytes=PathBuffer::new(path.as_bytes())?;
 #[cfg(any(target_os="os9",target_os="decb"))]
 {let fd=io::native::count(unsafe{coco_service_dir_open(bytes.as_ptr())})?;return Ok(ReadDir{fd:fd as i16,done:false});}
 #[allow(unreachable_code)] {let _=bytes;Err(Error::Unsupported)}
}
impl Drop for ReadDir{fn drop(&mut self){#[cfg(any(target_os="os9",target_os="decb"))]unsafe{coco_service_dir_close(self.fd);}}}
impl Iterator for ReadDir {
 type Item=Result<DirEntry>;
 fn next(&mut self)->Option<Self::Item>{
  if self.done{return None;}
  let mut name=[0;128];
  #[cfg(any(target_os="os9",target_os="decb"))]
  {
   match io::native::count(unsafe{coco_service_dir_next(self.fd,name.as_mut_ptr())}) {
    Err(e)=>{self.done=true;return Some(Err(e));},
    Ok(0)=>{self.done=true;return None;},
    Ok(1)=>{},_=>{self.done=true;return Some(Err(Error::InvalidInput));}
   }
   let len=name.iter().position(|&b|b==0).unwrap_or(128);
   if len==0 || len==128 || core::str::from_utf8(&name[..len]).is_err(){self.done=true;return Some(Err(Error::InvalidInput));}
   return Some(Ok(DirEntry{name,len}));
  }
  #[allow(unreachable_code)] {let _=(&mut name,self.fd);self.done=true;Some(Err(Error::Unsupported))}
 }
}
#[cfg(feature="alloc")]
pub fn read(path:&str)->Result<alloc::vec::Vec<u8>> {read_limited(path,16384)}
/// A bounded alternative to fs::read; returns TooLarge rather than a truncated
/// success. Allocation errors preserve the distinction from I/O and EOF.
#[cfg(feature="alloc")]
pub fn read_limited(path:&str,limit:usize)->Result<alloc::vec::Vec<u8>> {
 let mut f=File::open(path)?;let mut result=alloc::vec::Vec::new();let mut buffer=[0;128];
 loop{let n=f.read(&mut buffer)?;if n==0{break;}
  if n>limit.saturating_sub(result.len()){return Err(Error::TooLarge);}
  result.try_reserve(n).map_err(|_|Error::OutOfMemory)?;result.extend_from_slice(&buffer[..n]);
 }
 f.close()?;Ok(result)
}
pub fn write(path:&str,bytes:&[u8])->Result<()> {let mut f=File::create(path)?;f.write_all(bytes)?;f.close()}
