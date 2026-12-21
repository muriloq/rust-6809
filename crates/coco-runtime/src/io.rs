//! Small, allocation-free I/O interfaces. Errors are explicit; text and binary
//! I/O are separate. These APIs do not require, or claim to implement, Rust std.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]

#[doc = "PT: Interface pública `Error`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `Error`; see the module contract and bilingual reference."]
pub enum Error { Closed, Unsupported, InvalidInput, UnexpectedEof, WriteZero, OutOfMemory, TooLarge, Os(i16) }

#[doc = "PT: Interface pública `Result`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `Result`; see the module contract and bilingual reference."]
pub type Result<T> = core::result::Result<T, Error>;

#[cfg(any(test, all(target_arch="mc6809", any(target_os="decb", target_os="os9"))))]
fn checked_transfer(n: i16, requested: u16, errno: impl FnOnce() -> i16) -> Result<usize> {
    if n < 0 {
        Err(Error::Os(errno()))
    } else if n as u16 > requested {
        Err(Error::InvalidInput)
    } else {
        Ok(n as usize)
    }
}

#[doc = "PT: Interface pública `Read`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `Read`; see the module contract and bilingual reference."]
pub trait Read {
 fn read(&mut self, bytes: &mut [u8]) -> Result<usize>;
 fn read_exact(&mut self, mut bytes: &mut [u8]) -> Result<()> {
  while !bytes.is_empty() {
   let n = self.read(bytes)?;
   if n == 0 { return Err(Error::UnexpectedEof); }
   if n > bytes.len() { return Err(Error::InvalidInput); }
   bytes = &mut bytes[n..];
  }
  Ok(())
 }
}

#[doc = "PT: Interface pública `Write`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `Write`; see the module contract and bilingual reference."]
pub trait Write {
 fn write(&mut self, bytes: &[u8]) -> Result<usize>;
 fn write_all(&mut self, mut bytes: &[u8]) -> Result<()> {
  while !bytes.is_empty() {
   let n = self.write(bytes)?;
   if n == 0 { return Err(Error::WriteZero); }
   if n > bytes.len() { return Err(Error::InvalidInput); }
   bytes = &bytes[n..];
  }
  Ok(())
 }
}
/// Exclusive text console. ROM uses the 32x16 text screen; DECB uses its ROM
/// console via libdecb; OS-9 uses inherited paths 0 and 1 (including redirection).
/// LF is translated to CR on DECB/OS-9. File writes remain byte-exact.

