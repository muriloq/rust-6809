import copy,json,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools'))
from alloc_stress_models import MODELS,digest
from differential_alloc import generate,evaluate,render
from profile_alloc_stress import check_limits
ROOT=Path(__file__).resolve().parents[2]
class AllocatorVectors(unittest.TestCase):
 def test_literals_match_independent_models(self):
  specs=json.loads((ROOT/'tests/alloc_stress.json').read_text());self.assertEqual({s['id']for s in specs},set(MODELS))
  for s in specs:
   for v in s['vectors']:
    with self.subTest(case=s['id'],input=v['input']):self.assertEqual(v['expected'],MODELS[s['id']](*v['input']))
 def test_hand_empty_arithmetic_vectors(self):
  self.assertEqual(MODELS['alloc_oom_vec'](0,0,0),digest(list(range(8))+[0]))
  self.assertEqual(MODELS['alloc_oom_string'](0,0,0),digest([65,195,169,206,187,97,48]))
  self.assertEqual(MODELS['alloc_oom_deque'](0,0,0),digest([3,4,5,6,7,0,1,2]))
 def test_generated_model_no_steps(self):
  self.assertEqual(evaluate(dict(steps=[]),1,2,0),digest([3<<16|0,1,2,0,3,0,2,1,65535])^(4<<16))
 def test_generator_all_productions_and_distinct_bodies(self):
  bodies=set()
  for seed in range(8):
   p=generate(seed,version=4);self.assertEqual({s['op']for s in p['steps']},set(range(12)))
   self.assertEqual(p,generate(seed,version=4));bodies.add(render(p).split('\n',1)[1])
  self.assertEqual(len(bodies),8)
 def test_overwrite_and_retain_drop_model(self):
  p=dict(steps=[dict(op=9,k=1,imm=0),dict(op=9,k=1,imm=0),dict(op=10,k=1,imm=0)])
  # Initial [0,0,1,0]; slot replaced once; retain keeps only 1^round!=0.
  # round=0: initial drops 3 plus one replaced slot; created=6, live=2.
  self.assertEqual(evaluate(p,0,0,1),digest([4,1,1,0,0,65535])^((6<<16)|4))
 def test_raw_exhaustion_has_volatile_allocation_barriers(self):
  s=(ROOT/'tests/alloc_stress/oom_exhaust.rs').read_text()
  self.assertIn('write_volatile(&raw mut pointers[i]',s)
  self.assertIn('write_volatile(&raw mut failed',s)

class ResourceCeilings(unittest.TestCase):
 def row(self):return dict(id='case',profile='hdbdos',opt='0',code_bytes=100,static_ram_bytes=64,peak_stack_bytes=80,peak_heap_bytes=32)
 def test_each_resource_excess_is_rejected(self):
  row=self.row();limit={n:row[n]for n in ['code_bytes','static_ram_bytes','peak_stack_bytes','peak_heap_bytes']}
  check_limits([row],{'hdbdos/case/O0':limit})
  for field in limit:
   bad=dict(row);bad[field]+=1
   with self.subTest(field=field):
    with self.assertRaises(ValueError):check_limits([bad],{'hdbdos/case/O0':limit})
 def test_missing_limit_fails(self):
  with self.assertRaises(ValueError):check_limits([self.row()],{})

