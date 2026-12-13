#[macro_use] mod support;
use std::{collections::BTreeMap,io::{Read,Write,Seek,SeekFrom},rc::Rc};
fn main(){
 let seed=support::input();
 for round in 0..32u8{
  let mut bytes=Vec::with_capacity(96);
  for i in 0..96u8{bytes.push((i^seed).wrapping_add(round));}
  let label=format!("R{}K{}",round,seed);
  let shared=Rc::new((seed as u16)*257+round as u16);let clone=shared.clone();
  let mut index=BTreeMap::new();
  for i in 0..8u8{index.insert(i.wrapping_add(seed),i.wrapping_mul(17).wrapping_add(round));}
  let mut file=support::must(std::fs::OpenOptions::new().read(true).write(true).create(true).truncate(true).open("STRESS.BIN"));
  support::must(file.write_all(&bytes));support::must(file.write_all(label.as_bytes()));
  support::must(file.seek(SeekFrom::Start(0)));
  let mut buffer=[0;16];
  for offset in (0..96).step_by(16){support::must(file.read_exact(&mut buffer));for i in 0..16{assert_eq!(buffer[i],(((offset+i) as u8)^seed).wrapping_add(round));}}
  let mut suffix=[0;6];support::must(file.read_exact(&mut suffix[..label.len()]));assert_eq!(&suffix[..label.len()],label.as_bytes());
  assert_eq!(Rc::strong_count(&shared),2);assert_eq!(*clone,(seed as u16)*257+round as u16);
  for i in 0..8u8{assert_eq!(index.get(&i.wrapping_add(seed)),Some(&i.wrapping_mul(17).wrapping_add(round)));}
 }
 support::done("stress_collections_file");
}
