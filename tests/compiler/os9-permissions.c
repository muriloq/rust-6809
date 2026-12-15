#include <assert.h>
#include <errno.h>
#include <string.h>
#define OS9_WRITE 2
#define OS9_PWRITE 16
#define OS9_SS_FD 15
struct n9_xu { unsigned char path,fn; unsigned long pos; };
static unsigned char attrs;
static int attribute_error,ignore_fd,fd_calls,attribute_calls;
static int __os9_errno(int error){errno=error==208?ENOSYS:EACCES;return -1;}
static int n9_getstt_buf(int path,int fn,void *out,int count){assert(path==3&&fn==15&&count==16);for(int i=1;i<16;i++)((unsigned char*)out)[i]=(unsigned char)(i^0xa5);((unsigned char*)out)[0]=attrs;return 0;}
static int n9_setstt_xu(struct n9_xu *request){assert(request->path==3&&request->fn==28);attribute_calls++;if(attribute_error)return attribute_error;attrs=request->pos>>16;return 0;}
static int n9_setstt_buf(int path,int fn,const void *in,int count){assert(path==3&&fn==15&&count==16);fd_calls++;for(int i=1;i<16;i++)assert(((const unsigned char*)in)[i]==(unsigned char)(i^0xa5));if(!ignore_fd)attrs=((const unsigned char*)in)[0];return 0;}
#include "../../runtime/os9_permissions.h"
static void reset(void){attrs=0xff;attribute_error=ignore_fd=fd_calls=attribute_calls=0;errno=0;}
int main(void){
 reset();assert(os9_set_readonly(3,1)==0&&attrs==0xed&&fd_calls==0);assert(os9_set_readonly(3,0)==0&&attrs==0xff);
 reset();attribute_error=208;assert(os9_set_readonly(3,1)==0&&attrs==0xed&&fd_calls==1);assert(os9_set_readonly(3,0)==0&&attrs==0xff&&fd_calls==2);
 reset();attribute_error=208;ignore_fd=1;assert(os9_set_readonly(3,1)==-1&&errno==ENOSYS&&attrs==0xff);
 reset();attribute_error=214;assert(os9_set_readonly(3,1)==-1&&errno==EACCES&&fd_calls==0&&attrs==0xff);
 reset();assert(os9_set_readonly(-1,1)==-1&&errno==EBADF&&attribute_calls==0);assert(os9_set_readonly(256,1)==-1&&errno==EBADF);
}
