// Compact combined workload. Python defines every file byte.
#[macro_use]mod support;
static EXPECTED:[[u8;33];3]=[[224,28,167,139,30,3,116,131,56,57,58,59,60,61,62,63,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,16],[30,45,114,141,233,4,63,133,67,66,65,64,71,70,69,68,91,90,89,88,95,94,93,92,83,82,81,80,87,86,85,84,107],[36,54,113,142,232,5,62,134,82,83,80,81,86,87,84,85,74,75,72,73,78,79,76,77,66,67,64,65,70,71,68,69,122]];
use std::{fs,io::Read};
 fn must<T>(r:std::io::Result<T>)->T{match r{Ok(v)=>v,Err(e)=>{use std::io::Write;let _=std::io::stderr().write_all(b"ERRNO");let _=std::io::stderr().write_all(&e.raw_os_error().unwrap_or(-1).to_be_bytes());panic!("I/O failed")}}}
 #[inline(never)]fn step(v:u16,k:u8)->u16{v.rotate_left(3).wrapping_add(k as u16).wrapping_mul(17)}
use std::hash::{Hasher,BuildHasherDefault};
 #[derive(Default)]struct SmallHasher(u16);
 impl Hasher for SmallHasher{fn finish(&self)->u64{self.0 as u64}fn write(&mut self,b:&[u8]){for &x in b{self.0=self.0.wrapping_mul(33).wrapping_add(x as u16);}}}

fn main(){let k=support::input();let expected=match k{48=>&EXPECTED[0],75=>&EXPECTED[1],90=>&EXPECTED[2],_=>panic!("input")};
 let mut values=vec![k as u16,255,65535,32768];
 let mut map=std::collections::HashMap::<u8,u16,BuildHasherDefault<SmallHasher>>::default();
 for i in 0..4u8{map.insert(i,step(values[i as usize],k));}
 for i in 0..4u8{values[i as usize]=values[i as usize].wrapping_add(*map.get(&i).unwrap());}
 let mut bytes=[0u8;33];for i in 0..33{bytes[i]=(i as u8)^k;}
 for i in 0..4{bytes[i*2..i*2+2].copy_from_slice(&values[i].to_le_bytes());}
 must(fs::write("SMALL.BIN",&bytes));
 let mut file=must(fs::File::open("SMALL.BIN"));let mut actual=[0u8;33];must(file.read_exact(&mut actual));drop(file);
 assert_eq!(&actual,expected);
 for i in 0..4{assert_eq!(values[i],u16::from_le_bytes([expected[i*2],expected[i*2+1]]));}
use std::io::Write;assert!(std::io::stdout().write_all(b"PASS:combo_hash_file_l1\n").is_ok());}
