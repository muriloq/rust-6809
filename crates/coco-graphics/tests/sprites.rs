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
#[test] fn square_pixels_draw_clip_and_collide(){
 let f=Frame::<Sg24>::new(2,2,&[0x8a,0x95],SgColor::Black).unwrap().with_square_pixels().unwrap().with_square_pixels().unwrap();
 assert_eq!(f.size(),(2,8));
 for y in 0..8{assert_eq!(f.pixel(0,y).is_some(),y<4);assert_eq!(f.pixel(1,y).is_some(),y>=4);}
 let frames=[f];let a=Animation::new(&frames,&[0],1,true).unwrap();let s=Sprite::new(&a);let mut t=Sprite::new(&a);t.y=7*256;assert!(s.collides(&t,false));assert!(!s.collides(&t,true));t.y=3*256;assert!(s.collides(&t,true));t.y=8*256;assert!(!s.collides(&t,false));
 let mut bytes=[0x80;6144];let mut surface=Surface::<Sg24>::from_bytes(&mut bytes).unwrap();frames[0].draw(&mut surface,-1,-3).unwrap();assert_eq!(surface.pixel(0,0).unwrap(),SgColor::Black);for y in 1..5{assert_eq!(surface.pixel(0,y).unwrap(),SgColor::Ink(Ink::Yellow));}
 assert_eq!(Frame::<Pmode3>::new(1,1,&[0x40],Index2::new(0).unwrap()).unwrap().with_square_pixels().unwrap().size(),(1,2));
 assert_eq!(Frame::<Pmode4>::masked(1,1,&[0],&[0x7f]).unwrap().with_square_pixels().unwrap().size(),(1,1));
 let tall=[0x80;8192];assert!(Frame::<Sg24>::new(2,8192,&tall,SgColor::Black).unwrap().with_square_pixels().is_err());
}
#[test] fn opaque_is_explicitly_solid_including_black(){
 let frames=[Frame::<Pmode4>::opaque(2,1,&[0x40]).unwrap()];
 assert_eq!(frames[0].pixel(0,0),Some(BinaryColor::Off));assert_eq!(frames[0].pixel(1,0),Some(BinaryColor::On));
 let animation=Animation::new(&frames,&[0],1,true).unwrap();let a=Sprite::new(&animation);let mut b=Sprite::new(&animation);b.x=256;assert!(a.collides(&b,true));
 let mut memory=[255;6144];let mut surface=Surface::<Pmode4>::from_bytes(&mut memory).unwrap();a.draw(&mut surface).unwrap();assert_eq!(surface.bytes()[0],0x7f);
 assert_eq!(frames[0].native_bytes(),&[0x40]);
 let transparent=Frame::<Pmode4>::new(2,1,&[0x40],BinaryColor::Off).unwrap();assert!(transparent.pixel(0,0).is_none());
}
#[test] fn opaque_native_bytes_preserve_only_outside_the_frame(){
 let frame=Frame::<Pmode4>::opaque(8,2,&[0x0f,0xf0]).unwrap();
 for x in 0..=248{let mut bytes=[255;6144];let mut surface=Surface::<Pmode4>::from_bytes(&mut bytes).unwrap();frame.draw(&mut surface,x,0).unwrap();for y in 0..2{for at in 0..256{let within=at>=x as u16&&at<x as u16+8;let on=if within{([0x0fu8,0xf0][y as usize]>>(7-(at-x as u16)))&1!=0}else{true};assert_eq!(surface.pixel(at,y).unwrap(),if on{BinaryColor::On}else{BinaryColor::Off});}}}
 let frame=Frame::<Sg24>::opaque(4,1,&[0x80,0x9f]).unwrap();let mut bytes=[0xbf;6144];let mut surface=Surface::<Sg24>::from_bytes(&mut bytes).unwrap();frame.draw(&mut surface,1,0).unwrap();assert_eq!(&surface.bytes()[..3],&[0xba,0x95,0x9f]);
}
