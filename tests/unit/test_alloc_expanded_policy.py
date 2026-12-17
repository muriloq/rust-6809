import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools'))
from alloc_expanded_limits import extend
class ExpandedPolicy(unittest.TestCase):
 def test_read_only_metric_migration_does_not_regenerate_headroom(self):
  key='nitros9-l1/case/O0';old={key:dict(code_bytes=1000,static_ram_bytes=64,peak_stack_bytes=300,peak_heap_bytes=48)}
  row=dict(id='case',profile='nitros9-l1',opt='0',code_bytes=1090,static_ram_bytes=64,peak_stack_bytes=300,peak_heap_bytes=48)
  self.assertEqual(extend([row],old,{key:dict(read_only_bytes=90)})[key]['code_bytes'],1090)
  with self.assertRaises(ValueError):extend([dict(row,code_bytes=1091)],old,{key:dict(read_only_bytes=90)})
 def test_existing_stack_and_heap_ceilings_cannot_grow(self):
  key='hdbdos/case/O0';old={key:dict(code_bytes=1000,static_ram_bytes=64,peak_stack_bytes=300,peak_heap_bytes=48)}
  row=dict(id='case',profile='hdbdos',opt='0',code_bytes=900,static_ram_bytes=64,peak_stack_bytes=301,peak_heap_bytes=48)
  with self.assertRaises(ValueError):extend([row],old,{key:dict(read_only_bytes=0)})
 def test_fragmentation_stack_ceiling_is_tightened(self):
  key='hdbdos/alloc_fragmentation/O0';old={key:dict(code_bytes=1000,static_ram_bytes=64,peak_stack_bytes=1984,peak_heap_bytes=0)}
  row=dict(id='alloc_fragmentation',profile='hdbdos',opt='0',code_bytes=900,static_ram_bytes=64,peak_stack_bytes=900,peak_heap_bytes=0)
  self.assertLessEqual(extend([row],old,{key:dict(read_only_bytes=0)})[key]['peak_stack_bytes'],1408)
