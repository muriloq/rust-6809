//! Firmware-backed CoCo 1/2 drivers. IRQ callbacks must not call firmware or allocate.
use core::{marker::PhantomData,ptr::{read_volatile as read,write_volatile as write}};
use crate::critical;
#[cfg(coco_all_ram)]
unsafe extern "C" { fn coco_banked_basic_validate(kind:u8)->u16; }
unsafe extern "C"{
 fn coco_basic_putc(byte:u8);
 fn coco_basic_poll()->u8;
 fn coco_basic_joysticks(out:*mut u8);
 fn coco_basic_fp_from_i16(request:*mut u8);
 fn coco_basic_fp_to_i16(value:*const u8)->i16;
 fn coco_basic_fp_binary(request:*mut u8);
 fn coco_basic_fp_unary(request:*mut u8);
}
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
#[doc = "PT: Interface pública `Error`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `Error`; see the module contract and bilingual reference."]
pub enum Error{NotInitialized,OutOfRange,Busy,UnsupportedSource,FloatDivisionByZero,FloatDomain,FloatOutOfRange}

#[doc = "PT: Interface pública `Firmware`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `Firmware`; see the module contract and bilingual reference."]
pub struct Firmware{_local:PhantomData<*mut ()>}
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
#[doc = "PT: Interface pública `Joysticks`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `Joysticks`; see the module contract and bilingual reference."]
pub struct Joysticks{pub right_x:u8,pub right_y:u8,pub left_x:u8,pub left_y:u8,pub buttons:u8}

/// A packed five-byte Color BASIC floating-point value, not IEEE-754.
/// The bytes are the format stored in BASIC numeric variables: biased exponent,
/// sign in the high bit of the first mantissa byte, and 31 stored fraction bits.
/// The normalized leading significand bit is implicit.
#[derive(Clone,Copy,Debug,PartialEq,Eq)]

#[doc = "PT: Interface pública `BasicFloat`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `BasicFloat`; see the module contract and bilingual reference."]
pub struct BasicFloat([u8;5]);
impl BasicFloat{

#[doc = "PT: Interface pública `ZERO`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `ZERO`; see the module contract and bilingual reference."]
pub const ZERO:Self=Self([0;5]);

#[doc = "PT: Interface pública `ONE`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `ONE`; see the module contract and bilingual reference."]
pub const ONE:Self=Self([0x81,0,0,0,0]);
 /// Color BASIC packed representation of pi (not an IEEE constant).

#[doc = "PT: Interface pública `PI`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `PI`; see the module contract and bilingual reference."]
pub const PI:Self=Self([0x82,0x49,0x0f,0xda,0xa2]);
 /// Color BASIC packed representation of e (not an IEEE constant).

#[doc = "PT: Interface pública `E`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `E`; see the module contract and bilingual reference."]
pub const E:Self=Self([0x82,0x2d,0xf8,0x54,0x59]);
 /// Construct from five packed Color BASIC bytes. This does not convert IEEE values.

#[doc = "PT: Operação `from_packed_bytes`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `from_packed_bytes`; arguments and return follow the signature under the type contract in the library guide."]
pub const fn from_packed_bytes(bytes:[u8;5])->Self{Self(bytes)}

#[doc = "PT: Operação `packed_bytes`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `packed_bytes`; arguments and return follow the signature under the type contract in the library guide."]
pub const fn packed_bytes(self)->[u8;5]{self.0}

#[doc = "PT: Operação `is_zero`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `is_zero`; arguments and return follow the signature under the type contract in the library guide."]
pub const fn is_zero(self)->bool{self.0[0]==0}
}

