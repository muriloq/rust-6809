/* Original bounded RS-DOS sequential I/O. 35 tracks, 18x256-byte sectors,
 * 68 granules, flat 8.3 directory. Single process; no BASIC files may be open.
 * Firmware reference: Disk BASIC Unravelled II, FAT and directory definitions,
 * and the documented DSKCON vectors at C004/C006. No BASIC code is copied.
 * Callers serialize operations. Reject shared opens of a file, avoiding stale
 * directory/FAT state. Metadata is committed on close; not crash-atomic.
 */
#include <stdint.h>
#include <string.h>
#include <errno.h>
#include "decb_fs.h"
#define HANDLES 3
struct handle { unsigned char used,write,drive,entry,first,g,sec; unsigned offset; unsigned long pos,size; };
static struct handle handles[HANDLES];
static unsigned char sector[256],fat[256];
#ifndef DECB_FS_TEST
#ifdef COCO_STD_BANKED
extern int coco_std_banked_transfer(unsigned,unsigned,unsigned,unsigned,void *);
#define transfer coco_std_banked_transfer
#else
extern void coco_decb_transfer(void);
__attribute__((noinline)) static int transfer(unsigned op,unsigned drive,unsigned track,unsigned sec,void *buf) {
 volatile unsigned char *v=*(volatile unsigned char **)0xc006;
 unsigned char saved[7];unsigned i,status;
 for(i=0;i<7;i++)saved[i]=v[i];
 v[0]=op;v[1]=drive;v[2]=track;v[3]=sec;
 *(void *volatile *)(v+4)=buf;
 coco_decb_transfer();status=v[6];
 for(i=0;i<7;i++)v[i]=saved[i];
 if(status){errno=EIO;return -1;}return 0;
}
#endif /* COCO_STD_BANKED */
static int basic_idle(unsigned drive) {
 volatile unsigned char *f=(volatile unsigned char *)(0x800+74*drive);
 if(f[0] || f[1]){errno=EBUSY;return -1;}return 0;
}
#else
extern int coco_test_sector(unsigned,unsigned,unsigned,unsigned,void *);
#define transfer coco_test_sector
static int basic_idle(unsigned drive){(void)drive;return 0;}
#endif
static int fail(int error){errno=error;return -1;}
static int name83(const char *p,unsigned char name[11],unsigned *drive) {
 unsigned i=0,n=0,ext=0;memset(name,' ',11);*drive=0;
 while(p[i] && p[i]!=':'){
  unsigned char c=(unsigned char)p[i++];
  if(c=='.'){if(ext || !n)return fail(EINVAL);ext=1;n=0;continue;}
  if(c>='a'&&c<='z')c-=32;
  if(!((c>='A'&&c<='Z')||(c>='0'&&c<='9')||c=='_'||c=='-')||n>=(ext?3:8))return fail(EINVAL);
  name[(ext?8:0)+n++]=c;
 }
 if(!n)return fail(EINVAL);
 if(p[i]==':'){if(p[i+1]<'0'||p[i+1]>'3'||p[i+2])return fail(EINVAL);*drive=p[i+1]-'0';}
 return 0;
}
static int getfat(unsigned drive){if(basic_idle(drive))return -1;return transfer(2,drive,17,2,fat);}
static int putfat(unsigned drive){return transfer(3,drive,17,2,fat);}
static int dirsector(unsigned drive,unsigned entry){return transfer(2,drive,17,3+entry/8,sector);}
static unsigned char *direntry(unsigned entry){return sector+32*(entry%8);}
static int find(unsigned drive,const unsigned char name[11],unsigned *slot) {
 unsigned i;*slot=72;
 for(i=0;i<72;i++){
  unsigned char *e;if(!(i%8)&&dirsector(drive,i))return -1;e=direntry(i);
  if(!e[0]||e[0]==255){if(*slot==72)*slot=i;if(e[0]==255)return 0;continue;}
  if(!memcmp(e,name,11)){*slot=i;return 1;}
 }
 return 0;
}
/* Validate the entire chain before modification; bounded and cycle checked. */
static int chain(unsigned first,unsigned last,unsigned long *size) {
 unsigned char seen[68]={0};unsigned g=first,count=0,v;
 if(last>256)return fail(EIO);
 for(;;){if(g>=68||seen[g])return fail(EIO);seen[g]=1;count++;v=fat[g];
  if(v>=0xc0){if(v>0xc9||v==255||(v==0xc0&&last))return fail(EIO);*size=(unsigned long)(count-1)*2304+(v-0xc0-(last?1:0))*256+last;return 0;}
  g=v;
 }
}
static int release(unsigned first) {
 unsigned g=first,n=0;
 while(g<68 && n++<68){unsigned next=fat[g];fat[g]=255;if(next>=0xc0)return 0;g=next;}
 return fail(EIO);
}
static int busy(unsigned drive,unsigned entry){unsigned i;for(i=0;i<HANDLES;i++)if(handles[i].used&&handles[i].write!=2&&handles[i].drive==drive&&handles[i].entry==entry)return 1;return 0;}
static int freegranule(void){unsigned i;for(i=0;i<68;i++)if(fat[i]==255){fat[i]=0xc0;return i;}return fail(ENOSPC);}
int coco_decb_open(const char *path,int create) {
 unsigned char name[11],entry[32];unsigned drive,slot,index,last;unsigned long size=0;int found,g;
 for(index=0;index<HANDLES&&handles[index].used;index++){ }if(index==HANDLES)return fail(EMFILE);
 if(name83(path,name,&drive)||getfat(drive))return -1;
 found=find(drive,name,&slot);if(found<0)return -1;if(!found&&!create)return fail(ENOENT);
 if(slot>=72)return fail(ENOSPC);if(busy(drive,slot))return fail(EBUSY);
 if(found){memcpy(entry,direntry(slot),32);last=((unsigned)entry[14]<<8)|entry[15];if(chain(entry[13],last,&size))return -1;}
 if(create){
  if(found&&release(entry[13]))return -1;
  g=freegranule();if(g<0)return -1;
  memset(entry,0,32);memcpy(entry,name,11);entry[11]=1;entry[12]=0;entry[13]=g;
  /* FAT first; after any media failure the caller must stop using the disk. */
  if(putfat(drive)||dirsector(drive,slot))return -1;
  memcpy(direntry(slot),entry,32);if(transfer(3,drive,17,3+slot/8,sector))return -1;size=0;
 }
 handles[index].used=1;handles[index].write=!!create;handles[index].drive=drive;
 handles[index].entry=slot;handles[index].first=entry[13];handles[index].size=size;handles[index].pos=0;handles[index].g=entry[13];handles[index].sec=0;handles[index].offset=0;
 return 3+index;
}
static struct handle *handle(int fd){
 _Static_assert(HANDLES<=256,"handle index must fit in a byte");
 if(fd<3||fd>=3+HANDLES){errno=EBADF;return 0;}
 /* Range-check before narrowing: this exposes byte-by-byte MUL for indexing. */
 unsigned char index=(unsigned char)(fd-3);
 struct handle *h=handles+index;
 if(!h->used){errno=EBADF;return 0;}
 return h;
}
static int prepare(struct handle *h,int writing) {
 if(h->sec==9){unsigned next=fat[h->g];if(next>=0xc0){int fresh;if(!writing)return fail(EIO);fresh=freegranule();if(fresh<0)return -1;fat[h->g]=(unsigned char)fresh;next=fresh;}if(next>=68)return fail(EIO);h->g=next;h->sec=0;}
 return 0;
}
static void advance(struct handle *h,unsigned n){h->pos+=n;h->offset+=n;if(h->offset==256){h->offset=0;h->sec++;}}
static int data_sector(unsigned op,unsigned drive,unsigned g,unsigned s){unsigned track=g/2;if(track>=17)track++;return transfer(op,drive,track,1+(g%2)*9+s,sector);}
int coco_decb_read(int fd,void *out,unsigned count){
 struct handle *h=handle(fd);unsigned done=0;if(!h)return -1;if(h->write)return fail(EBADF);if(!count)return 0;
 if(getfat(h->drive))return -1;
 while(done<count&&h->pos<h->size){unsigned n=256-h->offset;if(n>count-done)n=count-done;if((unsigned long)n>h->size-h->pos)n=(unsigned)(h->size-h->pos);
  if(prepare(h,0)||data_sector(2,h->drive,h->g,h->sec))return done?(int)done:-1;
  memcpy((unsigned char *)out+done,sector+h->offset,n);done+=n;advance(h,n);
 }return done;
}
int coco_decb_write(int fd,const void *in,unsigned count){
 struct handle *h=handle(fd);unsigned done=0;if(!h)return -1;if(h->write!=1)return fail(EBADF);if(!count)return 0;
 if(getfat(h->drive))return -1;
 while(done<count){unsigned n=256-h->offset;if(n>count-done)n=count-done;
  if(h->pos+n>156672UL)return done?(int)done:fail(ENOSPC);
  if(prepare(h,1))break;
  if(h->offset){if(data_sector(2,h->drive,h->g,h->sec))break;}else memset(sector,0,256);
  memcpy(sector+h->offset,(const unsigned char *)in+done,n);
  if(data_sector(3,h->drive,h->g,h->sec))break;
  fat[h->g]=0xc1+h->sec;done+=n;advance(h,n);h->size=h->pos;
 }
 /* Persist each call so other handles see every allocated granule. */
 if(putfat(h->drive))return -1;
 if(!done&&count)return -1;return done;
}
int coco_decb_close(int fd){
 struct handle *h=handle(fd);unsigned char *e;unsigned last;if(!h)return -1;
 if(h->write==1){if(getfat(h->drive)||dirsector(h->drive,h->entry)){h->used=0;return -1;}e=direntry(h->entry);last=h->offset;if(!last&&h->size)last=256;e[14]=last>>8;e[15]=last;if(transfer(3,h->drive,17,3+h->entry/8,sector)){h->used=0;return -1;}}
 h->used=0;return 0;
}
int coco_decb_remove(const char *path){unsigned char name[11];unsigned drive,slot,last;unsigned long size;int found;
 if(name83(path,name,&drive)||getfat(drive))return -1;found=find(drive,name,&slot);if(found<0)return -1;if(!found)return fail(ENOENT);if(busy(drive,slot))return fail(EBUSY);
 last=((unsigned)direntry(slot)[14]<<8)|direntry(slot)[15];if(chain(direntry(slot)[13],last,&size)||release(direntry(slot)[13]))return -1;
 if(putfat(drive)||dirsector(drive,slot))return -1;direntry(slot)[0]=0;return transfer(3,drive,17,3+slot/8,sector);
}
/* Directory handles use a disjoint integer encoding and keep the next physical
 * entry index in the handle. A returned name buffer has room for 128 bytes. */
