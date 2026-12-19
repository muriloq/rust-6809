use coco_graphics::{packed::paint_mask_runs,Error};
#[test]
fn opaque_masks_preserve_every_guard_and_color_combination(){
    for foreground in [0,0xff,0x55,0xaa,0xc0,0xcf]{for background in [0,0xff,0x55,0xaa,0xc0,0xcf]{
        for count in [0usize,1,2,5,6,7,11,12,13,255,256,6144]{
            let mut runs=Vec::new();let mut expected=Vec::new();
            for n in 0..count{let mask=(n as u8).wrapping_mul(37);runs.extend_from_slice(&[1,mask]);expected.push((mask&foreground)|(!mask&background));}
            let mut bytes=vec![0xa7;count+2];paint_mask_runs(&mut bytes[1..count+1],&runs,foreground,background).unwrap();
            assert_eq!(&bytes[1..count+1],expected);assert_eq!((bytes[0],bytes[count+1]),(0xa7,0xa7));
        }
    }}
}
#[test]
fn malformed_streams_do_not_partially_change_the_destination(){
    for (runs,error)in [(&[1u8][..],Error::InvalidInput),(&[0,255][..],Error::InvalidInput),(&[1,255][..],Error::BufferTooSmall),(&[3,255][..],Error::BufferTooSmall)]{
        let mut bytes=[0x37;2];assert_eq!(paint_mask_runs(&mut bytes,runs,255,0),Err(error));assert_eq!(bytes,[0x37;2]);
    }
}