impl Firmware{
 /// # Safety
 /// BASIC ROM/RAM must be live; own its console, keyboard, analog mux and PIAs
 /// exclusively. Do not use from IRQ/FIRQ/NMI callbacks. Banked applications
 /// require the supported coco_all_ram launch profile and its ROM gates.
 /// Installed callbacks/guards must finish before returning to BASIC.

#[doc = "PT: Adquire o recurso sob o contrato de exclusividade e estado inicial descrito no tipo.\n\nEN: Acquire the resource under the exclusivity and initial-state contract described by its type."]
pub unsafe fn claim()->Result<Self,Error>{
  #[cfg(coco_all_ram)]
  let valid=critical::with(|_|unsafe{coco_banked_basic_validate(0)!=0});
  #[cfg(not(coco_all_ram))]
  let valid=critical::with(|_|unsafe{
   let ptr=|a:usize|u16::from_be_bytes([read(a as*const u8),read((a+1)as*const u8)]);
   [0xa000,0xa002,0xa00a].iter().all(|&a|(0xa000..0xc000).contains(&ptr(a)))&&
    read(0x010c as*const u8)==0x7e&&read(0x010f as*const u8)==0x7e&&(0x0400..0x0600).contains(&ptr(0x88))
  });
  if valid{Ok(Self{_local:PhantomData})}else{Err(Error::NotInitialized)}
 }
 /// Enable Color BASIC's ROM floating-point routines when the mapped ROM has
 /// the expected 1.2/1.3 entry-point signatures. Disk BASIC must remain mapped.

#[doc = "PT: Operação `float_math`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `float_math`; arguments and return follow the signature under the type contract in the library guide."]
pub fn float_math(&mut self)->Result<FloatMath<'_>,Error>{
  #[cfg(coco_all_ram)]
  let compatible=unsafe{coco_banked_basic_validate(1)!=0};
  #[cfg(not(coco_all_ram))]
  let compatible=unsafe{
   read(0xa001 as*const u8)==0xcb&&
   read(0xb9c5 as*const u8)==0x5d&&read(0xb9c6 as*const u8)==0x10&&read(0xb9c7 as*const u8)==0x27&&
   read(0xb4f4 as*const u8)==0x0f&&read(0xb4f5 as*const u8)==0x06&&
   read(0xb3ed as*const u8)==0xbd&&read(0xb3ee as*const u8)==0xb1&&read(0xb3ef as*const u8)==0x43&&
   read(0xbc14 as*const u8)==0x34&&read(0xbc15 as*const u8)==0x02&&read(0xbc16 as*const u8)==0xec&&read(0xbc17 as*const u8)==0x01
  };
  if compatible{Ok(FloatMath{_firmware:self})}else{Err(Error::UnsupportedSource)}
 }
 /// Open Extended Color BASIC's transcendental function package. This checks
 /// the mapped ECB 1.1 ROM as well as Color BASIC before exposing its entrypoints.

#[doc = "PT: Operação `extended_float_math`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `extended_float_math`; arguments and return follow the signature under the type contract in the library guide."]
pub fn extended_float_math(&mut self)->Result<ExtendedFloatMath<'_>,Error>{
  let base=self.float_math()?;
  #[cfg(coco_all_ram)]
  let extended=unsafe{coco_banked_basic_validate(2)!=0};
  #[cfg(not(coco_all_ram))]
  let extended=unsafe{
   read(0x8000 as*const u8)==b'E'&&read(0x8001 as*const u8)==b'X'&&
   read(0x8257 as*const u8)==0x83&&read(0x8258 as*const u8)==0xb0&&
   read(0x8259 as*const u8)==0x83&&read(0x825a as*const u8)==0x78&&
   read(0x8265 as*const u8)==0x84&&read(0x8266 as*const u8)==0x80&&
   read(0x83ab as*const u8)==0x81&&read(0x83ac as*const u8)==0x49
  };
  if extended{Ok(ExtendedFloatMath{inner:base})}else{Err(Error::UnsupportedSource)}
 }

#[doc = "PT: Escreve bytes/texto sob o contrato do transporte; a contagem pode ser parcial.\n\nEN: Write bytes/text under the transport contract; the count may be partial."]
pub fn write(&mut self,bytes:&[u8]){for &b in bytes{unsafe{coco_basic_putc(b);}}}

#[doc = "PT: Operação `poll_key`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `poll_key`; arguments and return follow the signature under the type contract in the library guide."]
pub fn poll_key(&mut self)->Option<u8>{match unsafe{coco_basic_poll()}{0=>None,v=>Some(v)}}

