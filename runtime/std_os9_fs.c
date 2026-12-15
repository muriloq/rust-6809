/* OS-9 std descriptor bridge. Kernel paths, positions and duplication are real
 * OS services; no Disk BASIC filename or drive translation is performed. */
#include <errno.h>
#include <fcntl.h>
#include <os9.h>
#include <stdio.h>
#include <sys/stat.h>
#include <unistd.h>
extern int __os9_errno(int);
static int fail(int e){errno=e;return -1;}
static unsigned char append_paths[256];
int coco_std_file_size(int,unsigned long *);
int coco_std_seek(int,unsigned long);
int coco_std_tell(int,unsigned long *);
int coco_exit_status;
int coco_std_open(const char *path,int mode){
 int flags;
 if(!(mode&7)||((mode&56)&&!(mode&6))||((mode&20)==20&&!(mode&32)))return fail(EINVAL);
 flags=(mode&1)?((mode&6)?O_RDWR:O_RDONLY):O_WRONLY;
 if(mode&4)flags|=O_APPEND;
 if(mode&8)flags|=O_CREAT;
 if(mode&16)flags|=O_TRUNC;
 if(mode&32)flags|=O_CREAT|O_EXCL;
 {int fd=open(path,flags,OS9_READ|OS9_WRITE|OS9_PREAD|OS9_PWRITE);if(fd>=0)append_paths[fd]=!!(mode&4);return fd;}
}
int coco_std_close(int fd){int result=close(fd);if(!result)append_paths[fd]=0;return result;}
int coco_std_dup(int fd){int out,error=n9_dup(fd,&out);if(error)return __os9_errno(error);append_paths[out]=append_paths[fd];return out;}
int coco_std_read(int fd,void *p,unsigned n){return read(fd,p,n);}
int coco_std_write(int fd,const void *p,unsigned n){
 if(fd<0||fd>255)return fail(EBADF);
 if(n&&append_paths[fd]){unsigned long end;if(coco_std_file_size(fd,&end)||coco_std_seek(fd,end))return -1;}
 return write(fd,p,n);
}
int coco_std_seek(int fd,unsigned long pos){struct n9_xu p={(unsigned char)fd,0,pos};int e;if(fd<0||fd>255)return fail(EBADF);e=n9_seek(&p);return e?__os9_errno(e):0;}
int coco_std_tell(int fd,unsigned long *pos){struct n9_xu p={(unsigned char)fd,OS9_SS_POS,0};int e;if(fd<0||fd>255)return fail(EBADF);e=n9_getstt_xu(&p);if(e)return __os9_errno(e);*pos=p.pos;return 0;}
/* I$Write is unbuffered at the std layer. There is no portable OS-9 fsync
 * service: sync_all must report this rather than claim durable storage. */
