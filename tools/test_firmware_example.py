#!/usr/bin/env python3
"""Build and execute the Cargo firmware example through normal ROM/.dsk startup."""
import argparse,json,subprocess,sys
from pathlib import Path
from coco import CoCo
from smoke import symbols
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=False);rows=[]
 for target in ['rom','decb']:
  for release in [False,True]:
   folder=out/target/('O2'if release else 'O0');folder.mkdir(parents=True)
   cmd=[sys.executable,'tools/cargo_coco.py','--manifest-path','examples/firmware/Cargo.toml','--target',target,'--output',str(folder)]+(['--release']if release else [])
   with (folder/'build.log').open('w')as log:subprocess.run(cmd,cwd=ROOT,check=True,stdout=log,stderr=log,timeout=300)
   products=[json.loads(line)for line in (folder/'cargo.log').read_text().splitlines()if line.startswith('{')]
   products=[r for r in products if r.get('reason')=='compiler-artifact']
   libm=next(r for r in products if r['target']['name']=='libm')
   application=next(r for r in products if 'staticlib'in r['target']['crate_types'])
   assert libm['profile']['opt_level']=='2',libm['profile']
   assert application['profile']['opt_level']==('2'if release else'0'),application['profile']
   labels=symbols(folder/'program.map');artifact=folder/('test.rom'if target=='rom'else'test.dsk')
   with CoCo(artifact,folder/'execution.xroar.log',target)as m:
    r=m.remote
    if target=='rom':
     # A short cartridge may already have returned before debugger attach.
     r.until(labels['rom_complete']);expected_sp=0x3d00
    else:
     r.until(labels['coco_main']);entry=r.registers();ret=int.from_bytes(r.read(entry['s'],2),'big');r.until(ret);expected_sp=entry['s']+2
    registers=r.registers();screen=r.read(0x400,512);(folder/'screen.bin').write_bytes(screen)
    assert registers['x']==42 and registers['s']==expected_sp,registers
    assert b'RUST BASIC DRIVERS' in bytes(b&63 for b in screen).translate(bytes.maketrans(bytes(range(1,27)),bytes(range(65,91)))),screen
    rows.append(dict(target=target,opt='2'if release else'0',actual=registers['x'],expected=42,stack_restored=True,application_opt=application['profile']['opt_level'],libm_opt=libm['profile']['opt_level'],status='PASS'))
 (out/'summary.json').write_text(json.dumps(dict(status='PASS',checks=rows),indent=2)+'\n');print('Cargo firmware example PASS')
if __name__=='__main__':main()
