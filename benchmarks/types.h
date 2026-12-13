#ifndef RUST6809_BENCH_TYPES_H
#define RUST6809_BENCH_TYPES_H
#ifdef _CMOC_VERSION_
typedef unsigned char u8;
typedef unsigned int u16;
typedef unsigned long u32;
typedef int i16;
typedef long i32;
#else
#include <stdint.h>
typedef uint8_t u8;
typedef uint16_t u16;
typedef uint32_t u32;
typedef int16_t i16;
typedef int32_t i32;
#endif
typedef char benchmark_widths[(sizeof(u8)==1 && sizeof(u16)==2 && sizeof(u32)==4 && sizeof(i32)==4)?1:-1];
#endif
