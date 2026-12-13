#!/usr/bin/env python3
"""Verify Cargo-built Rust application bodies through the existing platform adapters."""
import argparse,json,shutil,sys
from pathlib import Path
from smoke import ROOT,build_rom,command,execute,pack_disk
from os9 import execute_os9
from native_cc import driver


def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--output',type=Path,default=ROOT/'build/application-tests');args=p.parse_args()
 out=args.output.resolve()
 if out.exists():p.error('refusing to overwrite evidence')
 out.mkdir(parents=True);results=[]
 for target in ['decb','rom','os9']:
  for opt in ['0','2']:
   folder=out/target/('O'+opt);folder.mkdir(parents=True);log=folder/'build.log'
   cmd=[sys.executable,ROOT/'tools/cargo_coco.py','--manifest-path',ROOT/'examples/minimal/Cargo.toml','--target',target,'--output',folder/'package']
   if opt=='2':cmd+=['--release']
   command(cmd,log,'COMPILE_FAIL')
   shutil.copyfile(folder/'package/regression.o',folder/'regression.o')
   shim=folder/'application-adapter.c'
   shim.write_text('''#include <stdint.h>
extern uint16_t coco_main(void);
uint32_t rust_entry(uint16_t a,uint16_t b,uint16_t c) {
 (void)a;(void)b;(void)c; uint16_t result=coco_main();
#ifndef OS9_APPLICATION
 const char *s="RUST ON THE COCO";unsigned i;
 for(i=0;s[i];i++)if(((volatile uint8_t*)0x0400)[i]!=(s[i]&0x3f))return 0xbad;
#endif
 return result;
}
''')
   clang=driver(target)
   triple={'rom':'none','decb':'decb','os9':'os9'}[target];libraries=ROOT/'build/sysroot/lib/rustlib'/('mc6809-unknown-'+triple)/'lib'
   if target=='rom':
    build_rom(folder,opt,str(clang),libraries,[shim],patched_c=True);artifact=folder/'test.rom'
   elif target=='decb':
    command([clang,'-mcpu=mc6809','-O'+opt,ROOT/'tests/adapters/transport.c',ROOT/'runtime/mulhi.c',shim,folder/'regression.o','-Wl,--gc-sections','-Wl,-Map='+str(folder/'program.map'),'-o',folder/'test.bin'],log,'ASSEMBLE_OR_LINK_FAIL')
    pack_disk(folder/'test.bin',folder/'test.dsk');artifact=folder/'test.dsk'
   else:
    flags=['-mcpu=mc6809','-O'+opt,'-Wl,--gc-sections','-Wl,--defsym=__heap_size=128','-Wl,--defsym=__os9_mem_request=4096']
    command([clang,*flags,'-DOS9_COCO3=1','-DOS9_APPLICATION=1',ROOT/'tests/adapters/os9.c',ROOT/'tests/adapters/os9_locations.S',ROOT/'runtime/mulhi.c',shim,folder/'regression.o','-Wl,--os9-name=regression','-Wl,-Map='+str(folder/'program.map'),'-o',folder/'test.os9'],log,'ASSEMBLE_OR_LINK_FAIL')
    command([clang,*flags,'-DOS9_COCO3=1',ROOT/'runtime/os9_supervisor.c',ROOT/'runtime/os9_supervisor.S',ROOT/'runtime/os9_mmu_padding.S','-o',folder/'runner.os9'],log,'ASSEMBLE_OR_LINK_FAIL')
    command([clang,*flags,'-DOS9_EMULATOR_COMPLETE=1',ROOT/'runtime/os9_completion.c','-o',folder/'finish.os9'],log,'ASSEMBLE_OR_LINK_FAIL')
   vectors=[dict(input=[1,255,6809],expected=42)]
   actual=execute_os9(folder,vectors,profile='nitros9-l2') if target=='os9' else execute(folder,vectors,target,artifact)
   row=dict(target=target,opt=opt,status='PASS' if all(v['verified'] for v in actual) else 'FAIL',vectors=actual)
   results.append(row);(folder/'result.json').write_text(json.dumps(row,indent=2)+'\n');print(target,opt,row['status'],flush=True)
 (out/'summary.json').write_text(json.dumps(dict(status='PASS' if all(r['status']=='PASS' for r in results) else 'FAIL',results=results),indent=2)+'\n')
 return 0 if all(r['status']=='PASS' for r in results) else 1
if __name__=='__main__':raise SystemExit(main())
