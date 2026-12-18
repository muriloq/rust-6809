#!/usr/bin/env python3
"""Audit frozen host/OS-9 std executions against sources, bytes and completion."""
import argparse,ast,hashlib,json,re,runpy
from collections import Counter
from pathlib import Path
from os9 import execution_limits,validate_locations
from test_std_os9 import validate
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def require(condition,message):
 if not condition:raise SystemExit(message)

def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('run',type=Path);p.add_argument('--output',type=Path,required=True);p.add_argument('--partial',action='store_true');p.add_argument('--summary',type=Path);args=p.parse_args()
 root=args.run.resolve();summary=json.loads((args.summary or root/'summary.json').read_text());manifest=json.loads((root/'build.json').read_text());specs={s['id']:s for s in json.loads((root/'cases.json').read_text())}
 require(summary['status']=='PASS'or args.partial,'execution summary is not PASS')
 current={}
 origins=manifest.get('case_manifest_sources',{str(ROOT/'tests/std/os9.json'):sha(ROOT/'tests/std/os9.json')})
 for name,expected in origins.items():
  require(sha(name)==expected,'case manifest changed: '+name)
  current.update({s['id']:s for s in json.loads(Path(name).read_text())})
 for name,spec in specs.items():require(spec==current.get(name),'test manifest changed: '+name)
 for key in ('source_sha256','execution_sources_sha256'):
  for name,expected in manifest[key].items():require(sha(ROOT/name)==expected,'current source differs: '+name)
 for name,expected in manifest['snapshot_sha256'].items():require(sha(root/'sysroot'/name)==expected,'frozen sysroot differs: '+name)
 crc=runpy.run_path(str(ROOT/'.sources/llvm/tools/os9-module-check'))['crc_compute']
 expected={(name,opt,profile) for name in specs for opt in manifest['requested_opts'] for profile in manifest['requested_profiles']}
 actual={(r['id'],r['opt'],r['profile']) for r in summary['results']}
 require((actual<=expected if args.partial else actual==expected) and len(actual)==len(summary['results']),'requested configuration matrix was not fully executed')
 checks=[]
 def audit(row,negative=False):
  spec=specs.get(row['id']);folder=root/row['profile']/row['id']/('O'+row['opt']+('-mutant' if negative else ''))
  if not negative:
   source=root/'sources'/Path(spec['source']).name
   if row.get('support_sha256'):require(sha(root/'sources/support.rs')==row['support_sha256']==sha(ROOT/'tests/std/support.rs'),'support adapter changed')
   from rust_adapter import audit as audit_adapter
   require(set(row.get('rust_libraries',{}))==set(spec.get('rust_libraries',{})),'Rust adapter library set changed')
   for name,path in spec.get('rust_libraries',{}).items():
    library=row['rust_libraries'][name];snapshot=root/'sources'/Path(path).name
    require(sha(snapshot)==library['source_sha256']==sha(ROOT/path),'Rust adapter library source changed')
    for platform in ['host','os9']:audit_adapter(library['host' if platform=='host' else 'target'],folder/'adapters'/platform/name,snapshot,platform)
   require(row.get('native_probes_sha256',{})=={p:sha(ROOT/p) for p in spec.get('native_probes',[])},'native probe changed')
   require(row.get('rust_modules_sha256',{})=={p:sha(ROOT/p) for p in spec.get('rust_modules',{}).values()},'Rust adapter changed')
   for filename,path in spec.get('rust_modules',{}).items():require(sha(root/'sources'/filename)==sha(ROOT/path),'frozen Rust adapter changed')
   require(sha(source)==row['source_sha256']==sha(ROOT/spec['source']),'test source changed: '+row['id'])
   for key,value in spec['vectors'][0].items():require(row['vector'].get(key)==value,'test vector changed: '+row['id'])
  else:require(sha(root/'sources/main_vec.rs')==row['source_sha256']==sha(ROOT/'tests/std/main_vec.rs'),'negative-control source changed')
  require(row.get('host')=='PASS','host did not pass')
  if not negative:
   for filename,value in spec['vectors'][0].get('expected_files',{}).items():require((folder/'host-run'/filename).read_bytes()==bytes.fromhex(value),'host file output changed: '+filename)
   host=(folder/'host-output').read_bytes()+(folder/'host-errors').read_bytes()
   require(all(s.encode() in host for s in spec['vectors'][0]['host_output_contains']),'host output changed')
   require(row.get('host_exit')==0 if spec['vectors'][0]['expected_exit']==0 else row.get('host_exit',0)<0,'host exit did not match the oracle')
  artifact=folder/'test.os9';data=artifact.read_bytes()
  require(sha(artifact)==row['artifact_sha256'],'module changed')
  from smoke import symbols
  if not negative and any(n not in symbols(folder/'package/program.map') for n in spec.get('required_symbols',[])):raise SystemExit('required native helper absent')
  require(data[:2]==b'\x87\xcd' and int.from_bytes(data[2:4],'big')==len(data) and crc(data)==0x800fe3,'invalid OS-9 module envelope/CRC')
  work=folder/'vector-001';names=['output','errors','status','done','locations',*row['vector'].get('expected_files',{})]
  files={name:(work/name).read_bytes() for name in names if (work/name).is_file()}
  for name in ('output','status','done'):files.setdefault(name,b'')
  actual=validate(files,row['vector'])
  if negative:
   require(row.get('negative_control') and actual['status']=='WRONG_RESULT' and actual['child_exit']==0 and actual['missing_output'],'missing-output mutant escaped')
  else:require(row.get('verified') and actual['verified'] and row['status']=='PASS','unverified target result')
  if actual['child_exit']==0:validate_locations(files.get('locations',b''),2 if row['profile']!='nitros9-l1' else 1)
  runtime=json.loads((folder/'os9-runtime.json').read_text())
  limits=execution_limits(row['profile'],row['vector'])
  require(runtime.get('vector_limits')==[limits],'execution budget differs from manifest')
  require(all(row.get(k)==v for k,v in limits.items()),'result execution budget differs')
  argv=ast.literal_eval((work/'xroar.log').read_text().splitlines()[0])
  require(argv.count('-timeout')==1 and argv[argv.index('-timeout')+1]==str(limits['simulated_seconds']),
          'XRoar timeout differs from declared execution budget')
  require(sha(runtime['boot'])==runtime['boot_sha256'],'boot disk changed')
  for name,expected in runtime.get('additional_modules',{}).items():require(sha(name)==expected,'runtime module changed')
  if not row['vector'].get('fpo9',True):require(not runtime.get('additional_modules'),'integer-only probe received FPO9')
  build=json.loads((folder/'package/build.json').read_text())
  if not negative:require(build.get('release')==(row['opt']=='2') if spec.get('cargo_manifest') else build['opt']==row['opt'],'application optimization differs from request')
  if not negative:
   from memory_profile import resolve,footprint
   profile=resolve(spec.get('memory_profile'),'os9',spec.get('os9_stack_bytes'),spec.get('os9_memory_request_bytes'))
   if row.get('supervisor_sha256'):
    require(sha(folder/'runner.os9')==row['supervisor_sha256'] and row['supervisor_memory_request_bytes']==profile['supervisor_memory_request_bytes'],'supervisor memory configuration changed')
    require('-Wl,--defsym=__os9_mem_request='+str(profile['supervisor_memory_request_bytes']) in (folder/'supervisor.log').read_text(),'supervisor memory link flag absent')
   require(build.get('memory_profile')==spec.get('memory_profile'),'memory profile changed')
   if spec.get('memory_profile'):
    require(build.get('resolved_memory_profile')==profile,'resolved memory profile changed')
    require(build.get('footprint')==footprint(data,profile['footprint_limit_bytes']),'recorded footprint changed')
   require(bool(build.get('freestanding'))==bool(spec.get('freestanding')),'entry adapter configuration changed')
   for key,default in [('os9_stack_bytes',6144),('os9_memory_request_bytes',8192)]:
    recorded='stack_bytes' if key=='os9_stack_bytes' else 'memory_request_bytes'
    require(build.get(recorded,default)==profile[recorded],'memory budget changed')
   if 'os9_stack_bytes' in spec or spec.get('memory_profile'):
    sections=__import__('report_results').sections(folder/'package/program.map')
    require(sections.get('.stack')==profile['stack_bytes'],'linked stack reservation differs')
  if not negative and row['opt']=='0':
   require(build.get('compact_std'),'O0 compact policy absent')
   irs=list((folder/'package').rglob('*.ll'))
   found=False
   for ir in irs:
    text=ir.read_text();witness=re.escape(spec.get('optimization_witness','main'));m=re.search(r'^; (?:application|std_hello)::'+witness+r'\n(?:;[^\n]*\n)*define [^\n]* #(\d+)',text,re.M)
    if not m:continue
    attrs=re.search(r'^attributes #'+m[1]+r' = \{([^\n]*)\}',text,re.M)
    if attrs and 'optnone' in attrs[1] and 'noinline' in attrs[1]:found=True;break
   require(found,'O0 application main lost optnone: '+row['id'])
  checks.append(dict(id=row['id'],opt=row['opt'],profile=row['profile'],negative_control=negative,
   artifact_sha256=sha(artifact),evidence_sha256={name:sha(work/name) for name in names if (work/name).is_file()}))
 invalid=[]
 for row,negative in [(r,False)for r in summary['results']]+[(r,True)for r in summary['negative_controls']]:
  try:audit(row,negative)
  except (Exception,SystemExit)as error:
   if not args.partial:raise
   invalid.append(dict(id=row['id'],opt=row['opt'],profile=row['profile'],negative_control=negative,reason=str(error)))
 require(args.partial or {r['id'] for r in summary['results']}==set(specs),'declared and executed case IDs differ')
 report=dict(status='PARTIAL'if args.partial else'PASS',invalid=invalid,scope='CoCo Rust core/std on explicitly executed OS-9 profiles; per-case requirements and entry adapters are recorded',
  compiler_pins=manifest['pins'],compiler_and_runtime_sha256=manifest['source_sha256'],
  execution_sources_sha256=manifest['execution_sources_sha256'],
  test_manifest_sha256=sha(root/'cases.json'),
  host_executions=len(summary['results']),verified_os9_executions=sum(not r['negative_control']for r in checks),
  profile_counts=dict(Counter(r['profile'] for r in summary['results'])),
  optimization_counts=dict(Counter(r['opt'] for r in summary['results'])),
  negative_controls=summary['negative_controls'],results=summary['results'],checks=checks,
  evidence_root=str(root),physical_execution='NOT_RUN',
  limitations=['OS-9 Rust target allocates constrained index registers with basic allocation before greedy allocation of other registers',
   'Selected std platform fork; excluded services and unsupported operations are documented',
   'Fixed process address space, configurable bounded Rust heap; not arbitrary-crate compatibility'])
 args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(json.dumps(report,indent=2)+'\n')
 print(report['status']+':',report['verified_os9_executions'],'verified OS-9 executions;',sum(r['negative_control']for r in checks),'console mutants rejected;',len(invalid),'invalid records')
if __name__=='__main__':main()
