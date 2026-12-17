#include <stdint.h>
#include <stddef.h>
struct __attribute__((packed)) ApiWire {uint8_t tag;uint32_t value;uint16_t tail;};
_Static_assert(sizeof(struct ApiWire)==7,"wire size");
_Static_assert(offsetof(struct ApiWire,value)==1,"wire value offset");
_Static_assert(offsetof(struct ApiWire,tail)==5,"wire tail offset");
extern struct ApiWire api_wire_roundtrip(struct ApiWire value,uint16_t seed);
uint32_t api_wire_probe(uint16_t a,uint16_t b,uint16_t c){
 struct ApiWire input={(uint8_t)a,((uint32_t)a<<16)|b,c};
 struct ApiWire result=api_wire_roundtrip(input,b);
 uint32_t word=((((uint32_t)a<<16)|b)<<7)|((((uint32_t)a<<16)|b)>>25);
 word+=b;
 if(result.tag!=(uint8_t)(a^b)||result.value!=word||result.tail!=(uint16_t)(c-b))return 0xbad49005UL;
 return result.value^((uint32_t)result.tail<<8)^result.tag;
}
