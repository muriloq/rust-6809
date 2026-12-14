#!/usr/bin/env python3
"""Audit a frozen std execution run and retain a compact reproducible report."""
import argparse,hashlib,json,re
from collections import Counter
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def size_regressions(before,run,rows):
 old=json.loads((before/'summary.json').read_text())
 current={(r['id'],r['opt']):r for r in rows};regressions=[]
 def end(folder):
  for line in (folder/'package/program.map').read_text().splitlines():
   if line.rstrip().endswith('__bss_end = .'):return int(line.split()[0],16)
  raise SystemExit('missing BSS end in retained link map')
 for row in old['results']:
  if row['status']=='PASS':continue
  if row['opt']!='0':raise SystemExit('size baseline includes a different optimization')
  folder=before/row['id']/'O0';log=(folder/'package/compile.log').read_text()
  if 'exceeds application RAM' not in log:raise SystemExit('size baseline contains a non-memory failure')
  after=current[(row['id'],'0')]
  for name in ['source_sha256','support_sha256','input_hex','expected_exit','expected_output','requires']:
   if row[name]!=after[name]:raise SystemExit('size regression changed '+name+': '+row['id'])
  if after['status']!='PASS' or not after['verified']:raise SystemExit('size regression was not executed and verified')
  after_folder=run/row['id']/'O0';a=end(folder);b=end(after_folder)
  if not a>0xfe00>=b or b>=a:raise SystemExit('size regression did not move within the unchanged RAM limit')
  regressions.append(dict(id=row['id'],before_status=row['status'],after_status=after['status'],
   before_region_bytes=a-0x2700,after_region_bytes=b-0x2700,saved_bytes=a-b,
   region_capacity_bytes=0xfe00-0x2700,source_sha256=row['source_sha256'],
   original_evidence=str(folder.resolve()),verified_evidence=str(after_folder.resolve())))
 if not regressions:raise SystemExit('no historical memory failures to qualify')
 return regressions
