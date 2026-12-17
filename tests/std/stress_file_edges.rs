#[macro_use] mod support;
use std::{fs::{self,OpenOptions},io::{Read,Write,Seek,SeekFrom,ErrorKind}};

#[cfg(target_arch="mc6809")]
unsafe extern "C" { fn __coco_std_heap_reset(); fn __coco_std_heap_stats(out:*mut u16); }

fn main(){
    #[cfg(target_arch="mc6809")]
    unsafe { __coco_std_heap_reset(); }
    let seed=support::input();
    let mut live=vec![seed,seed^255,0x55,0xaa];

    // Missing-file failure is followed by successful creation and exact I/O.
    assert_eq!(OpenOptions::new().read(true).open("EDGE.BIN").err().unwrap().kind(),ErrorKind::NotFound);
    let file=support::must(OpenOptions::new().create(true).truncate(true).read(true).write(true).open("EDGE.BIN"));
    let mut file=file;
    support::must(file.write_all(&live));
    support::must(file.flush());

    // Append ignores a prior seek, then clone and original share the cursor.
    support::must(file.seek(SeekFrom::Start(0)));
    let mut append=support::must(OpenOptions::new().read(true).append(true).open("EDGE.BIN"));
    support::must(append.seek(SeekFrom::Start(0)));
    support::must(append.write_all(&[0x10,0x20])); drop(append);
    let mut clone=support::must(file.try_clone());
    assert_eq!(support::must(clone.stream_position()),0);
    let mut first=[0;2]; support::must(file.read_exact(&mut first));
    assert_eq!(first,[seed,seed^255]);
    assert_eq!(support::must(clone.stream_position()),2);

    // A short read reports UnexpectedEof after preserving the three available
    // bytes; the next read observes EOF. No uninitialized tail is inspected.
    let mut short=[0xa5;5];
    assert_eq!(file.read_exact(&mut short).err().unwrap().kind(),ErrorKind::UnexpectedEof);
    assert_eq!(&short[..4],&[0x55,0xaa,0x10,0x20]); assert_eq!(short[4],0xa5);
    assert_eq!(support::must(file.read(&mut short)),0);
    drop(clone);drop(file);

    // Repeated open/read/close interleaved with live collections catches file
    // descriptor leaks and checks every byte through the filesystem API.
    for round in 0..16u8 {
        let mut input=support::must(fs::File::open("EDGE.BIN"));
        let mut bytes=[0;6]; support::must(input.read_exact(&mut bytes));
        for (i,&byte) in bytes.iter().enumerate(){
            let expected=if i<4{live[i]}else if i==4{0x10}else{0x20};
            assert_eq!(byte,expected);
        }
        assert_eq!(support::must(input.read(&mut [0])),0);drop(input);
        live.push(seed.wrapping_add(round));
    }
    let expected=[seed,seed^255,0x55,0xaa,0x10,0x20];
    assert_eq!(support::must(fs::read("EDGE.BIN")),expected);
    drop(live);

    #[cfg(target_arch="mc6809")]
    unsafe {
        let mut stats=[0u16;5]; __coco_std_heap_stats(stats.as_mut_ptr());
        assert_eq!(stats[0],512);assert_eq!(stats[1],0);
        assert!(stats[2]<=stats[0]);
    }
    support::done("stress_file_edges");
}
