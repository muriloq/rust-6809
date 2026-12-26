use coco_graphics::{ColorConflictPolicy,Error as GraphicsError,Ink,Mode,Sg24,SgColor,Sg8};
use coco_video::{Error,MemoryBuffer,VideoMemory};

#[test]
fn retained_validation_survives_typed_edits_and_rejects_raw_corruption(){
    let mut bytes=[0x80;6144];
    let mut video=MemoryBuffer::new(Mode::Sg24,&mut bytes).unwrap();
    for x in 0..64{
        let mut surface=video.surface::<Sg24>().unwrap();
        surface.write_pixel(x,0,SgColor::Ink(Ink::Red),ColorConflictPolicy::RecolorGroup).unwrap();
    }
    assert_eq!(video.surface::<Sg24>().unwrap().pixel(63,0).unwrap(),SgColor::Ink(Ink::Red));
    // Raw mutation through the surface must invalidate the owner's cache.
    video.surface::<Sg24>().unwrap().into_raw().bytes_mut()[6000]=0x81;
    assert!(matches!(video.surface::<Sg24>(),Err(Error::Graphics(GraphicsError::NonCanonical))));
    video.memory_mut().unwrap()[6000]=0x80;
    assert!(video.surface::<Sg24>().is_ok());
    // Direct raw mutation must also invalidate a previously retained proof.
    video.memory_mut().unwrap()[6130]=0;
    assert!(matches!(video.surface::<Sg24>(),Err(Error::Graphics(GraphicsError::NonCanonical))));
    video.memory_mut().unwrap()[6130]=0x80;
    assert!(video.surface::<Sg24>().is_ok());
    assert!(matches!(video.surface::<Sg8>(),Err(Error::InvalidInput)));
    video.close().unwrap();
    assert!(matches!(video.surface::<Sg24>(),Err(Error::Closed)));
}
