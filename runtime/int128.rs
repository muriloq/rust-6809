//! Private LLVM helper ABI: three unaligned, big-endian 16-byte buffers.
use crate::wide::Wide;
unsafe extern "C" {fn abort()->!;}
unsafe fn load(p:*const u8)->Wide {Wide(unsafe{core::ptr::read_unaligned(p.cast::<[u8;16]>())})}
unsafe fn store(p:*mut u8,v:Wide){unsafe{core::ptr::write_unaligned(p.cast::<[u8;16]>(),v.0);}}
fn negate(a:Wide)->Wide {Wide::ZERO.sub(a).0}
fn divide(a:Wide,b:Wide,signed:bool,remainder:bool)->Wide {
 let negative_a=signed&&a.0[0]&128!=0;let negative_b=signed&&b.0[0]&128!=0;
 let x=if negative_a{negate(a)}else{a};let y=if negative_b{negate(b)}else{b};
 let(q,r)=match x.div_rem(y){Some(pair)=>pair,None=>unsafe{abort()}};
 let value=if remainder{r}else{q};
 if if remainder{negative_a}else{negative_a^negative_b}{negate(value)}else{value}
}
fn high_product(a:Wide,b:Wide,signed:bool)->Wide {
 let mut z=[0u8;32];
 for i in (0..16).rev(){let mut carry=0u16;
  for j in (0..16).rev(){let k=i+j+1;
   let v=(a.0[i] as u16)*(b.0[j] as u16)+z[k] as u16+carry;
   z[k]=v as u8;carry=v>>8;
  }
  z[i]=carry as u8;
 }
 let mut high=Wide::ZERO;high.0.copy_from_slice(&z[..16]);
 if signed&&a.0[0]&128!=0 {high=high.sub(b).0;}
 if signed&&b.0[0]&128!=0 {high=high.sub(a).0;}
 high
}
fn shift(mut a:Wide,b:Wide,kind:u8)->Wide {
 // Out-of-range LLVM shifts yield poison. Choose a masked result, avoiding
 // a trap if a speculative poison value is later discarded by a select.
 for _ in 0..(b.0[15]&127) {
  if kind==0 {a=a.shl1().0;}else{
   let mut carry=if kind==2{a.0[0]&128}else{0};
   for byte in &mut a.0 {let v=*byte;*byte=(v>>1)|carry;carry=v<<7;}
  }
 }
 a
}
macro_rules! binary {
 ($name:ident,$op:expr)=>{
  #[unsafe(no_mangle)]pub unsafe extern "C" fn $name(out:*mut u8,a:*const u8,b:*const u8){
   let x=unsafe{load(a)};let y=unsafe{load(b)};unsafe{store(out,($op)(x,y));}
  }
 };
}
binary!(__rust6809_u128_mul,|a:Wide,b:Wide|a.mul(b));
binary!(__rust6809_u128_umulh,|a,b|high_product(a,b,false));
binary!(__rust6809_u128_smulh,|a,b|high_product(a,b,true));
binary!(__rust6809_u128_udiv,|a,b|divide(a,b,false,false));
binary!(__rust6809_u128_urem,|a,b|divide(a,b,false,true));
binary!(__rust6809_u128_sdiv,|a,b|divide(a,b,true,false));
binary!(__rust6809_u128_srem,|a,b|divide(a,b,true,true));
binary!(__rust6809_u128_shl,|a,b|shift(a,b,0));
binary!(__rust6809_u128_lshr,|a,b|shift(a,b,1));
binary!(__rust6809_u128_ashr,|a,b|shift(a,b,2));

#[cfg(test)]mod tests{
 use super::*;
 fn w(v:u128)->Wide{Wide(v.to_be_bytes())}
 fn v(a:Wide)->u128{u128::from_be_bytes(a.0)}
 #[test]fn native_reference_matrix(){let values=[0,1,255,65535,1<<64,1<<127,u128::MAX];
 for a in values {for b in values {
  assert_eq!(v(high_product(w(a),w(b),false)),{
   // Four 64-bit partial products, independent of the 8-bit limb algorithm.
   let mask=u64::MAX as u128;let a0=a&mask;let a1=a>>64;let b0=b&mask;let b1=b>>64;
   let p=a0*b0;let cross1=a1*b0+(p>>64);let cross2=a0*b1+(cross1&mask);
   a1*b1+(cross1>>64)+(cross2>>64)
  });
  if b!=0 {assert_eq!(v(divide(w(a),w(b),false,false)),a/b);assert_eq!(v(divide(w(a),w(b),false,true)),a%b);}
  let(sa,sb)=(a as i128,b as i128);
  if sb!=0&&!(sa==i128::MIN&&sb==-1){assert_eq!(v(divide(w(a),w(b),true,false)) as i128,sa/sb);assert_eq!(v(divide(w(a),w(b),true,true)) as i128,sa%sb);}
 }
 for n in [0,1,7,8,15,16,63,64,127]{assert_eq!(v(shift(w(a),w(n),0)),a<<n);assert_eq!(v(shift(w(a),w(n),1)),a>>n);assert_eq!(v(shift(w(a),w(n),2)) as i128,(a as i128)>>n);}
 }}
}
