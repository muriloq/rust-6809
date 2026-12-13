//! Same Rust program for host, XRoar and a physical 64 KiB CoCo.
mod nonce;
use std::io::{Read,Write};
fn crc16(bytes:&[u8])->u16{
 let mut crc=0xffffu16;
 for &byte in bytes{crc^=(byte as u16)<<8;for _ in 0..8{crc=if crc&0x8000!=0{(crc<<1)^0x1021}else{crc<<1};}}
 crc
}
fn main(){
 println!("COCO RUST CHECK: TYPE K");
 let mut key=[0];std::io::stdin().read_exact(&mut key).unwrap();assert_eq!(key[0],b'K');
 for name in ["HWRESULT.BIN","HWRET.BIN"]{match std::fs::remove_file(name){Ok(())=>{},Err(e)if e.kind()==std::io::ErrorKind::NotFound=>{},Err(e)=>panic!("remove: {}",e)}}
 let delta=key[0].wrapping_sub(b'K');let mut digits=*b"123456789";for byte in &mut digits{*byte=byte.wrapping_add(delta);}
 let crc=crc16(&digits);assert_eq!(crc,0x29b1);
 let mut data=[0;257];for i in 0..257{data[i]=((i as u16).wrapping_mul(17)^(((i as u16)>>8)*29)^key[0] as u16) as u8;}
 std::fs::write("HWTEST.BIN",data).unwrap();
 let mut file=std::fs::File::open("HWTEST.BIN").unwrap();let mut chunk=[0;17];let mut offset=0;
 while offset<data.len(){let n=17.min(data.len()-offset);file.read_exact(&mut chunk[..n]).unwrap();assert_eq!(&chunk[..n],&data[offset..offset+n]);offset+=n;}
 drop(file);
 let mut record=[0;22];record[..8].copy_from_slice(&nonce::TOKEN);record[8..16].copy_from_slice(b"COCO6809");record[16..18].copy_from_slice(&crc.to_be_bytes());record[18..].copy_from_slice(b"PASS");
 std::fs::write("HWRESULT.BIN",record).unwrap();
 println!("PASS HARDWARE CRC={:04X}",crc);std::io::stdout().flush().unwrap();
}
