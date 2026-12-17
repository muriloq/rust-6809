pub fn run(a:u16,b:u16,_:u16)->u32{
 #[cfg(target_os="os9")]{
 use coco_runtime::{env,process::os9::{ProcessManager,Error}};
 let Ok(mut args)=env::args()else{return 2;};if args.len()!=1||args.next().map(|s|s.to_bytes().is_empty())!=Some(false)||args.next_back().is_some(){return 3;}
 let mut cwd=[0;128];let Ok(current)=env::current_dir(&mut cwd)else{return 4;};
 if env::set_current_dir(current).is_err(){return 5;}
 let mut manager=unsafe{ProcessManager::claim()};
 if manager.wait()!=Err(Error::InvalidInput)||manager.spawn(c"regression",b"child",0)!=Err(Error::InvalidInput){return 6;}
 if !matches!(manager.spawn(c"module_that_does_not_exist",b"\r",0),Err(Error::Kernel(_)))||manager.pending().is_some(){return 7;}
 let Ok(pid)=manager.spawn(c"regression",b"child\r",0)else{return 8;};
 if manager.spawn(c"regression",b"child\r",0)!=Err(Error::Busy){return 9;}
 let Ok(status)=manager.wait()else{return 10;};
 if status.pid!=pid||status.code!=37||manager.pending().is_some(){return 11;}
 }
 (a as u32)<<16|b as u32
}
