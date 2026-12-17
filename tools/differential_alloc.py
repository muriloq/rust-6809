#!/usr/bin/env python3
"""Bounded collection/move/closure/drop grammar with independent list semantics."""
import argparse,concurrent.futures,copy,hashlib,json,subprocess,sys
from pathlib import Path
from differential import generate as integer_program,reduce_steps,discrepancies
from alloc_stress_models import INPUTS,case_spec,digest
ROOT=Path(__file__).resolve().parents[1]
MASK=65535

def generate(seed,count=24,version=5):
 if version not in (4,5):raise ValueError('unknown collection grammar')
 if version==5 and count<14:raise ValueError('grammar 5 needs fourteen guaranteed productions')
 p=integer_program(seed,count,3);p['version']=version
 if version==5:
  for i,step in enumerate(p['steps']):
   if i in (12,13):step['op']=i
   elif i>=14:step['op']=(step['op']+step['imm'])%14
 return p

def case_id(p):return ('alloc_generated_v5_'if p['version']==5 else 'alloc_generated_')+f"{p['seed']:08x}"

def evaluate(p,a,b,c):
 values=[a,b,c,a^b];queue=[c,b,a,65535];slot=None;x=a^b;created=4;dropped=0;failures=0
 for r in range(c&3):
  for s in p['steps']:
   op,k,imm=s['op'],s['k'],s['imm']
   if op==0:
    if len(values)<8:values.append(((a^b^imm)+r)&MASK);created+=1
   elif op==1:
    if slot is not None:dropped+=1
    slot=values.pop() if values else None
   elif op==2:
    if len(values)>1:values=values[1:]+values[:1]
   elif op==3:
    delta=((b^imm)+r)&MASK;values=[(v+delta)&MASK for v in values];x^=sum(values)&MASK
   elif op==4:
    if slot is not None:
     if len(values)<8:values.insert((a^r)%(len(values)+1),slot)
     else:dropped+=1
     slot=None
   elif op==5:
    if len(queue)<8:queue.append(x^imm)
    else:x^=queue.pop(0)
   elif op==6:
    if queue:queue.append((queue.pop(0)+imm)&MASK)
   elif op==7:
    if values and queue:
     i=x%len(values);q=queue.pop(0);values[i],q=q,values[i];queue.append(q)
   elif op==8:
    for i,v in enumerate(values):
     word=(v*257)&MASK;values[i]=(((word<<3)|(word>>13))&MASK)^imm;x^=values[i]
   elif op==9:
    new=x^imm
    if slot is not None:x=(x+slot)&MASK;dropped+=1
    slot=new;created+=1
   elif op==10:
    kept=[v for v in values if(v^imm^r)&3];dropped+=len(values)-len(kept);values=kept
   elif op==11:values=list(values)
   elif op==12:
    temporary=[(x+imm+i)&MASK for i in range(1+(imm&3))];x^=sum(temporary)&MASK
   elif op==13:
    values=[v^imm for v in values];failures+=1
   else:raise ValueError(op)
 if dropped+len(values)+(slot is not None)!=created:raise ValueError('model lifecycle imbalance')
 # Keep the recurrence explicit; no Rust algorithm or host output is the oracle.
 result=(x<<16)|dropped
 for v in values+queue+([a,b,c,a^b]if p.get('version',4)==5 else []):result=(result*33+v)&0xffffffff
 if slot is not None:result^=slot
 return result^((created<<16)|dropped)^((failures<<8)if p.get('version',4)==5 else 0)

