"""Exercise the shared OS-9 directory bridge without the former std-only define."""
import ctypes,errno,subprocess,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
class DirectoryErrors(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.temp=tempfile.TemporaryDirectory();folder=Path(cls.temp.name)
  (folder/'os9.h').write_text('#define OS9_READ 1\n#define OS9_DIR 128\n#define OS9_E_EOF 211\nint _os_open(const char *,int,int *);\nint _os_read(int,void *,int *);\n')
  (folder/'mock.c').write_text('''#include <errno.h>
static int calls,read_error;
void reset(int error){calls=0;read_error=error;errno=0;}
int conversions(void){return calls;}
int __os9_errno(int error){calls++;errno=error==216?ENOENT:EIO;return -1;}
int _os_open(const char *p,int mode,int *fd){(void)p;(void)mode;(void)fd;return 216;}
int _os_read(int fd,void *p,int *n){(void)fd;(void)p;(void)n;return read_error;}
int coco_std_close(int fd){(void)fd;return 0;}
''')
  subprocess.run(['cc','-shared','-fPIC','-D__os9__','-I'+str(folder),str(ROOT/'runtime/services.c'),str(folder/'mock.c'),'-o',str(folder/'bridge.so')],check=True,capture_output=True)
  cls.lib=ctypes.CDLL(str(folder/'bridge.so'),use_errno=True)
 @classmethod
 def tearDownClass(cls):cls.temp.cleanup()
 def test_missing_directory_is_mapped_to_enoent(self):
  self.lib.reset(0);self.assertEqual(self.lib.coco_service_dir_open(b'ABSENT'),-1)
  self.assertEqual(self.lib.conversions(),1);self.assertEqual(ctypes.get_errno(),errno.ENOENT)
 def test_read_error_is_mapped(self):
  self.lib.reset(244);self.assertEqual(self.lib.coco_service_dir_next(3,ctypes.create_string_buffer(128)),-1)
  self.assertEqual(self.lib.conversions(),1);self.assertEqual(ctypes.get_errno(),errno.EIO)
 def test_clean_eof_remains_end_of_iteration(self):
  self.lib.reset(211);self.assertEqual(self.lib.coco_service_dir_next(3,ctypes.create_string_buffer(128)),0)
  self.assertEqual(self.lib.conversions(),0);self.assertEqual(ctypes.get_errno(),0)
