use std::io::{self, Read};
#[cfg(target_os="os9")] extern crate coco_runtime;
#[cfg(target_os="os9")] unsafe extern "C" { fn coco_test_stdin_terminal()->u16; fn coco_test_input_phase(phase:u16); }
fn exercise()->Result<(),u16>{
    #[cfg(target_os="os9")] {
        use std::io::IsTerminal;
        if unsafe{coco_test_stdin_terminal()}!=0 || !io::stdin().is_terminal(){return Err(1);}
    }
    for (i,expected) in [65u8,10,90].iter().enumerate(){
        #[cfg(target_os="os9")] {
            unsafe{coco_test_input_phase(1+2*i as u16);}
            let mut ready=false;
            for _ in 0..120 {
                if coco_runtime::os9::input_ready(0)==Ok(true){ready=true;break;}
                let _=coco_runtime::os9::sleep_ticks(1);
            }
            if !ready{return Err(2);}
            unsafe{coco_test_input_phase(2+2*i as u16);}
            let _=coco_runtime::os9::sleep_ticks(8);
        }
        let mut byte=[0];
        if io::stdin().read_exact(&mut byte).is_err(){return Err(3);}
        if byte[0]!=*expected{return Err(0x100|(i as u16)<<4|byte[0]as u16);}
    }
    Ok(())
}
fn main(){
    let result=exercise();
    #[cfg(target_os="os9")]unsafe{coco_test_input_phase(7);}
    assert!(result.is_ok(),"stdin terminal failure: {}",result.err().unwrap_or(0));
    println!("PASS:stdin_terminal");
}
