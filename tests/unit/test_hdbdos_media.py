import sys
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools'))
from hdbdos import ide_image,extract_volume,SECTORS
from ebdt_disk import disk_image,read_files


class IDELogicalVolumes(unittest.TestCase):
 def test_stride_offset_and_volume_isolation(self):
  a=disk_image([('FIRST.BIN',1,0,bytes(range(256))+b'A')]);b=disk_image([('OTHER.BIN',1,0,b'independent')])
  image=ide_image({0:a,3:b},count=4,offset=7)
  self.assertEqual(len(image),(7+4*SECTORS)*512);self.assertEqual(image[:7*512],bytes(7*512))
  for sector in [0,1,255,256,629]:
   start=(7+sector)*512;self.assertEqual(image[start:start+256],a[sector*256:(sector+1)*256]);self.assertEqual(image[start+256:start+512],bytes(256))
  self.assertEqual(extract_volume(image,0,7),a);self.assertEqual(extract_volume(image,3,7),b)
  self.assertEqual(read_files(extract_volume(image,2,7)),{})
 def test_boundaries_and_truncation_are_rejected(self):
  for volumes,count,offset in [({},0,0),({},257,0),({},1,-1),({4:disk_image([])},4,0),({0:b'invalid'},1,0)]:
   with self.assertRaises(ValueError):ide_image(volumes,count,offset)
  for image,unit,offset in [(b'bad',0,0),(bytes(512),0,0),(bytes(SECTORS*512),1,0),(bytes(SECTORS*512),0,-1)]:
   with self.assertRaises(ValueError):extract_volume(image,unit,offset)