#[doc = "PT: Interface pública `Console`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `Console`; see the module contract and bilingual reference."]
pub struct Console { row: usize, column: usize, file: Option<crate::fs::File>, error: bool }
impl Console {
 /// # Safety
 /// Own the text console exclusively. ROM requires the standard text mapping
 /// at $0400; DECB requires live BASIC firmware and no competing PIA owner.
 /// OS-9 requires valid inherited paths; concurrent readers must be excluded.

#[doc = "PT: Constrói o valor; consulte as validações e os efeitos de inicialização no contrato do tipo.\n\nEN: Construct the value; see the type contract for validation and initialization effects."]
pub unsafe fn new() -> Self { Self { row: 0, column: 0, file: None, error: false } }
 /// Send text to an owned OS-9 file instead of inherited terminal paths.
 #[cfg(target_os="os9")]

#[doc = "PT: Assume posse do arquivo/caminho para I/O e mantém seu redirecionamento.\n\nEN: Take ownership of a file/path for I/O, retaining its redirection."]
pub fn from_file(file: crate::fs::File) -> Self {Self {row:0,column:0,file:Some(file),error:false}}
 fn output_path(&self) -> i16 {self.file.as_ref().map_or(if self.error {2} else {1}, |f|f.fd)}
 fn input_path(&self) -> i16 {self.file.as_ref().map_or(0, |f|f.fd)}
 /// Ask the OS-9 path driver without consuming input. An unsupported
 /// GetStat remains an OS error. Regular files may merely acknowledge the
 /// call; this service is not an EOF test.
 #[cfg(target_os="os9")]

#[doc = "PT: Consulta prontidão; não é teste de EOF e pode ser indisponível no transporte.\n\nEN: Query readiness; this is not an EOF test and may be unsupported by the transport."]
pub fn input_ready(&self)->Result<bool>{crate::os9::input_ready(self.input_path()as u8).map_err(|e|Error::Os(e as i16))}
 /// Read the console driver's joystick service; no direct hardware access.
 #[cfg(target_os="os9")]

#[doc = "PT: Operação `joystick`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `joystick`; arguments and return follow the signature under the type contract in the library guide."]
pub fn joystick(&self,side:crate::os9::JoystickSide)->Result<crate::os9::Joystick>{crate::os9::joystick(self.input_path()as u8,side).map_err(|e|Error::Os(e as i16))}
 #[cfg(all(target_arch="mc6809", target_os="none"))]
 fn byte(&mut self, byte: u8) {
  use core::ptr::{read_volatile, write_volatile};
  if byte == b'\n' || byte == b'\r' {
   self.column = 0; self.row += 1;
  } else {
   unsafe { write_volatile((0x400+self.row*32+self.column) as *mut u8, byte.to_ascii_uppercase() & 63); }
   self.column += 1;
   if self.column == 32 { self.column = 0; self.row += 1; }
  }
  if self.row == 16 {
   unsafe {
    for i in 0..480 { write_volatile((0x400+i) as *mut u8, read_volatile((0x420+i) as *const u8)); }
    for i in 480..512 { write_volatile((0x400+i) as *mut u8, 32); }
   }
   self.row = 15;
  }
 }
}
impl Write for Console {
 fn write(&mut self, bytes: &[u8]) -> Result<usize> {
  #[cfg(all(target_arch="mc6809", target_os="none"))]
  { for &byte in bytes { self.byte(byte); } return Ok(bytes.len()); }
  #[cfg(all(target_arch="mc6809", any(target_os="decb", target_os="os9")))]
  { for &byte in bytes { let b = if byte == b'\n' { b'\r' } else { byte }; let n = native::console_write(self.output_path(), core::slice::from_ref(&b))?; if n != 1 { return Err(Error::WriteZero); } } return Ok(bytes.len()); }
  #[allow(unreachable_code)]
  { let _ = (bytes, self.row, self.column, self.output_path(), self.input_path()); Err(Error::Unsupported) }
 }
}
impl Read for Console {
 fn read(&mut self, bytes: &mut [u8]) -> Result<usize> {
  if bytes.is_empty() { return Ok(0); }
  #[cfg(all(target_arch="mc6809", any(target_os="decb", target_os="os9")))]
  { return native::console_read(self.input_path(), bytes); }
  #[allow(unreachable_code)] Err(Error::Unsupported)
 }
}
impl core::fmt::Write for Console {
 fn write_str(&mut self, s: &str) -> core::fmt::Result {
  self.write_all(s.as_bytes()).map_err(|_| core::fmt::Error)
 }
}
#[cfg(all(target_arch="mc6809", any(target_os="decb", target_os="os9")))]

#[doc = "PT: Interface pública `native`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `native`; see the module contract and bilingual reference."]
pub(crate) mod native {
 use super::{Error, Result};
 unsafe extern "C" {
  // Pointers are borrowed for the call only. The callee may access at most
  // count bytes and must return -1 with errno, or a count in 0..=count.
  fn coco_console_read(fd:i16,bytes:*mut u8,count:u16)->i16;
  fn coco_console_write(fd:i16,bytes:*const u8,count:u16)->i16;
  fn coco_service_read(fd: i16, bytes: *mut u8, count: u16) -> i16;
  fn coco_service_write(fd: i16, bytes: *const u8, count: u16) -> i16;
  fn coco_service_errno() -> i16;
 }

#[doc = "PT: Operação `count`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `count`; arguments and return follow the signature under the type contract in the library guide."]
pub fn count(n: i16) -> Result<usize> { if n < 0 { Err(Error::Os(unsafe { coco_service_errno() })) } else { Ok(n as usize) } }

