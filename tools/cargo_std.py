#!/usr/bin/env python3
"""Build one ordinary Cargo binary against the pinned Disk BASIC std sysroot."""
import argparse,hashlib,json,os,shutil,subprocess
from pathlib import Path
from smoke import ROOT
from rustc_std import package_disk
from std_paths import remap_paths

def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--manifest-path',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--sysroot',type=Path,default=ROOT/'build/std/sysroot');p.add_argument('--release',action='store_true');p.add_argument('--compact-std',action=argparse.BooleanOptionalAction,default=True);args=p.parse_args()
 out=args.output.resolve();out.mkdir(parents=True,exist_ok=True);manifest=args.manifest_path.resolve()
 info=args.sysroot.resolve().parent/'build.json'
 if not info.exists():p.error('std sysroot manifest missing; run tools/build_std.py')
 banked=bool(json.loads(info.read_text()).get('banked'));layout='banked' if banked else 'expanded'
 flags=['-Zunstable-options','-Zcrate-attr=feature(std_decb)','--sysroot',str(args.sysroot.resolve()),'-Cpanic=abort','-Cembed-bitcode=yes','-Clink-arg=-T'+str(ROOT/('runtime/decb-std-banked.ld' if banked else 'runtime/decb-std.ld')),'-Clink-arg=-Wl,--gc-sections','-Clink-arg=-Wl,-Map='+str(out/'program.map')]
 if not args.release:flags+=['-Ctarget-feature=-static-stack']
 flags+=remap_paths(ROOT,application_sources=manifest.parent)
 if not args.release and args.compact_std:flags+=['-Zmc6809-compact-std']
 env=dict(os.environ,RUSTC=str(ROOT/'tools/rustc_coco.py'),RUSTC_BOOTSTRAP='1',CARGO_HOME=str(ROOT/'.tools/cargo'),CARGO_TARGET_DIR=str(out/'cargo'),CARGO_ENCODED_RUSTFLAGS='\x1f'.join(flags),PATH=str(ROOT/'tools')+os.pathsep+os.environ['PATH'])
 env.pop('RUSTFLAGS',None)
 cmd=[str(ROOT/'.tools/bootstrap/bin/cargo'),'build','-Zjson-target-spec','--offline','--message-format=json','--manifest-path',str(manifest),'--target',str(ROOT/'targets/mc6809-unknown-decb.json'),'--config','profile.dev.panic="abort"','--config','profile.dev.lto="fat"','--config','profile.release.panic="abort"','--config','profile.release.lto="fat"']
 if args.release:cmd.append('--release')
 run=subprocess.run(cmd,env=env,capture_output=True,text=True,cwd=manifest.parent);(out/'cargo.log').write_text(run.stdout+run.stderr)
 if run.returncode:raise RuntimeError('Cargo build failed; see '+str(out/'cargo.log'))
 executables=[Path(item['executable']) for line in run.stdout.splitlines() if (item:=json.loads(line)).get('reason')=='compiler-artifact' and item.get('executable') and 'bin' in item.get('target',{}).get('kind',[])]
 if len(executables)!=1:raise RuntimeError('expected one Cargo binary')
 shutil.copyfile(executables[0],out/'test.bin');package_disk(out/'test.bin',out/'test.dsk',layout)
 (out/'build.json').write_text(json.dumps(dict(manifest=str(manifest),manifest_sha256=hashlib.sha256(manifest.read_bytes()).hexdigest(),source_sha256={str(f.relative_to(manifest.parent)):hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted((manifest.parent/'src').rglob('*.rs'))},sysroot_manifest_sha256=hashlib.sha256(info.read_bytes()).hexdigest(),command=cmd,rustflags=flags,layout=layout,release=args.release,compact_std=not args.release and args.compact_std,artifact_sha256=hashlib.sha256((out/'test.dsk').read_bytes()).hexdigest(),execution='NOT_RUN'),indent=2)+'\n');print(out/'test.dsk')
if __name__=='__main__':main()
