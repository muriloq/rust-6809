#include "../types.h"
u32 kernel_run(u16 a,u16 b,u16 c) {
 u16 data[16],n=b%17,state=a,i,j,key,index;
 for(i=0;i<16;++i) data[i]=0xdead;
 for(i=0;i<n;++i) {
  state=(u16)(state*25173U+13849U);
  switch(c&3) {case 0:data[i]=state;break;case 1:data[i]=i;break;case 2:data[i]=n-i;break;default:data[i]=state&3;break;}
 }
 for(i=1;i<n;++i) {key=data[i];j=i;while(j>0&&data[j-1]>key) {data[j]=data[j-1];--j;} data[j]=key;}
 index=((c>>4)&7)*2;
 return ((u32)data[index]<<16)|data[index+1];
}