int coco_decb_dir_open(const char *path){unsigned drive=0,i;if(strcmp(path,".")&&strcmp(path,"/")&&strcmp(path,":")){if(path[0]<'0'||path[0]>'3'||path[1]!=':'||path[2])return fail(EINVAL);drive=path[0]-'0';}if(basic_idle(drive))return -1;
 for(i=0;i<HANDLES&&handles[i].used;i++){ }if(i==HANDLES)return fail(EMFILE);memset(handles+i,0,sizeof handles[i]);handles[i].used=1;handles[i].drive=drive;handles[i].write=2;return i+3;
}
int coco_decb_dir_next(int fd,char *name){struct handle *h=handle(fd);if(!h)return -1;if(h->write!=2)return fail(EBADF);
 while(h->pos<72){unsigned entry=(unsigned)h->pos++,i,n=0;unsigned char *e;if(dirsector(h->drive,entry))return -1;e=direntry(entry);if(e[0]==255){h->pos=72;return 0;}if(!e[0])continue;
  for(i=0;i<8&&e[i]!=' ';i++)name[n++]=e[i];if(e[8]!=' '){name[n++]='.';for(i=8;i<11&&e[i]!=' ';i++)name[n++]=e[i];}name[n]=0;return 1;
 }return 0;
}

#ifdef DECB_FS_TEST
void coco_test_reset(void){memset(handles,0,sizeof handles);}
#endif
