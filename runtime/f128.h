/* IEEE binary128 encoded as 16 big-endian bytes, on host and CoCo alike. */
#ifndef RUST6809_F128_H
#define RUST6809_F128_H
#include <stdint.h>
/* Modes: 0 nearest/ties-even, 1 toward zero, 2 toward -inf, 3 toward +inf.
 * Flags: inexact=1, underflow=2, overflow=4, divide-by-zero=8, invalid=16.
 * Tininess is detected after rounding. NaNs are canonical quiet NaNs.
 * Unsupported modes return 0x80 without touching output.
 * Buffers contain 16 accessible bytes; output may overlap either input.
 * This port uses process-local SoftFloat state and is not interrupt-reentrant.
 */
#define COCO_F128_DECL(name) \
 uint8_t coco_f128_##name(uint8_t *,const uint8_t *,const uint8_t *,uint8_t); \
 void __rust6809_f128_##name(uint8_t *,const uint8_t *,const uint8_t *)
COCO_F128_DECL(add);
COCO_F128_DECL(sub);
COCO_F128_DECL(mul);
COCO_F128_DECL(div);
#undef COCO_F128_DECL
#endif
