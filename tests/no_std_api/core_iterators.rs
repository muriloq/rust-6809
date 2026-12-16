#[inline(never)]fn transform(value:u16,seed:u16)->u32{(value as u32).wrapping_mul(257)^seed as u32}
#[inline(never)]fn exercise(a:u16,b:u16,c:u16)->u32{
 let mut values=[0u16;12];for i in 0..12{values[i]=a.wrapping_add(i as u16*17)^b;}
 let length=((c&15)as usize).min(12);let mut count=0u16;
 let sum=values[..length].iter().copied().enumerate().filter(|(i,_)|(*i as u16^b)&1==0).map(|(_,v)|{count+=1;transform(v,c)}).fold(0u32,u32::wrapping_add);
 let mut expected=0u32;let mut expected_count=0u16;
 for i in 0..length{if(i as u16^b)&1==0{expected_count+=1;expected=expected.wrapping_add((values[i]as u32).wrapping_mul(257)^c as u32);}}
 if sum!=expected||count!=expected_count{return 0xbad44001;}
 let mut digest=sum;
 for(left,right)in values[..length].iter().zip(values[..length].iter().rev()){digest=digest.wrapping_mul(33).wrapping_add((*left^*right)as u32);}
 let optional=if a&1==0{Some(a)}else{None};let mapped=optional.map(|x|x.wrapping_add(b)).and_then(|x|if x&1==0{Some(x)}else{None}).unwrap_or(c);
 let result:Result<u16,u16>=if b&1==0{Ok(mapped)}else{Err(b)};
 let result=result.map(|x|x^a).map_err(|x|x.wrapping_add(c));
 let tail=match result{Ok(x)=>x as u32,Err(x)=>0x10000|x as u32};
 let mut ends=values[..length].iter();if ends.next().copied()!=if length==0{None}else{Some(values[0])}{return 0xbad44002;}
 if ends.next_back().copied()!=if length<2{None}else{Some(values[length-1])}{return 0xbad44003;}
 digest^tail
}
pub fn run(a:u16,b:u16,c:u16)->u32{exercise(a,b,c)}
