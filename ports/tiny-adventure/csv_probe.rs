use csv::ReaderBuilder;
fn main(){
 let sample="TAG;TEXT;LIFE\r\nBEGIN;\"Olá; \"\"CoCo\"\"\nsegunda linha\";-30\r\nEND;;20\r\n";
 let mut reader=ReaderBuilder::new().delimiter(b';').buffer_capacity(7).from_reader(sample.as_bytes());
 let mut n=0;
 for result in reader.records(){
  let row=match result{Ok(row)=>row,Err(_)=>panic!("CSV QUOTES FAIL")};
  if n==0{assert!(row.get(0)==Some("BEGIN"));assert!(row.get(1)==Some("Olá; \"CoCo\"\nsegunda linha"));assert!(row.get(2)==Some("-30"));}
  else{assert!(row.get(0)==Some("END")&&row.get(1)==Some("")&&row.get(2)==Some("20"));}n+=1;
 }
 assert!(n==2);
 let mut invalid=ReaderBuilder::new().buffer_capacity(7).has_headers(false).from_reader(&b"\xff,x\n"[..]);assert!(invalid.records().next().unwrap().is_err());
 let mut unequal=ReaderBuilder::new().buffer_capacity(7).from_reader(&b"a,b\n1,2,3\n"[..]);assert!(unequal.records().next().unwrap().is_err());
 println!("CSV 1.4 OK");
}
