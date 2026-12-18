//! PT: HDB-DOS com ROM desmapeada e troca explícita em arquivo.
//! EN: HDB-DOS with ROM unmapped and explicit disk-backed storage.
#![no_std]
#[cfg(not(all(target_os="decb",coco_all_ram)))]
compile_error!("Build with cargo_coco.py --target decb --all-ram");
use coco_runtime::{io::{Write,stdout,Error},swap::{SwapFile,PageCache,CacheSlot}};
const VIRTUAL_PAGES:u32=if cfg!(feature="large-swap"){352}else{128};
const CHECKPOINT:u32=VIRTUAL_PAGES*256;
const STORE_BYTES:u32=CHECKPOINT+8192;
static IMAGE:[u8;16384]=pattern();
const CACHE_BYTES:usize=if cfg!(feature="cache6"){6144}else{8192};
static mut CACHE:[u8;CACHE_BYTES]=[0;CACHE_BYTES];
static mut SLOTS:[CacheSlot;CACHE_BYTES/256]=[CacheSlot::EMPTY;CACHE_BYTES/256];
static mut DONE:u16=0;
const fn pattern()->[u8;16384]{let mut b=[0;16384];let mut i=0;while i<b.len(){b[i]=(i as u8).wrapping_mul(37)^((i>>8)as u8);i+=1;}b}
fn value(page:u32,byte:usize)->u8{(page as u8).wrapping_mul(13)^((page>>8)as u8).wrapping_mul(91)^(byte as u8).wrapping_mul(7)}
// Place this function after constants to exercise execution above the ROM edge.
#[unsafe(link_section=".coco_high_text")]
#[inline(never)]
fn run()->Result<(),u16>{
 if (run as*const()as usize)<0x8000{return Err(1);}
 for i in 0..IMAGE.len(){if unsafe{core::ptr::read_volatile(IMAGE.as_ptr().add(i))}!=(i as u8).wrapping_mul(37)^((i>>8)as u8){return Err(2);}}
 let buffer=unsafe{&mut *core::ptr::addr_of_mut!(CACHE)};
 if (buffer.as_ptr()as usize)<0x8000{return Err(3);}
 let mut swap=SwapFile::create_new("RUST.SWP",STORE_BYTES).map_err(|_|4u16)?;
 {
  let slots=unsafe{&mut *core::ptr::addr_of_mut!(SLOTS)};
  let mut cache=PageCache::<_,256>::new(&mut swap,buffer,slots).map_err(|_|5u16)?;
  for page in 0..VIRTUAL_PAGES{let bytes=cache.page_mut(page).map_err(|_|6u16)?;for i in 0..256{bytes[i]=value(page,i);}}
  cache.flush().map_err(|_|7u16)?;
  for page in (0..VIRTUAL_PAGES).rev(){let bytes=cache.page(page).map_err(|_|8u16)?;for i in 0..256{if bytes[i]!=value(page,i){return Err(9);}}}
  cache.flush().map_err(|_|10u16)?;
 }
 // PT: Reutiliza o buffer RAM depois de salvar. EN: Reuse RAM after saving it.
 buffer.fill(0x5a);swap.save(CHECKPOINT,buffer).map_err(|_|11u16)?;
 buffer.fill(0);swap.restore(CHECKPOINT,buffer).map_err(|_|12u16)?;
 if buffer.iter().any(|&b|b!=0x5a){return Err(13);}
 if swap.save(u32::MAX,&[1])!=Err(Error::InvalidInput){return Err(20);}
 swap.close().map_err(|_|14u16)?;
 let mut reopened=SwapFile::open("RUST.SWP").map_err(|_|21u16)?;
 if reopened.len()!=STORE_BYTES{return Err(22);}
 reopened.restore(0,&mut buffer[..256]).map_err(|_|23u16)?;
 for i in 0..256{if buffer[i]!=value(0,i){return Err(24);}}
 reopened.close().map_err(|_|25u16)?;
 // PT: ROM só é mapeada dentro dos gates. EN: ROM is mapped only inside gates.
 let mut firmware=unsafe{coco_runtime::basic::Firmware::claim()}.map_err(|_|15u16)?;
 let four={let mut math=firmware.float_math().map_err(|_|16u16)?;
  let number=math.from_i16(1234);if math.to_i16(number).map_err(|_|17u16)?!=1234{return Err(18);}
  let other=math.from_i16(3);let sum=math.add(&number,&other).map_err(|_|27u16)?;
  if math.to_i16(sum).map_err(|_|28u16)?!=1237{return Err(29);}math.from_i16(4)};
 let root={let mut math=firmware.extended_float_math().map_err(|_|30u16)?;math.sqrt(&four).map_err(|_|31u16)?};
 if firmware.float_math().map_err(|_|32u16)?.to_i16(root).map_err(|_|33u16)?!=2{return Err(34);}
 unsafe extern "C" fn ignored_irq(){}
 if !matches!(unsafe{firmware.vsync(ignored_irq)},Err(coco_runtime::basic::Error::UnsupportedSource)){return Err(26);}
 let _=firmware.poll_key();let _=firmware.joysticks();
 firmware.write(b"ALL-RAM SWAP OK\n");
 stdout().write_all(b"RETURNING TO BASIC\n").map_err(|_|19u16)?;
 unsafe{core::ptr::write_volatile(core::ptr::addr_of_mut!(DONE),0x64a5);}
 Ok(())
}
#[unsafe(no_mangle)]
pub extern "C" fn coco_main()->u16{match run(){Ok(())=>0,Err(code)=>code}}
#[panic_handler]
fn panic(_: &core::panic::PanicInfo)->!{loop{core::hint::spin_loop();}}
