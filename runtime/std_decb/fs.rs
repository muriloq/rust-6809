//! RS-DOS-backed portable file operations. The filesystem is flat; links,
//! subdirectories and per-file permission bits have no on-disk representation.
use crate::{ffi::OsString,fmt,io::{self,Read,Write,Seek,SeekFrom},path::{Path,PathBuf}};
use coco_runtime::{fs as native,io as nio};
use coco_runtime::platform::*;
fn checked(n:i16)->io::Result<usize>{if n<0{Err(io::Error::last_os_error())}else{Ok(n as usize)}}
fn unsupported<T>()->io::Result<T>{Err(io::ErrorKind::Unsupported.into())}
pub(crate) fn native_path(path:&Path)->io::Result<native::PathBuffer>{
 let b=path.as_os_str().as_encoded_bytes();
 #[cfg(target_os="decb")] {let stripped=if b.starts_with(b"/")&&b.len()>1{&b[1..]}else if b.len()>=3&&(b'0'..=b'3').contains(&b[0])&&&b[1..3]==b":/"{&b[3..]}else{b};if stripped.contains(&b'/')&&b!=b"/"{return Err(io::ErrorKind::NotADirectory.into());}}
 io::result(native::PathBuffer::new(b))
}
pub struct File{inner:native::File}
impl fmt::Debug for File{fn fmt(&self,f:&mut fmt::Formatter<'_>)->fmt::Result{f.debug_struct("File").field("fd",&self.inner.as_raw_fd()).finish()}}
impl File{
 pub fn open<P:AsRef<Path>>(p:P)->io::Result<Self>{OpenOptions::new().read(true).open(p)}
 pub fn create<P:AsRef<Path>>(p:P)->io::Result<Self>{OpenOptions::new().write(true).create(true).truncate(true).open(p)}
 pub fn create_new<P:AsRef<Path>>(p:P)->io::Result<Self>{OpenOptions::new().write(true).create_new(true).open(p)}
 pub fn options()->OpenOptions{OpenOptions::new()}
 pub fn sync_all(&self)->io::Result<()>{io::result(self.inner.sync_all())}
 pub fn sync_data(&self)->io::Result<()>{self.sync_all()}
 pub fn metadata(&self)->io::Result<Metadata>{let m=io::result(self.inner.metadata())?;Ok(Metadata{size:m.len(),kind:FileType(if m.is_dir(){2}else{1}),readonly:m.readonly()})}
 pub fn try_clone(&self)->io::Result<Self>{Ok(Self{inner:io::result(self.inner.try_clone())?})}
 pub fn set_len(&self,size:u64)->io::Result<()>{io::result(self.inner.set_len(size))}
 pub fn set_permissions(&self,p:Permissions)->io::Result<()>{io::result(self.inner.set_readonly(p.readonly()))}
 fn read_inner(&self,b:&mut[u8])->io::Result<usize>{io::result(self.inner.read_bytes(b))}
 fn write_inner(&self,b:&[u8])->io::Result<usize>{io::result(self.inner.write_bytes(b))}
 fn seek_inner(&self,p:SeekFrom)->io::Result<u64>{io::result(self.inner.seek(match p{SeekFrom::Start(n)=>native::SeekFrom::Start(n),SeekFrom::Current(n)=>native::SeekFrom::Current(n),SeekFrom::End(n)=>native::SeekFrom::End(n)}))}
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
 pub fn open<P:AsRef<Path>>(&self,p:P)->io::Result<File>{let name=native_path(p.as_ref())?;let mode=(self.read as i16)|((self.write as i16)<<1)|((self.append as i16)<<2)|((self.create as i16)<<3)|((self.truncate as i16)<<4)|((self.create_new as i16)<<5);let fd=checked(unsafe{coco_std_open(name.as_ptr().cast(),mode)})?;Ok(File{inner:unsafe{native::File::from_raw_fd(fd as i16)}})}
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
impl crate::os::fd::AsRawFd for File{fn as_raw_fd(&self)->crate::os::fd::RawFd{self.inner.as_raw_fd()}}
impl crate::os::fd::IntoRawFd for File{fn into_raw_fd(self)->crate::os::fd::RawFd{self.inner.into_raw_fd()}}
impl crate::os::fd::FromRawFd for File{unsafe fn from_raw_fd(fd:crate::os::fd::RawFd)->Self{Self{inner:unsafe{native::File::from_raw_fd(fd)}}}}
impl crate::os::fd::AsFd for File{fn as_fd(&self)->crate::os::fd::BorrowedFd<'_>{unsafe{crate::os::fd::BorrowedFd::borrow_raw(self.inner.as_raw_fd())}}}
impl From<crate::os::fd::OwnedFd> for File{fn from(fd:crate::os::fd::OwnedFd)->Self{use crate::os::fd::{IntoRawFd,FromRawFd};unsafe{Self::from_raw_fd(fd.into_raw_fd())}}}
impl From<File> for crate::os::fd::OwnedFd{fn from(f:File)->Self{use crate::os::fd::{IntoRawFd,FromRawFd};unsafe{Self::from_raw_fd(f.into_raw_fd())}}}
impl io::IsTerminal for File{fn is_terminal(&self)->bool{unsafe extern "C"{fn coco_std_is_terminal(fd:i16)->i16;}unsafe{coco_std_is_terminal(self.inner.as_raw_fd())!=0}}}

#[cfg(target_os="os9")]#[path="fs_os9.rs"]mod platform;
#[cfg(target_os="os9")]pub use platform::{canonicalize,create_dir,create_dir_all,remove_dir,remove_dir_all};
#[cfg(target_os="os9")]pub(crate) use platform::current_dir;
