#include "../types.h"
u32 kernel_run(u16 a,u16 b,u16 c) {
 u8 composite[256];u16 limit=32+a%225,p=2,j,i,count=0,sum=0;
 (void)c;
 for(i=0;i<256;++i) composite[i]=0;
 while(p*p<limit) {if(!composite[p]) {j=p*p;while(j<limit) {composite[j]=1;j+=p;}} ++p;}
 for(i=2;i<limit;++i) if(!composite[i]) {++count;sum=(u16)(sum+i);}
 return ((u32)count<<16)|(sum^b);
}
