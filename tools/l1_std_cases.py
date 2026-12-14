#!/usr/bin/env python3
"""Generate/check bounded 64 KiB combinations; keep the large suite unchanged."""
import argparse,json,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
KEYS=[48,75,90]

def file_oracle(key):
 values=[key,255,65535,32768];data=bytearray(i^key for i in range(33))
 for i,v in enumerate(values):
  rotated=((v<<3)|(v>>13))&65535
  result=(v+((rotated+key)*17))&65535
  data[2*i:2*i+2]=result.to_bytes(2,'little')
 return bytes(data)

def render_combo(kind):
 source=(ROOT/'tests/templates/l1_combo.rs.in').read_text()
 hasher='''use std::hash::{Hasher,BuildHasherDefault};
 #[derive(Default)]struct SmallHasher(u16);
 impl Hasher for SmallHasher{fn finish(&self)->u64{self.0 as u64}fn write(&mut self,b:&[u8]){for &x in b{self.0=self.0.wrapping_mul(33).wrapping_add(x as u16);}}}
'''
 replacements={'@ID@':'combo_'+kind+'_file_l1','@EXPECTED@':json.dumps([list(file_oracle(k)) for k in KEYS],separators=(',',':')),
 '@VALUES@':'[k as u16,255,65535,32768]' if kind=='btree' else 'vec![k as u16,255,65535,32768]',
 '@MAP@':'std::collections::BTreeMap::new()' if kind=='btree' else 'std::collections::HashMap::<u8,u16,BuildHasherDefault<SmallHasher>>::default()',
 '@HASHER@':'' if kind=='btree' else hasher}
 for old,new in replacements.items():source=source.replace(old,new)
 return source

def specs():
 result=[dict(id='float_parse64_l1',source='tests/std/float_parse64_l1.rs',requires=['core-f64-parser','ieee-boundaries','no-alloc'],
  freestanding=True,optimization_witness='run',rust_modules={'l1_float_transport.rs':'tests/adapters/l1_float_transport.rs'},
  memory_profile='os9-l1-64k',os9_stack_bytes=3072,os9_memory_request_bytes=0,
  vectors=[dict(stdin_hex='4b',expected_exit=0,host_output_contains=['PASS:float_parse64_l1'],target_output_contains=['PASS:float_parse64_l1'],fpo9=False,simulated_seconds=1200)])]
 for kind in ['btree','hash']:
  name='combo_'+kind+'_file_l1'
  for k in KEYS:
   result.append(dict(id=name+'_k'+str(k),source='tests/std/'+name+'.rs',
    requires=['std','file-io','calls','boundary-u16', 'btree-array' if kind=='btree' else 'vec-hashmap-custom-hasher'],
    memory_profile='os9-l1-64k',os9_stack_bytes=1536,os9_memory_request_bytes=0,
    vectors=[dict(stdin_hex=bytes([k]).hex(),expected_exit=0,host_output_contains=['PASS:'+name],target_output_contains=['PASS:'+name],fpo9=False,expected_files={'SMALL.BIN':file_oracle(k).hex()})]))
 for k in KEYS:
  length=129 if k==48 else 257
  data=bytes((((i&255)*17+k)&255)^((i>>8)&255) for i in range(length))
  result.append(dict(id='stream_collections_l1_k'+str(k),source='tests/std/stream_collections_l1.rs',
   requires=['std','streaming-file-io','rc-refcell-vec','string','file-boundaries-128-256'],
   memory_profile='os9-l1-64k',os9_stack_bytes=1536,os9_memory_request_bytes=0,
   vectors=[dict(stdin_hex=bytes([k]).hex(),expected_exit=0,host_output_contains=['PASS:stream_collections_l1'],target_output_contains=['PASS:stream_collections_l1'],fpo9=False,expected_files={'STREAM.BIN':data.hex()})]))
 record_sets={'empty':[], 'ascending':[(i,i*257) for i in range(8)],'reverse':[(7-i,i*257) for i in range(8)],'duplicates':[(3,65535),(0,0),(3,1),(255,32768),(0,255),(128,256),(3,32767),(1,65534)]}
 encode=lambda rs:b''.join(bytes([key])+value.to_bytes(2,'little') for key,value in rs).hex()
 for name,records in record_sets.items():
  result.append(dict(id='record_sort_l1_'+name,source='examples/os9-record-sort.rs',
   requires=['std','file-io','vec','stable-sort','binary-records'],memory_profile='os9-l1-64k',os9_stack_bytes=1536,os9_memory_request_bytes=0,
   vectors=[dict(stdin_hex='',expected_exit=0,host_output_contains=['PASS:record_sort_l1'],target_output_contains=['PASS:record_sort_l1'],fpo9=False,
    input_files={'RECORDS.BIN':encode(records)},expected_files={'RECORDS.BIN':encode(records),'SORTED.BIN':encode(sorted(records,key=lambda r:r[0]))})]))
 return result

def float_vectors(source):return re.findall(r'\("([^"\n]*)",0x([0-9a-f]+)u64\)',source)

def main():
 p=argparse.ArgumentParser(__doc__);p.add_argument('--generate',action='store_true');a=p.parse_args()
 artifacts={ROOT/'tests/std'/('combo_'+k+'_file_l1.rs'):render_combo(k) for k in ['btree','hash']}
 artifacts[ROOT/'tests/std/os9_l1.json']=json.dumps(specs(),indent=2)+'\n'
 for path,text in artifacts.items():
  if a.generate:path.write_text(text)
  elif not path.exists() or path.read_text()!=text:raise SystemExit('regenerate '+str(path))
 original=float_vectors((ROOT/'tests/std/float_parse_boundaries64.rs').read_text());compact=float_vectors((ROOT/'tests/std/float_parse64_l1.rs').read_text())
 if len(original)!=21 or compact!=original:raise SystemExit('compact float corpus changed')
 print('PASS: bounded fixtures and all 21 original IEEE vectors')
if __name__=='__main__':main()
