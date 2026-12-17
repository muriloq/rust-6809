"""Shared compiler support: SDK builtins + native MUL div10 + byte IEEE helpers.

Rename only replaced definitions in private archive members, retaining the SDK
operations that share those members. Never modify the SDK archive itself.
"""
import hashlib,json,os,shutil,subprocess
from pathlib import Path
from build_div10 import build as div10
from native_cc import driver,compile_c
ROOT=Path(__file__).resolve().parents[1]
LLVM_LIBRARY=Path(os.environ.get('COCO_LLVM_LIBRARY',ROOT/'build/llvm/lib/libLLVM.so.24.0git')).resolve()
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def build(destination,platform):
 destination=Path(destination);destination.mkdir(parents=True,exist_ok=True)
 base=div10(destination/'div10',platform)
 archive=destination/'libcoco_builtins.a';ar=ROOT/'.sources/mc6809/bin/llvm-ar';nm=ROOT/'.sources/mc6809/bin/llvm-nm';objcopy=ROOT/'.sources/mc6809/bin/llvm-objcopy'
 inputs=[base,Path(__file__),ROOT/'tools/native_cc.py',ROOT/'tools/clang_coco.py',ROOT/'runtime/std_os9_float.c',ROOT/'runtime/std_os9_float.S',ar,nm,objcopy,LLVM_LIBRARY]
 atomics=destination/'core_atomics_decb.o'
 if platform!='os9':inputs.append(ROOT/'runtime/core_atomics_decb.c')
 fingerprint=hashlib.sha256(''.join(sha(p) for p in inputs).encode()).hexdigest();stamp=destination/'build.json'
 old=json.loads(stamp.read_text()) if stamp.exists() else {}
 if old.get('fingerprint')==fingerprint and archive.exists() and old.get('archive_sha256')==sha(archive):return archive
 c=destination/'coco_ieee_bytes.o';asm=destination/'coco_ieee_abi.o'
 compile_c(driver(platform),ROOT/'runtime/std_os9_float.c',c,'2',destination/'compile.log',os9=platform=='os9',extra_flags=['-Oz'])
 subprocess.run([driver(platform),'-mcpu=mc6809','-c',ROOT/'runtime/std_os9_float.S','-o',asm],check=True)
 defined=subprocess.check_output([nm,'--defined-only',asm],text=True)
 symbols={line.split()[-1] for line in defined.splitlines() if len(line.split())==3 and line.split()[1] in ('T','W') and line.split()[-1].startswith('__')}
 required={'__negdf2','__negsf2','__cmpdf2','__cmpsf2'}
 if not required<=symbols:raise RuntimeError('IEEE adapter symbol layout changed')
 # These are the only SDK object groups whose definitions we replace.
 replacements=[];renamed={}
 listing=subprocess.check_output([ar,'t',base],text=True).splitlines()
 for member in listing:
  if member not in ('fp_arith.S.obj','fp_cmp.S.obj'):continue
  obj=destination/member;obj.write_bytes(subprocess.check_output([ar,'p',base,member]))
  names={line.split()[-1] for line in subprocess.check_output([nm,'--defined-only',obj],text=True).splitlines() if len(line.split())==3 and line.split()[1] in ('T','W')}
  overlap=sorted(names&symbols)
  if overlap:
   subprocess.run([objcopy,*['--redefine-sym='+name+'=__coco_sdk_'+name[2:] for name in overlap],obj],check=True)
   renamed[member]=overlap;replacements.append(obj)
 if not required<=set().union(*map(set,renamed.values())):raise RuntimeError('pinned SDK float member layout changed')
 shutil.copyfile(base,archive)
 subprocess.run([ar,'rcs',archive,*replacements,c,asm],check=True)
 if platform!='os9':
  compile_c(driver(platform),ROOT/'runtime/core_atomics_decb.c',atomics,'2',destination/'compile.log',extra_flags=['-Oz','-fno-builtin'])
  subprocess.run([ar,'rcs',archive,atomics],check=True)
 stamp.write_text(json.dumps(dict(fingerprint=fingerprint,archive_sha256=sha(archive),renamed_sdk_symbols=renamed,provided_symbols=sorted(symbols),source_sha256={str(p):sha(p) for p in inputs}),indent=2)+'\n')
 return archive