def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('run',type=Path);p.add_argument('--output',type=Path,required=True);p.add_argument('--o0-run',type=Path,action='append',default=[]);p.add_argument('--size-baseline',type=Path,help='retain and compare previously oversized O0 cases without changing sources, vectors or RAM limit');args=p.parse_args()
 run=args.run.resolve();summary=json.loads((run/'summary.json').read_text());manifest=json.loads((run/'build.json').read_text());cases=json.loads((run/'cases.json').read_text())
 if summary['status']!='PASS':raise SystemExit('std execution run is not PASS')
 specs={c['id']:c for c in cases};rows=summary['results'];debug_profiles=[]
 for name,expected in manifest.get('case_manifest_sources',{}).items():
  if sha(name)!=expected:raise SystemExit('case manifest changed: '+name)
 if {r['id'] for r in rows}!=set(specs):raise SystemExit('declared case set differs from executed set')
 for row in rows:
  folder=run/row['id']/('O'+row['opt']);source=run/'sources'/Path(specs[row['id']]['source']).name
  if row.get('native_probes_sha256',{})!={p:sha(ROOT/p) for p in specs[row['id']].get('native_probes',[])}:raise SystemExit('native probe changed')
  if row['status']!='PASS' or not row.get('verified') or row.get('host')!='PASS' or not row.get('completed'):raise SystemExit('unverified std execution')
  if sha(source)!=row['source_sha256'] or sha(run/'sources/support.rs')!=row['support_sha256']:raise SystemExit('frozen test source changed')
  if sha(ROOT/specs[row['id']]['source'])!=row['source_sha256'] or sha(ROOT/'tests/std/support.rs')!=row['support_sha256']:raise SystemExit('current source differs from tested source')
  if sha(folder/'package/test.dsk')!=row['artifact_sha256']:raise SystemExit('packaged executable changed')
  from smoke import symbols
  if any(n not in symbols(folder/'package/program.map') for n in specs[row['id']].get('required_symbols',[])):raise SystemExit('required native helper absent')
  if sha(folder/'screen.bin')!=row['screen_sha256']:raise SystemExit('display evidence changed')
  if 'tools/std_disk_gate.py' in manifest.get('execution_sources_sha256',{}):
   state=json.loads((folder/'state.json').read_text())
   if not state.get('startup_handshake') or len(state.get('expected_firmware_hex',''))!=128 or state.get('expected_firmware_hex')!=state.get('observed_firmware_hex'):raise SystemExit('startup/firmware mapping evidence missing')
  build=json.loads((folder/'package/build.json').read_text())
  if build['opt']!=row['opt'] or '-Copt-level='+row['opt'] not in build['command']:raise SystemExit('application optimization differs from declared test')
  if row['opt']=='0' and build.get('compact_std'):
   if not build.get('application_optnone') or '-Zmc6809-compact-std' not in build['command']:raise SystemExit('compact debug policy missing')
   ir=(folder/'package/test.ll').read_text()
   main=re.search(r'^; application::main\n(?:;[^\n]*\n)*define [^\n]* #(\d+)',ir,re.M)
   if not main:raise SystemExit('debug application main missing from LLVM IR')
   attr=re.search(r'^attributes #'+main[1]+r' = \{([^\n]*)\}',ir,re.M)[1]
   if 'optnone' not in attr or 'noinline' not in attr or 'alwaysinline' in attr:raise SystemExit('debug application main lost optimization protection')
   debug_profiles.append(dict(id=row['id'],application_opt='0',dependency_opt='z',main_optnone=True,llvm_ir_sha256=sha(folder/'package/test.ll')))
 for name,expected in manifest['snapshot_sha256'].items():
  if sha(run/'sysroot'/name)!=expected:raise SystemExit('frozen sysroot changed: '+name)
 for name,expected in manifest['source_sha256'].items():
  if sha(ROOT/name)!=expected:raise SystemExit('current compiler/runtime differs from tested snapshot: '+name)
 for name,expected in manifest.get('execution_sources_sha256',{}).items():
  if sha(ROOT/name)!=expected:raise SystemExit('current execution adapter differs from tested snapshot: '+name)
 if manifest.get('storage',{}).get('kind')=='hdbdos':
  if sha(Path(manifest['storage']['rom']))!=manifest['storage']['rom_sha256']:raise SystemExit('tested HDB-DOS firmware changed')
 negative=summary.get('negative_control',{})
 if negative.get('status')!='PASS' or negative.get('observed_status')!='WRONG_RESULT' or negative.get('actual_exit')!=0:raise SystemExit('console negative control missing')
 o0=[]
 for root in args.o0_run:
  old=json.loads((root/'summary.json').read_text())
  frozen=json.loads((root/'build.json').read_text())
  for name,expected in frozen['snapshot_sha256'].items():
   if sha(root/'sysroot'/name)!=expected:raise SystemExit('unoptimized frozen sysroot changed: '+name)
  for name,expected in frozen['source_sha256'].items():
   if sha(ROOT/name)!=expected:raise SystemExit('unoptimized compiler/runtime differs: '+name)
  for row in old['results']:
   if row['opt']!='0':raise SystemExit('unoptimized qualification contains another optimization')
   source=root/'sources'/Path(specs[row['id']]['source']).name
   if sha(source)!=row['source_sha256'] or sha(ROOT/specs[row['id']]['source'])!=row['source_sha256']:raise SystemExit('unoptimized source changed')
   if sha(root/'sources/support.rs')!=row['support_sha256'] or sha(ROOT/'tests/std/support.rs')!=row['support_sha256']:raise SystemExit('unoptimized adapter changed')
   if row['status']=='PASS':
    folder=root/row['id']/'O0'
    if not row.get('verified') or not row.get('completed') or row.get('host')!='PASS':raise SystemExit('unverified unoptimized execution')
    if sha(folder/'package/test.dsk')!=row['artifact_sha256'] or sha(folder/'screen.bin')!=row['screen_sha256']:raise SystemExit('unoptimized execution evidence changed')
   detail=None
   if row['status']!='PASS':
    log=root/row['id']/('O'+row['opt'])/'package/compile.log'
    if log.exists():
     text=log.read_text()
     if 'exceeds application RAM' in text or 'exceeds 16-bit length' in text:detail='MEMORY_LIMIT; linker rejected oversized executable'
   o0.append(dict(id=row['id'],status=row['status'],diagnosis=detail,original_result=str((root/row['id']/('O'+row['opt'])/'result.json').resolve())))
 if not args.o0_run:
  o0=[dict(id=r['id'],status=r['status'],diagnosis=None,original_result=str(run/r['id']/'O0/result.json')) for r in rows if r['opt']=='0']
 report=dict(scope='Disk BASIC portable std platform; explicit exclusions and native unsupported operations are documented',status='PASS',compiler_pins=manifest['pins'],compiler_and_runtime_sha256=manifest['source_sha256'],test_manifest_sha256=sha(run/'cases.json'),sysroot_manifest_sha256=sha(run/'build.json'),host_executions=len(rows),verified_coco_executions=len(rows),optimization_counts=dict(Counter(r['opt'] for r in rows)),debug_profiles=debug_profiles,negative_control=negative,results=rows,unoptimized_qualification=o0,unoptimized_counts=dict(Counter(r['status'] for r in o0)),evidence_root=str(run),limitations=['Fixed 64 KiB machine budget; arbitrary combinations can still exceed available RAM','Compact debug profile keeps application MIR at O0 and LLVM functions optnone; dependencies use Oz; module-level LTO can specialize library calls','RS-DOS has no subdirectories, links, persistent permissions, OS pipes or stack backtrace service','Environment/process management, time, synchronization, threads, networking and unwinding excluded','Not upstream Rust std or a proof of arbitrary-program/compiler correctness'])
 if args.size_baseline:report['size_regressions']=size_regressions(args.size_baseline,run,rows)
 report['storage']=manifest.get('storage',{'kind':'decb'})
 args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(json.dumps(report,indent=2)+'\n');print(f'PASS: {len(rows)} host and {len(rows)} CoCo executions; console mutant rejected')
if __name__=='__main__':main()
