#!/usr/bin/env python3
"""Build one ordinary Cargo binary against a pinned CoCo std sysroot."""
import argparse,hashlib,json,os,shutil,subprocess
from pathlib import Path
from smoke import ROOT
from rustc_std import package_disk
from std_paths import remap_paths

def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--manifest-path',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--sysroot',type=Path,default=ROOT/'build/std/sysroot');p.add_argument('--release',action='store_true');p.add_argument('--features',action='append',default=[]);p.add_argument('--console-buffer',action='store_true');p.add_argument('--link-arg',action='append',default=[]);p.add_argument('--link-only',action='store_true',help='skip eager assembly and IR emission for Cargo dependencies');p.add_argument('--compact-std',action=argparse.BooleanOptionalAction,default=True);args=p.parse_args()
 out=args.output.resolve();out.mkdir(parents=True,exist_ok=True);manifest=args.manifest_path.resolve()
 info=args.sysroot.resolve().parent/'build.json'
 if not info.exists():p.error('std sysroot manifest missing; run tools/build_std.py')
 platform=json.loads(info.read_text()).get('platform','decb')
 banked=bool(json.loads(info.read_text()).get('banked'));layout='banked' if banked else 'expanded'
 if args.console_buffer:
  if not banked or platform!='decb':p.error('--console-buffer requires all-RAM DECB std')
  layout='banked-console'
 flags=['-Zunstable-options','-Zcrate-attr=feature(std_decb)','--sysroot',str(args.sysroot.resolve()),'-Cpanic=abort','-Cembed-bitcode=yes','-Clink-arg=-T'+str(ROOT/('runtime/decb-std-banked.ld' if banked else 'runtime/decb-std.ld')),'-Clink-arg=-Wl,--gc-sections','-Clink-arg=-Wl,-Map='+str(out/'program.map')]
 if args.console_buffer:flags+=['-Clink-arg=-Wl,--defsym=__coco_dp_base=0x3f','-Clink-arg=-T'+str(ROOT/'runtime/console-buffer.ld')]
 flags+=['-Lnative='+str(args.sysroot.resolve()/'lib/rustlib'/('mc6809-unknown-'+platform)/'lib')]
 if platform=='os9':
  flags=[f for f in flags if not f.startswith('-Clink-arg=-T')]
  libraries=args.sysroot.resolve()/'lib/rustlib/mc6809-unknown-os9/lib'
  flags+=['-Clink-arg=-T'+str(libraries/'os9-std.lds'),'-Clink-arg=-Wl,--defsym=__heap_size=0','-Clink-arg=-Wl,--defsym=__os9_mem_request=8192','-Clink-arg=-Wl,--os9-name=regression']
  flags+=['-Clink-arg=-Wl,--defsym=__stack_size=6144']
  layout='os9-native'
 flags+=['-Clink-arg='+arg for arg in args.link_arg]
 if banked:flags+=['--cfg','coco_all_ram','--check-cfg=cfg(coco_all_ram)']
 if not args.link_only:flags+=['--emit=asm,llvm-ir,link']
 flags+=remap_paths(ROOT,application_sources=manifest.parent)
 if not args.release and args.compact_std:flags+=['-Zmc6809-compact-std']
 env=dict(os.environ,RUSTC=str(ROOT/'tools/rustc_coco.py'),RUSTC_BOOTSTRAP='1',CARGO_HOME=str(ROOT/'.tools/cargo'),CARGO_TARGET_DIR=str(out/'cargo'),CARGO_ENCODED_RUSTFLAGS='\x1f'.join(flags),PATH=str(ROOT/'tools')+os.pathsep+os.environ['PATH'])
 env.pop('RUSTFLAGS',None)
 cmd=[str(ROOT/'.tools/bootstrap/bin/cargo'),'build','-Zjson-target-spec','--offline','--message-format=json','--manifest-path',str(manifest),'--target',str(ROOT/('targets/mc6809-unknown-'+platform+'.json')),'--config','profile.dev.panic="abort"','--config','profile.dev.lto="fat"','--config','profile.release.panic="abort"','--config','profile.release.lto="fat"']
 if args.release:cmd.append('--release')
 if args.features:cmd+=['--features',','.join(args.features)]
 run=subprocess.run(cmd,env=env,capture_output=True,text=True,cwd=manifest.parent);(out/'cargo.log').write_text(run.stdout+run.stderr)
 if run.returncode:raise RuntimeError('Cargo build failed; see '+str(out/'cargo.log'))
 executables=[Path(item['executable']) for line in run.stdout.splitlines() if (item:=json.loads(line)).get('reason')=='compiler-artifact' and item.get('executable') and 'bin' in item.get('target',{}).get('kind',[])]
 if len(executables)!=1:raise RuntimeError('expected one Cargo binary')
 if platform=='os9':
  artifact=out/'test.os9';shutil.copyfile(executables[0],artifact)
  with (out/'module-check.log').open('w') as log:subprocess.run(['python3',str(ROOT/'.sources/llvm/tools/os9-module-check'),str(artifact)],stdout=log,stderr=subprocess.STDOUT,check=True)
 else:
  artifact=out/'test.dsk';shutil.copyfile(executables[0],out/'test.bin');package_disk(out/'test.bin',artifact,layout)
 (out/'build.json').write_text(json.dumps(dict(platform=platform,manifest=str(manifest),manifest_sha256=hashlib.sha256(manifest.read_bytes()).hexdigest(),source_sha256={str(f.relative_to(manifest.parent)):hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted((manifest.parent/'src').rglob('*.rs'))},sysroot_manifest_sha256=hashlib.sha256(info.read_bytes()).hexdigest(),command=cmd,rustflags=flags,layout=layout,release=args.release,compact_std=not args.release and args.compact_std,artifact_sha256=hashlib.sha256(artifact.read_bytes()).hexdigest(),execution='NOT_RUN'),indent=2)+'\n');print(artifact)
if __name__=='__main__':main()