def render(p):
 lines=['// differential_alloc grammar '+str(p['version'])+', seed '+str(p['seed']),
  'extern crate alloc;use alloc::{vec::Vec,collections::VecDeque};use api_verifier::Token;',
  '#[inline(never)]fn mix(t:&mut Token,seed:u16)->u16{t.0=t.0.wrapping_mul(257).rotate_left(3)^seed;t.0}',
  '#[inline(never)]fn exercise(a:u16,b:u16,c:u16)->u32{',
  'let mut values=Vec::new();if values.try_reserve_exact(8).is_err(){return 0xbad57001;}',
  'for v in [a,b,c,a^b]{values.push(Token(v));}',
  'let mut queue=VecDeque::new();if queue.try_reserve_exact(8).is_err(){return 0xbad57002;}for v in [c,b,a,65535]{queue.push_back(v);}',
  'let mut slot:Option<Token>=None;let mut x=a^b;let mut created=4u16;',
  'for round in 0..(c&3){']
 if p['version']==5:
  lines[3:3]=[
   '#[inline(never)]fn retain_tokens(v:&mut Vec<Token>,mask:u16,round:u16){v.retain(|t|(t.0^mask^round)&3!=0);}',
   '#[inline(never)]fn fault_mutate(v:&mut Vec<Token>,seed:u16)->bool{let mut expected=[0u16;8];for(i,t)in v.iter_mut().enumerate(){t.0^=seed;expected[i]=t.0;}let ptr=v.as_ptr();let cap=v.capacity();let n=v.len();let fails=api_verifier::failures();let drops=api_verifier::drops();api_verifier::fail_next();if v.try_reserve_exact(cap+8).is_ok(){return false;}if v.len()!=n||v.capacity()!=cap||v.as_ptr()!=ptr||api_verifier::failures()!=fails+1||api_verifier::drops()!=drops{return false;}for i in 0..n{if v[i].0!=expected[i]{return false;}}true}',
   '#[inline(never)]fn temporary(x:u16,seed:u16)->Option<u16>{let mut v=Vec::new();if v.try_reserve_exact(4).is_err(){return None;}for i in 0..(1+(seed&3)){v.push(x.wrapping_add(seed).wrapping_add(i));}Some(v.iter().copied().fold(0u16,u16::wrapping_add))}',
  ]
  at=next(i for i,line in enumerate(lines)if line.startswith('let mut values='))
  lines[at:at]=['let mut anchor=Vec::new();if anchor.try_reserve_exact(4).is_err(){return 0xbad58001;}for v in [a,b,c,a^b]{anchor.push(v);}']
 for s in p['steps']:
  imm=s['imm'];lines.append([
   f'if values.len()<8{{values.push(Token((a^b^{imm}).wrapping_add(round)));created+=1;}}',
   'slot=values.pop();',
   'if values.len()>1{let front=values.remove(0);values.push(front);}',
   f'{{let delta=(b^{imm}).wrapping_add(round);let mut sum=0u16;values.iter_mut().for_each(|t|{{t.0=t.0.wrapping_add(delta);sum=sum.wrapping_add(t.0);}});x^=sum;}}',
   'if let Some(t)=slot.take(){if values.len()<8{let index=(a^round)as usize%(values.len()+1);values.insert(index,t);}else{drop(t);}}',
   f'if queue.len()<8{{queue.push_back(x^{imm});}}else{{x^=queue.pop_front().unwrap();}}',
   f'if let Some(v)=queue.pop_front(){{queue.push_back(v.wrapping_add({imm}));}}',
   'if !values.is_empty(){let index=x as usize%values.len();if let Some(mut q)=queue.pop_front(){core::mem::swap(&mut values[index].0,&mut q);queue.push_back(q);}}',
   f'for t in values.iter_mut(){{x^=mix(t,{imm});}}',
   f'{{let old=slot.replace(Token(x^{imm}));created+=1;if let Some(old)=old{{x=x.wrapping_add(old.0);drop(old);}}}}',
   (f'retain_tokens(&mut values,{imm},round);'if p['version']==5 else f'values.retain(|t|(t.0^{imm}^round)&3!=0);'),
   'if values.len()>1{let tail=values.split_off(values.len()/2);values.extend(tail);}',
   f'match temporary(x,{imm}){{Some(sum)=>x^=sum,None=>return 0xbad58004}}',
   f'if !fault_mutate(&mut values,{imm}){{return 0xbad58002;}}',
  ][s['op']])
 lines += ['}',
  'let before=api_verifier::drops();if before+values.len()as u16+slot.is_some()as u16!=created{return 0xbad57003;}',
  'let mut result=((x as u32)<<16)|before as u32;for t in &values{result=result.wrapping_mul(33).wrapping_add(t.0 as u32);}for &q in &queue{result=result.wrapping_mul(33).wrapping_add(q as u32);}if let Some(ref t)=slot{result^=t.0 as u32;}',
  'drop(values);drop(slot);drop(queue);if api_verifier::drops()!=created{return 0xbad57004;}result^(((created as u32)<<16)|before as u32)',
  '}',
  'pub fn run(a:u16,b:u16,c:u16)->u32{if !api_verifier::begin(){return 0xbad57f01;}let result=exercise(a,b,c);if !api_verifier::end(){return 0xbad57f02;}result}']
 if p['version']==5:
  # The anchor survives every temporary allocation and failed reserve.
  end=lines.index('}')
  lines[end:end]=['if anchor.as_slice()!=[a,b,c,a^b]{return 0xbad58003;}']
  pos=next(i for i,line in enumerate(lines)if line.startswith('let mut result='))
  lines[pos]=lines[pos].replace('if let Some(ref t)=slot', 'for &v in &anchor{result=result.wrapping_mul(33).wrapping_add(v as u32);}if let Some(ref t)=slot')
  pos=next(i for i,line in enumerate(lines)if line.startswith('drop(values);'))
  lines[pos]=lines[pos].replace('drop(values);','drop(anchor);drop(values);').replace('before as u32)', 'before as u32)^((api_verifier::failures()as u32)<<8)')
 return '\n'.join(lines)+'\n'

