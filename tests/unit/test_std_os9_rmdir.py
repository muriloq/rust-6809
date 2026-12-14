"""Exercise the actual C bridge against legacy-kernel contracts and errors."""
import subprocess
import tempfile
import unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]

HEADER = '''
#define OS9_READ 1
#define OS9_WRITE 2
#define OS9_EXEC 4
#define OS9_PREAD 8
#define OS9_PWRITE 16
#define OS9_PEXEC 32
#define OS9_DIR 128
#define OS9_SS_SIZE 2
#define OS9_SS_POS 5
#define OS9_SS_FD 15
struct n9_xu {unsigned char path,fn;unsigned long pos;};
int _os_open(const char *,int,int *);
int __os9_errno(int);
int n9_getstt_buf(int,int,void *,int);
int n9_setstt_xu(struct n9_xu *);
int n9_getstt_xu(struct n9_xu *);
int n9_seek(struct n9_xu *);
int n9_dup(int,int *);
int n9_delete(const char *);
'''

DRIVER = '''
#include <assert.h>
#include <string.h>
#define close fixture_close
#include "@SOURCE@"
#include "@ERROR_SOURCE@"
static int phase,open_error,stat_error,attr_error,close_error,delete_error,deleted,closed;
int _os_open(const char *p,int flags,int *fd){assert(!strcmp(p,"KEEP"));assert(flags==131);assert(phase++==0);*fd=3;return open_error;}
int n9_getstt_buf(int fd,int code,void *p,int n){assert(fd==3 && code==15 && n==16);assert(phase++==1);((unsigned char *)p)[0]=191;return stat_error;}
int n9_setstt_xu(struct n9_xu *p){assert(phase++==2);assert(p->path==3 && p->fn==28 && p->pos==0x3f0000UL);return attr_error;}
int fixture_close(int fd){assert(fd==3);closed++;if(close_error){errno=EIO;return -1;}return 0;}
int n9_delete(const char *p){assert(!strcmp(p,"KEEP"));deleted++;return delete_error;}
int __os9_errno(int e){errno=e==238?ENOTEMPTY:EACCES;return -1;}
static void reset(void){phase=open_error=stat_error=attr_error=close_error=delete_error=deleted=closed=0;errno=0;}
int main(void){
 assert(coco_std_error_kind(ENOTEMPTY)==17);
 reset();assert(coco_std_rmdir("KEEP")==0 && closed==1 && deleted==1);
 reset();attr_error=238;assert(coco_std_rmdir("KEEP")==-1 && errno==ENOTEMPTY && closed==1 && !deleted);
 reset();attr_error=214;assert(coco_std_rmdir("KEEP")==-1 && errno==EACCES && closed==1 && !deleted);
 reset();open_error=214;assert(coco_std_rmdir("KEEP")==-1 && !closed && !deleted);
 reset();stat_error=214;assert(coco_std_rmdir("KEEP")==-1 && phase==2 && closed==1 && !deleted);
 reset();close_error=1;assert(coco_std_rmdir("KEEP")==-1 && errno==EIO && closed==1 && !deleted);
 reset();delete_error=214;assert(coco_std_rmdir("KEEP")==-1 && errno==EACCES && closed==1 && deleted==1);
 return 0;
}
'''


class Rmdir(unittest.TestCase):
    def test_legacy_attribute_service_and_failure_propagation(self):
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)
            (out / 'os9.h').write_text(HEADER)
            (out / 'driver.c').write_text(DRIVER.replace('@SOURCE@', str(ROOT / 'runtime/std_os9_fs.c')).replace('@ERROR_SOURCE@', str(ROOT / 'runtime/std_native.c')))
            subprocess.run(['cc', '-O2', '-ffunction-sections', '-fdata-sections', '-Wl,--gc-sections',
                            '-fsanitize=undefined', '-fno-sanitize-recover=all', '-I' + str(out),
                            str(out / 'driver.c'), '-o', str(out / 'probe')], check=True, capture_output=True)
            subprocess.run([str(out / 'probe')], check=True, capture_output=True)
