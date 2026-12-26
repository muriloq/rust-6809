#!/usr/bin/env python3
"""Compare deterministic full-game trajectories against a saved engine source.

Both engines run the same seeded input and contact/drop/late-level scenarios.
The complete observable state is serialized without struct padding each frame.
"""
import argparse
import hashlib
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]
HARNESS=r'''
#[path="ENGINE"] mod engine;
#[path="MOTION"] mod motion;
#[path="STEPPER"] mod stepper;
use engine::*;
use std::io::{self,Write};
fn main(){let mut out=io::BufWriter::new(io::stdout().lock());
for scenario in 0..64u32{let mut g=Game::new();g.level=[1,9,17,33,65,1000000,u32::MAX,2][scenario as usize%8];g.generate();g.phase=Phase::Ready;
 if scenario&1!=0{g.phase=Phase::Play;g.pickup(0);for(i,b)in g.balls.iter_mut().enumerate(){b.attached=false;b.x=(40+i as i32*70)*Q;b.y=(120+i as i32*18)*Q;}}
 if scenario&2!=0{g.pickup(2);g.pickup(1);}
 if scenario&4!=0{g.pickup(4);}
 let mut seed=0x41424344^scenario;
 for frame in 0..512{let bits=random(&mut seed);g.step(Input{left:bits&7==0,right:bits&7==1,fire:frame%31==0});
 if frame%47==0{let slot=(frame/47)%4;g.drops[slot]=Drop{x:24+(bits%210)as i16,y:150+(bits%30)as i16,kind:(bits%5)as u8,live:true};}
 if frame==300{g.damage((bits%168)as usize);}
 write!(out,"{scenario} {frame} {:?} {} {} {} {} {} {} {} {} {:?}",g.phase,g.score,g.level,g.lives,g.paddle,g.width,g.notes,g.last_note,g.tick,g.timers).unwrap();
 write!(out," {}",g.revision).unwrap();
 for b in &g.balls{write!(out," {} {} {} {} {} {}",b.x,b.y,b.vx,b.vy,b.live,b.attached).unwrap();}
 for d in &g.drops{write!(out," {} {} {} {}",d.x,d.y,d.kind,d.live).unwrap();}
 for (b,bonus) in g.board.iter().zip(&g.bonus){write!(out," {:x}{:x}{:x}",b.kind,b.hp,bonus).unwrap();}writeln!(out).unwrap();
}}}
'''
def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--reference',type=Path,required=True);p.add_argument('--output',type=Path,required=True);args=p.parse_args();args.output.mkdir(parents=True,exist_ok=True)
 snapshots=[]
 for name,source in [('reference',args.reference),('current',ROOT/'examples/brickstorm/src')]:
  source=source.resolve();code=HARNESS
  for marker,file in [('ENGINE','engine.rs'),('MOTION','motion.rs'),('STEPPER','stepper.rs')]:code=code.replace(marker,str(source/file))
  rs=args.output/(name+'.rs');rs.write_text(code);exe=args.output/name
  with (args.output/(name+'-compile.log')).open('w')as log:subprocess.run([str(ROOT/'.tools/bootstrap/bin/rustc'),'--edition=2024','-O',str(rs),'-o',str(exe)],stdout=log,stderr=subprocess.STDOUT,check=True)
  result=subprocess.check_output([str(exe.resolve())]);snapshots.append(result);(args.output/(name+'.sha256')).write_text(hashlib.sha256(result).hexdigest()+'\n')
 if snapshots[0]!=snapshots[1]:
  for old,new in zip(snapshots[0].splitlines(),snapshots[1].splitlines()):
   if old!=new:raise AssertionError(f'first trajectory difference:\n{old.decode()}\n{new.decode()}')
 print('PASS: 64 scenarios x 512 frames = 32,768 complete observable game states identical')
if __name__=='__main__':main()
