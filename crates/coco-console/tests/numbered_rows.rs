use coco_console::document::{wrap_normalized_rows,wrap_numbered_rows};

fn reference<const W:usize>(body:&str,choices:&[String])->Vec<[u8;W]>{
 let options:Vec<String>=choices.iter().enumerate().map(|(i,c)|format!("[{}] {}",i+1,c)).collect();
 let mut lines=vec![body];lines.extend(options.iter().map(|s|s.as_str()));
 let mut result=Vec::new();
 wrap_normalized_rows(&lines,|row|{result.push(row);Ok::<(),()>(())}).unwrap();result
}
fn check<const W:usize>(body:&str,choices:&[String]){
 let mut result=Vec::new();
 wrap_numbered_rows(body,choices.iter().map(|s|s.as_str()),|row|{result.push(row);Ok::<(),()>(())}).unwrap();
 assert_eq!(result,reference::<W>(body,choices),"width {W}, body {body:?}, choices {choices:?}");
}
#[test]fn numbered_choices_match_formatted_paragraphs_including_unicode_and_decimal_carries(){
 let words=["", " ","abc", "a  b\tc\nd", "Português: ação, coração, maçã.","東京 → café", "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"];
 for body in words{
  let choices:Vec<_>=(0..120).map(|i|words[i%words.len()].to_string()).collect();
  check::<1>(body,&choices);check::<2>(body,&choices);check::<3>(body,&choices);
  check::<5>(body,&choices);check::<8>(body,&choices);check::<40>(body,&choices);
 }
}
#[test]fn numbered_choices_match_a_reproducible_varied_text_corpus(){
 let mut seed=0x680925u32;
 for _ in 0..256{
  let mut choices=Vec::new();
  for _ in 0..12{
   let mut text=String::new();
   for _ in 0..96{seed=seed.wrapping_mul(1664525).wrapping_add(1013904223);text.push(match seed%19{0=>' ',1=>'\t',2=>'\n',3=>'é',4=>'ç',5=>'→',n=>(b'a'+n as u8)as char});}
   choices.push(text);
  }
  check::<40>(&choices[0],&choices);
 }
}
#[test]fn numbered_wrapping_stops_at_the_first_sink_error(){
 let mut seen=0;
 let error=wrap_numbered_rows::<3,_>("abc def",["choice"],|_|{seen+=1;Err(17)});
 assert_eq!(error,Err(17));assert_eq!(seen,1);
}
#[test]fn empty_choice_still_emits_its_number(){
 let mut rows=Vec::new();wrap_numbered_rows::<8,_>("",[""],|r|{rows.push(r);Ok::<(),()>(())}).unwrap();
 assert_eq!(rows,vec![*b"[1]     "]);
}
