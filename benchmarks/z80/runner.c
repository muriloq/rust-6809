/* Flat 64 KiB, original Z80, no wait states; SDCC 4.0 stack ABI. */
#include <z80ex/z80ex.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static uint8_t ram[65536];
static unsigned writes_outside,peak;
static Z80EX_BYTE read_byte(Z80EX_CONTEXT *c,Z80EX_WORD a,int m,void*u){(void)c;(void)m;(void)u;return ram[a];}
static void write_byte(Z80EX_CONTEXT*c,Z80EX_WORD a,Z80EX_BYTE b,void*u){(void)c;(void)u;if(a<0x8000||a>=0xf000)writes_outside++;ram[a]=b;}
static Z80EX_BYTE port_read(Z80EX_CONTEXT*c,Z80EX_WORD p,void*u){(void)c;(void)p;(void)u;writes_outside++;return 0xff;}
static void port_write(Z80EX_CONTEXT*c,Z80EX_WORD p,Z80EX_BYTE b,void*u){(void)c;(void)p;(void)b;(void)u;writes_outside++;}
static Z80EX_BYTE irq_read(Z80EX_CONTEXT*c,void*u){(void)c;(void)u;return 0xff;}
static void word(unsigned a,unsigned v){ram[a]=v;ram[a+1]=v>>8;}
int main(int argc,char **argv){
 if(argc!=7)return 2;
 FILE*f=fopen(argv[1],"rb");if(!f)return 2;
 if(fread(ram,1,65536,f)!=65536||fgetc(f)!=EOF)return 2;fclose(f);
 unsigned entry=strtoul(argv[2],0,0),a=strtoul(argv[3],0,0),b=strtoul(argv[4],0,0),c=strtoul(argv[5],0,0);
 uint32_t expected=strtoul(argv[6],0,0);
 unsigned sp=0xeff8;word(sp,0xf000);word(sp+2,a);word(sp+4,b);word(sp+6,c);
 memset(ram+0xe000,0xa5,0x800);
 Z80EX_CONTEXT*cpu=z80ex_create(read_byte,0,write_byte,0,port_read,0,port_write,0,irq_read,0);
 z80ex_set_reg(cpu,regHL,0);z80ex_set_reg(cpu,regDE,0);z80ex_set_reg(cpu,regPC,entry);z80ex_set_reg(cpu,regSP,sp);
 uint64_t states=0;peak=sp;unsigned steps=0;
 while(z80ex_get_reg(cpu,regPC)!=0xf000&&states<100000000){
  states+=z80ex_step(cpu);unsigned s=z80ex_get_reg(cpu,regSP);if(s<peak)peak=s;steps++;
 }
 uint32_t actual=((uint32_t)z80ex_get_reg(cpu,regDE)<<16)|z80ex_get_reg(cpu,regHL);
 int complete=z80ex_get_reg(cpu,regPC)==0xf000;
 int guards=1;for(unsigned i=0xe000;i<0xe800;i++)if(ram[i]!=0xa5)guards=0;
 int stack=z80ex_get_reg(cpu,regSP)==sp+2;
 const char*status=!complete?"TIMEOUT":writes_outside||!guards||!stack?"RUNNER_ERROR":actual!=expected?"WRONG_RESULT":"PASS";
 printf("{\"status\":\"%s\",\"actual\":%u,\"expected\":%u,\"tstates\":%llu,\"steps\":%u,\"peak_stack_bytes\":%u,\"stack_restored\":%s,\"guards\":%s,\"illegal_writes_or_io\":%u}\n",status,actual,expected,(unsigned long long)states,steps,sp-peak,stack?"true":"false",guards?"true":"false",writes_outside);
 z80ex_destroy(cpu);return strcmp(status,"PASS")?1:0;
}
