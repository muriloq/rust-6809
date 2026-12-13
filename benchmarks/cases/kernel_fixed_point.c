#include "../types.h"
u32 kernel_run(u16 a,u16 b,u16 c) {
 u16 positions[16],i,step,index; i16 velocities[16]; i32 delta,dt=(c>>3)&31;
 for(i=0;i<16;++i) {positions[i]=(u16)(a+i*257U);velocities[i]=(i16)(u16)(b-i*31U);}
 for(step=0;step<(c&7);++step) for(i=0;i<16;++i) {
  delta=((i32)velocities[i]*dt)/256;
  positions[i]=(u16)(positions[i]+(u16)delta);
 }
 index=((c>>8)&7)*2;
 return ((u32)positions[index]<<16)|positions[index+1];
}
