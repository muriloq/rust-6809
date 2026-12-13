#include "types.h"
#ifdef _CMOC_VERSION_
void inputs_ready(void) {asm { nop }}
void results_ready(void) {asm { nop }}
/* CMOC explicitly does not implement volatile. Keep debugger I/O in opaque
 * assembly routines in a separate translation unit. Nothing here is timed. */
u16 benchmark_get(u16 address) {
 u16 value;
 asm {
  ldx :address
  ldd ,x
  std :value
 }
 return value;
}
void benchmark_put(u16 address,u8 value) {
 asm {
  ldx :address
  ldb :value
  stb ,x
 }
}
#else
__attribute__((noinline)) void inputs_ready(void) {__asm__ __volatile__("nop");}
__attribute__((noinline)) void results_ready(void) {__asm__ __volatile__("nop");}
u16 benchmark_get(u16 address) {
 volatile u8 *p=(volatile u8*)(uintptr_t)address;
 return ((u16)p[0]<<8)|p[1];
}
void benchmark_put(u16 address,u8 value) {*(volatile u8*)(uintptr_t)address=value;}
#endif
