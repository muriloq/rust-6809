"""Run the actual CRT capture implementation, including rejection paths."""
import ctypes,errno,subprocess,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
class Context(unittest.TestCase):
 def test_immutable_capture_and_bounds(self):
  with tempfile.TemporaryDirectory()as folder:
   lib=Path(folder)/'context.so'
   subprocess.run(['cc','-shared','-fPIC',str(ROOT/'runtime/context_os9.c'),'-o',str(lib)],check=True)
   c=ctypes.CDLL(str(lib),use_errno=True);ptr=ctypes.POINTER(ctypes.c_char_p)
   c.coco_runtime_capture_args.argtypes=[ctypes.c_int,ptr];c.coco_runtime_arg.restype=ctypes.c_char_p
   self.assertEqual(c.coco_runtime_argc(),-1);self.assertEqual(ctypes.get_errno(),errno.EINVAL)
   self.assertIsNone(c.coco_runtime_arg(0))
   for count,values in [(-1,None),(1,None),(1,(ctypes.c_char_p*1)(None))]:
    self.assertEqual(c.coco_runtime_capture_args(count,values),-1)
   argv=(ctypes.c_char_p*3)(b'regression',b'alpha',b'Z9')
   self.assertEqual(c.coco_runtime_capture_args(3,argv),0)
   self.assertEqual(c.coco_runtime_capture_args(3,argv),0)
   self.assertEqual(c.coco_runtime_argc(),3)
   self.assertEqual([c.coco_runtime_arg(i)for i in range(3)],[b'regression',b'alpha',b'Z9'])
   for i in [-1,3,32767]:self.assertIsNone(c.coco_runtime_arg(i))
   other=(ctypes.c_char_p*1)(b'overwrite')
   self.assertEqual(c.coco_runtime_capture_args(1,other),-1)
   self.assertEqual(c.coco_runtime_argc(),3);self.assertEqual(c.coco_runtime_arg(1),b'alpha')
