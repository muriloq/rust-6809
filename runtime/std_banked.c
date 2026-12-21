/* ROM gates for the optional all-RAM std profile. Buffers passed to firmware
 * are bounced below $8000: RAM above that address disappears when ROM is on.
 * Enter from all-RAM application context, with the active stack in low RAM.
 * IRQ/FIRQ stay masked until the BASIC-return trampoline restores entry CC.
 * Callers lend valid buffers for the duration of the call. No pointer to an
 * application buffer is passed through to firmware.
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
static volatile unsigned char busy DATA;
#define BARRIER() __asm__ volatile("":::"memory")
#define MASK_IRQS() __asm__ volatile("orcc #$50":::"memory")
#define ROM() do{BARRIER();*(volatile unsigned char *)0xffde=0;BARRIER();}while(0)
#define RAM() do{MASK_IRQS();BARRIER();*(volatile unsigned char *)0xffdf=0;BARRIER();}while(0)

static LOW int claim_bounce(void) {
 MASK_IRQS();
 if(busy){errno=EBUSY;return -1;}
 busy=1;
 BARRIER();
 return 0;
}
static void release_bounce(void) {
 BARRIER();
 busy=0;
}

LOW int coco_std_banked_read(int fd,void *out,unsigned count){
 int n;
 if(!count)return 0;
 if(count>sizeof bounce)count=sizeof bounce;
 if(claim_bounce())return -1;
 ROM();n=read(fd,bounce,count);RAM();
 if(n>0){
  if((unsigned)n>count){errno=EIO;n=-1;}
  else memcpy(out,bounce,(unsigned)n);
 }
 release_bounce();
 return n;
}
LOW int coco_std_banked_write(int fd,const void *in,unsigned count){
 unsigned done=0;
 int actual=0;
 if(count>INT16_MAX)count=INT16_MAX;
 if(!count)return 0;
 if(claim_bounce())return -1;
 while(done<count){
  unsigned n=count-done;
  if(n>sizeof bounce)n=sizeof bounce;
  memcpy(bounce,(const unsigned char *)in+done,n);
  ROM();actual=write(fd,bounce,n);RAM();
  if(actual<=0)break;
  if((unsigned)actual>n){errno=EIO;actual=-1;break;}
  done+=(unsigned)actual;
 }
 release_bounce();
 return done?(int)done:actual;
}
LOW int coco_std_banked_transfer(unsigned op,unsigned drive,unsigned track,unsigned sec,void *buf){
 volatile unsigned char *v=std_banked_vars;
 unsigned char saved[7];
 unsigned i,status;
 /* Both commands borrow a complete sector; reject other firmware commands. */
 if(op!=2&&op!=3){errno=EINVAL;return -1;}
 if(claim_bounce())return -1;
 if(op==3)memcpy(bounce,buf,sizeof bounce);
 for(i=0;i<7;i++)saved[i]=v[i];
 v[0]=op;v[1]=drive;v[2]=track;v[3]=sec;*(void *volatile *)(v+4)=bounce;
 ROM();coco_decb_transfer();RAM();status=v[6];
 for(i=0;i<7;i++)v[i]=saved[i];
 if(!status&&op==2)memcpy(buf,bounce,sizeof bounce);
 release_bounce();
 if(status){errno=EIO;return -1;}
 return 0;
}
