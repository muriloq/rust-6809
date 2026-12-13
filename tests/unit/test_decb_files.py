"""Host sector-level oracle for the exact C filesystem used on Disk BASIC."""
import ctypes as C
import errno
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools'))
from ebdt_disk import disk_image,read_files,offset
def pattern(n):return bytes(((i*17+9)^((i>>8)*29))&255 for i in range(n))
class DiskFiles(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.tmp=tempfile.TemporaryDirectory();p=Path(cls.tmp.name)
  (p/'bridge.c').write_text('typedef int(*transfer_t)(unsigned,unsigned,unsigned,unsigned,void*); static transfer_t transfer; void set_transfer(transfer_t p){transfer=p;} int coco_test_sector(unsigned a,unsigned b,unsigned c,unsigned d,void*e){return transfer(a,b,c,d,e);}')
  subprocess.run(['cc','-shared','-fPIC','-O2','-Wall','-Wextra','-fsanitize=undefined','-fno-sanitize-recover=undefined','-DDECB_FS_TEST',str(ROOT/'runtime/decb_fs.c'),str(p/'bridge.c'),'-o',str(p/'fs.so')],check=True,capture_output=True)
  cls.lib=C.CDLL(str(p/'fs.so'),use_errno=True)
  for name,args in [('open',[C.c_char_p,C.c_int]),('read',[C.c_int,C.c_void_p,C.c_uint]),('write',[C.c_int,C.c_void_p,C.c_uint]),('close',[C.c_int]),('remove',[C.c_char_p]),('dir_open',[C.c_char_p]),('dir_next',[C.c_int,C.c_void_p])]:
   fn=getattr(cls.lib,'coco_decb_'+name);fn.argtypes=args;fn.restype=C.c_int
 @classmethod
 def tearDownClass(cls):cls.tmp.cleanup()
 def setUp(self):
  self.image=bytearray(disk_image([('SEED.BIN',2,0,pattern(3072))]));self.fail_write=False
  def transfer(op,drive,track,sector,buf):
   if drive!=0 or track>=35 or not 1<=sector<=18:C.set_errno(errno.EIO);return -1
   start=offset(track,sector)
   if op==2:C.memmove(buf,bytes(self.image[start:start+256]),256)
   elif op==3:
    if self.fail_write:C.set_errno(errno.EIO);return -1
    self.image[start:start+256]=C.string_at(buf,256)
   else:raise AssertionError(op)
   return 0
  self.callback=C.CFUNCTYPE(C.c_int,C.c_uint,C.c_uint,C.c_uint,C.c_uint,C.c_void_p)(transfer)
  self.lib.set_transfer(self.callback);self.lib.coco_test_reset()
 def read(self,fd,n):
  b=C.create_string_buffer(bytes([165])*(n+32),n+32);size=self.lib.coco_decb_read(fd,C.byref(b,16),n)
  self.assertEqual(b.raw[:16],bytes([165])*16);self.assertEqual(b.raw[16+max(size,0):],bytes([165])*(n+16-max(size,0)))
  return size,b.raw[16:16+max(size,0)]
 def test_fixture_distinguishes_sector_addresses(self):
  data=pattern(2304*2);self.assertNotEqual(data[:256],data[256:512]);self.assertNotEqual(data[:2304],data[2304:])
 def test_sector_and_granule_boundaries(self):
  for size in [1,255,256,257,2303,2304,2305,5000]:
   data=pattern(size);fd=self.lib.coco_decb_open(b'OUT.BIN',1);self.assertGreaterEqual(fd,3)
   for i in range(0,size,137):self.assertEqual(self.lib.coco_decb_write(fd,data[i:i+137],len(data[i:i+137])),len(data[i:i+137]))
   self.assertEqual(self.lib.coco_decb_close(fd),0)
   self.assertEqual(read_files(bytes(self.image))['OUT.BIN']['data'],data)
   fd=self.lib.coco_decb_open(b'out.bin',0);self.assertEqual(self.read(fd,size+10),(size,data));self.assertEqual(self.read(fd,1),(0,b''));self.lib.coco_decb_close(fd)
 def test_directory_and_empty(self):
  fd=self.lib.coco_decb_open(b'EMPTY.DAT',1);self.assertGreaterEqual(fd,3);self.assertEqual(self.lib.coco_decb_close(fd),0)
  self.assertEqual(read_files(bytes(self.image))['EMPTY.DAT']['data'],b'')
  fd=self.lib.coco_decb_open(b'EMPTY.DAT',0);self.assertEqual(self.read(fd,1),(0,b''));self.lib.coco_decb_close(fd)
  fd=self.lib.coco_decb_dir_open(b'.');names=[];buf=C.create_string_buffer(128)
  while self.lib.coco_decb_dir_next(fd,buf)==1:names.append(buf.value)
  self.assertEqual(names,[b'SEED.BIN',b'EMPTY.DAT']);self.lib.coco_decb_close(fd)
  self.assertEqual(self.lib.coco_decb_remove(b'EMPTY.DAT'),0)
  self.assertEqual(set(read_files(bytes(self.image))),{'SEED.BIN'})
 def test_shared_open_and_bad_paths(self):
  fd=self.lib.coco_decb_open(b'SEED.BIN',0);self.assertGreaterEqual(fd,3)
  self.assertEqual(self.lib.coco_decb_open(b'SEED.BIN',1),-1);self.assertEqual(C.get_errno(),errno.EBUSY)
  self.assertEqual(self.lib.coco_decb_remove(b'SEED.BIN'),-1);self.lib.coco_decb_close(fd)
  for path in [b'',b'../x',b'LONGERTHAN.BIN',b'A.B.C',b'A:',b'A:4',b'.BIN']:
   self.assertEqual(self.lib.coco_decb_open(path,1),-1,path)
  self.assertEqual(self.lib.coco_decb_open(b'MISSING',0),-1);self.assertEqual(C.get_errno(),errno.ENOENT)
 def test_cycles_are_rejected_without_writes(self):
  first=self.image[offset(17,3)+13];self.image[offset(17,2)+first]=first;before=bytes(self.image)
  self.assertEqual(self.lib.coco_decb_open(b'SEED.BIN',1),-1);self.assertEqual(bytes(self.image),before)
 def test_full_disk_and_truncation(self):
  fd=self.lib.coco_decb_open(b'FULL.BIN',1);data=bytes([123])*2304;written=0
  for _ in range(68):
   n=self.lib.coco_decb_write(fd,data,len(data))
   if n<0:break
   written+=n
  self.assertGreater(written,0);self.assertEqual(self.lib.coco_decb_write(fd,b'x',1),-1);self.assertEqual(self.lib.coco_decb_close(fd),0)
  self.assertEqual(len(read_files(bytes(self.image))['FULL.BIN']['data']),written)
  fd=self.lib.coco_decb_open(b'FULL.BIN',1);self.assertGreaterEqual(fd,3);self.assertEqual(self.lib.coco_decb_write(fd,b'z',1),1);self.lib.coco_decb_close(fd)
  self.assertEqual(read_files(bytes(self.image))['FULL.BIN']['data'],b'z')
 def test_handle_limit_and_bad_descriptors(self):
  handles=[]
  for name in [b'A',b'B',b'C']:handles.append(self.lib.coco_decb_open(name,1))
  self.assertTrue(all(fd>=3 for fd in handles));self.assertEqual(self.lib.coco_decb_open(b'D',1),-1);self.assertEqual(C.get_errno(),errno.EMFILE)
  for fd in handles:self.assertEqual(self.lib.coco_decb_close(fd),0)
  self.assertEqual(self.read(handles[0],1)[0],-1);self.assertEqual(C.get_errno(),errno.EBADF)
 def test_write_failure_is_reported(self):
  self.fail_write=True;self.assertEqual(self.lib.coco_decb_open(b'FAIL.BIN',1),-1)
