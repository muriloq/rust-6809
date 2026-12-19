#!/usr/bin/env python3
"""Build the CoCo std platform fork in an isolated DECB or OS-9 sysroot."""
import argparse,hashlib,json,os,re,shutil,subprocess
from std_paths import remap_paths
from core_sysroot import install as install_core
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
LLVM_LIBRARY=Path(os.environ.get('COCO_LLVM_LIBRARY',ROOT/'build/llvm/lib/libLLVM.so.24.0git')).resolve()
TRIPLE='mc6809-unknown-decb'
def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--platform',choices=['decb','os9'],default='decb');p.add_argument('--output',type=Path);p.add_argument('--banked',action=argparse.BooleanOptionalAction,default=True);p.add_argument('--heap-bytes',type=int,default=512);p.add_argument('--minimal-panic',action='store_true',help='exit with status 101 without formatting panic diagnostics');args=p.parse_args()
 TRIPLE='mc6809-unknown-'+args.platform
 if args.output is None:args.output=ROOT/('build/std' if args.platform=='decb' else 'build/std-os9')
 if args.platform=='os9':args.banked=False
 if args.heap_bytes<16 or args.heap_bytes%16:p.error('heap bytes must be a positive multiple of 16')
 out=args.output.resolve();out.mkdir(parents=True,exist_ok=True);sysroot=out/'sysroot';lib=sysroot/'lib/rustlib'/TRIPLE/'lib';lib.mkdir(parents=True,exist_ok=True)
 if args.platform=='os9':
  from os9_std_link import corrected_script
  original=ROOT/'.sources/mc6809/lib/clang/24/lib/mc6809-unknown-os9/mc6809-os9.lds'
  (lib/'os9-std.lds').write_text(corrected_script(original.read_text()))
  for name in ('c','os9'):
   shutil.copyfile(ROOT/('.sources/mc6809/lib/clang-runtimes/'+TRIPLE+'/lib/lib'+name+'.a'),lib/('lib'+name+'.a'))
 for file in (ROOT/'build/sysroot/lib/rustlib'/TRIPLE/'lib').glob('*.rlib'):
  if not (lib/file.name).exists():shutil.copyfile(file,lib/file.name)
 src=out/'src';src.mkdir(exist_ok=True);up=ROOT/'.sources/rust/library/std/src'
 # Real upstream modules and APIs; only Arc conversions are removed because
 # synchronization is explicitly outside the Disk BASIC port.
 for name in ['prelude','ffi','path.rs','ascii.rs','byte_str.rs','num','collections']:
  source=up/name;dest=src/name
  if source.is_dir():shutil.copytree(source,dest,dirs_exist_ok=True)
  else:shutil.copyfile(source,dest)
 (src/'sys/os_str').mkdir(parents=True,exist_ok=True);shutil.copyfile(up/'sys/os_str/bytes.rs',src/'sys/os_str.rs')
 for name in ['path.rs','ffi/os_str.rs','sys/os_str.rs']:
  f=src/name;text=f.read_text().replace('use crate::sync::Arc;','')
  text=re.sub(r'(?m)^(impl From<[^\n]+ for Arc<[^\n]+ \{)',r'#[cfg(any())]\n\1',text)
  text=text.replace('    pub fn into_arc(&self)', '    #[cfg(any())]\n    pub fn into_arc(&self)')
  f.write_text(text)
 (src/'sys/path.rs').write_text((up/'sys/path/unix_like.rs').read_text().replace('use crate::env;','').replace('env::current_dir()?','PathBuf::from("/")').replace('cfg!(any(unix, target_os = "hermit", target_os = "wasi", target_os = "motor"))','true'))
 prefix=(up/'sys/path/mod.rs').read_text().split('cfg_select!')[0]
 (src/'sys/path.rs').write_text(prefix+(src/'sys/path.rs').read_text())
 path_source=src/'sys/path.rs'
 path_text=path_source.read_text().replace("pub fn parse_prefix(_: &OsStr) -> Option<Prefix<'_>> {\n    None\n}","pub fn parse_prefix(p: &OsStr) -> Option<Prefix<'_>> {let b=p.as_encoded_bytes();if b.len()>=2 && b[0]>=b'0' && b[0]<=b'3' && b[1]==b':'{Some(Prefix::Disk(b[0]))}else{None}}").replace('pub const HAS_PREFIXES: bool = false;','pub const HAS_PREFIXES: bool = true;')
 # A bare drive denotes its flat root. Resolving a drive-relative working
 # directory is outside the excluded process-environment services; never
 # return a relative path as a successful absolute() result.
 path_text=path_text.replace('pub(crate) fn absolute(path: &Path) -> io::Result<PathBuf> {', 'pub(crate) fn absolute(path: &Path) -> io::Result<PathBuf> {\n    let b=path.as_os_str().as_encoded_bytes();\n    if b.len()==2 && parse_prefix(path.as_os_str()).is_some(){return Ok(PathBuf::from(crate::format!("{}:/",b[0] as char)));}')
 path_text=path_text.replace('    Ok(normalized)', '    if !normalized.is_absolute(){return Err(io::ErrorKind::Unsupported.into());}\n    Ok(normalized)')
 if args.platform=='decb':path_source.write_text(path_text)
 else:path_source.write_text((prefix+(up/'sys/path/unix_like.rs').read_text()).replace('use crate::env;','').replace('env::current_dir()?','crate::fs::current_dir()?').replace('cfg!(any(unix, target_os = "hermit", target_os = "wasi", target_os = "motor"))','true'))
 (src/'collections').mkdir(exist_ok=True)
 (src/'io').mkdir(exist_ok=True);shutil.copyfile(up/'io/error.rs',src/'io/error.rs')
 for file in (ROOT/'runtime/std_decb').glob('*.rs'):shutil.copyfile(file,src/file.name)
 shutil.copytree(ROOT/'runtime/std_decb/io',src/'io',dirs_exist_ok=True)
 if args.minimal_panic:
  f=src/'panic.rs';text=f.read_text();start=text.index('pub(crate) fn report(')
  f.write_text(text[:start]+"pub(crate) fn report(_: &PanicInfo<'_>)->! { coco_runtime::process::exit(101) }\n")
 # Reuse the pinned feature list needed by upstream std modules.
 root=src/'lib.rs';root.write_text(root.read_text()+'\n')

 features=re.findall(r'#!\[feature\([^]]+\)\]',(up/'lib.rs').read_text(),re.S)
 text=root.read_text()
 feature_names=set()
 for block in [*features,*re.findall(r'#!\[feature\([^]]+\)\]',text,re.S)]:
  feature_names.update(re.findall(r'\b[a-z][a-z_0-9]+\b',block)[1:])
 feature_names-={'io_error_internals','ipv6_hop_limit','stdarch_internal','panic_unwind','hash_map_internals','once_lazy_lock_get_unchecked','hash_map_macro','float_gamma','restricted_std'}
 text=re.sub(r'#!\[feature\([^]]+\)\]','',text,flags=re.S)
 root.write_text(text.replace('#![no_std]','#![no_std]\n#![feature('+','.join(sorted(feature_names))+')]'))
 (src/'heap_config.rs').write_text(f'const HEAP_BYTES:usize={args.heap_bytes};\nconst HEAP_SLOTS:usize={args.heap_bytes//16};\n')
 env=dict(os.environ,RUSTC_BOOTSTRAP='1',PATH=str(ROOT/'tools')+os.pathsep+os.environ['PATH'])
 compiler=ROOT/'build/rust/host/stage1/bin/rustc';target=ROOT/'targets'/(TRIPLE+'.json')
 compiler_libraries=sorted((compiler.parent.parent/'lib').glob('librustc_driver*.so'))
 base=[str(compiler),'-Zunstable-options','--edition=2024','--target',str(target),'--sysroot',str(sysroot),'-Cpanic=abort','-Copt-level=2','-Ldependency='+str(lib),'-Lnative='+str(lib),'-Lnative='+str(ROOT/('.sources/mc6809/lib/clang-runtimes/'+TRIPLE+'/lib'))]
 base+=remap_paths(ROOT,library_sources=out)
 def rust(name,file,extra=()):
  compiler_base=[x.replace('--edition=2024','--edition=2021') if name=='libm' else x for x in base]
  cmd=[*compiler_base,'--crate-name',name,'--crate-type=rlib',str(file),'--out-dir',str(lib),*extra]
  # Cache actual source/dependency/compiler bytes, never just a timestamp.
  tracked=[compiler,*compiler_libraries,LLVM_LIBRARY,target,file]
  if name=='compiler_builtins':
   native_triple='mc6809-unknown-os9' if args.platform=='os9' else 'mc6809-unknown-unknown'
   tracked+=[lib/'libcoco_builtins.a',ROOT/('build/f128/'+('os9' if args.platform=='os9' else 'rom')+'/O2/libcoco_f128.a')]
  source_root=file.parent if name not in ('core','alloc') else file.parent.parent
  tracked+=sorted(source_root.rglob('*.rs'))
  if name in ('std','coco_runtime','compiler_builtins'):
   tracked+=sorted((ROOT/'runtime').glob('*.rs'))+sorted((ROOT/'crates/coco-runtime/src').rglob('*.rs'))
  order=['core','compiler_builtins','alloc','libm','coco_runtime','hashbrown','panic_abort','std']
  tracked += [lib/('lib'+n+'.rlib') for n in order[:order.index(name)] if (lib/('lib'+n+'.rlib')).exists()]
  if name in ('std','coco_runtime'):tracked+=sorted(lib.glob('*.a'))
  fingerprint=hashlib.sha256(repr(cmd).encode())
  for f in dict.fromkeys(tracked):fingerprint.update(str(f).encode());fingerprint.update(hashlib.sha256(f.read_bytes()).digest())
  stamp=out/(name+'.fingerprint');digest=fingerprint.hexdigest()
  if stamp.exists() and stamp.read_text()==digest and (lib/('lib'+name+'.rlib')).exists():return
  with (out/(name+'.log')).open('w') as log:
   log.write(repr(cmd)+'\n');log.flush();subprocess.run(cmd,env=env,stdout=log,stderr=subprocess.STDOUT,check=True)
  stamp.write_text(digest)
 coresrc,core_info=install_core(TRIPLE,lib)
 # Keep alloc's relative source includes pointed at the same prepared core.
 for name in ('core','core-src'):
  link=out/name
  if link.is_symlink():link.unlink()
  elif link.exists():shutil.rmtree(link)
  link.symlink_to(coresrc,target_is_directory=True)
 for name in ('stdarch','portable-simd'):
  link=out/name
  if not link.exists():link.symlink_to(ROOT/'.sources/rust/library'/name,target_is_directory=True)
 from build_core_builtins import build as build_builtins
 shutil.copyfile(build_builtins(out/'core-builtins-native',args.platform),lib/'libcoco_builtins.a')
 rust('compiler_builtins',ROOT/'runtime/native_builtins.rs',['--cfg','coco_fast_div10','--cfg','coco_selective_builtins','-Lnative='+str(ROOT/('build/f128/'+('os9' if args.platform=='os9' else 'rom')+'/O2'))])
 # Keep stack buffers bounded on the 16-bit target, without changing public I/O APIs.
 allocsrc=out/'alloc-src';shutil.copytree(ROOT/'.sources/rust/library/alloc',allocsrc,dirs_exist_ok=True)
 read=allocsrc/'src/io/read.rs';read.write_text(read.read_text().replace('target_os = "espidf" => 512,','any(target_os = "decb", target_os = "os9") => 256, target_os = "espidf" => 512,'))
 # alloc has relative includes into core; keep its original relative neighbour.
 # Copy under the expected sibling name for include_str paths.
 rust('alloc',allocsrc/'src/lib.rs',['-Zforce-unstable-if-unmarked','--cfg','feature="optimize_for_size"','-Copt-level=z'])
 # Upstream libm's runtime feature detector is only consumed by its x86
 # implementation, but its module is enabled for every target with pointer
 # atomics.  DECB has correct 16-bit pointer atomics and intentionally does
 # not advertise AtomicU32, so compile the detector only where it is used.
 # Keep this adaptation in the build copy rather than changing upstream source.
 libm_src=out/'libm-src'
 shutil.copytree(ROOT/'crates/coco-runtime/vendor/libm/src',libm_src,dirs_exist_ok=True)
 support=libm_src/'math/support/mod.rs'
 support_text=support.read_text().replace(
  '#[cfg(target_has_atomic = "ptr")]\npub(crate) mod feature_detect;',
  '#[cfg(any(target_arch = "x86", target_arch = "x86_64"))]\npub(crate) mod feature_detect;')
 support.write_text(support_text)
 rust('libm',libm_src/'lib.rs')
 if args.platform=='os9':
  from os9_math import build as build_math
  shutil.copyfile(build_math(sysroot,out/'math-native'),lib/'libcoco_math.a')
 from platform_services import build as build_services
 shutil.copyfile(build_services(out/'platform-native',args.platform,args.banked),lib/'libcoco_platform.a')
 rust('coco_runtime' ,ROOT/'crates/coco-runtime/src/lib.rs',['--cfg','feature="alloc"','--cfg','feature="swap"',*(['--cfg','coco_all_ram']if args.banked else[]),'--extern=libm='+str(lib/'liblibm.rlib'),'-Copt-level=z'])
 rust('hashbrown',ROOT/'crates/coco-runtime/vendor/hashbrown/src/lib.rs',['--cfg','feature="nightly"','--cfg','feature="rustc-internal-api"','--cfg','feature="rustc-dep-of-std"','--extern=alloc='+str(lib/'liballoc.rlib'),'--extern=core='+str(lib/'libcore.rlib'),'-Zforce-unstable-if-unmarked'])
 rust('panic_abort',ROOT/'.sources/rust/library/panic_abort/src/lib.rs',['--extern=alloc='+str(lib/'liballoc.rlib')])
 for generated in src.rglob('*.rs'):
  if 'prelude' not in generated.parts and generated.name!='lib.rs' and generated.name!='heap_config.rs':
   generated.write_text(generated.read_text()+'\nuse crate::prelude::rust_2024::*;\nuse crate::panic;\n')
 prelude=src/'prelude/v1.rs';prelude.write_text(prelude.read_text().replace(', thread_local',''))
 from native_cc import driver,compile_c
 objects=[]
 native_sources=['runtime/services_decb.S','runtime/std_native.c','runtime/mulhi.c']
 if args.platform=='os9':native_sources=['runtime/std_native.c','runtime/mulhi.c']
 if args.banked:
  from all_ram import native as build_banked_native
  objects+=build_banked_native(out/'banked-native')
  native_sources=['runtime/std_native.c','runtime/mulhi.c']
 elif args.platform!='os9':native_sources+=['runtime/critical.S','runtime/basic_rom.S','runtime/interrupts.S']
 for i,file in enumerate(native_sources):
  obj=out/('native-'+str(i)+'.o');file=ROOT/file
  if file.suffix=='.c':
   flags=['-Oz']+(['-DCOCO_STD_OS9=1'] if args.platform=='os9' else [])
   if args.banked and file.name in ('services.c','std_decb_fs.c'):flags+=['-DCOCO_STD_BANKED=1','-Dread=coco_std_banked_read','-Dwrite=coco_std_banked_write']
   compile_c(driver(args.platform),file,obj,'2',out/'native.log',os9=args.platform=='os9',extra_flags=flags)
  else:subprocess.run([str(driver(args.platform)),'-mcpu=mc6809','-c',str(file),'-o',str(obj)],check=True)
  objects.append(obj)
 archive=lib/('libcoco_std_'+args.platform+'.a');archive.unlink(missing_ok=True);subprocess.run([str(ROOT/'.sources/mc6809/bin/llvm-ar'),'rcs',str(archive),*map(str,objects)],check=True)
 rust('std',src/'lib.rs',['--extern=coco_runtime='+str(lib/'libcoco_runtime.rlib'),'--extern=hashbrown='+str(lib/'libhashbrown.rlib'),'--extern=alloc='+str(lib/'liballoc.rlib'),'--extern=libm='+str(lib/'liblibm.rlib'),'-Copt-level=z'])
 tracked=[compiler,ROOT/'build/llvm/lib/libLLVM.so.24.0git',target,ROOT/'toolchain.lock.json',ROOT/'patches/llvm-mc6809-rust.patch',ROOT/'patches/rustc-mc6809.patch',Path(__file__),ROOT/'tools/rustc_std.py',ROOT/'tools/memory_profile.py',ROOT/'targets/memory-profiles.json',ROOT/'runtime/decb-std.ld',ROOT/'runtime/std_native.c',ROOT/'runtime/std_core_os_functions.rs',ROOT/'runtime/std_banked.c',ROOT/'runtime/std_banked.S',ROOT/'runtime/std_bank_stage.S',ROOT/'runtime/decb-std-banked.ld',ROOT/'runtime/decb-bank-bounds.ld',ROOT/'runtime/decb-bank-stage.ld',ROOT/'runtime/std_decb_fs.c',ROOT/'runtime/decb_fs.c',ROOT/'runtime/decb_fs.h',ROOT/'runtime/services.c',ROOT/'runtime/services_decb.S',ROOT/'runtime/mulhi.c',*sorted((ROOT/'runtime/std_decb').rglob('*.rs'))]
 def hashes(files):return {str(f.relative_to(ROOT)):hashlib.sha256(f.read_bytes()).hexdigest() for f in files if f.is_file()}
 tracked+=[ROOT/'runtime/std_os9_fs.c',ROOT/'runtime/os9_permissions.h',ROOT/'runtime/std_os9_float.c',ROOT/'runtime/std_os9_float.S',ROOT/'tools/os9_std_link.py',ROOT/'tools/os9_math.py',original] if args.platform=='os9' else []
 tracked+=compiler_libraries+[ROOT/'tools/std_paths.py',ROOT/'tools/compact_float_parse.py',ROOT/'tools/core_sysroot.py',ROOT/'tools/build_core_builtins.py']
 from platform_services import sources as platform_sources
 tracked += [ROOT/file for file in native_sources+platform_sources(args.platform)]+[ROOT/'tools/platform_services.py']
 tracked+=[ROOT/'tools/all_ram.py',ROOT/'runtime/basic_banked.c',ROOT/'runtime/basic_rom.S',ROOT/'runtime/critical.S',ROOT/'runtime/interrupts.S']
 tracked+=[ROOT/'tools/build_div10.py',ROOT/'runtime/udivdi10.S']
 tracked+=sorted((ROOT/'runtime').glob('*.rs'))+sorted((ROOT/'crates/coco-runtime/src').rglob('*.rs'))
 tracked+=[ROOT/'tools/native_cc.py',ROOT/'tools/clang_coco.py']
 tracked+=[ROOT/'tools'/name for name in ('build.py','patch_llvm.py','os9_llvm.py','f128_llvm.py','int128_llvm.py')]
 (out/'build.json').write_text(json.dumps(dict(platform=args.platform,core_build=core_info,sysroot=str(sysroot),heap_bytes=args.heap_bytes,banked=args.banked,minimal_panic=args.minimal_panic,pins=json.loads((ROOT/'toolchain.lock.json').read_text()),source_sha256={**core_info['source_sha256'],**hashes(tracked)},generated_sha256=hashes(sorted(src.rglob('*.rs'))),library_sha256=hashes(sorted(lib.glob('*')))),indent=2)+'\n')
 # Retain the licenses of the pinned sources copied into this platform fork.
 licenses=out/'licenses';licenses.mkdir(exist_ok=True)
 for name in ['LICENSE-APACHE','LICENSE-MIT']:shutil.copyfile(ROOT/'.sources/rust'/name,licenses/('Rust-'+name))
 shutil.copyfile(ROOT/'crates/coco-runtime/vendor/libm/LICENSE.txt',licenses/'libm-LICENSE.txt')
 print(sysroot)
if __name__=='__main__':main()
