/* ROM gates for the optional all-RAM std profile. Buffers passed to firmware
 * are bounced below $8000: RAM above that address disappears when ROM is on.
 * IRQ/FIRQ stay masked until the BASIC-return trampoline restores entry CC.
 */
#include <stdint.h>
#include <string.h>
#include <unistd.h>
#include <errno.h>
#define LOW __attribute__((section(".text.std_bridge"),noinline))
#define DATA __attribute__((section(".data.std_bridge")))
extern volatile unsigned char *std_banked_vars;
extern void coco_decb_transfer(void);
static unsigned char bounce[256] DATA;
#define BARRIER() __asm__ volatile("":::"memory")
#define ROM() do{BARRIER();*(volatile unsigned char *)0xffde=0;BARRIER();}while(0)
#define RAM() do{__asm__ volatile("orcc #$50":::"memory");BARRIER();*(volatile unsigned char *)0xffdf=0;BARRIER();}while(0)
LOW int coco_std_banked_read(int fd,void *out,unsigned count){
 int n;if(!count)return 0;if(count>256)count=256;
 ROM();n=read(fd,bounce,count);RAM();
 if(n>0)memcpy(out,bounce,(unsigned)n);return n;
}
LOW int coco_std_banked_write(int fd,const void *in,unsigned count){
 unsigned done=0;while(done<count){unsigned n=count-done;int actual;if(n>256)n=256;
  memcpy(bounce,(const unsigned char *)in+done,n);ROM();actual=write(fd,bounce,n);RAM();
  if(actual<=0)return done?done:actual;done+=(unsigned)actual;
 }return done;
}
LOW int coco_std_banked_transfer(unsigned op,unsigned drive,unsigned track,unsigned sec,void *buf){
 volatile unsigned char *v=std_banked_vars;unsigned char saved[7];unsigned i,status;
 if(op==3)memcpy(bounce,buf,256);
 for(i=0;i<7;i++)saved[i]=v[i];
 v[0]=op;v[1]=drive;v[2]=track;v[3]=sec;*(void *volatile *)(v+4)=bounce;
 ROM();coco_decb_transfer();RAM();status=v[6];
 for(i=0;i<7;i++)v[i]=saved[i];
 if(status){errno=EIO;return -1;}
 if(op==2)memcpy(buf,bounce,256);return 0;
}
