#!/usr/bin/env python3
"""Bounded std combinations: independent Python oracle plus shared Rust bodies.

Fixed-width wrapping state, indirect/nested calls, joins, Rc/RefCell, two maps,
format/parse, 257-byte files, seeks at 127/128/129, rename and exact byte checks.
Seeds, operation lists, all runtime inputs and literal expected files are saved.
"""
import argparse,json,random,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
KEYS=[48,75,90]

def rol(n,r):return ((n<<r)|(n>>(16-r)))&65535 if r else n

def oracle(seed,steps,key):
 ops=operations(seed,steps);state=[(key*257+i*0x123)&65535 for i in range(12)]
 for i,(a,b,delta,r) in enumerate(ops):
  x,y=state[a],state[b]
  n=(rol(x,r)+y+(delta^key))&65535 if (i^key)&1==0 else ((x-rol(y,(16-r)%16))*(delta|1)+key)&65535
  state[a]=n;state[b]=x^rol(n^0xa55a,(16-r)%16)
 for i in range(6):state[i]=(state[i]+state[i+6]+key)&65535;state[i+6]=rol(state[i+6],key&7)
 data=bytearray(((i*37+state[i%12])&255)^key for i in range(257))
 for i,v in enumerate(state):data[i*2:i*2+2]=v.to_bytes(2,'little')
 pos=127+key%3
 for j in range(8):data[pos+j]^=(key+j+3)&255
 return bytes(data)

def operations(seed,steps):
 rng=random.Random(seed);return [(rng.randrange(12),rng.randrange(12),rng.randrange(65536),rng.randrange(8)) for _ in range(steps)]

def render(name,seed,steps):
 text='// Seed '+str(seed)+'; Python integer/file oracle. No target-layout assumptions.\n#[macro_use]mod support;\n'
 text+='const OPS:&[(usize,usize,u16,u32)]=&['+','.join(str(x).replace(' ','') for x in operations(seed,steps))+'];\n'
 text+='static EXPECTED:[[u8;257];3]=['+','.join('['+','.join(str(b) for b in oracle(seed,steps,key))+']' for key in KEYS)+'];\n'
 text+='''use std::{collections::{BTreeMap,HashMap},rc::Rc,cell::RefCell,fs::{self,OpenOptions},io::{Read,Write,Seek,SeekFrom}};
fn must<T>(r:std::io::Result<T>)->T{match r{Ok(v)=>v,Err(_)=>panic!("I/O failed")}}
#[inline(never)]fn first(a:u16,b:u16,d:u16,r:u32,k:u8)->u16{a.rotate_left(r).wrapping_add(b).wrapping_add(d^k as u16)}
#[inline(never)]fn second(a:u16,b:u16,d:u16,r:u32,k:u8)->u16{a.wrapping_sub(b.rotate_right(r)).wrapping_mul(d|1).wrapping_add(k as u16)}
#[inline(never)]fn update(values:&mut[u16],k:u8){
 for(i,&(a,b,d,r))in OPS.iter().enumerate(){let x=values[a];let y=values[b];
  let call:fn(u16,u16,u16,u32,u8)->u16=if(i^(k as usize))&1==0{first}else{second};
  let n=call(x,y,d,r,k);values[a]=n;values[b]=x^(n^0xa55a).rotate_right(r);
 }
}
fn main(){let k=support::input();let expected=match k{48=>&EXPECTED[0],75=>&EXPECTED[1],90=>&EXPECTED[2],_=>panic!("input")};
 let mut state=[0u16;12];for i in 0..12{state[i]=(k as u16).wrapping_mul(257).wrapping_add((i as u16).wrapping_mul(0x123));}
 {let cell=Rc::new(RefCell::new(state.to_vec()));let alias=cell.clone();assert_eq!(Rc::strong_count(&cell),2);
  update(&mut alias.borrow_mut(),k);drop(alias);assert_eq!(Rc::strong_count(&cell),1);state.copy_from_slice(&cell.borrow());}
 {let mut tree=BTreeMap::new();let mut hash=HashMap::with_capacity(6);
  for i in 0..6u16{tree.insert(i,state[i as usize]);hash.insert(i,state[i as usize+6]);}
  for i in 0..6u16{let n=tree.get_mut(&i).unwrap();*n=n.wrapping_add(*hash.get(&i).unwrap()).wrapping_add(k as u16);state[i as usize]=*n;state[i as usize+6]=hash.remove(&i).unwrap().rotate_left((k&7)as u32);}}
 let text=format!("{:04x}",state[0]);assert_eq!(u16::from_str_radix(&text,16).unwrap_or_else(|_|panic!("hex parse")),state[0]);drop(text);
 let mut data=Vec::with_capacity(257);for i in 0..257usize{data.push(((i as u16).wrapping_mul(37).wrapping_add(state[i%12])as u8)^k);}
 for(i,v)in state.iter().enumerate(){data[i*2..i*2+2].copy_from_slice(&v.to_le_bytes());}
 let pos=127+k as usize%3;let mut patch=[0u8;8];for j in 0..8{patch[j]=data[pos+j]^(k.wrapping_add(j as u8).wrapping_add(3));}
 must(fs::write("WORK.BIN",&data));drop(data);
 let mut file=must(OpenOptions::new().read(true).write(true).open("WORK.BIN"));
 must(file.seek(SeekFrom::Start(pos as u64)));must(file.write_all(&patch));assert_eq!(must(file.stream_position()),(pos+8)as u64);
 must(file.seek(SeekFrom::Start(0)));let mut got=[0u8;257];must(file.read_exact(&mut got));assert_eq!(&got,expected);drop(file);
 must(fs::rename("WORK.BIN","FINAL.BIN"));assert_eq!(must(fs::metadata("FINAL.BIN")).len(),257);
'''
 return text+'println!("PASS:'+name+':{}",k);}\n'