#[doc = "PT: Limpa o destino conforme o contrato do tipo; não seleciona outro modo de vídeo.\n\nEN: Clear the destination under its type contract; does not select a different video mode."]
pub fn clear(&mut self){critical::with(|_|unsafe{for a in 0x400..0x600{write(a as*mut u8,0x60);}write(0x88 as*mut u8,4);write(0x89 as*mut u8,0);});}

#[doc = "PT: Atualiza/oculta o cursor conforme o backend, sem rolagem implícita.\n\nEN: Update/hide the backend cursor without implicit scrolling."]
pub fn cursor(&mut self,row:u8,col:u8)->Result<(),Error>{
  if row>=16||col>=32{return Err(Error::OutOfRange);}
  let b=(0x400u16+(row as u16)*32+col as u16).to_be_bytes();critical::with(|_|unsafe{write(0x88 as*mut u8,b[0]);write(0x89 as*mut u8,b[1]);});Ok(())
 }

#[doc = "PT: Operação `joysticks`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `joysticks`; arguments and return follow the signature under the type contract in the library guide."]
pub fn joysticks(&mut self)->Joysticks{let mut b=[0;5];unsafe{coco_basic_joysticks(b.as_mut_ptr());}Joysticks{right_x:b[0],right_y:b[1],left_x:b[2],left_y:b[3],buttons:b[4]}}
 /// Own the shared analog mux until the guard is dropped. This temporarily
 /// excludes joystick/keyboard firmware calls through this Firmware token.

#[doc = "PT: Operação `audio`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `audio`; arguments and return follow the signature under the type contract in the library guide."]
pub fn audio(&mut self)->Audio<'_>{
  let saved=critical::with(|_|unsafe{
   let ca=read(0xff01 as*const u8);let cb=read(0xff03 as*const u8);let gate=read(0xff23 as*const u8);let dac_ctrl=read(0xff21 as*const u8);
   write(0xff21 as*mut u8,dac_ctrl|4);let value=read(0xff20 as*const u8);
   write(0xff21 as*mut u8,dac_ctrl&!4);let ddr=read(0xff20 as*const u8);write(0xff20 as*mut u8,ddr|0xfc);write(0xff21 as*mut u8,dac_ctrl|4);
   write(0xff01 as*mut u8,ca&!8);write(0xff03 as*mut u8,cb&!8);write(0xff23 as*mut u8,gate|8);
   [ca,cb,gate,dac_ctrl,value,ddr]
  });Audio{_firmware:self,saved}
 }
}

/// A borrowed handle to the Color BASIC software floating-point package.
/// Calls mask IRQ/FIRQ, switch DP to BASIC's direct page, and restore both on return.

#[doc = "PT: Interface pública `FloatMath`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `FloatMath`; see the module contract and bilingual reference."]
pub struct FloatMath<'a>{_firmware:&'a mut Firmware}
impl FloatMath<'_>{
 /// Convert a signed 16-bit integer using BASIC's GIVABF routine.

#[doc = "PT: Operação `from_i16`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `from_i16`; arguments and return follow the signature under the type contract in the library guide."]
pub fn from_i16(&mut self,value:i16)->BasicFloat{
  let mut request=[0u8;7];request[..2].copy_from_slice(&value.to_be_bytes());
  unsafe{coco_basic_fp_from_i16(request.as_mut_ptr());}
  BasicFloat([request[2],request[3],request[4],request[5],request[6]])
 }
 /// Convert a BASIC float to i16 by truncating its fractional part toward zero.
 /// Values outside [-32768,32767] return `FloatOutOfRange` without entering BASIC's error handler.

#[doc = "PT: Operação `to_i16`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `to_i16`; arguments and return follow the signature under the type contract in the library guide."]
pub fn to_i16(&mut self,value:BasicFloat)->Result<i16,Error>{
  if value.0[0]>=0x90&&value.0!=[0x90,0x80,0,0,0]{return Err(Error::FloatOutOfRange);}
  Ok(unsafe{coco_basic_fp_to_i16(value.0.as_ptr())})
 }

#[doc = "PT: Operação `add`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `add`; arguments and return follow the signature under the type contract in the library guide."]
pub fn add(&mut self,left:&BasicFloat,right:&BasicFloat)->Result<BasicFloat,Error>{self.binary(0,left,right)}

