"""Build pinned portable atomics for direct-rustc regressions (Cargo uses paths)."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def build(compiler,folder,level,log,target_flags=(),env=None,arc=False,force_fallback=False):
 from smoke import command
 folder=Path(folder);vendor=ROOT/'crates/coco-runtime/vendor';target=bool(target_flags)
 def crate(name,package,flags):
  command([compiler,'--edition=2018','--crate-type=rlib','--crate-name='+name,'-Copt-level='+str(level),*target_flags,'-Ldependency='+str(folder),*flags,vendor/package/'src/lib.rs','--out-dir',folder],log,'COMPILE_FAIL',env=env)
 cs=['--cfg','feature="restore-state-u8"']if target else['--cfg','feature="std"','--cfg','feature="restore-state-bool"']
 crate('critical_section','critical-section',cs)
 atomic=['--cfg','feature="critical-section"','--cfg','feature="fallback"','--extern=critical_section='+str(folder/'libcritical_section.rlib')]
 if force_fallback:atomic+=['--cfg','portable_atomic_no_cfg_target_has_atomic','--cfg','portable_atomic_no_atomic_cas','--cfg','portable_atomic_no_asm','--cfg','portable_atomic_no_outline_atomics','--cfg','portable_atomic_no_atomic_64']
 crate('portable_atomic','portable-atomic',atomic)
 if arc:crate('portable_atomic_util','portable-atomic-util',['--cfg','feature="alloc"','--extern=portable_atomic='+str(folder/'libportable_atomic.rlib')])
 names=['critical_section','portable_atomic']+(['portable_atomic_util']if arc else[])
 return ['-Ldependency='+str(folder)]+['--extern='+name+'='+str(folder/('lib'+name+'.rlib'))for name in names]
