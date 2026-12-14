/* Test-only wrapper around rustc's genuine ordinary-main C entry point. */
#include <stdint.h>
#include <fcntl.h>
#include <os9.h>
#include <unistd.h>
extern int __real_main(int,char **);
extern void os9_locations(uint8_t *);
int __wrap_main(int argc,char **argv){
#ifdef OS9_COCO3
 uint8_t locations[30];enum{WIDTH=15};
#else
 uint8_t locations[14];enum{WIDTH=7};
#endif
 int errors=open("/dd/errors",O_WRONLY|O_CREAT|O_TRUNC,3),copy,status,fd;
 unsigned offset=0;
 if(errors<0||close(2)||n9_dup(errors,&copy)||copy!=2||close(errors))return 103;
 os9_locations(locations);
 status=__real_main(argc,argv);
 os9_locations(locations+WIDTH);
 fd=open("/dd/locations",O_WRONLY|O_CREAT|O_TRUNC,3);
 if(fd<0)return 104;
 while(offset<sizeof locations){int n=write(fd,locations+offset,sizeof locations-offset);if(n<=0)return 105;offset+=n;}
 if(close(fd))return 106;
 return status;
}