#[doc = "PT: Operação `sub`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `sub`; arguments and return follow the signature under the type contract in the library guide."]
pub fn sub(&mut self,left:&BasicFloat,right:&BasicFloat)->Result<BasicFloat,Error>{self.binary(1,left,right)}

#[doc = "PT: Operação `mul`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `mul`; arguments and return follow the signature under the type contract in the library guide."]
pub fn mul(&mut self,left:&BasicFloat,right:&BasicFloat)->Result<BasicFloat,Error>{self.binary(2,left,right)}

#[doc = "PT: Operação `div`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `div`; arguments and return follow the signature under the type contract in the library guide."]
pub fn div(&mut self,left:&BasicFloat,right:&BasicFloat)->Result<BasicFloat,Error>{self.binary(3,left,right)}
 fn binary(&mut self,op:u8,left:&BasicFloat,right:&BasicFloat)->Result<BasicFloat,Error>{
  if op==3&&right.0[0]==0{return Err(Error::FloatDivisionByZero);}
  if left.0[0]==0xff||right.0[0]==0xff{return Err(Error::FloatOutOfRange);}
  let le=left.0[0] as u16;let re=right.0[0] as u16;
  let range_ok=match op{
   0|1=>left.is_zero()||right.is_zero()||(le<0xfe&&re<0xfe),
   2=>left.is_zero()||right.is_zero()||le+re<=0x17e,
   3=>left.is_zero()||le.saturating_sub(re)<0x7e,
   _=>false,
  };
  if !range_ok{return Err(Error::FloatOutOfRange);}
  let mut request=[0u8;16];request[0]=op;
  request[1..6].copy_from_slice(&left.0);request[6..11].copy_from_slice(&right.0);
  unsafe{coco_basic_fp_binary(request.as_mut_ptr());}
  Ok(BasicFloat([request[11],request[12],request[13],request[14],request[15]]))
 }
}

/// Extended Color BASIC's transcendental functions. Angles use radians and
/// `log` is BASIC LOG (natural logarithm). Arithmetic/conversions are inherited.

#[doc = "PT: Interface pública `ExtendedFloatMath`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `ExtendedFloatMath`; see the module contract and bilingual reference."]
pub struct ExtendedFloatMath<'a>{inner:FloatMath<'a>}
impl<'a> core::ops::Deref for ExtendedFloatMath<'a>{type Target=FloatMath<'a>;fn deref(&self)->&Self::Target{&self.inner}}
impl<'a> core::ops::DerefMut for ExtendedFloatMath<'a>{fn deref_mut(&mut self)->&mut Self::Target{&mut self.inner}}
impl ExtendedFloatMath<'_>{

#[doc = "PT: Calcula seno; observe representação, domínio e faixa do tipo numérico.\n\nEN: Compute sine; observe the numeric type representation, domain and range."]
pub fn sin(&mut self,x:&BasicFloat)->Result<BasicFloat,Error>{self.unary(0,x)}

#[doc = "PT: Calcula cosseno; observe representação, domínio e faixa do tipo numérico.\n\nEN: Compute cosine; observe the numeric type representation, domain and range."]
pub fn cos(&mut self,x:&BasicFloat)->Result<BasicFloat,Error>{self.unary(1,x)}

#[doc = "PT: Calcula tangente; observe representação, domínio e faixa do tipo numérico.\n\nEN: Compute tangent; observe the numeric type representation, domain and range."]
pub fn tan(&mut self,x:&BasicFloat)->Result<BasicFloat,Error>{self.unary(2,x)}

#[doc = "PT: Calcula arco tangente; observe representação, domínio e faixa do tipo numérico.\n\nEN: Compute arctangent; observe the numeric type representation, domain and range."]
pub fn atan(&mut self,x:&BasicFloat)->Result<BasicFloat,Error>{self.unary(3,x)}

#[doc = "PT: Calcula exponencial natural; observe representação, domínio e faixa do tipo numérico.\n\nEN: Compute natural exponential; observe the numeric type representation, domain and range."]
pub fn exp(&mut self,x:&BasicFloat)->Result<BasicFloat,Error>{self.unary(4,x)}

#[doc = "PT: Calcula logaritmo natural; observe representação, domínio e faixa do tipo numérico.\n\nEN: Compute natural logarithm; observe the numeric type representation, domain and range."]
pub fn log(&mut self,x:&BasicFloat)->Result<BasicFloat,Error>{self.unary(5,x)}

#[doc = "PT: Calcula raiz quadrada; observe representação, domínio e faixa do tipo numérico.\n\nEN: Compute square root; observe the numeric type representation, domain and range."]
pub fn sqrt(&mut self,x:&BasicFloat)->Result<BasicFloat,Error>{self.unary(6,x)}

#[doc = "PT: Operação `fix`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `fix`; arguments and return follow the signature under the type contract in the library guide."]
pub fn fix(&mut self,x:&BasicFloat)->Result<BasicFloat,Error>{self.unary(7,x)}
 fn unary(&mut self,op:u8,x:&BasicFloat)->Result<BasicFloat,Error>{
  if x.is_zero(){match op{0|2|3=>return Ok(BasicFloat::ZERO),1=>return Ok(BasicFloat::ONE),_=>{}}}
  if (x.is_zero()&&op==5)||(x.0[0]!=0&&x.0[1]&0x80!=0&&(op==5||op==6)){return Err(Error::FloatDomain);}
  if x.0[0]==0xff{return Err(Error::FloatOutOfRange);}
  if op==4{
   let mut magnitude=x.0;magnitude[1]&=0x7f;
   if magnitude>[0x87,0x2e,0,0,0]{return Err(Error::FloatOutOfRange);}
  }
  let mut request=[0u8;11];request[0]=op;request[1..6].copy_from_slice(&x.0);
  unsafe{coco_basic_fp_unary(request.as_mut_ptr());}
  let out=BasicFloat([request[6],request[7],request[8],request[9],request[10]]);
  if out.is_zero(){return Ok(BasicFloat::ZERO);}
  if out.0[0]==0xff{Err(Error::FloatOutOfRange)}else{Ok(out)}
 }
}


