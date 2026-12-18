//! Fixed-width, big-endian 128-bit integers without unsupported native operations.
use core::{cmp::Ordering,fmt};
#[derive(Clone,Copy,Debug,PartialEq,Eq)]

#[doc = "PT: Interface pública `Wide`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `Wide`; see the module contract and bilingual reference."]
pub struct Wide(pub [u8;16]);
impl Wide {

#[doc = "PT: Interface pública `ZERO`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `ZERO`; see the module contract and bilingual reference."]
pub const ZERO:Self=Self([0;16]);

#[doc = "PT: Operação `compare`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `compare`; arguments and return follow the signature under the type contract in the library guide."]
pub fn compare(self,b:Self)->Ordering {
  for i in 0..16 {if self.0[i]!=b.0[i] {return self.0[i].cmp(&b.0[i]);}}
  Ordering::Equal
 }

#[doc = "PT: Operação `add`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `add`; arguments and return follow the signature under the type contract in the library guide."]
pub fn add(self,b:Self)->(Self,bool) {
  let mut z=[0;16];let mut carry=0u16;
  for i in (0..16).rev(){let v=self.0[i] as u16+b.0[i] as u16+carry;z[i]=v as u8;carry=v>>8;}
  (Self(z),carry!=0)
 }

#[doc = "PT: Operação `sub`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `sub`; arguments and return follow the signature under the type contract in the library guide."]
pub fn sub(self,b:Self)->(Self,bool) {
  let mut z=[0;16];let mut borrow=0u16;
  for i in (0..16).rev(){let rhs=b.0[i] as u16+borrow;let lhs=self.0[i] as u16;z[i]=lhs.wrapping_sub(rhs) as u8;borrow=(lhs<rhs) as u16;}
  (Self(z),borrow!=0)
 }

#[doc = "PT: Operação `shl1`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `shl1`; arguments and return follow the signature under the type contract in the library guide."]
pub fn shl1(self)->(Self,bool) {
  let mut z=[0;16];let mut carry=0;
  for i in (0..16).rev(){z[i]=(self.0[i]<<1)|carry;carry=self.0[i]>>7;}
  (Self(z),carry!=0)
 }

#[doc = "PT: Operação `mul`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `mul`; arguments and return follow the signature under the type contract in the library guide."]
pub fn mul(self,b:Self)->Self {
  let mut z=[0u8;16];
  for i in (0..16).rev(){let mut carry=0u16;
   for j in (16-i-1..16).rev(){let k=i+j-15;
    let v=(self.0[i] as u16)*(b.0[j] as u16)+z[k] as u16+carry;
    z[k]=v as u8;carry=v>>8;
   }
  }
  Self(z)
 }

#[doc = "PT: Operação `div_rem`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `div_rem`; arguments and return follow the signature under the type contract in the library guide."]
pub fn div_rem(self,b:Self)->Option<(Self,Self)> {
  if b==Self::ZERO{return None;}
  let mut q=Self::ZERO;let mut r=Self::ZERO;
  for bit in 0..128 {
   let (next,carry)=r.shl1();r=next;r.0[15]|=(self.0[bit/8]>>(7-bit%8))&1;
   if carry||r.compare(b)!=Ordering::Less {r=r.sub(b).0;q.0[bit/8]|=1<<(7-bit%8);}
  }
  Some((q,r))
 }

#[doc = "PT: Operação `write_decimal`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `write_decimal`; arguments and return follow the signature under the type contract in the library guide."]
pub fn write_decimal(self,out:&mut impl fmt::Write)->fmt::Result {
  let mut n=self;let mut digits=[0u8;39];let mut start=39;
  loop {
   let mut rem=0u16;
   for byte in &mut n.0 {let v=(rem<<8)|*byte as u16;*byte=(v/10) as u8;rem=v%10;}
   start-=1;digits[start]=b'0'+rem as u8;if n==Self::ZERO{break;}
  }
  for &d in &digits[start..] {out.write_char(d as char)?;}
  Ok(())
 }
}
#[cfg(test)]
mod tests {
 use super::*;
 fn wide(v:u128)->Wide{Wide(v.to_be_bytes())}
 fn value(v:Wide)->u128{u128::from_be_bytes(v.0)}
 struct Buffer{bytes:[u8;40],len:usize}
 impl fmt::Write for Buffer{fn write_str(&mut self,s:&str)->fmt::Result {if self.len+s.len()>40{return Err(fmt::Error)};self.bytes[self.len..self.len+s.len()].copy_from_slice(s.as_bytes());self.len+=s.len();Ok(())}}
 #[test]fn boundary_matrix(){let vals=[0,1,255,256,65535,65536,u64::MAX as u128,1<<64,1<<127,u128::MAX];
 for a in vals {for b in vals {
  let(z,c)=wide(a).add(wide(b));assert_eq!((value(z),c),a.overflowing_add(b));
  let(z,c)=wide(a).sub(wide(b));assert_eq!((value(z),c),a.overflowing_sub(b));
  assert_eq!(value(wide(a).mul(wide(b))),a.wrapping_mul(b));
  assert_eq!(wide(a).div_rem(wide(b)).map(|(q,r)|(value(q),value(r))),if b==0{None}else{Some((a/b,a%b))});
 }}}
 #[test]fn deterministic_comparison(){let mut x=0x6809u128;
 for _ in 0..4096 {x=x.wrapping_mul(0xda942042e4dd58b5).wrapping_add(1);let b=x.rotate_left(37)|1;
 assert_eq!(value(wide(x).mul(wide(b))),x.wrapping_mul(b));let(q,r)=wide(x).div_rem(wide(b)).unwrap();assert_eq!((value(q),value(r)),(x/b,x%b));}}
 #[test]fn decimal_extrema(){let mut b=Buffer{bytes:[0;40],len:0};wide(u128::MAX).write_decimal(&mut b).unwrap();assert_eq!(&b.bytes[..b.len],b"340282366920938463463374607431768211455");}
}
