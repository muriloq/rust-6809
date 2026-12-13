/* Host-only independent oracle. No SoftFloat code is linked into this DSO. */
#include <stdint.h>
#include <string.h>
#include <fenv.h>
extern __float128 reference_operation(unsigned char,__float128,__float128);
uint8_t reference_f128(uint8_t *out,const uint8_t *a,const uint8_t *b,uint8_t op,uint8_t mode) {
 uint8_t ab[16],bb[16],zb[16],flags=0;int i,raised;
 __float128 x,y,z;fenv_t saved;
 const int modes[4]={FE_TONEAREST,FE_TOWARDZERO,FE_DOWNWARD,FE_UPWARD};
 if(op>3||mode>3)return 0x80;
 for(i=0;i<16;i++) {
#if __BYTE_ORDER__ == __ORDER_LITTLE_ENDIAN__
  ab[15-i]=a[i];bb[15-i]=b[i];
#else
  ab[i]=a[i];bb[i]=b[i];
#endif
 }
 memcpy(&x,ab,16);memcpy(&y,bb,16);
 fegetenv(&saved);fesetround(modes[mode]);feclearexcept(FE_ALL_EXCEPT);
 z=reference_operation(op,x,y);
 raised=fetestexcept(FE_ALL_EXCEPT);fesetenv(&saved);
 if(raised&FE_INEXACT)flags|=1;if(raised&FE_UNDERFLOW)flags|=2;
 if(raised&FE_OVERFLOW)flags|=4;if(raised&FE_DIVBYZERO)flags|=8;if(raised&FE_INVALID)flags|=16;
 memcpy(zb,&z,16);
 for(i=0;i<16;i++) {
#if __BYTE_ORDER__ == __ORDER_LITTLE_ENDIAN__
  out[i]=zb[15-i];
#else
  out[i]=zb[i];
#endif
 }
 /* The port's documented NaN policy is a positive canonical quiet NaN. */
 if((out[0]&0x7f)==0x7f && out[1]==0xff) {
  int nan=0;for(i=2;i<16;i++)nan|=out[i];
  if(nan){memset(out,0,16);out[0]=0x7f;out[1]=0xff;out[2]=0x80;}
 }
 return flags;
}
