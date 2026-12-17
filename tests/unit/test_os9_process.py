"""Exercise real manager state transitions with a deterministic kernel adapter."""
import subprocess,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
class Processes(unittest.TestCase):
 def test_queue_ownership_and_errors(self):
  with tempfile.TemporaryDirectory()as folder:
   folder=Path(folder);source=folder/'test.rs';binary=folder/'test'
   source.write_text('#[path='+repr(str(ROOT/'crates/coco-runtime/src/os9_process.rs')).replace("'",'"')+'] mod api;\n'+r'''
use api::{ProcessManager,Error,ExitStatus};
static mut SPAWN:u16=0;static mut WAIT:u16=0;static mut PID:u8=0;static mut CODE:u8=0;
#[unsafe(no_mangle)]unsafe extern "C" fn coco_os9_spawn(p:*const u16)->u16{unsafe{assert_eq!(*p.add(2),6);assert_eq!(*p.add(3),2);SPAWN}}
#[unsafe(no_mangle)]unsafe extern "C" fn coco_os9_wait(p:*mut u8)->u16{unsafe{*p=PID;*p.add(1)=CODE;WAIT}}
#[test]fn ownership(){unsafe{
 let mut m=ProcessManager::claim();assert_eq!(m.wait(),Err(Error::InvalidInput));
 for (name,params)in [(c"",b"child\r".as_slice()),(c"two words",b"child\r"),(c"test",b"child")]{assert_eq!(m.spawn(name,params,2),Err(Error::InvalidInput));}
 SPAWN=0x1d8;assert_eq!(m.spawn(c"test",b"child\r",2),Err(Error::Kernel(0xd8)));assert_eq!(m.pending(),None);
 SPAWN=7;assert_eq!(m.spawn(c"test",b"child\r",2),Ok(7));assert_eq!(m.pending(),Some(7));
 assert_eq!(m.spawn(c"test",b"child\r",2),Err(Error::Busy));
 WAIT=0xd0;assert_eq!(m.wait(),Err(Error::Kernel(0xd0)));assert_eq!(m.pending(),Some(7));
 WAIT=0;PID=8;CODE=19;assert_eq!(m.wait(),Err(Error::UnexpectedChild{expected:7,actual:8,status:19}));assert_eq!(m.pending(),Some(7));
 PID=7;CODE=37;assert_eq!(m.wait(),Ok(ExitStatus{pid:7,code:37}));assert_eq!(m.pending(),None);assert_eq!(m.wait(),Err(Error::InvalidInput));
}}
''')
   subprocess.run([str(ROOT/'.tools/bootstrap/bin/rustc'),'--edition=2024','--test',str(source),'-o',str(binary)],check=True,capture_output=True)
   subprocess.run([str(binary)],check=True,capture_output=True)