def write_case(p,folder):
 folder.mkdir(parents=True,exist_ok=False);source=folder/'generated.rs';source.write_text(render(p))
 (folder/'program.json').write_text(json.dumps(p,indent=2)+'\n')
 spec=case_spec('alloc_oom_vec',str(source.resolve()))
 spec['id']=case_id(p)
 spec['vectors']=[dict(input=v,expected=evaluate(p,*v))for v in INPUTS]
 manifest=folder/'cases.json';manifest.write_text(json.dumps([spec],indent=2)+'\n');return manifest

def run(p,folder,profile,jobs=2):
 manifest=write_case(p,folder)
 cmd=[sys.executable,'tools/smoke.py','--manifest',str(manifest),'--results-dir',str(folder/'results'),'--jobs',str(jobs),'--overflow-checks','on','--case',case_id(p),'--target','decb'if profile=='hdbdos'else'os9']
 cmd+=['--storage','hdbdos']if profile=='hdbdos'else['--os9-profile',profile]
 with(folder/'execution.log').open('w')as log:r=subprocess.run(cmd,cwd=ROOT,stdout=log,stderr=log,timeout=1200)
 rows=[r for f in (folder/'results').glob('*-summary.json')for r in json.loads(f.read_text())]
 return r.returncode,rows

def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--output',type=Path,required=True);p.add_argument('--seed-count',type=int,default=32);p.add_argument('--seed-start',type=int,default=0);p.add_argument('--jobs',type=int,default=4);p.add_argument('--profile',choices=['hdbdos','nitros9-l1','nitros9-l2'],required=True);p.add_argument('--reduction-budget',type=int,default=12);p.add_argument('--grammar',type=int,choices=[4,5],default=5);a=p.parse_args()
 if a.seed_count<1 or a.jobs<1 or a.reduction_budget<0:p.error('invalid bounds')
 out=a.output.resolve();out.mkdir(parents=True,exist_ok=False);results=[]
 def worker(seed):
  program=generate(seed,version=a.grammar);folder=out/f'seed-{seed:08x}';code,rows=run(program,folder,a.profile)
  wanted=discrepancies(rows);reduction=None
  if code and wanted:
   def interesting(candidate,attempt):
    _,check=run(candidate,folder/'reduction'/f'trial-{attempt:03}',a.profile)
    return bool(discrepancies(check)&wanted)
   reduced,attempts=reduce_steps(program,interesting,a.reduction_budget)
   _,check=run(reduced,folder/'minimized',a.profile)
   reduction=dict(attempts=attempts,original_steps=len(program['steps']),steps=len(reduced['steps']),reproduced=bool(discrepancies(check)&wanted))
   (folder/'reduction.json').write_text(json.dumps(reduction,indent=2)+'\n')
  passed=code==0 and len(rows)==2 and all(r['status']=='PASS'and r['host']=='PASS'and len(r['vectors'])==len(INPUTS)and all(v['verified']for v in r['vectors'])for r in rows)
  return dict(seed=seed,status='PASS'if passed else'FAIL',source_body_sha256=hashlib.sha256(render(program).split('\n',1)[1].encode()).hexdigest(),folder=str(folder),reduction=reduction)
 seeds=range(a.seed_start,a.seed_start+a.seed_count)
 with concurrent.futures.ThreadPoolExecutor(max_workers=a.jobs)as pool:
  for row in pool.map(worker,seeds):
   results.append(row);print(a.profile,row['seed'],row['status'],flush=True)
   (out/'progress.json').write_text(json.dumps(results,indent=2)+'\n')
 unique=len({r['source_body_sha256']for r in results});status='PASS'if all(r['status']=='PASS'for r in results)and unique==a.seed_count else'FAIL'
 (out/'summary.json').write_text(json.dumps(dict(status=status,profile=a.profile,seeds=results,unique_source_bodies=unique,grammar=a.grammar,seed_start=a.seed_start,seed_count=a.seed_count),indent=2)+'\n')
 return 0 if status=='PASS'else 1
if __name__=='__main__':raise SystemExit(main())
