"""One native service implementation for no_std and std; preserve platform CRTs."""
import hashlib,json,subprocess
from pathlib import Path
from native_cc import driver,compile_c
ROOT=Path(__file__).resolve().parents[1]
def sources(platform):
 return ['runtime/services.c','runtime/std_os9_fs.c','runtime/context_os9.c','runtime/os9_api.S','runtime/os9_signals.S','runtime/console_os9.S']if platform=='os9'else['runtime/services.c','runtime/std_decb_fs.c']
def build(out,platform,banked=False):
 out=Path(out);out.mkdir(parents=True,exist_ok=True);objects=[]
 for index,name in enumerate(sources(platform)):
  file=ROOT/name;obj=out/(str(index)+'.o')
  if file.suffix=='.c':
   flags=['-Oz']+(['-DCOCO_DECB=1']if platform=='decb'else[])
   if banked:flags+=['-DCOCO_STD_BANKED=1','-Dread=coco_std_banked_read','-Dwrite=coco_std_banked_write']
   compile_c(driver(platform),file,obj,'2',out/'build.log',os9=platform=='os9',extra_flags=flags)
  else:subprocess.run([str(driver(platform)),'-mcpu=mc6809','-c',str(file),'-o',str(obj)],check=True)
  objects.append(obj)
 archive=out/'libcoco_platform.a';archive.unlink(missing_ok=True)
 subprocess.run([str(ROOT/'.sources/mc6809/bin/llvm-ar'),'rcs',str(archive),*map(str,objects)],check=True)
 tracked=[ROOT/n for n in sources(platform)]+[ROOT/'runtime/decb_fs.c',ROOT/'runtime/decb_fs.h',ROOT/'runtime/os9_permissions.h',Path(__file__)]
 (out/'build.json').write_text(json.dumps(dict(platform=platform,banked=banked,sources_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest()for p in tracked},archive_sha256=hashlib.sha256(archive.read_bytes()).hexdigest()),indent=2)+'\n')
 return archive
