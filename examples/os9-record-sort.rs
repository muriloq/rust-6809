// Bounded binary-record file utility: RECORDS.BIN -> SORTED.BIN.
// Records are (key: u8, payload: little-endian u16); at most eight records.
// Stable insertion sort preserves payload order for equal keys.
use std::{fs::File,io::{Read,Write}};
fn must<T>(r:std::io::Result<T>)->T{match r{Ok(v)=>v,Err(_)=>panic!("record I/O")}}
#[inline(never)]fn sort(records:&mut [[u8;3]]){
 for i in 1..records.len(){let v=records[i];let mut j=i;while j>0&&records[j-1][0]>v[0]{records[j]=records[j-1];j-=1;}records[j]=v;}
}
fn main(){
 let mut input=must(File::open("RECORDS.BIN"));let mut records=Vec::<[u8;3]>::with_capacity(8);
 loop{let mut r=[0u8;3];let n=must(input.read(&mut r[..1]));if n==0{break;}must(input.read_exact(&mut r[1..]));assert!(records.len()<8,"at most eight records");records.push(r);}
 drop(input);sort(&mut records);let mut output=must(File::create("SORTED.BIN"));
 for r in &records{must(output.write_all(r));}drop(output);drop(records);
 must(std::io::stdout().write_all(b"PASS:record_sort_l1\n"));
}
