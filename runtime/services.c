/* Native C ABI bridge: use the selected platform's existing runtime. */
#include <unistd.h>
#include <errno.h>
#ifdef COCO_DECB
#include "decb_fs.h"
#endif
int coco_console_read(int fd,void *bytes,unsigned count){return read(fd,bytes,count);}
int coco_console_write(int fd,const void *bytes,unsigned count){return write(fd,bytes,count);}
int coco_service_errno(void) { return errno; }
int coco_service_read(int fd, void *bytes, unsigned count) {
#ifdef COCO_DECB
 if(fd>=3)return coco_decb_read(fd,bytes,count);
#endif
 return read(fd, bytes, count); }
int coco_service_write(int fd, const void *bytes, unsigned count) {
#ifdef COCO_DECB
 if(fd>=3)return coco_decb_write(fd,bytes,count);
#endif
 return write(fd, bytes, count); }
#ifdef __os9__
#include <fcntl.h>
int coco_service_open(const char *name, int create) {
 return create ? open(name, O_WRONLY|O_CREAT|O_TRUNC, 3) : open(name, O_RDONLY);
}
int coco_service_close(int fd) { return close(fd); }
int coco_service_remove(const char *name) { return unlink(name); }
#endif

#ifdef COCO_DECB
int coco_service_open(const char *path,int create){return coco_decb_open(path,create);}
int coco_service_close(int fd){return coco_decb_close(fd);}
int coco_service_remove(const char *path){return coco_decb_remove(path);}
int coco_service_dir_open(const char *path){return coco_decb_dir_open(path);}
int coco_service_dir_next(int fd,char *name){return coco_decb_dir_next(fd,name);}
#endif
#ifdef __os9__
#include <os9.h>
static int directory_error(int error){
 /* Match open/read/close's libc errno convention in the shared archive.
  * std and no_std link this same object; raw OS-9 status APIs stay separate. */
 extern int __os9_errno(int);return __os9_errno(error);
}
int coco_service_dir_open(const char *path){int fd,error=_os_open(path,OS9_READ|OS9_DIR,&fd);if(error)return directory_error(error);return fd;}
int coco_service_dir_next(int fd,char *name){
 unsigned char entry[32];int done=0,n,i,error;
 for(;;){done=0;while(done<32){n=32-done;error=_os_read(fd,entry+done,&n);if(error){if(error==OS9_E_EOF&&!done)return 0;return directory_error(error);}if(!n){if(done){errno=EIO;return -1;}return 0;}done+=n;}
 if(!entry[0])continue;
 for(i=0;i<29;i++){name[i]=entry[i]&127;if(entry[i]&128){name[i+1]=0;break;}}
 if(i==29){errno=EIO;return -1;}
 if(name[0]=='.'&&(!name[1]||(name[1]=='.'&&!name[2])))continue;
 return 1;
 }
}
_Noreturn void coco_service_exit(int status){_exit(status);}
#endif
#if !defined(__os9__) && !defined(COCO_DECB)
_Noreturn void coco_service_exit(int status){(void)status;for(;;){}}
#endif
/* Directory descriptors use the native directory table, separate from RS-DOS
 * extended file descriptions. Never close one through the other namespace. */
#ifdef COCO_DECB
int coco_service_dir_close(int fd){return coco_decb_close(fd);}
#endif
#ifdef __os9__
extern int coco_std_close(int);
int coco_service_dir_close(int fd){return coco_std_close(fd);}
#endif