#[doc = "PT: Interface pública `Audio`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `Audio`; see the module contract and bilingual reference."]
pub struct Audio<'a>{_firmware:&'a mut Firmware,saved:[u8;6]}
impl Audio<'_>{
#[doc = "PT: Operação `sample`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `sample`; arguments and return follow the signature under the type contract in the library guide."]
pub fn sample(&mut self,value:u8)->Result<(),Error>{if value>63{return Err(Error::OutOfRange);}critical::with(|_|unsafe{let old=read(0xff20 as*const u8);write(0xff20 as*mut u8,(old&3)|(value<<2));});Ok(())}}
impl Drop for Audio<'_>{fn drop(&mut self){critical::with(|_|unsafe{
 write(0xff21 as*mut u8,self.saved[3]|4);write(0xff20 as*mut u8,self.saved[4]);
 write(0xff21 as*mut u8,self.saved[3]&!4);write(0xff20 as*mut u8,self.saved[5]);write(0xff21 as*mut u8,self.saved[3]);
 for (address,old) in [(0xff01,self.saved[0]),(0xff03,self.saved[1]),(0xff23,self.saved[2])]{let current=read(address as*const u8);write(address as*mut u8,(current&!8)|(old&8));}
});}}

#[cfg(test)]
mod tests{
 use super::BasicFloat;
 #[test]fn packed_bytes_round_trip(){let b=[0x81,0x00,0x12,0x34,0x56];assert_eq!(BasicFloat::from_packed_bytes(b).packed_bytes(),b);}
 #[test]fn zero_is_encoded_by_zero_exponent(){assert!(BasicFloat::ZERO.is_zero());assert!(BasicFloat::from_packed_bytes([0,0x80,1,2,3]).is_zero());assert!(!BasicFloat::from_packed_bytes([0x81,0x80,0,0,0]).is_zero());}
 #[test]fn common_constants_use_color_basic_packing(){assert_eq!(BasicFloat::ONE.packed_bytes(),[0x81,0,0,0,0]);assert_eq!(BasicFloat::PI.packed_bytes(),[0x82,0x49,0x0f,0xda,0xa2]);assert_eq!(BasicFloat::E.packed_bytes(),[0x82,0x2d,0xf8,0x54,0x59]);}
}
