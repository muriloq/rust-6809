//! Byte-exact OS-9 and Disk BASIC sequential files; ROM returns Unsupported.
use crate::io::{Error, Read, Result, Write};
#[cfg(any(target_os="os9",target_os="decb"))]
use crate::io;
pub struct File { pub(crate) fd: i16 }
#[cfg(any(target_os="os9",target_os="decb"))]
unsafe extern "C" {
 fn coco_service_open(path: *const u8, create: i16) -> i16;
 fn coco_service_close(fd: i16) -> i16;
 fn coco_service_remove(path: *const u8) -> i16;
}
fn path_bytes(path: &str) -> Result<[u8;128]> {
 if path.is_empty() || path.len() >= 128 || path.bytes().any(|b| b < 32 || b >= 127) {return Err(Error::InvalidInput);}
 let mut bytes=[0;128]; bytes[..path.len()].copy_from_slice(path.as_bytes()); Ok(bytes)
}
impl File {
 pub fn open(path: &str) -> Result<Self> { Self::open_mode(path, false) }
 /// Create a new file, or truncate an existing file, for writing.
 pub fn create(path: &str) -> Result<Self> { Self::open_mode(path, true) }
 fn open_mode(path: &str, create: bool) -> Result<Self> {
  let bytes=path_bytes(path)?;
  #[cfg(any(target_os="os9",target_os="decb"))]
  { let fd=io::native::count(unsafe {coco_service_open(bytes.as_ptr(),create as i16)})?; return Ok(Self{fd:fd as i16}); }
  #[allow(unreachable_code)] {let _=(bytes,create);Err(Error::Unsupported)}
 }
 /// Close explicitly to observe close/write-back errors. Drop closes best-effort.
 pub fn close(mut self) -> Result<()> {
  let fd=self.fd; self.fd=-1;
  #[cfg(any(target_os="os9",target_os="decb"))]
  {io::native::count(unsafe {coco_service_close(fd)})?;return Ok(());}
  #[allow(unreachable_code)] {let _=fd;Err(Error::Unsupported)}
 }
}
impl Read for File {
 fn read(&mut self, bytes:&mut[u8])->Result<usize> {
  #[cfg(any(target_os="os9",target_os="decb"))] {return io::native::read(self.fd,bytes);}
  #[allow(unreachable_code)] {let _=bytes;Err(Error::Unsupported)}
 }
}
impl Write for File {
 fn write(&mut self, bytes:&[u8])->Result<usize> {
  #[cfg(any(target_os="os9",target_os="decb"))] {return io::native::write(self.fd,bytes);}
  #[allow(unreachable_code)] {let _=bytes;Err(Error::Unsupported)}
 }
}
impl Drop for File {
 fn drop(&mut self) {
  #[cfg(any(target_os="os9",target_os="decb"))]
  if self.fd>=0 {unsafe {coco_service_close(self.fd);}}
 }
}
pub fn remove_file(path:&str)->Result<()> {
 let bytes=path_bytes(path)?;
 #[cfg(any(target_os="os9",target_os="decb"))]
 {io::native::count(unsafe {coco_service_remove(bytes.as_ptr())})?;return Ok(());}
 #[allow(unreachable_code)] {let _=bytes;Err(Error::Unsupported)}
}
#[cfg(test)] mod tests {
 use super::*;
 #[test] fn valid_path() {assert_eq!(&path_bytes("/dd/test").unwrap()[..9],b"/dd/test\0");}
 #[test] fn invalid_paths() {for p in ["","a\0b","a\rb","a\nb","é"] {assert_eq!(path_bytes(p),Err(Error::InvalidInput));}assert_eq!(path_bytes(core::str::from_utf8(&[b'a';128]).unwrap()),Err(Error::InvalidInput));assert!(path_bytes(core::str::from_utf8(&[b'a';127]).unwrap()).is_ok());}
 #[test] fn absent_filesystem() {assert!(matches!(File::open("/x"),Err(Error::Unsupported)));}
}

#[cfg(any(target_os="os9",target_os="decb"))]
unsafe extern "C" {
 fn coco_service_dir_open(path:*const u8)->i16;
 fn coco_service_dir_next(fd:i16,name:*mut u8)->i16;
}
/// Flat entry name. No metadata syscall or heap allocation is implicit.
pub struct DirEntry {name:[u8;128],len:usize}
impl DirEntry {pub fn file_name(&self)->&str {unsafe{core::str::from_utf8_unchecked(&self.name[..self.len])}}}
pub struct ReadDir {file:File,done:bool}
pub fn read_dir(path:&str)->Result<ReadDir>{
 let bytes=path_bytes(path)?;
 #[cfg(any(target_os="os9",target_os="decb"))]
 {let fd=io::native::count(unsafe{coco_service_dir_open(bytes.as_ptr())})?;return Ok(ReadDir{file:File{fd:fd as i16},done:false});}
 #[allow(unreachable_code)] {let _=bytes;Err(Error::Unsupported)}
}
impl Iterator for ReadDir {
 type Item=Result<DirEntry>;
 fn next(&mut self)->Option<Self::Item>{
  if self.done{return None;}
  let mut name=[0;128];
  #[cfg(any(target_os="os9",target_os="decb"))]
  {
   match io::native::count(unsafe{coco_service_dir_next(self.file.fd,name.as_mut_ptr())}) {
    Err(e)=>{self.done=true;return Some(Err(e));},
    Ok(0)=>{self.done=true;return None;},
    Ok(1)=>{},_=>{self.done=true;return Some(Err(Error::InvalidInput));}
   }
   let len=name.iter().position(|&b|b==0).unwrap_or(128);
   if len==0 || len==128 || core::str::from_utf8(&name[..len]).is_err(){self.done=true;return Some(Err(Error::InvalidInput));}
   return Some(Ok(DirEntry{name,len}));
  }
  #[allow(unreachable_code)] {let _=(&mut name,self.file.fd);self.done=true;Some(Err(Error::Unsupported))}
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
