#include "../types.h"
static const u8 check[9]={'1','2','3','4','5','6','7','8','9'};
static u16 update(u16 crc,u8 byte) {
 u16 i;
 crc^=(u16)byte<<8;
 for(i=0;i<8;++i) crc=(u16)((crc<<1)^((crc&0x8000)?0x1021:0));
 return crc;
}
u32 kernel_run(u16 a,u16 b,u16 c) {
 u16 crc=(u16)(0xffff^a),i,n;
 if(!(c&1)) {n=b%10;for(i=0;i<n;++i) crc=update(crc,check[i]);}
 else {n=b%257;for(i=0;i<n;++i) crc=update(crc,(u8)i^(u8)c);}
 return crc;
}