 pub fn transfer_count(n: i16, requested: u16) -> Result<usize> {
     super::checked_transfer(n, requested, || unsafe { coco_service_errno() })
 }

#[doc = "PT: Operação `console_read`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `console_read`; arguments and return follow the signature under the type contract in the library guide."]
pub fn console_read(fd:i16,bytes:&mut[u8])->Result<usize>{
 if bytes.is_empty(){return Ok(0);}
 let requested=bytes.len().min(i16::MAX as usize) as u16;
 transfer_count(unsafe{coco_console_read(fd,bytes.as_mut_ptr(),requested)},requested)
}

#[doc = "PT: Operação `console_write`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `console_write`; arguments and return follow the signature under the type contract in the library guide."]
pub fn console_write(fd:i16,bytes:&[u8])->Result<usize>{
 if bytes.is_empty(){return Ok(0);}
 let requested=bytes.len().min(i16::MAX as usize) as u16;
 transfer_count(unsafe{coco_console_write(fd,bytes.as_ptr(),requested)},requested)
}

#[doc = "PT: Lê até a capacidade do buffer e retorna a contagem; zero indica fim de arquivo.\n\nEN: Read up to buffer capacity and return the count; zero indicates EOF."]
pub fn read(fd: i16, bytes: &mut [u8]) -> Result<usize> {
 if bytes.is_empty(){return Ok(0);}
 let requested=bytes.len().min(i16::MAX as usize) as u16;
 transfer_count(unsafe{coco_service_read(fd,bytes.as_mut_ptr(),requested)},requested)
}

#[doc = "PT: Escreve bytes/texto sob o contrato do transporte; a contagem pode ser parcial.\n\nEN: Write bytes/text under the transport contract; the count may be partial."]
pub fn write(fd: i16, bytes: &[u8]) -> Result<usize> {
 if bytes.is_empty(){return Ok(0);}
 let requested=bytes.len().min(i16::MAX as usize) as u16;
 transfer_count(unsafe{coco_service_write(fd,bytes.as_ptr(),requested)},requested)
}
}
#[cfg(test)]
mod tests {
 use super::*;
 struct Partial { position: usize, zero: bool }
 impl Write for Partial { fn write(&mut self, b: &[u8]) -> Result<usize> { let n=if self.zero {0} else { b.len().min(2) }; self.position+=n; Ok(n) } }
 impl Read for Partial { fn read(&mut self,b:&mut[u8])->Result<usize> {let n=if self.zero{0}else{b.len().min(2)}; for x in &mut b[..n]{*x=self.position as u8;self.position+=1;} Ok(n)} }
 struct Invalid;
 impl Read for Invalid {fn read(&mut self,b:&mut[u8])->Result<usize>{Ok(b.len()+1)}}
 impl Write for Invalid {fn write(&mut self,b:&[u8])->Result<usize>{Ok(b.len()+1)}}
 #[test] fn invalid_counts() {assert_eq!(Invalid.read_exact(&mut[0]),Err(Error::InvalidInput));assert_eq!(Invalid.write_all(&[0]),Err(Error::InvalidInput));}
 #[test]
 fn native_transfer_checks_the_exact_requested_count() {
     let unused_errno = || panic!("errno is only valid after a native failure");
     assert_eq!(checked_transfer(12, 11, unused_errno), Err(Error::InvalidInput));
     assert_eq!(checked_transfer(1, 0, unused_errno), Err(Error::InvalidInput));
     assert_eq!(checked_transfer(11, 11, unused_errno), Ok(11));
     assert_eq!(checked_transfer(6, 11, unused_errno), Ok(6));
     assert_eq!(checked_transfer(0, 0, unused_errno), Ok(0));
     assert_eq!(checked_transfer(-1, 11, || 5), Err(Error::Os(5)));
 }
 #[test] fn partial_write() { let mut p=Partial{position:0,zero:false}; assert_eq!(p.write_all(&[1;7]),Ok(()));assert_eq!(p.position,7); }
 #[test] fn partial_read() { let mut p=Partial{position:0,zero:false};let mut b=[0;7];assert_eq!(p.read_exact(&mut b),Ok(()));assert_eq!(b,[0,1,2,3,4,5,6]); }
 #[test] fn zero_progress() {let mut p=Partial{position:0,zero:true};assert_eq!(p.write_all(&[1]),Err(Error::WriteZero));assert_eq!(p.read_exact(&mut[0]),Err(Error::UnexpectedEof));assert_eq!(p.read_exact(&mut[]),Ok(()));assert_eq!(p.write_all(&[]),Ok(()));}
}

