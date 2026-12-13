pub use core::hash::*;
pub use self::random::{DefaultHasher,RandomState};
pub(crate) mod random {
 use core::hash::{BuildHasher,Hasher};
 // A compact platform-specific default: Rust does not promise a hash algorithm.
 // There is no entropy source. These keys are predictable: no HashDoS claim.
 struct Seed(core::cell::Cell<u16>);unsafe impl Sync for Seed{}
 static SEED:Seed=Seed(core::cell::Cell::new(0));
 #[derive(Clone,Debug)]pub struct RandomState{seed:u16}
 impl RandomState{pub fn new()->Self{let n=SEED.0.get().wrapping_add(1);SEED.0.set(n);Self{seed:n}}}
 impl Default for RandomState{fn default()->Self{Self::new()}}
 #[derive(Clone,Debug)]pub struct DefaultHasher{value:u32}
 impl DefaultHasher{pub fn new()->Self{Self{value:0x811c9dc5}}}
 impl Default for DefaultHasher{fn default()->Self{Self::new()}}
 impl Hasher for DefaultHasher{fn finish(&self)->u64{self.value as u64}fn write(&mut self,b:&[u8]){for &v in b{self.value=(self.value^(v as u32)).wrapping_mul(0x01000193);}}}
 impl BuildHasher for RandomState{type Hasher=DefaultHasher;fn build_hasher(&self)->DefaultHasher{DefaultHasher{value:0x811c9dc5^(self.seed as u32)}}}
}
