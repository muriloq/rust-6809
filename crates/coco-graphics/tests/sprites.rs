use coco_graphics::{*,sprite::*};
#[test] fn masked_clipped_black(){
 let f=Frame::<Pmode4>::masked(3,1,&[0x40],&[0x1f]).unwrap();
 for x in -4..258{let mut bytes=[255;6144];let mut s=Surface::<Pmode4>::from_bytes(&mut bytes).unwrap();f.draw(&mut s,x,0).unwrap();for p in 0..256{let relative=p as i32-x as i32;assert_eq!(s.pixel(p,0).unwrap(),if relative==0||relative==2{BinaryColor::Off}else{BinaryColor::On});}}
 assert!(Frame::<Pmode4>::masked(1,1,&[128],&[128]).is_err());
}
#[test] fn bitmap_byte_oracle(){
 for x in -8..130{let f=Frame::<Pmode3>::new(5,2,&[0x1b,0x40,0xe4,0xc0],Index2::new(0).unwrap()).unwrap();let mut bytes=[0x55;6144];let mut s=Surface::<Pmode3>::from_bytes(&mut bytes).unwrap();f.draw(&mut s,x,-1).unwrap();let actual=s.bytes();let mut expected=[0x55;6144];for(i,c)in [3u8,2,1,0,3].iter().enumerate(){let dx=x as i32+i as i32;if (0..128).contains(&dx)&&*c!=0{let shift=6-2*(dx as usize%4);expected[dx as usize/4]=(expected[dx as usize/4]&!(3<<shift))|(*c<<shift);}}assert_eq!(actual,expected);}
}
#[test] fn sg_policies_and_atomic_rejection(){
 let f=Frame::<Sg24>::new(2,2,&[0x8f,0x9f],SgColor::Black).unwrap();
 let mut bytes=[0x80;6144];let mut s=Surface::<Sg24>::from_bytes(&mut bytes).unwrap();s.write_pair(1,1,Ink::Red,true,true).unwrap();let before=s.bytes().to_vec();assert_eq!(f.draw_with_policy(&mut s,1,0,ColorConflictPolicy::RejectConflict),Err(Error::ColorConflict));assert_eq!(s.bytes(),before);
 f.draw(&mut s,1,0).unwrap();assert_eq!(s.pixel(3,1).unwrap(),SgColor::Ink(Ink::Yellow));
 let mut bytes=[0xbf;6144];let mut s=Surface::<Sg24>::from_bytes(&mut bytes).unwrap();f.draw_with_policy(&mut s,1,0,ColorConflictPolicy::PreserveGroupColor).unwrap();assert_eq!(s.pixel(1,0).unwrap(),SgColor::Ink(Ink::Red));
 assert!(Frame::<Sg24>::new(2,1,&[0x81],SgColor::Black).is_err());
}
#[test] fn animation_motion_collision(){
 let frames=[Frame::<Pmode4>::masked(2,1,&[0],&[0x3f]).unwrap(),Frame::<Pmode4>::new(1,1,&[128],BinaryColor::Off).unwrap()];
 assert!(Animation::new(&frames,&[2],1,true).is_err());assert!(Animation::new(&frames,&[],1,true).is_err());assert!(Animation::new(&frames,&[0],0,true).is_err());
 let a=Animation::new(&frames,&[0,1],2,false).unwrap();let mut s=Sprite::new(&a);let mut t=Sprite::new(&a);t.x=2*256;assert!(!s.collides(&t,false));t.x=256;assert!(s.collides(&t,true));s.vx=128;s.tick();assert_eq!(s.position(),(0,0));s.tick();assert_eq!(s.position(),(1,0));assert_eq!(s.frame().size(),(1,1));s.tick();s.tick();assert!(s.finished());
 let transparent=[Frame::<Pmode4>::new(2,1,&[0],BinaryColor::Off).unwrap()];let b=Animation::new(&transparent,&[0],1,true).unwrap();let u=Sprite::new(&b);let v=Sprite::new(&b);assert!(u.collides(&v,false));assert!(!u.collides(&v,true));
 let looping=Animation::new(&frames,&[0,1],1,true).unwrap();let mut s=Sprite::new(&looping);s.tick();s.tick();assert_eq!(s.frame().size(),(2,1));assert!(!s.finished());
}
#[test] fn sg_shifted_right_wins_and_rejects_before_writing(){
 let frame=Frame::<Sg24>::new(4,1,&[0x8f,0x9f],SgColor::Black).unwrap();
 let mut bytes=[0x80;6144];let mut s=Surface::<Sg24>::from_bytes(&mut bytes).unwrap();
 assert_eq!(frame.draw_with_policy(&mut s,1,0,ColorConflictPolicy::RejectConflict),Err(Error::ColorConflict));assert!(s.bytes().iter().all(|b|*b==0x80));
 frame.draw(&mut s,1,0).unwrap();assert_eq!(&s.bytes()[..3],&[0x85,0x9f,0x9a]);
}
