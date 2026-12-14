#!/usr/bin/env python3
"""Audit real 64 KiB L1 executions and publish declared program footprints."""
import argparse,ast,hashlib,json,subprocess,sys
from pathlib import Path
from l1_std_cases import ROOT,float_vectors
from report_results import sections
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('run',type=Path);p.add_argument('--output',type=Path,required=True);a=p.parse_args();run=a.run.resolve()
 a.output.parent.mkdir(parents=True,exist_ok=True);execution=a.output.with_suffix('.execution.json')
 subprocess.run([sys.executable,ROOT/'tools/report_std_os9.py',run,'--output',execution],check=True)
 report=json.loads(execution.read_text());cases={s['id']:s for s in json.loads((run/'cases.json').read_text())};rows=[]
 assert report['profile_counts'].keys()=={'nitros9-l1'}
 for r in report['results']:
  f=run/r['profile']/r['id']/('O'+r['opt']);binary=f/'test.os9';d=binary.read_bytes();config=json.loads((f/'os9-runtime.json').read_text())['configuration']
  assert config['ram_kib']==64 and config['machine']=='cocous'
  cmd=ast.literal_eval((f/'vector-001/xroar.log').read_text().splitlines()[0])
  assert cmd.count('-ram')==1 and cmd[cmd.index('-ram')+1]=='64' and cmd[cmd.index('-machine-cpu')+1]=='6809'
  build=json.loads((f/'package/build.json').read_text());sec=sections(f/'package/program.map');spec=cases[r['id']]
  assert build['memory_request_bytes']==0 and sec['.stack']==spec['os9_stack_bytes'] and build['freestanding']==spec.get('freestanding',False)
  assert '-Clink-arg=-Wl,--defsym=__os9_mem_request=0' in build['command']
  data=int.from_bytes(d[11:13],'big');rounded=lambda n:(n+255)//256*256
  rows.append(dict(id=r['id'],opt=r['opt'],input_hex=spec['vectors'][0]['stdin_hex'],module_bytes=len(d),header_data_bytes=data,
   reserved_stack_bytes=sec['.stack'],rounded_module_plus_declared_data_bytes=rounded(len(d))+rounded(data),
   initial_c_heap_growth_request_bytes=0,rust_std_entry=not build['freestanding'],module_sha256=sha(binary)))
 full=ROOT/'tests/std/float_parse_boundaries64.rs';small=ROOT/'tests/std/float_parse64_l1.rs';assert float_vectors(full.read_text())==float_vectors(small.read_text()) and len(float_vectors(small.read_text()))==21
 result=dict(status='PASS',machine='CoCo 1/2, original 6809, 64 KiB',host_executions=report['host_executions'],verified_target_executions=report['verified_os9_executions'],
  original_f64_expected_bits_preserved=21,extra_f64_special_input_checks=15,file_lengths_bytes=sorted({len(bytes.fromhex(value)) for spec in cases.values() for value in spec['vectors'][0].get('expected_files',{}).values()}),rows=rows,execution_report_sha256=sha(execution),
  original_full_sources_sha256={str(p.relative_to(ROOT)):sha(p) for p in [full,ROOT/'tests/std/generated/combo_seed_1.rs']},
  scope=['Compact combinations split BTreeMap/array and Vec/HashMap/custom hasher/file into separate programs','Both f64 cases use the real Rust core parser: float_parse64_l1 is freestanding; float_parse64_std_l1 uses ordinary std entry, std I/O and default std panic reporting with a separately compiled adapter','Header data includes static storage and declared stack; subtotal excludes kernel, shell, supervisor and kernel filesystem buffers','Large 257-byte/full-combination std tests remain unchanged for the larger profiles'],evidence_root=str(run))
 a.output.write_text(json.dumps(result,indent=2)+'\n');print('PASS:',len(rows),'verified 64 KiB executions')
if __name__=='__main__':main()
