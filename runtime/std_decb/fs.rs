//! RS-DOS-backed portable file operations. The filesystem is flat; links,
//! subdirectories and per-file permission bits have no on-disk representation.
use crate::{ffi::{CString,OsString},fmt,io::{self,Read,Write,Seek,SeekFrom},path::{Path,PathBuf}};
use coco_runtime::{fs as native,io as nio};
unsafe extern "C" {
 fn coco_std_open(p:*const u8,mode:i16)->i16;fn coco_std_close(fd:i16)->i16;fn coco_std_dup(fd:i16)->i16;
 fn coco_std_read(fd:i16,p:*mut u8,n:u16)->i16;fn coco_std_write(fd:i16,p:*const u8,n:u16)->i16;
 fn coco_std_seek(fd:i16,pos:u32)->i16;fn coco_std_tell(fd:i16,pos:*mut u32)->i16;
 fn coco_std_sync(fd:i16)->i16;fn coco_std_set_len(fd:i16,size:u32)->i16;fn coco_std_file_size(fd:i16,size:*mut u32)->i16;
 fn coco_std_stat(p:*const u8,size:*mut u32,kind:*mut i16)->i16;fn coco_std_rename(a:*const u8,b:*const u8)->i16;fn coco_std_remove(p:*const u8)->i16;
}
fn checked(n:i16)->io::Result<usize>{if n<0{Err(io::Error::last_os_error())}else{Ok(n as usize)}}
fn unsupported<T>()->io::Result<T>{Err(io::ErrorKind::Unsupported.into())}
#[cfg(target_os="decb")]
pub(crate) fn native_path(path:&Path)->io::Result<CString>{
 let b=path.as_os_str().as_encoded_bytes();let mut out=Vec::new();
 if b.len()>=3 && b[0]>=b'0'&&b[0]<=b'3'&&b[1]==b':'&&b[2]==b'/'{
  if b.len()==3 {out.extend_from_slice(&b[..2]);}else{out.extend_from_slice(&b[3..]);out.push(b':');out.push(b[0]);}
 }else{out.extend_from_slice(if b.starts_with(b"/")&&b.len()>1{&b[1..]}else{b});}
 if out.contains(&b'/')&&out.as_slice()!=b"/"{return Err(io::ErrorKind::NotADirectory.into());}
 CString::new(out).map_err(|_|io::ErrorKind::InvalidInput.into())
}
#[cfg(target_os="os9")]
pub(crate) fn native_path(path:&Path)->io::Result<CString>{let b=path.as_os_str().as_encoded_bytes();if b.is_empty()||b.len()>=128||b.iter().any(|&v|v<=32||v>=127){return Err(io::ErrorKind::InvalidInput.into());}CString::new(b).map_err(|_|io::ErrorKind::InvalidInput.into())}
pub struct File{fd:i16}
impl fmt::Debug for File{fn fmt(&self,f:&mut fmt::Formatter<'_>)->fmt::Result{f.debug_struct("File").field("fd",&self.fd).finish()}}
impl Drop for File{fn drop(&mut self){unsafe{coco_std_close(self.fd);}}}
impl File{
 pub fn open<P:AsRef<Path>>(p:P)->io::Result<Self>{OpenOptions::new().read(true).open(p)}
 pub fn create<P:AsRef<Path>>(p:P)->io::Result<Self>{OpenOptions::new().write(true).create(true).truncate(true).open(p)}
 pub fn create_new<P:AsRef<Path>>(p:P)->io::Result<Self>{OpenOptions::new().write(true).create_new(true).open(p)}
 pub fn options()->OpenOptions{OpenOptions::new()}
 pub fn sync_all(&self)->io::Result<()>{checked(unsafe{coco_std_sync(self.fd)})?;Ok(())}
 pub fn sync_data(&self)->io::Result<()>{self.sync_all()}
 pub fn metadata(&self)->io::Result<Metadata>{let mut n=0;checked(unsafe{coco_std_file_size(self.fd,&mut n)})?;
  #[cfg(target_os="decb")]let kind=1i16;
  #[cfg(target_os="os9")]let kind={unsafe extern "C"{fn coco_std_file_kind(fd:i16,kind:*mut i16)->i16;}let mut k=0;checked(unsafe{coco_std_file_kind(self.fd,&mut k)})?;k};
  Ok(Metadata{size:n as u64,kind:FileType((kind&3) as u8),readonly:kind&4!=0})}
 pub fn try_clone(&self)->io::Result<Self>{Ok(Self{fd:checked(unsafe{coco_std_dup(self.fd)})? as i16})}
 pub fn set_len(&self,size:u64)->io::Result<()>{let size=u32::try_from(size).map_err(|_|io::ErrorKind::FileTooLarge)?;checked(unsafe{coco_std_set_len(self.fd,size)})?;Ok(())}
 pub fn set_permissions(&self,p:Permissions)->io::Result<()>{
  #[cfg(target_os="os9")] {unsafe extern "C"{fn coco_std_readonly(fd:i16,readonly:i16)->i16;}checked(unsafe{coco_std_readonly(self.fd,p.readonly() as i16)})?;Ok(())}
  #[cfg(target_os="decb")] {if p.readonly(){unsupported()}else{self.metadata()?;Ok(())}}
 }
 fn read_inner(&self,b:&mut[u8])->io::Result<usize>{checked(unsafe{coco_std_read(self.fd,b.as_mut_ptr(),b.len().min(32767) as u16)})}
 fn write_inner(&self,b:&[u8])->io::Result<usize>{checked(unsafe{coco_std_write(self.fd,b.as_ptr(),b.len().min(32767) as u16)})}
 fn seek_inner(&self,from:SeekFrom)->io::Result<u64>{
  let position=match from{SeekFrom::Start(n)=>n,SeekFrom::Current(delta)=>{let mut n=0;checked(unsafe{coco_std_tell(self.fd,&mut n)})?;(n as u64).checked_add_signed(delta).ok_or(io::ErrorKind::InvalidInput)?},SeekFrom::End(delta)=>self.metadata()?.len().checked_add_signed(delta).ok_or(io::ErrorKind::InvalidInput)?};
  let n=u32::try_from(position).map_err(|_|io::ErrorKind::InvalidInput)?;checked(unsafe{coco_std_seek(self.fd,n)})?;Ok(position)
 }
}
impl Read for File{fn read(&mut self,b:&mut[u8])->io::Result<usize>{self.read_inner(b)}}
impl Read for &File{fn read(&mut self,b:&mut[u8])->io::Result<usize>{self.read_inner(b)}}
impl Write for File{fn write(&mut self,b:&[u8])->io::Result<usize>{self.write_inner(b)}fn flush(&mut self)->io::Result<()>{if cfg!(target_os="os9"){Ok(())}else{self.sync_all()}}}
impl Write for &File{fn write(&mut self,b:&[u8])->io::Result<usize>{self.write_inner(b)}fn flush(&mut self)->io::Result<()>{if cfg!(target_os="os9"){Ok(())}else{self.sync_all()}}}
impl Seek for File{fn seek(&mut self,p:SeekFrom)->io::Result<u64>{self.seek_inner(p)}}
impl Seek for &File{fn seek(&mut self,p:SeekFrom)->io::Result<u64>{self.seek_inner(p)}}
#[derive(Clone,Debug,Default)]pub struct OpenOptions{read:bool,write:bool,append:bool,truncate:bool,create:bool,create_new:bool}
impl OpenOptions{
 pub fn new()->Self{Self::default()}
 pub fn read(&mut self,b:bool)->&mut Self{self.read=b;self}pub fn write(&mut self,b:bool)->&mut Self{self.write=b;self}
 pub fn append(&mut self,b:bool)->&mut Self{self.append=b;self}pub fn truncate(&mut self,b:bool)->&mut Self{self.truncate=b;self}
 pub fn create(&mut self,b:bool)->&mut Self{self.create=b;self}pub fn create_new(&mut self,b:bool)->&mut Self{self.create_new=b;self}
 pub fn open<P:AsRef<Path>>(&self,p:P)->io::Result<File>{let name=native_path(p.as_ref())?;let mode=(self.read as i16)|((self.write as i16)<<1)|((self.append as i16)<<2)|((self.create as i16)<<3)|((self.truncate as i16)<<4)|((self.create_new as i16)<<5);let fd=checked(unsafe{coco_std_open(name.as_ptr().cast(),mode)})?;Ok(File{fd:fd as i16})}
}
#[derive(Clone,Debug)]pub struct Metadata{size:u64,kind:FileType,readonly:bool}
impl Metadata{pub fn len(&self)->u64{self.size}pub fn is_file(&self)->bool{self.kind.is_file()}pub fn is_dir(&self)->bool{self.kind.is_dir()}pub fn is_symlink(&self)->bool{false}pub fn file_type(&self)->FileType{self.kind}pub fn permissions(&self)->Permissions{Permissions(self.readonly)}}
#[derive(Clone,Copy,Debug,Eq,PartialEq,Hash)]pub struct FileType(u8);
impl FileType{pub fn is_file(&self)->bool{self.0==1}pub fn is_dir(&self)->bool{self.0==2}pub fn is_symlink(&self)->bool{false}}
#[derive(Clone,Debug,Eq,PartialEq)]pub struct Permissions(bool);
impl Permissions{pub fn readonly(&self)->bool{self.0}pub fn set_readonly(&mut self,b:bool){self.0=b;}}
pub struct ReadDir{inner:native::ReadDir,path:PathBuf}
impl fmt::Debug for ReadDir{fn fmt(&self,f:&mut fmt::Formatter<'_>)->fmt::Result{f.debug_struct("ReadDir").field("path",&self.path).finish()}}
pub struct DirEntry{name:OsString,path:PathBuf}
impl fmt::Debug for DirEntry{fn fmt(&self,f:&mut fmt::Formatter<'_>)->fmt::Result{f.debug_struct("DirEntry").field("name",&self.name).finish()}}
impl DirEntry{pub fn file_name(&self)->OsString{self.name.clone()}pub fn path(&self)->PathBuf{self.path.join(&self.name)}pub fn metadata(&self)->io::Result<Metadata>{metadata(self.path())}pub fn file_type(&self)->io::Result<FileType>{self.metadata().map(|m|m.file_type())}}
impl Iterator for ReadDir{type Item=io::Result<DirEntry>;fn next(&mut self)->Option<Self::Item>{self.inner.next().map(|v|{let e=io::result(v)?;Ok(DirEntry{name:OsString::from(e.file_name()),path:self.path.clone()})})}}
pub fn read_dir<P:AsRef<Path>>(p:P)->io::Result<ReadDir>{let path=p.as_ref();let name=native_path(path)?;Ok(ReadDir{inner:io::result(native::read_dir(name.to_str().map_err(|_|io::ErrorKind::InvalidInput)?))?,path:path.to_owned()})}
pub fn read<P:AsRef<Path>>(p:P)->io::Result<Vec<u8>>{let mut f=File::open(p)?;let mut out=Vec::new();f.read_to_end(&mut out)?;Ok(out)}
pub fn read_to_string<P:AsRef<Path>>(p:P)->io::Result<String>{let mut f=File::open(p)?;let mut out=String::new();f.read_to_string(&mut out)?;Ok(out)}
pub fn write<P:AsRef<Path>,C:AsRef<[u8]>>(p:P,data:C)->io::Result<()>{let mut f=File::create(p)?;f.write_all(data.as_ref())?;f.flush()}
pub fn remove_file<P:AsRef<Path>>(p:P)->io::Result<()>{let name=native_path(p.as_ref())?;checked(unsafe{coco_std_remove(name.as_ptr().cast())})?;Ok(())}
pub fn metadata<P:AsRef<Path>>(p:P)->io::Result<Metadata>{let name=native_path(p.as_ref())?;let mut size=0;let mut kind=0;checked(unsafe{coco_std_stat(name.as_ptr().cast(),&mut size,&mut kind)})?;Ok(Metadata{size:size as u64,kind:FileType((kind&3) as u8),readonly:kind&4!=0})}
pub fn symlink_metadata<P:AsRef<Path>>(p:P)->io::Result<Metadata>{metadata(p)}
pub fn exists<P:AsRef<Path>>(p:P)->io::Result<bool>{match metadata(p){Ok(_)=>Ok(true),Err(e)if e.kind()==io::ErrorKind::NotFound=>Ok(false),Err(e)=>Err(e)}}
#[cfg(target_os="decb")]
pub fn canonicalize<P:AsRef<Path>>(p:P)->io::Result<PathBuf>{let path=p.as_ref();let info=metadata(path)?;let name=native_path(path)?;let bytes=name.as_bytes();if info.is_dir(){return Ok(if bytes.len()==2&&bytes[1]==b':'{PathBuf::from(format!("{}:/",bytes[0] as char))}else{PathBuf::from("0:/")});}let uppercase=name.to_str().map_err(|_|io::ErrorKind::InvalidInput)?.to_ascii_uppercase();if let Some((name,drive))=uppercase.rsplit_once(':'){Ok(PathBuf::from(format!("{}:/{}",drive,name)))}else{Ok(PathBuf::from(format!("0:/{}",uppercase)))}}
pub fn read_link<P:AsRef<Path>>(p:P)->io::Result<PathBuf>{metadata(p)?;Err(io::ErrorKind::InvalidInput.into())}
pub fn rename<P:AsRef<Path>,Q:AsRef<Path>>(a:P,b:Q)->io::Result<()>{let a=native_path(a.as_ref())?;let b=native_path(b.as_ref())?;checked(unsafe{coco_std_rename(a.as_ptr().cast(),b.as_ptr().cast())})?;Ok(())}
pub fn copy<P:AsRef<Path>,Q:AsRef<Path>>(a:P,b:Q)->io::Result<u64>{let from=canonicalize(a.as_ref())?;if let Ok(to)=canonicalize(b.as_ref()){if from==to{return Err(io::ErrorKind::InvalidInput.into());}}let mut a=File::open(a)?;let mut b=File::create(b)?;let count=io::copy(&mut a,&mut b)?;b.flush()?;Ok(count)}
#[cfg(target_os="decb")]
pub fn create_dir<P:AsRef<Path>>(p:P)->io::Result<()>{if metadata(p.as_ref()).map(|m|m.is_dir()).unwrap_or(false){Err(io::ErrorKind::AlreadyExists.into())}else{unsupported()}}
#[cfg(target_os="decb")]
pub fn create_dir_all<P:AsRef<Path>>(p:P)->io::Result<()>{if metadata(p.as_ref()).map(|m|m.is_dir()).unwrap_or(false){Ok(())}else{unsupported()}}
#[cfg(target_os="decb")]
pub fn remove_dir<P:AsRef<Path>>(p:P)->io::Result<()>{if metadata(p.as_ref())?.is_dir(){Err(io::ErrorKind::PermissionDenied.into())}else{Err(io::ErrorKind::NotADirectory.into())}}
#[cfg(target_os="decb")]
pub fn remove_dir_all<P:AsRef<Path>>(p:P)->io::Result<()>{remove_dir(p)}
pub fn hard_link<P:AsRef<Path>,Q:AsRef<Path>>(a:P,_b:Q)->io::Result<()>{metadata(a)?;unsupported()}
pub fn set_permissions<P:AsRef<Path>>(p:P,permissions:Permissions)->io::Result<()>{
 #[cfg(target_os="os9")] {let name=native_path(p.as_ref())?;unsafe extern "C"{fn coco_std_chmod(p:*const u8,readonly:i16)->i16;}checked(unsafe{coco_std_chmod(name.as_ptr().cast(),permissions.readonly()as i16)})?;Ok(())}
 #[cfg(target_os="decb")] {metadata(p)?;if permissions.readonly(){unsupported()}else{Ok(())}}
}
#[derive(Debug,Default)]pub struct DirBuilder{recursive:bool}
impl DirBuilder{pub fn new()->Self{Self::default()}pub fn recursive(&mut self,recursive:bool)->&mut Self{self.recursive=recursive;self}pub fn create<P:AsRef<Path>>(&self,p:P)->io::Result<()>{if self.recursive{create_dir_all(p)}else{create_dir(p)}}}
impl crate::os::fd::AsRawFd for File{fn as_raw_fd(&self)->crate::os::fd::RawFd{self.fd}}
impl crate::os::fd::IntoRawFd for File{fn into_raw_fd(self)->crate::os::fd::RawFd{let fd=self.fd;core::mem::forget(self);fd}}
impl crate::os::fd::FromRawFd for File{unsafe fn from_raw_fd(fd:crate::os::fd::RawFd)->Self{assert!(fd>=0);Self{fd}}}
impl crate::os::fd::AsFd for File{fn as_fd(&self)->crate::os::fd::BorrowedFd<'_>{unsafe{crate::os::fd::BorrowedFd::borrow_raw(self.fd)}}}
impl From<crate::os::fd::OwnedFd> for File{fn from(fd:crate::os::fd::OwnedFd)->Self{use crate::os::fd::{IntoRawFd,FromRawFd};unsafe{Self::from_raw_fd(fd.into_raw_fd())}}}
impl From<File> for crate::os::fd::OwnedFd{fn from(f:File)->Self{use crate::os::fd::{IntoRawFd,FromRawFd};unsafe{Self::from_raw_fd(f.into_raw_fd())}}}
impl io::IsTerminal for File{fn is_terminal(&self)->bool{unsafe extern "C"{fn coco_std_is_terminal(fd:i16)->i16;}unsafe{coco_std_is_terminal(self.fd)!=0}}}

#[cfg(target_os="os9")]#[path="fs_os9.rs"]mod platform;
#[cfg(target_os="os9")]pub use platform::{canonicalize,create_dir,create_dir_all,remove_dir,remove_dir_all};
#[cfg(target_os="os9")]pub(crate) use platform::current_dir;
