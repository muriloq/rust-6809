/* Extended result block for a complete binary128 result. Existing cartridge
 * startup, linker, XRoar/GDB adapter and completion protocol are reused.
 */
#include <stdint.h>
extern uint8_t quad_operation(uint8_t *,const uint8_t *,const uint8_t *,uint8_t);
__attribute__((noreturn)) void abort(void);
static volatile uint8_t *const io=(volatile uint8_t *)0x3e00;
/* 1,648 bytes fit below the existing $3500 RAM/stack boundary. This groups
 * calls to reduce debugger traffic; all operand bytes still arrive at runtime.
 */
volatile struct {
 uint8_t before[16],inputs[32][33],between[16],results[32][17],after[16];
} quad_batch;
__attribute__((noinline)) void inputs_ready(void) {__asm__ __volatile__("nop");}
__attribute__((noinline)) void results_ready(void) {__asm__ __volatile__("nop");}
int main(void) {
 uint8_t a[16],b[16],flags,mode;uint16_t i,n,j;
 struct {uint8_t before[8],value[16],after[8];} z;
 for(i=0;i<16;i++) {
  ((volatile uint8_t *)0x3df0)[i]=0xa5;io[0x10+i]=0x5a;
  io[0x70+i]=0xc3;io[0xa0+i]=0x3c;
  quad_batch.before[i]=0xa5;quad_batch.between[i]=0xc3;quad_batch.after[i]=0x3c;
 }
 for(i=0;i<32;i++)for(j=0;j<17;j++)quad_batch.results[i][j]=0xcc;
 io[2]=0;io[3]=0;io[6]=0xff;io[7]=0xff;io[0]=0x68;io[1]=9;
 do {inputs_ready();} while(!(((uint16_t)io[2]<<8)|io[3]));
 n=((uint16_t)io[4]<<8)|io[5];
 if(!n||n>32)abort();
 for(j=0;j<n;j++) {
  io[6]=0;io[7]=(uint8_t)j; /* Exact active vector, retained on a trap/hang. */
  for(i=0;i<8;i++){z.before[i]=0xa5;z.after[i]=0x5a;}
  for(i=0;i<16;i++){a[i]=quad_batch.inputs[j][i];b[i]=quad_batch.inputs[j][16+i];z.value[i]=0xcc;}
  mode=quad_batch.inputs[j][32];flags=quad_operation(z.value,a,b,mode);
  for(i=0;i<8;i++)if(z.before[i]!=0xa5||z.after[i]!=0x5a)abort();
  for(i=0;i<16;i++)quad_batch.results[j][i]=z.value[i];
  quad_batch.results[j][16]=flags;
#ifdef QUAD_NEGATIVE
  if(!j)quad_batch.results[j][15]^=1; /* Isolated oracle/transport control. */
#endif
 }
 io[0xa]=io[2];io[0xb]=io[3];io[0]=0x60;io[1]=13;
 results_ready();return 0;
}
__attribute__((noinline,noreturn)) void native_trap(void) {
 io[0]=0xba;io[1]=0xd0;for(;;){__asm__ __volatile__("nop");}
}
__attribute__((noreturn)) void abort(void) {native_trap();}
__attribute__((noreturn)) void _exit(int code) {(void)code;native_trap();}
