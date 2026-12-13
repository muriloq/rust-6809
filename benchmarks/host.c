#include <stdio.h>
#include <stdlib.h>
#include "types.h"
extern u32 kernel_run(u16,u16,u16);
int main(int argc,char **argv) {
 if(argc!=4) return 2;
 printf("%lu\n",(unsigned long)kernel_run((u16)strtoul(argv[1],0,10),(u16)strtoul(argv[2],0,10),(u16)strtoul(argv[3],0,10)));
 return 0;
}
