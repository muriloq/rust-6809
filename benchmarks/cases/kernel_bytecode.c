#include "../types.h"
static const u8 program[10]={0,5,1,3,2,7,3,2,4,0};
u32 kernel_run(u16 a,u16 b,u16 c) {
 u16 x=a,y=b,z=a^b,ip=0,step,op,arg,next;
 for(step=0;step<(c&63);++step) {
  op=program[ip*2];arg=program[ip*2+1];next=(ip+1)%5;
  switch(op) {
   case 0:x=(u16)(x+arg);break;
   case 1:y^=(u16)(x+arg);break;
   case 2:x=(u16)((x<<arg)|(x>>(16-arg)));break;
   case 3:if(y&1) next=arg%5;break;
   default:z=(u16)(z+(x^y)+b);next=0;break;
  }
  ip=next;
 }
 return ((u32)(x^z)<<16)|y;
}