def specs(fixtures,seeds,steps,keys=KEYS):
 result=[];inputs=[]
 for seed in seeds:
  name='combo_seed_'+str(seed);source=fixtures/(name+'.rs');source.write_text(render(name,seed,steps));relative=str(source.relative_to(ROOT))
  for key in keys:
   result.append(dict(id=name+'_k'+str(key),source=relative,requires=['std','combined-collections-files','seeded-differential'],vectors=[dict(stdin_hex=bytes([key]).hex(),expected_exit=0,host_output_contains=[f'PASS:{name}:{key}'],target_output_contains=[f'PASS:{name}:{key}'],expected_files={'FINAL.BIN':oracle(seed,steps,key).hex()},fpo9=False)]))
  inputs.append(dict(seed=seed,steps=steps,operations=operations(seed,steps),keys=keys))
 return result,inputs

def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--output',type=Path,required=True);p.add_argument('--seed',type=lambda s:int(s,0),action='append');p.add_argument('--steps',type=int,default=32);p.add_argument('--jobs',default=4,type=int);p.add_argument('--generate-only',action='store_true');args=p.parse_args()
 out=args.output.resolve()
 if out.exists() or not 1<=args.steps<=96:p.error('fresh output and 1..96 steps required')
 out.mkdir(parents=True);fixtures=out/'fixtures';fixtures.mkdir();cases,inputs=specs(fixtures,args.seed or [1,6809,49344,65535],args.steps)
 manifest=out/'cases.json';manifest.write_text(json.dumps(cases,indent=2)+'\n');(out/'inputs.json').write_text(json.dumps(inputs,indent=2)+'\n')
 if args.generate_only:return
 commands=[['tools/test_std.py','--manifest',manifest,'--output',out/'decb','--jobs',str(args.jobs)],['tools/test_std.py','--manifest',manifest,'--storage','hdbdos','--output',out/'hdbdos','--jobs',str(args.jobs)],['tools/test_std_os9.py','--manifest',manifest,'--output',out/'os9','--profile','nitros9-l2','tandy-l2','tandy-l2-beta','tandy-windowing','--jobs',str(args.jobs)]]
 rows=[]
 for i,command in enumerate(commands):
  run=subprocess.run([sys.executable,*map(str,command)],cwd=ROOT)
  name=['decb','hdbdos','os9'][i];row=dict(platform=name,returncode=run.returncode,status='FAIL')
  if run.returncode==0:
   audit=subprocess.run([sys.executable,'tools/report_std_os9.py' if name=='os9' else 'tools/report_std.py',str(out/name),'--output',str(out/(name+'-report.json'))],cwd=ROOT)
   row['status']='PASS' if audit.returncode==0 else 'FAIL'
  rows.append(row)
 result=dict(status='PASS' if all(r['status']=='PASS' for r in rows) else 'FAIL',seeds=inputs,stages=rows)
 (out/'summary.json').write_text(json.dumps(result,indent=2)+'\n')
 return 0 if result['status']=='PASS' else 1

if __name__=='__main__':raise SystemExit(main())
