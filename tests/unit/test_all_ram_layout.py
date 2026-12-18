import json,subprocess,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools'))
from all_ram import layout,package
from smoke import ROOT
class AllRam(unittest.TestCase):
 def test_code_budgets_include_no_io_or_firmware_workspace(self):
  for console,base,budget in [(False,0x2700,54784),(True,0x3f00,48640)]:
   p=layout(console);self.assertEqual((p['load_address'],p['code_data_bss_heap_budget']),(base,budget))
   self.assertEqual(p['direct_page_register'],base>>8);self.assertEqual(p['application_end'],0xfe00)
 def test_wrong_platform_is_rejected_before_building(self):
  for target in ['rom','os9']:
   with tempfile.TemporaryDirectory()as folder:
    out=Path(folder)/'output'
    r=subprocess.run([sys.executable,str(ROOT/'tools/cargo_coco.py'),'--manifest-path','missing','--target',target,'--all-ram','--output',str(out)],capture_output=True,text=True)
    self.assertEqual(r.returncode,2);self.assertIn('requires --target decb',r.stderr);self.assertFalse(out.exists())
 def test_malformed_and_multiple_records_are_rejected_without_running_a_loader(self):
  def record(start,data):return b'\0'+len(data).to_bytes(2,'big')+start.to_bytes(2,'big')+data
  values=[record(0x2600,b'x')+b'\xff\0\0\x26\0',record(0x2700,b'x')+record(0x2800,b'y')+b'\xff\0\0\x27\0',record(0xfdff,b'xx')+b'\xff\0\0\xfd\xff']
  for raw in values:
   with tempfile.TemporaryDirectory()as folder:
    binary=Path(folder)/'test.bin';binary.write_bytes(raw)
    with self.assertRaises((ValueError,RuntimeError)):package(binary,Path(folder)/'test.dsk')
    self.assertFalse((Path(folder)/'test.dsk').exists())
