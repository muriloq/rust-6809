//! Real upstream alloc containers. HashMap has a deterministic, non-secret hash:
//! suitable for trusted local data, not adversarial network keys or HashDoS defense.
pub use alloc::{boxed::Box,collections::BTreeMap,rc::{Rc,Weak},string::String,vec::Vec};
#[cfg(feature="hashmap")]

#[doc = "PT: Interface pública `HashMap`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `HashMap`; see the module contract and bilingual reference."]
pub type HashMap<K,V> = hashbrown::HashMap<K,V,core::hash::BuildHasherDefault<Fnv1a>>;
/// FNV-1a 32-bit. write_u* retain the core Hasher byte encoding (native endian),
/// so hash values must not be serialized as a portable data format.

#[doc = "PT: Interface pública `Fnv1a`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `Fnv1a`; see the module contract and bilingual reference."]
pub struct Fnv1a(u32);
impl Default for Fnv1a {fn default()->Self{Self(2166136261)}}
impl core::hash::Hasher for Fnv1a {
 fn finish(&self)->u64{self.0 as u64}
 fn write(&mut self,bytes:&[u8]){for &b in bytes{self.0=(self.0^b as u32).wrapping_mul(16777619);}}
}
#[cfg(test)] mod tests {
 use super::*;use core::hash::Hasher;
 #[test]fn hash_vectors(){let mut h=Fnv1a::default();assert_eq!(h.finish(),2166136261);h.write(b"hello");assert_eq!(h.finish(),0x4f9f2cab);let mut split=Fnv1a::default();split.write(b"he");split.write(b"llo");assert_eq!(h.finish(),split.finish());}
}

#[cfg(feature="arc")]pub use crate::sync::{Arc,Weak as ArcWeak};
