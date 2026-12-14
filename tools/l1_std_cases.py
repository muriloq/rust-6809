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
  os9_stack_bytes=3072,os9_memory_request_bytes=0,
  vectors=[dict(stdin_hex='4b',expected_exit=0,host_output_contains=['PASS:float_parse64_l1'],target_output_contains=['PASS:float_parse64_l1'],fpo9=False,simulated_seconds=1200)])]
 for kind in ['btree','hash']:
  name='combo_'+kind+'_file_l1'
  for k in KEYS:
   result.append(dict(id=name+'_k'+str(k),source='tests/std/'+name+'.rs',
    requires=['std','file-io','calls','boundary-u16', 'btree-array' if kind=='btree' else 'vec-hashmap-custom-hasher'],
    os9_stack_bytes=2560,os9_memory_request_bytes=0,
    vectors=[dict(stdin_hex=bytes([k]).hex(),expected_exit=0,host_output_contains=['PASS:'+name],target_output_contains=['PASS:'+name],fpo9=False,expected_files={'SMALL.BIN':file_oracle(k).hex()})]))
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
