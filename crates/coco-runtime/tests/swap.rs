#![cfg(feature="swap")]
use coco_runtime::{swap::{BackingStore,CacheSlot,PageCache},io::{Error,Result}};
struct Memory { bytes:Vec<u8>,reads:usize,writes:usize,flushes:usize,fail_read:bool,fail_write:bool,fail_flush:bool }
impl Memory {fn new()->Self{Self{bytes:(0..32).collect(),reads:0,writes:0,flushes:0,fail_read:false,fail_write:false,fail_flush:false}}}
impl BackingStore for Memory {
 fn len(&self)->u32{self.bytes.len()as u32}
 fn read_at(&mut self,offset:u32,out:&mut[u8])->Result<()>{
  self.reads+=1;
  if self.fail_read{self.fail_read=false;out.fill(0xee);return Err(Error::UnexpectedEof);}
  out.copy_from_slice(&self.bytes[offset as usize..offset as usize+out.len()]);Ok(())
 }
 fn write_at(&mut self,offset:u32,data:&[u8])->Result<()>{
  self.writes+=1;if self.fail_write{self.fail_write=false;return Err(Error::WriteZero);}
  self.bytes[offset as usize..offset as usize+data.len()].copy_from_slice(data);Ok(())
 }
 fn flush(&mut self)->Result<()>{self.flushes+=1;if self.fail_flush{self.fail_flush=false;Err(Error::WriteZero)}else{Ok(())}}
}
#[test]fn dirty_eviction_preserves_more_pages_than_fit_in_ram(){
 let mut store=Memory::new();let mut bytes=[0;8];let mut slots=[CacheSlot::EMPTY;2];
 {let mut cache=PageCache::<_,4>::new(&mut store,&mut bytes,&mut slots).unwrap();
  assert_eq!((cache.capacity_pages(),cache.page_count()),(2,8));
  for p in 0..8{cache.page_mut(p).unwrap().copy_from_slice(&[p as u8,19,23,91]);}
  for p in (0..8).rev(){assert_eq!(cache.page(p).unwrap(),&[p as u8,19,23,91]);}
  cache.flush().unwrap();}
 assert_eq!(store.bytes,(0..8).flat_map(|p|[p,19,23,91]).collect::<Vec<_>>());
 assert_eq!(store.writes,8);
}
#[test]fn a_failed_write_retains_the_dirty_page_for_retry(){
 let mut store=Memory::new();store.fail_write=true;let mut bytes=[0;4];let mut slots=[CacheSlot::EMPTY;1];
 {let mut cache=PageCache::<_,4>::new(&mut store,&mut bytes,&mut slots).unwrap();
  cache.page_mut(0).unwrap().fill(0x71);
  assert_eq!(cache.page(1),Err(Error::WriteZero));
  assert_eq!(cache.page(0).unwrap(),&[0x71;4]);
  cache.flush().unwrap();assert_eq!(cache.page(1).unwrap(),&[4,5,6,7]);}
 assert_eq!(&store.bytes[..4],&[0x71;4]);assert_eq!(store.writes,2);
}
#[test]fn a_partial_failed_read_is_never_exposed_as_a_valid_page(){
 let mut store=Memory::new();store.fail_read=true;let mut bytes=[0;4];let mut slots=[CacheSlot::EMPTY;1];
 {let mut cache=PageCache::<_,4>::new(&mut store,&mut bytes,&mut slots).unwrap();
  assert_eq!(cache.page(3),Err(Error::UnexpectedEof));
  assert_eq!(cache.page(3).unwrap(),&[12,13,14,15]);
  assert_eq!(cache.page(3).unwrap(),&[12,13,14,15]);}
 assert_eq!(store.reads,2);
}
#[test]fn flush_failure_can_be_retried_even_after_pages_were_written(){
 let mut store=Memory::new();store.fail_flush=true;let mut bytes=[0;4];let mut slots=[CacheSlot::EMPTY;1];
 {let mut cache=PageCache::<_,4>::new(&mut store,&mut bytes,&mut slots).unwrap();
  cache.page_mut(0).unwrap().fill(77);assert_eq!(cache.flush(),Err(Error::WriteZero));cache.flush().unwrap();
  cache.invalidate().unwrap();assert_eq!(cache.page(0).unwrap(),&[77;4]);}
 assert_eq!(store.writes,1);assert_eq!(store.flushes,3);
}
#[test]fn invalid_sizes_and_page_ids_do_not_touch_storage(){
 let mut store=Memory::new();let mut bytes=[0;7];let mut slots=[CacheSlot::EMPTY;2];
 assert!(matches!(PageCache::<_,0>::new(&mut store,&mut bytes,&mut slots),Err(Error::InvalidInput)));
 assert!(matches!(PageCache::<_,4>::new(&mut store,&mut bytes,&mut slots),Err(Error::InvalidInput)));
 let mut bytes=[0;8];{let mut cache=PageCache::<_,4>::new(&mut store,&mut bytes,&mut slots).unwrap();assert_eq!(cache.page(8),Err(Error::InvalidInput));}
 assert_eq!(store.reads+store.writes+store.flushes,0);
}
