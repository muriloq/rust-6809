#include <stdint.h>
uint8_t *native_fill(uint8_t *p,uint8_t byte,uint16_t count) {
 uint16_t i;for(i=0;i<count;i++)((volatile uint8_t*)p)[i]=byte^(uint8_t)i;
 return p;
}