int coco_std_sync(int fd){(void)fd;return fail(ENOSYS);}
int coco_std_set_len(int fd,unsigned long size){
 struct n9_xu p={(unsigned char)fd,OS9_SS_SIZE,size};unsigned long old,position;int error;
 if(fd<0||fd>255)return fail(EBADF);
 if(coco_std_file_size(fd,&old))return -1;
 if(size<=old){
  int result,saved;
  /* RBF truncation reuses its path sector buffer. Move to sector zero
   * first so a dirty buffer beyond the new end is flushed under its old
   * sector identity, then restore the caller's original cursor. */
  if(coco_std_tell(fd,&position)||coco_std_seek(fd,0))return -1;
  error=n9_setstt_xu(&p);result=error?__os9_errno(error):0;saved=errno;
  if(coco_std_seek(fd,position)&&!result)return -1;
  errno=saved;return result;
 }
 /* RBF S.SSize does not zero truncated bytes when growing again. Explicit
  * writes preserve Rust's zero-extension contract, even within an old sector. */
 if(coco_std_tell(fd,&position)||coco_std_seek(fd,old))return -1;
 {unsigned char zero[64]={0};
  while(old<size){unsigned count=size-old>64?64:(unsigned)(size-old);int n=write(fd,zero,count);
   if(n<=0){int saved=n<0?errno:EIO;coco_std_seek(fd,position);errno=saved;return -1;}
   old+=n;
  }
 }
 return coco_std_seek(fd,position);
}
int coco_std_file_size(int fd,unsigned long *size){struct n9_xu p={(unsigned char)fd,OS9_SS_SIZE,0};int e;if(fd<0||fd>255)return fail(EBADF);e=n9_getstt_xu(&p);if(e)return __os9_errno(e);*size=p.pos;return 0;}
static int file_info(int fd,unsigned long *size,int *kind){
 unsigned char packet[16];int error=n9_getstt_buf(fd,OS9_SS_FD,packet,sizeof packet);
 if(error)return __os9_errno(error);
 *kind=((packet[0]&OS9_DIR)?2:1)|((packet[0]&(OS9_WRITE|OS9_PWRITE))?0:4);
 *size=((unsigned long)packet[9]<<24)|((unsigned long)packet[10]<<16)|((unsigned long)packet[11]<<8)|packet[12];
 return 0;
}
int coco_std_stat(const char *path,unsigned long *size,int *kind){
 int fd,error=_os_open(path,OS9_READ,&fd),result,saved;
 if(error){error=_os_open(path,OS9_READ|OS9_DIR,&fd);if(error)return __os9_errno(error);}
 result=file_info(fd,size,kind);saved=errno;
 if(close(fd)&&!result)return -1;
 errno=saved;return result;
}
int coco_std_file_kind(int fd,int *kind){unsigned long size;return file_info(fd,&size,kind);}
int coco_std_rename(const char *from,const char *to){return rename(from,to);}
int coco_std_remove(const char *path){return unlink(path);}
int coco_std_is_terminal(int fd){return isatty(fd);}
int coco_std_mkdir(const char *path){return mkdir(path,OS9_READ|OS9_WRITE|OS9_EXEC|OS9_PREAD|OS9_PWRITE|OS9_PEXEC);}
int coco_std_rmdir(const char *path){
 unsigned char packet[16];int fd,error,saved;
 struct n9_xu request;
 error=_os_open(path,OS9_READ|OS9_WRITE|OS9_DIR,&fd);
 if(error)return __os9_errno(error);
 error=n9_getstt_buf(fd,OS9_SS_FD,packet,sizeof packet);
 if(!error){
  /* Tandy Level II SS.FD updates owner/dates, not FD.ATT, even when
   * returning success. SS.Attr ($1c) is the native attribute service;
   * its kernel checks reject nonempty directories and the volume root.
   * n9_xu supplies the new attribute byte in the low byte of X. */
  request.path=(unsigned char)fd;request.fn=0x1c;
  request.pos=(unsigned long)(packet[0]&~OS9_DIR)<<16;
  error=n9_setstt_xu(&request);
 }
 saved=error;
 if(close(fd)&&!error)return -1;
 if(saved)return __os9_errno(saved);
 error=n9_delete(path);return error?__os9_errno(error):0;
}
int coco_std_getcwd(char *p,unsigned n){return getcwd(p,n)?0:-1;}

/* SS.Attr changes only the requested write bits; preserve DIR/SHARE/EXEC and
 * read bits. SS.FD is read-only on Tandy kernels for attribute updates. */
#include "os9_permissions.h"
int coco_std_readonly(int fd,int readonly){return os9_set_readonly(fd,readonly);}

int coco_std_chdir(const char *path){int error=n9_chgdir(path,OS9_READ);return error?__os9_errno(error):0;}
int coco_std_chmod(const char *path,int readonly){
 int fd,error=_os_open(path,OS9_READ,&fd),result,saved;
 if(error){error=_os_open(path,OS9_READ|OS9_DIR,&fd);if(error)return __os9_errno(error);}
 result=coco_std_readonly(fd,readonly);saved=errno;
 if(close(fd)&&!result)return -1;
 errno=saved;return result;
}
