/* Byte-buffer adapter to Berkeley SoftFloat's portable memory interface.
 * Compile this and SoftFloat with -fno-strict-aliasing (upstream word views).
 * No native C floating-point type or 128-bit integer is used here.
 */
#include "f128.h"
#include "softfloat/platform.h"
#include "softfloat/include/primitiveTypes.h"
#include "softfloat/include/softfloat.h"

static void decode(float128_t *z,const uint8_t *p) {
 uint32_t *w=(uint32_t *)z;
 uint8_t i;
 for(i=0;i<4;i++) {
  uint8_t j=(uint8_t)(i*4);
  w[indexWord(4,3-i)]=((uint32_t)p[j]<<24)|((uint32_t)p[j+1]<<16)|((uint32_t)p[j+2]<<8)|p[j+3];
 }
}
static void encode(uint8_t *p,const float128_t *a) {
 const uint32_t *w=(const uint32_t *)a;
 uint8_t i;
 for(i=0;i<4;i++) {
  uint32_t v=w[indexWord(4,3-i)];uint8_t j=(uint8_t)(i*4);
  p[j]=(uint8_t)(v>>24);p[j+1]=(uint8_t)(v>>16);p[j+2]=(uint8_t)(v>>8);p[j+3]=(uint8_t)v;
 }
}
#define OP(name) \
uint8_t coco_f128_##name(uint8_t *out,const uint8_t *a,const uint8_t *b,uint8_t mode) { \
 float128_t x,y,z;uint_fast8_t old_mode,old_tiny,old_flags,flags; \
 if(mode>3)return 0x80; \
 decode(&x,a);decode(&y,b); \
 old_mode=softfloat_roundingMode;old_tiny=softfloat_detectTininess;old_flags=softfloat_exceptionFlags; \
 softfloat_roundingMode=mode;softfloat_detectTininess=softfloat_tininess_afterRounding;softfloat_exceptionFlags=0; \
 f128M_##name(&x,&y,&z);flags=softfloat_exceptionFlags; \
 softfloat_roundingMode=old_mode;softfloat_detectTininess=old_tiny;softfloat_exceptionFlags=old_flags; \
 encode(out,&z);return (uint8_t)flags; \
} \
void __rust6809_f128_##name(uint8_t *out,const uint8_t *a,const uint8_t *b) { \
 (void)coco_f128_##name(out,a,b,0); \
}
OP(add)
OP(sub)
OP(mul)
OP(div)
#undef OP
