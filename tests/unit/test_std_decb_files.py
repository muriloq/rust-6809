"""std descriptor/open/seek/resize semantics against the real sector implementation."""
import ctypes as C
import errno
from pathlib import Path
import subprocess
import tempfile
import unittest
import test_decb_files as legacy
ROOT=legacy.ROOT
pattern=legacy.pattern
class StandardFiles(legacy.DiskFiles):
 @classmethod
 def setUpClass(cls):
  cls.tmp=tempfile.TemporaryDirectory();p=Path(cls.tmp.name)
  (p/'bridge.c').write_text('#include <errno.h>\ntypedef int(*transfer_t)(unsigned,unsigned,unsigned,unsigned,void*);static transfer_t transfer;void set_transfer(transfer_t p){transfer=p;}int coco_test_sector(unsigned a,unsigned b,unsigned c,unsigned d,void*e){int n=transfer(a,b,c,d,e);if(n<0)errno=EIO;return n;}')
  subprocess.run(['cc','-shared','-fPIC','-O2','-fsanitize=undefined','-fno-sanitize-recover=undefined','-DDECB_FS_TEST',str(ROOT/'runtime/std_decb_fs.c'),str(p/'bridge.c'),'-o',str(p/'fs.so')],check=True,capture_output=True)
  cls.lib=C.CDLL(str(p/'fs.so'),use_errno=True)
  signatures={'open':[C.c_char_p,C.c_int],'close':[C.c_int],'dup':[C.c_int],'read':[C.c_int,C.c_void_p,C.c_uint],'write':[C.c_int,C.c_void_p,C.c_uint],'seek':[C.c_int,C.c_ulong],'tell':[C.c_int,C.POINTER(C.c_ulong)],'sync':[C.c_int],'set_len':[C.c_int,C.c_ulong],'file_size':[C.c_int,C.POINTER(C.c_ulong)],'stat':[C.c_char_p,C.POINTER(C.c_ulong),C.POINTER(C.c_int)],'rename':[C.c_char_p,C.c_char_p],'remove':[C.c_char_p],'is_terminal':[C.c_int]}
  for name,args in signatures.items():
   f=getattr(cls.lib,'coco_std_'+name);f.argtypes=args;f.restype=C.c_int
  for name,args in [('open',[C.c_char_p,C.c_int]),('read',[C.c_int,C.c_void_p,C.c_uint]),('write',[C.c_int,C.c_void_p,C.c_uint]),('close',[C.c_int]),('remove',[C.c_char_p]),('dir_open',[C.c_char_p]),('dir_next',[C.c_int,C.c_void_p])]:
   f=getattr(cls.lib,'coco_decb_'+name);f.argtypes=args;f.restype=C.c_int
 def setUp(self):super().setUp();self.lib.coco_std_reset()
 def std_read(self,fd,n):
  b=C.create_string_buffer(n+1);actual=self.lib.coco_std_read(fd,b,n);return actual,b.raw[:max(actual,0)]
 def test_update_preserves_tail_and_granule_chain(self):
  f=self.lib.coco_std_open(b'SEED.BIN',3);self.assertGreaterEqual(f,3)
  self.assertEqual(self.lib.coco_std_seek(f,255),0);self.assertEqual(self.lib.coco_std_write(f,b'ABCDE',5),5)
  self.lib.coco_std_seek(f,2300);self.assertEqual(self.lib.coco_std_write(f,b'abcdefghij',10),10)
  self.lib.coco_std_seek(f,0);expected=bytearray(pattern(3072));expected[255:260]=b'ABCDE';expected[2300:2310]=b'abcdefghij'
  self.assertEqual(self.std_read(f,4000),(3072,bytes(expected)));self.assertEqual(self.lib.coco_std_close(f),0)
 def test_duplicates_share_cursor_and_opens_do_not(self):
  f=self.lib.coco_std_open(b'SEED.BIN',1);clone=self.lib.coco_std_dup(f);other=self.lib.coco_std_open(b'SEED.BIN',1)
  self.assertEqual(self.std_read(f,3),(3,pattern(3)));self.assertEqual(self.std_read(clone,3),(3,pattern(6)[3:]));self.assertEqual(self.std_read(other,3),(3,pattern(3)))
  self.assertEqual(self.lib.coco_std_close(f),0);self.assertEqual(self.std_read(clone,1),(1,pattern(7)[6:]));self.lib.coco_std_close(clone);self.lib.coco_std_close(other)
 def test_append_exclusive_and_sparse_resize(self):
  f=self.lib.coco_std_open(b'NEW.DAT',2|32);self.assertGreaterEqual(f,3);self.assertEqual(self.lib.coco_std_open(b'NEW.DAT',2|32),-1);self.assertEqual(C.get_errno(),errno.EEXIST)
  self.assertEqual(self.lib.coco_std_write(f,b'abc',3),3);self.lib.coco_std_close(f)
  f=self.lib.coco_std_open(b'NEW.DAT',1|4);self.lib.coco_std_seek(f,0);self.assertEqual(self.lib.coco_std_write(f,b'de',2),2)
  self.lib.coco_std_seek(f,0);self.assertEqual(self.std_read(f,5),(5,b'abcde'))
  self.assertEqual(self.lib.coco_std_set_len(f,260),0);self.lib.coco_std_seek(f,0);self.assertEqual(self.std_read(f,260),(260,b'abcde'+bytes(255)))
  self.assertEqual(self.lib.coco_std_set_len(f,2),0);self.lib.coco_std_seek(f,0);self.assertEqual(self.std_read(f,100),(2,b'ab'))
  self.lib.coco_std_close(f);f=self.lib.coco_std_open(b'NEW.DAT',3)
  self.lib.coco_std_seek(f,257);self.assertEqual(self.lib.coco_std_write(f,b'Z',1),1);self.lib.coco_std_seek(f,0);self.assertEqual(self.std_read(f,300),(258,b'ab'+bytes(255)+b'Z'));self.lib.coco_std_close(f)
 def test_metadata_rename_and_empty_resize(self):
  size=C.c_ulong();kind=C.c_int();self.assertEqual(self.lib.coco_std_stat(b'SEED.BIN',C.byref(size),C.byref(kind)),0);self.assertEqual((size.value,kind.value),(3072,1))
  self.assertEqual(self.lib.coco_std_rename(b'SEED.BIN',b'MOVED.BIN'),0);self.assertEqual(self.lib.coco_std_stat(b'SEED.BIN',C.byref(size),C.byref(kind)),-1)
  f=self.lib.coco_std_open(b'MOVED.BIN',3);self.assertEqual(self.lib.coco_std_set_len(f,0),0);self.assertEqual(self.std_read(f,1),(0,b''));self.lib.coco_std_close(f)
  self.assertEqual(self.lib.coco_std_stat(b'MOVED.BIN',C.byref(size),C.byref(kind)),0);self.assertEqual(size.value,0)
  self.assertEqual(self.lib.coco_std_rename(b'NONE',b'NONE'),-1)

 def test_open_options_and_failure_do_not_truncate(self):
  self.assertEqual(self.lib.coco_std_open(b'SEED.BIN',1|16),-1)
  self.assertEqual(self.lib.coco_std_open(b'SEED.BIN',4|16),-1)
  self.assertEqual(self.lib.coco_std_open(b'SEED.BIN',2|32|16),-1)
  f=self.lib.coco_std_open(b'SEED.BIN',1)
  self.assertEqual(self.std_read(f,4000),(3072,pattern(3072)))
  self.assertEqual(self.lib.coco_std_set_len(f,1),-1)
  self.assertEqual(self.lib.coco_std_write(f,b'x',1),-1)
  self.lib.coco_std_close(f)
 def test_descriptor_exhaustion_and_shared_truncation(self):
  f=self.lib.coco_std_open(b'SEED.BIN',3)
  copies=[self.lib.coco_std_dup(f) for _ in range(5)]
  self.assertTrue(all(fd>=3 for fd in copies))
  self.assertEqual(self.lib.coco_std_open(b'BAD.BIN',2|32),-1)
  self.assertNotIn('BAD.BIN',legacy.read_files(self.image))
  for fd in copies:self.lib.coco_std_close(fd)
  g=self.lib.coco_std_open(b'SEED.BIN',2|16)
  self.assertEqual(self.std_read(f,3),(0,b''))
  self.assertEqual(self.lib.coco_std_write(g,b'z',1),1)
  self.assertEqual(self.std_read(f,3),(1,b'z'))
  self.lib.coco_std_close(g);self.lib.coco_std_close(f)
 def test_directory_iterator_does_not_lock_file_at_cursor(self):
  directory=self.lib.coco_decb_dir_open(b'/');self.assertGreaterEqual(directory,3)
  f=self.lib.coco_std_open(b'SEED.BIN',1);self.assertGreaterEqual(f,3)
  self.assertEqual(self.std_read(f,4),(4,pattern(4)))
  self.lib.coco_std_close(f);self.lib.coco_decb_close(directory)

 def inject_failure(self,predicate):
  previous=self.callback;self.transfer_trace=[]
  def transfer(op,drive,track,sector,buf):
   self.transfer_trace.append((op,drive,track,sector))
   return -1 if predicate(op,drive,track,sector) else previous(op,drive,track,sector,buf)
  self.original_callback=previous
  self.callback=C.CFUNCTYPE(C.c_int,C.c_uint,C.c_uint,C.c_uint,C.c_uint,C.c_void_p)(transfer)
  self.lib.set_transfer(self.callback)
 def clear_failure(self):
  self.callback=self.original_callback;self.lib.set_transfer(self.callback)
 def test_read_fault_does_not_touch_destination_or_advance_cursor(self):
  f=self.lib.coco_std_open(b'SEED.BIN',1);self.assertGreaterEqual(f,3)
  self.inject_failure(lambda op,d,t,s:op==2 and t!=17)
  out=C.create_string_buffer(bytes([165])*288,288)
  self.assertEqual(self.lib.coco_std_read(f,C.byref(out,16),256),-1)
  self.assertEqual(C.get_errno(),errno.EIO);self.assertEqual(out.raw,bytes([165])*288)
  pos=C.c_ulong();self.assertEqual(self.lib.coco_std_tell(f,C.byref(pos)),0);self.assertEqual(pos.value,0)
  self.clear_failure();self.assertEqual(self.std_read(f,256),(256,pattern(256)));self.lib.coco_std_close(f)
 def test_partial_read_preserves_canaries_and_can_resume(self):
  f=self.lib.coco_std_open(b'SEED.BIN',1)
  self.inject_failure(lambda op,d,t,s:op==2 and t==0 and s==2)
  out=C.create_string_buffer(bytes([165])*544,544)
  self.assertEqual(self.lib.coco_std_read(f,C.byref(out,16),512),256)
  self.assertEqual(out.raw[:16],bytes([165])*16);self.assertEqual(out.raw[16:272],pattern(256));self.assertEqual(out.raw[272:],bytes([165])*272)
  self.clear_failure();self.assertEqual(self.std_read(f,256),(256,pattern(512)[256:]));self.lib.coco_std_close(f)
 def test_partial_write_reports_count_and_preserves_unwritten_tail(self):
  f=self.lib.coco_std_open(b'SEED.BIN',3)
  self.inject_failure(lambda op,d,t,s:op==3 and t==0 and s==2)
  self.assertEqual(self.lib.coco_std_write(f,b'Z'*512,512),256)
  self.clear_failure();self.lib.coco_std_seek(f,0)
  self.assertEqual(self.std_read(f,3072),(3072,b'Z'*256+pattern(3072)[256:]));self.lib.coco_std_close(f)
  self.assertEqual(legacy.read_files(self.image)['SEED.BIN']['data'],b'Z'*256+pattern(3072)[256:])
 def test_failed_fat_read_cannot_create_or_truncate(self):
  before=bytes(self.image);self.inject_failure(lambda op,d,t,s:op==2 and t==17 and s==2)
  self.assertEqual(self.lib.coco_std_open(b'SEED.BIN',2|16),-1);self.assertEqual(C.get_errno(),errno.EIO)
  self.assertEqual(bytes(self.image),before)
 def test_metadata_write_errors_are_not_successes(self):
  for sector in [2,3]:
   with self.subTest(sector=sector):
    self.setUp();f=self.lib.coco_std_open(b'SEED.BIN',3)
    self.inject_failure(lambda op,d,t,s:op==3 and t==17 and s==sector)
    self.assertEqual(self.lib.coco_std_write(f,b'Z',1),-1);self.assertEqual(C.get_errno(),errno.EIO)
    # After a media failure the volume must be discarded/recovered; do not
    # invent a crash-atomicity or retry guarantee for native RS-DOS.
 def test_full_disk_reclaims_space_after_truncate(self):
  f=self.lib.coco_std_open(b'FULL.BIN',2|32);self.assertGreaterEqual(f,3)
  block=pattern(1024);written=0
  for _ in range(160):
   n=self.lib.coco_std_write(f,block,len(block))
   if n<0:break
   self.assertGreater(n,0);written+=n
  else:self.fail('disk did not become full within its physical bound')
  self.assertEqual(C.get_errno(),errno.ENOSPC);self.assertEqual(self.lib.coco_std_close(f),0)
  decoded=legacy.read_files(self.image)
  self.assertEqual(decoded['SEED.BIN']['data'],pattern(3072))
  self.assertEqual(decoded['FULL.BIN']['data'],(block*((written+1023)//1024))[:written])
  f=self.lib.coco_std_open(b'FULL.BIN',2|16);self.assertGreaterEqual(f,3);self.assertEqual(self.lib.coco_std_close(f),0)
  f=self.lib.coco_std_open(b'REUSED.BIN',2|32);self.assertGreaterEqual(f,3);self.assertEqual(self.lib.coco_std_write(f,b'reused',6),6);self.lib.coco_std_close(f)
  self.assertEqual(legacy.read_files(self.image)['REUSED.BIN']['data'],b'reused')
