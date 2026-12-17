"""Signal API transitions and every instruction-boundary read/clear race."""
import subprocess,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
class Signals(unittest.TestCase):
 def test_api_coalescing_budget_ownership_and_nesting(self):
  with tempfile.TemporaryDirectory()as tmp:
   out=Path(tmp);compiler=ROOT/'.tools/bootstrap/bin/rustc';vendor=ROOT/'crates/coco-runtime/vendor/critical-section/src/lib.rs'
   subprocess.run([str(compiler),'--edition=2018','--crate-type=rlib','--crate-name=critical_section','--cfg','feature="restore-state-u8"',str(vendor),'--out-dir',str(out)],check=True,capture_output=True)
   text='#[path='+repr(str(ROOT/'crates/coco-runtime/src/os9_signals.rs')).replace("'",'"')+']mod api;\n'+r'''
use std::sync::Mutex;
struct State{ready:bool,gate:u8,flags:[bool;256]}
static STATE:Mutex<State>=Mutex::new(State{ready:false,gate:0,flags:[false;256]});
#[unsafe(no_mangle)]extern "C" fn coco_os9_signals_install()->u16{let mut s=STATE.lock().unwrap();if s.ready{256}else{s.ready=true;0}}
#[unsafe(no_mangle)]extern "C" fn coco_os9_signal_take(i:u16)->u16{let mut s=STATE.lock().unwrap();if !s.ready{return 257;}if s.gate!=0{return 256;}if i<2||i>255{return 258;}let pending=s.flags[i as usize];s.flags[i as usize]=false;pending as u16}
#[unsafe(no_mangle)]unsafe extern "C" fn coco_os9_signal_send(p:*const u8)->u16{if unsafe{*p}!=7{return 208;}let signal=unsafe{*p.add(1)};if signal>1{STATE.lock().unwrap().flags[signal as usize]=true;}0}
#[unsafe(no_mangle)]extern "C" fn _critical_section_1_0_acquire()->u8{let mut s=STATE.lock().unwrap();let old=s.gate;s.gate=1;old}
#[unsafe(no_mangle)]extern "C" fn _critical_section_1_0_release(old:u8){STATE.lock().unwrap().gate=old;}
#[test]fn behavior(){use api::{Signals,Error,send};let mut signals=unsafe{Signals::install()}.unwrap();assert!(matches!(unsafe{Signals::install()},Err(Error::AlreadyInstalled)));assert_eq!(signals.poll(),Ok(None));assert_eq!(send(8,128),Err(Error::Kernel(208)));
 signals.with_exclusion(|s|{for code in [128,128,255]{send(7,code).unwrap();}assert_eq!(s.poll(),Err(Error::SectionActive));s.with_exclusion(|s|assert_eq!(s.dispatch(9,|_|panic!("callback during exclusion")),Err(Error::SectionActive)));assert_eq!(s.poll(),Err(Error::SectionActive));});
 assert_eq!(signals.dispatch(0,|_|panic!("zero budget")),Ok(0));let mut codes=Vec::new();assert_eq!(signals.dispatch(1,|c|codes.push(c)),Ok(1));assert_eq!(codes,[128]);assert_eq!(signals.dispatch(9,|c|codes.push(c)),Ok(1));assert_eq!(codes,[128,255]);assert_eq!(signals.poll(),Ok(None));
 send(7,128).unwrap();assert_eq!(signals.poll(),Ok(Some(128)));assert_eq!(signals.poll(),Ok(None));send(7,0).unwrap();send(7,1).unwrap();assert_eq!(signals.poll(),Ok(None));
 STATE.lock().unwrap().ready=false;assert_eq!(signals.poll(),Err(Error::NotInitialized));}
'''
   (out/'test.rs').write_text(text)
   subprocess.run([str(compiler),'--edition=2024','--test','--extern=critical_section='+str(out/'libcritical_section.rlib'),str(out/'test.rs'),'-o',str(out/'test')],check=True,capture_output=True)
   subprocess.run([str(out/'test')],check=True,capture_output=True,timeout=10)
 def test_empty_read_never_erases_a_new_signal(self):
  # Execute the actual straight-line 6809 read/conditional-clear block, with
  # the intercept's single byte write injected at every instruction boundary.
  source=(ROOT/'runtime/os9_signals.S').read_text();body=source.split(' ldb ,y\n',1)[1].split(' clra\n',1)[0]
  ops=['ldb ,y']+[l.split('/*')[0].strip()for l in body.splitlines()if l.split('/*')[0].strip()]
  def outcomes(code):
   result=[]
   for initial in [0,1]:
    for inject in range(len(code)+1):
     flag=initial;b=0;zero=False;pc=0;steps=0;sent=False
     while pc<len(code):
      if steps==inject:flag=1;sent=True
      op=code[pc];pc+=1;steps+=1
      if op=='ldb ,y':b=flag;zero=b==0
      elif op=='beq 5f':
       if zero:pc=code.index('5:')+1
      elif op=='clr ,y':flag=0
      elif op!='5:':raise AssertionError('unmodeled instruction '+op)
     if not sent:flag=1
     result.append(bool(b or flag))
   return result
  self.assertTrue(all(outcomes(ops)))
  self.assertIn(False,outcomes([op for op in ops if op!='beq 5f']))
 def test_handler_and_provider_do_not_mask_hardware_interrupts(self):
  source=(ROOT/'runtime/os9_signals.S').read_text().lower()
  code='\n'.join(l.split('/*')[0]for l in source.splitlines())
  self.assertNotRegex(code,r'\b(orcc|andcc|cwai)\b')
