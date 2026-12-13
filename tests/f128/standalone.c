#include "../../runtime/f128.h"
#ifndef QUAD_OP
#error QUAD_OP must name one of add/sub/mul/div
#endif
#define CONCAT2(a,b) a##b
#define CONCAT(a,b) CONCAT2(a,b)
uint8_t quad_operation(uint8_t *z,const uint8_t *a,const uint8_t *b,uint8_t mode) {
 return CONCAT(coco_f128_,QUAD_OP)(z,a,b,mode);
}
