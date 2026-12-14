#!/usr/bin/env python3
"""Compile identical std f64 sources against two sysroots; no execution claim."""
import argparse,json,shutil,subprocess,sys
from pathlib import Path
from rust_adapter import ROOT,build,sha
from native_cc import compile_c,driver

def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--baseline-sysroot',type=Path,required=True);p.add_argument('--sysroot',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
 if out.exists():p.error('fresh output required')
 out.mkdir(parents=True);source=out/'float_parse64_std_l1.rs';adapter=out/'l1_float_std_transport.rs'
 shutil.copyfile(ROOT/'tests/std'/source.name,source);shutil.copyfile(ROOT/'tests/adapters'/adapter.name,adapter)
 rows=[];pins=[]
 for label,sysroot in [('before',a.baseline_sysroot.resolve()),('after',a.sysroot.resolve())]:
  manifest=json.loads((sysroot.parent/'build.json').read_text());pins.append(manifest['pins'])
  if manifest.get('platform')!='os9':raise ValueError('OS-9 sysroot required')
  for opt in ['0','2']:
   f=out/label/('O'+opt);f.mkdir(parents=True)
   library,info=build('l1_float_std_transport',adapter,f/'adapter',sysroot)
   compile_c(driver('os9'),ROOT/'tests/adapters/std_os9_main.c',f/'entry.o','2',f/'native.log',os9=True)
   cmd=[sys.executable,str(ROOT/'tools/rustc_std.py'),str(source),'--output',str(f/'package'),'--sysroot',str(sysroot),'--opt',opt,'--memory-profile','os9-l1-64k','--os9-stack-bytes','2560','--extern=l1_float_std_transport='+str(library),'--link-arg='+str(f/'entry.o'),'--link-arg='+str(ROOT/'tests/adapters/os9_locations.S'),'--link-arg=-Wl,--wrap=main']
   with (f/'driver.log').open('w') as log:r=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
   b=(f/'package/test.os9').read_bytes();data=int.from_bytes(b[11:13],'big')
   rows.append(dict(label=label,opt=opt,compile_exit=r.returncode,module_bytes=len(b),declared_data_bytes=data,page_rounded_total=((len(b)+255)//256+(data+255)//256)*256,execution='NOT_RUN',source_sha256=sha(source),adapter_source_sha256=sha(adapter),artifact_sha256=sha(f/'package/test.os9'),sysroot_manifest_sha256=sha(sysroot.parent/'build.json'),command=cmd))
   print(label,opt,len(b),data,flush=True)
 status='PASS' if all(r['compile_exit']==0 for r in rows) and pins[0]==pins[1] else 'FAIL'
 (out/'summary.json').write_text(json.dumps(dict(status=status,scope='Same Rust source, adapter, O0/O2 flags, stack and C wrapper; only std/runtime sysroot differs. Compile/size comparison only.',compiler_pins_equal=pins[0]==pins[1],results=rows),indent=2)+'\n')
 return 0 if status=='PASS' else 1
if __name__=='__main__':raise SystemExit(main())
