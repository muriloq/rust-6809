/* Returning all-RAM profile. Only the wrappers and original ROM-call bodies
 * execute while ROM is mapped. User pointers are touched only in RAM mode. */
#include <stdint.h>
#include <string.h>
#define LOW(name) __attribute__((section(".text.coco_banked." #name),noinline))
#define ROM() do{__asm__ volatile("":::"memory");*(volatile uint8_t *)0xffde=0;__asm__ volatile("":::"memory");}while(0)
#define RAM() do{__asm__ volatile("orcc #$50":::"memory");*(volatile uint8_t *)0xffdf=0;__asm__ volatile("":::"memory");}while(0)
extern void coco_rom_basic_putc(uint8_t);
extern uint8_t coco_rom_basic_poll(void);
extern void coco_rom_basic_joysticks(uint8_t *);
extern void coco_rom_basic_fp_from_i16(uint8_t *);
extern int16_t coco_rom_basic_fp_to_i16(const uint8_t *);
extern void coco_rom_basic_fp_binary(uint8_t *);
extern void coco_rom_basic_fp_unary(uint8_t *);
LOW(putc) void coco_basic_putc(uint8_t byte){ROM();coco_rom_basic_putc(byte);RAM();}
LOW(poll) uint8_t coco_basic_poll(void){uint8_t result;ROM();result=coco_rom_basic_poll();RAM();return result;}
LOW(joysticks) void coco_basic_joysticks(uint8_t *p){uint8_t local[5];ROM();coco_rom_basic_joysticks(local);RAM();memcpy(p,local,5);}
LOW(from_i16) void coco_basic_fp_from_i16(uint8_t *p){uint8_t local[7];memcpy(local,p,2);ROM();coco_rom_basic_fp_from_i16(local);RAM();memcpy(p+2,local+2,5);}
LOW(to_i16) int16_t coco_basic_fp_to_i16(const uint8_t *p){int16_t result;uint8_t local[5];memcpy(local,p,5);ROM();result=coco_rom_basic_fp_to_i16(local);RAM();return result;}
LOW(binary) void coco_basic_fp_binary(uint8_t *p){uint8_t local[16];memcpy(local,p,11);ROM();coco_rom_basic_fp_binary(local);RAM();memcpy(p+11,local+11,5);}
LOW(unary) void coco_basic_fp_unary(uint8_t *p){uint8_t local[11];memcpy(local,p,6);ROM();coco_rom_basic_fp_unary(local);RAM();memcpy(p+6,local+6,5);}
#define BYTE(a) (*(volatile uint8_t *)(a))
#define WORD(a) (*(volatile uint16_t *)(a))
LOW(validate) uint16_t coco_banked_basic_validate(uint8_t kind){
 uint16_t result;ROM();
 if(kind==0){
  uint16_t a=WORD(0xa000),b=WORD(0xa002),c=WORD(0xa00a),cursor=WORD(0x88);
  result=a>=0xa000&&a<0xc000&&b>=0xa000&&b<0xc000&&c>=0xa000&&c<0xc000&&BYTE(0x10c)==0x7e&&BYTE(0x10f)==0x7e&&cursor>=0x400&&cursor<0x600;
 }else if(kind==1){
  result=BYTE(0xa001)==0xcb&&BYTE(0xb9c5)==0x5d&&BYTE(0xb9c6)==0x10&&BYTE(0xb9c7)==0x27&&BYTE(0xb4f4)==0x0f&&BYTE(0xb4f5)==6&&BYTE(0xb3ed)==0xbd&&BYTE(0xb3ee)==0xb1&&BYTE(0xb3ef)==0x43&&BYTE(0xbc14)==0x34&&BYTE(0xbc15)==2&&BYTE(0xbc16)==0xec&&BYTE(0xbc17)==1;
 }else{
  result=BYTE(0x8000)=='E'&&BYTE(0x8001)=='X'&&BYTE(0x8257)==0x83&&BYTE(0x8258)==0xb0&&BYTE(0x8259)==0x83&&BYTE(0x825a)==0x78&&BYTE(0x8265)==0x84&&BYTE(0x8266)==0x80&&BYTE(0x83ab)==0x81&&BYTE(0x83ac)==0x49;
 }
 RAM();return result;
}
