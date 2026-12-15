/* Shared by the native bridge and focused mocked-kernel tests. */
static int os9_set_readonly(int fd,int readonly){
 unsigned char packet[16],wanted;struct n9_xu request;int error;
 if(fd<0||fd>255){errno=EBADF;return -1;}
 error=n9_getstt_buf(fd,OS9_SS_FD,packet,sizeof packet);
 if(error)return __os9_errno(error);
 request.path=(unsigned char)fd;request.fn=0x1c;
 wanted=readonly?(packet[0]&~(OS9_WRITE|OS9_PWRITE)):(packet[0]|OS9_WRITE|OS9_PWRITE);
 request.pos=(unsigned long)wanted<<16;
 error=n9_setstt_xu(&request);
 if(error){
  __os9_errno(error);if(errno!=ENOSYS)return -1;
  /* Older Level I RBF has SS.FD but no SS.Attr. Keep all existing owner,
   * date and directory fields, then verify: some Tandy kernels silently
   * ignore FD.ATT, so a successful SetStt alone is not sufficient. */
  packet[0]=wanted;error=n9_setstt_buf(fd,OS9_SS_FD,packet,sizeof packet);
  if(error)return __os9_errno(error);
 }
 error=n9_getstt_buf(fd,OS9_SS_FD,packet,sizeof packet);
 if(error)return __os9_errno(error);
 if(packet[0]!=wanted){errno=ENOSYS;return -1;}return 0;
}
