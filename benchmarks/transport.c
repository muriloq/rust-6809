#include "types.h"
extern u32 kernel_run(u16,u16,u16);
extern void inputs_ready(void);
extern void results_ready(void);
extern u16 benchmark_get(u16 address);
extern void benchmark_put(u16 address,u8 value);
static u16 get16(u16 offset) {return benchmark_get((u16)(0x3e00+offset));}
int main(void) {
 u32 result;u16 i;
#ifdef _CMOC_VERSION_
 asm {
  orcc #$50
  clr $ffd6
  clr $ffd8
 }
#else
 __asm__ __volatile__("orcc #0x50\n\tclr 0xffd6\n\tclr 0xffd8");
#endif
 for(i=0;i<16;++i) {benchmark_put(0x3500+i,0xa5);benchmark_put(0x3df0+i,0xa5);benchmark_put(0x3e10+i,0x5a);}
 benchmark_put(0x3e02,0);benchmark_put(0x3e03,0);benchmark_put(0x3e00,0x68);benchmark_put(0x3e01,9);
 do {inputs_ready();} while(get16(2)==0);
 result=kernel_run(get16(4),get16(6),get16(8));
 benchmark_put(0x3e0c,(u8)(result>>24));benchmark_put(0x3e0d,(u8)(result>>16));benchmark_put(0x3e0e,(u8)(result>>8));benchmark_put(0x3e0f,(u8)result);
 benchmark_put(0x3e0a,(u8)(get16(2)>>8));benchmark_put(0x3e0b,(u8)get16(2));benchmark_put(0x3e00,0x60);benchmark_put(0x3e01,13);
 results_ready();
 return 0;
}
#ifndef _CMOC_VERSION_
__attribute__((noreturn)) void abort(void) {for(;;) {__asm__ __volatile__("nop");}}
__attribute__((noreturn)) void _exit(int code) {(void)code;abort();}
#endif
