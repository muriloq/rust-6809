/* Independent C callers/callees, separately compiled without LTO. */
#include <stdint.h>
struct Triple {uint8_t x,y,z;};
uint32_t combinations_many(uint8_t a,uint16_t b,uint32_t c,const uint16_t *p,struct Triple t,uint8_t d,uint32_t e,uint16_t f,uint8_t g,uint16_t h) {
 uint32_t x=(uint32_t)a + ((uint32_t)b<<8) + c;
 x^=((uint32_t)*p<<16)|f;
 x+=((uint32_t)t.x<<24)|((uint32_t)t.y<<16)|((uint32_t)t.z<<8)|d;
 return (x^e)+g+h;
}
#ifndef __mc6809__
uint16_t combinations_words(uint16_t a,uint16_t b,uint16_t c,uint16_t d,uint16_t e,uint16_t f,uint16_t g,uint16_t h,uint8_t *witness) {
 *witness=(uint8_t)(d!=(uint16_t)(a^b)||e!=(uint16_t)(b^c)||f!=(uint16_t)(a^c)||g!=(uint16_t)(a+c)||h!=(uint16_t)(b-c));
 return a^b^c^d^e^f^g^h;
}
#endif
struct Tail {uint8_t data[5];};
struct A1 {uint8_t data[1];};
extern struct A1 combinations_a1(struct A1,uint8_t);
struct A2 {uint8_t data[2];};
extern struct A2 combinations_a2(struct A2,uint8_t);
struct A3 {uint8_t data[3];};
extern struct A3 combinations_a3(struct A3,uint8_t);
struct A4 {uint8_t data[4];};
extern struct A4 combinations_a4(struct A4,uint8_t);
struct A5 {uint8_t data[5];};
extern struct A5 combinations_a5(struct A5,uint8_t);
struct A7 {uint8_t data[7];};
extern struct A7 combinations_a7(struct A7,uint8_t);
struct A8 {uint8_t data[8];};
extern struct A8 combinations_a8(struct A8,uint8_t);
struct A9 {uint8_t head[4];struct Tail tail;};
extern struct A9 combinations_a9(struct A9,uint8_t);
uint32_t combinations_aggregates(uint16_t a,uint16_t b,uint16_t c) {
 uint16_t i;uint8_t seed=(uint8_t)b;
 switch(c&7) {
 case 0: {struct A1 value,result;uint8_t *bytes=(uint8_t*)&value,*out;
 for(i=0;i<1;++i) bytes[i]=(uint8_t)(a+i*29);
 result=combinations_a1(value,seed);out=(uint8_t*)&result;
 for(i=0;i<1;++i) if(out[i]!=(uint8_t)(((uint8_t)(a+i*29)+seed)^(uint8_t)(i*17))) return 0xbadc0000UL|i;
 return ((uint32_t)1<<16)|0x600d;}
 case 1: {struct A2 value,result;uint8_t *bytes=(uint8_t*)&value,*out;
 for(i=0;i<2;++i) bytes[i]=(uint8_t)(a+i*29);
 result=combinations_a2(value,seed);out=(uint8_t*)&result;
 for(i=0;i<2;++i) if(out[i]!=(uint8_t)(((uint8_t)(a+i*29)+seed)^(uint8_t)(i*17))) return 0xbadc0000UL|i;
 return ((uint32_t)2<<16)|0x600d;}
 case 2: {struct A3 value,result;uint8_t *bytes=(uint8_t*)&value,*out;
 for(i=0;i<3;++i) bytes[i]=(uint8_t)(a+i*29);
 result=combinations_a3(value,seed);out=(uint8_t*)&result;
 for(i=0;i<3;++i) if(out[i]!=(uint8_t)(((uint8_t)(a+i*29)+seed)^(uint8_t)(i*17))) return 0xbadc0000UL|i;
 return ((uint32_t)3<<16)|0x600d;}
 case 3: {struct A4 value,result;uint8_t *bytes=(uint8_t*)&value,*out;
 for(i=0;i<4;++i) bytes[i]=(uint8_t)(a+i*29);
 result=combinations_a4(value,seed);out=(uint8_t*)&result;
 for(i=0;i<4;++i) if(out[i]!=(uint8_t)(((uint8_t)(a+i*29)+seed)^(uint8_t)(i*17))) return 0xbadc0000UL|i;
 return ((uint32_t)4<<16)|0x600d;}
 case 4: {struct A5 value,result;uint8_t *bytes=(uint8_t*)&value,*out;
 for(i=0;i<5;++i) bytes[i]=(uint8_t)(a+i*29);
 result=combinations_a5(value,seed);out=(uint8_t*)&result;
 for(i=0;i<5;++i) if(out[i]!=(uint8_t)(((uint8_t)(a+i*29)+seed)^(uint8_t)(i*17))) return 0xbadc0000UL|i;
 return ((uint32_t)5<<16)|0x600d;}
 case 5: {struct A7 value,result;uint8_t *bytes=(uint8_t*)&value,*out;
 for(i=0;i<7;++i) bytes[i]=(uint8_t)(a+i*29);
 result=combinations_a7(value,seed);out=(uint8_t*)&result;
 for(i=0;i<7;++i) if(out[i]!=(uint8_t)(((uint8_t)(a+i*29)+seed)^(uint8_t)(i*17))) return 0xbadc0000UL|i;
 return ((uint32_t)7<<16)|0x600d;}
 case 6: {struct A8 value,result;uint8_t *bytes=(uint8_t*)&value,*out;
 for(i=0;i<8;++i) bytes[i]=(uint8_t)(a+i*29);
 result=combinations_a8(value,seed);out=(uint8_t*)&result;
 for(i=0;i<8;++i) if(out[i]!=(uint8_t)(((uint8_t)(a+i*29)+seed)^(uint8_t)(i*17))) return 0xbadc0000UL|i;
 return ((uint32_t)8<<16)|0x600d;}
 case 7: {struct A9 value,result;uint8_t *bytes=(uint8_t*)&value,*out;
 for(i=0;i<9;++i) bytes[i]=(uint8_t)(a+i*29);
 result=combinations_a9(value,seed);out=(uint8_t*)&result;
 for(i=0;i<9;++i) if(out[i]!=(uint8_t)(((uint8_t)(a+i*29)+seed)^(uint8_t)(i*17))) return 0xbadc0000UL|i;
 return ((uint32_t)9<<16)|0x600d;}
 }
 return 0xbadfffffUL;
}