/// Single-process inherited standard streams. No shared Rust cursor or buffer.

#[doc = "PT: Interface pública `Stdin`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `Stdin`; see the module contract and bilingual reference."]
pub struct Stdin;

#[doc = "PT: Interface pública `Stdout`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `Stdout`; see the module contract and bilingual reference."]
pub struct Stdout;

#[doc = "PT: Interface pública `Stderr`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `Stderr`; see the module contract and bilingual reference."]
pub struct Stderr;

#[doc = "PT: Operação `stdin`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `stdin`; arguments and return follow the signature under the type contract in the library guide."]
pub fn stdin()->Stdin{Stdin}

#[doc = "PT: Operação `stdout`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `stdout`; arguments and return follow the signature under the type contract in the library guide."]
pub fn stdout()->Stdout{Stdout}

#[doc = "PT: Operação `stderr`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `stderr`; arguments and return follow the signature under the type contract in the library guide."]
pub fn stderr()->Stderr{Stderr}
impl Read for Stdin {
 fn read(&mut self,b:&mut[u8])->Result<usize>{
  #[cfg(all(target_arch="mc6809",any(target_os="decb",target_os="os9")))] {return native::console_read(0,b);}
  #[allow(unreachable_code)] {let _=b;Err(Error::Unsupported)}
 }
}
fn stream_write(error:bool,b:&[u8])->Result<usize>{
 #[cfg(all(target_arch="mc6809",any(target_os="decb",target_os="os9")))]
 {let mut c=unsafe{Console::new()};c.error=error;return c.write(b);}
 #[allow(unreachable_code)] {let _=(error,b);Err(Error::Unsupported)}
}
impl Write for Stdout {fn write(&mut self,b:&[u8])->Result<usize>{stream_write(false,b)}}
impl Write for Stderr {fn write(&mut self,b:&[u8])->Result<usize>{stream_write(true,b)}}
impl core::fmt::Write for Stdout {fn write_str(&mut self,s:&str)->core::fmt::Result{self.write_all(s.as_bytes()).map_err(|_|core::fmt::Error)}}
impl core::fmt::Write for Stderr {fn write_str(&mut self,s:&str)->core::fmt::Result{self.write_all(s.as_bytes()).map_err(|_|core::fmt::Error)}}

#[doc = "PT: Operação `print`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `print`; arguments and return follow the signature under the type contract in the library guide."]
pub fn print(args:core::fmt::Arguments<'_>)->core::fmt::Result{core::fmt::write(&mut stdout(),args)}

#[doc = "PT: Operação `print_error`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `print_error`; arguments and return follow the signature under the type contract in the library guide."]
pub fn print_error(args:core::fmt::Arguments<'_>)->core::fmt::Result{core::fmt::write(&mut stderr(),args)}
#[doc(hidden)]
#[doc = "PT: Operação `_print`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `_print`; arguments and return follow the signature under the type contract in the library guide."]
pub fn _print(args:core::fmt::Arguments<'_>){if print(args).is_err(){panic!("stdout write failed");}}
#[doc(hidden)]
#[doc = "PT: Operação `_eprint`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `_eprint`; arguments and return follow the signature under the type contract in the library guide."]
pub fn _eprint(args:core::fmt::Arguments<'_>){if print_error(args).is_err(){panic!("stderr write failed");}}
#[macro_export] macro_rules! print {($($arg:tt)*)=>{{$crate::io::_print(core::format_args!($($arg)*));}};}
#[macro_export] macro_rules! println {()=>{$crate::print!("\n")};($($arg:tt)*)=>{$crate::print!("{}\n",core::format_args!($($arg)*))};}
#[macro_export] macro_rules! eprint {($($arg:tt)*)=>{{$crate::io::_eprint(core::format_args!($($arg)*));}};}
#[macro_export] macro_rules! eprintln {()=>{$crate::eprint!("\n")};($($arg:tt)*)=>{$crate::eprint!("{}\n",core::format_args!($($arg)*))};}