class ObserverHighModules(unittest.TestCase):
 def test_read_only_engine_keeps_explicit_high_user_code(self):
  import subprocess,tempfile
  from setup_stack_profiler import OBSERVER
  prefix=r'''
#include <string.h>
#include <assert.h>
struct debug_part{int unused;};
struct debug_target{struct debug_part *reg_part[16];unsigned reg_num[16];};
struct machine{struct{struct debug_target *target;}debug;unsigned(*read_byte)(struct machine*,unsigned,int);};
static unsigned pc=0xe100,init=1,bank=7;
static unsigned fake_reg(unsigned reg){return reg==8?pc:init;}
#define DELEGATE_CALL(a,b) fake_reg(b)
static int debug_get_register_composite(struct debug_target*t,int n,int size,unsigned char *p){memset(p,0,size);p[8]=bank;return size;}
'''
  suffix=r'''
static unsigned read_byte(struct machine*m,unsigned a,int b){return 0;}
int main(void){struct debug_target target={0};struct machine m={0};m.debug.target=&target;m.read_byte=read_byte;
 for(unsigned i=0;i<16;i++)target.reg_num[i]=i;
 coco_profile_machine=&m;coco_profile_min=65535;coco_profile_active=1;coco_profile_init=9;coco_profile_page=10;coco_profile_bank=7;coco_profile_hi=0x4000;
 coco_stack_observe(0x2000);assert(coco_profile_observations==0);
 coco_code_active=1;coco_code_lo=0xe000;coco_code_hi=0xe200;
 coco_stack_observe(0x2000);assert(coco_profile_observations==1);
 init=0;coco_stack_observe(0x1000);assert(coco_profile_observations==1);init=1;
 bank=8;coco_stack_observe(0x1000);assert(coco_profile_observations==1);bank=7;
 pc=0xe300;coco_stack_observe(0x1000);assert(coco_profile_observations==1);
 pc=0xd100;coco_code_active=0;coco_stack_observe(0x2100);assert(coco_profile_observations==2);
 assert(coco_profile_min==0x2000&&coco_profile_max==0x2100&&!coco_profile_bad);
 return 0;}
'''
  with tempfile.TemporaryDirectory()as d:
   source=Path(d)/'observer.c';binary=Path(d)/'observer';source.write_text(prefix+OBSERVER+suffix)
   subprocess.run(['cc','-std=c11',source,'-o',binary],check=True,capture_output=True)
   subprocess.run([binary],check=True,capture_output=True)
 def test_module_bounds_require_exact_executable_bytes(self):
  from profile_alloc_stress import module_bounds
  class Remote:
   def __init__(self,blob):self.blob=blob
   def read(self,a,n):return self.blob[a:a+n]
  module=b'\x87\xcd'+bytes(11)+b'code'*20+b'crc'
  memory=bytearray(65536);memory[0xe000:0xe000+len(module)]=module
  self.assertEqual(module_bounds(Remote(memory),0xe020,module),(0xe00d,0xe000+len(module)-3))
  memory[0xe020]^=1
  with self.assertRaises(Exception):module_bounds(Remote(memory),0xe020,module)


class ExpandedCorpus(unittest.TestCase):
 def test_v4_sources_and_oracles_preserved(self):
  import hashlib
  for ref in json.loads((ROOT/'tests/alloc_grammar4_reference.json').read_text()):
   p=generate(ref['seed'],version=4)
   self.assertEqual(hashlib.sha256(render(p).split('\n',1)[1].encode()).hexdigest(),ref['source_body_sha256'])
   for v in ref['vectors']:self.assertEqual(evaluate(p,*v['input']),v['expected'])
 def test_v5_32_unique_programs_and_all_productions(self):
  programs=[generate(seed)for seed in range(32)]
  self.assertEqual(len({render(p).split('\n',1)[1]for p in programs}),32)
  for p in programs:self.assertEqual({s['op']for s in p['steps']},set(range(14)))
 def test_v5_independent_temporary_and_failure_vector(self):
  p=dict(version=5,steps=[dict(op=12,k=1,imm=3),dict(op=13,k=1,imm=5)])
  self.assertEqual(evaluate(p,1,2,1),digest([29<<16,4,7,4,6,1,2,1,65535,1,2,1,3])^(4<<16)^256)
 def test_all_measured_vectors_required(self):
  from profile_alloc_stress import check_vector_coverage
  spec=dict(vectors=[dict(input=[i,0,0],expected=i)for i in range(6)])
  row=dict(measured_inputs=[v['input']for v in spec['vectors']],samples=[dict(v,status='PASS',verified=True)for v in spec['vectors']])
  check_vector_coverage(row,spec)
  row['samples']=row['samples'][::5];row['measured_inputs']=row['measured_inputs'][::5]
  with self.assertRaises(ValueError):check_vector_coverage(row,spec)
 def test_prologue_reservation_is_distinct_from_call_chain(self):
  from alloc_stack_frames import reservations
  asm='.type test,@function\ntest:\n pshs y\n tfr s,y\n leas -656,s\n andb #240\n.LBB0:\n lbsr allocator\n'
  self.assertEqual(reservations(asm),[dict(symbol='test',category='application',fixed_reservation_bytes=656,aligns_stack_16=True)])


class Grammar5FrozenVectors(unittest.TestCase):
 def test_32_original_programs_and_outputs_survive_renderer_refactoring(self):
  import hashlib
  for ref in json.loads((ROOT/'tests/alloc_grammar5_vectors.json').read_text()):
   p=generate(ref['seed']);body=json.dumps(p,sort_keys=True,separators=(',',':')).encode()
   self.assertEqual(hashlib.sha256(body).hexdigest(),ref['program_sha256'])
   for v in ref['vectors']:self.assertEqual(evaluate(p,*v['input']),v['expected'])
