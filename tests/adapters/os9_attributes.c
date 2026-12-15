/* Independent native attribute probe, not the Rust Metadata bridge. */
#ifdef __os9__
#include <os9.h>
#include <unistd.h>
int coco_test_attributes(const char *name){
 int fd,error=_os_open(name,OS9_READ,&fd);unsigned char packet[16];
 if(error){error=_os_open(name,OS9_READ|OS9_DIR,&fd);if(error)return 0x100|error;}
 error=n9_getstt_buf(fd,OS9_SS_FD,packet,sizeof packet);close(fd);
 return error?(0x100|error):packet[0];
}
#endif
