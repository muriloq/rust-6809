/* std's descriptor layer shares the proven RS-DOS sector/FAT implementation.
 * File descriptions have independent cursors; duplicate descriptors share a
 * description. There are no threads, signals or interrupt-context std callers.
 */
#include <unistd.h>
#include "decb_fs.c"
#define SLOTS 9
#define MAXFILE 156672UL
#define R 1
#define W 2
#define APP 4
#define CREATE 8
#define TRUNC 16
#define EXCL 32
struct description{unsigned char refs,kind,mode,file;unsigned long pos;};
struct file_ref{unsigned char refs;int legacy;};
static struct description descriptions[SLOTS]={{1,1,R,0,0},{1,2,W,1,0},{1,2,W,2,0}};
static signed char descriptors[SLOTS]={0,1,2,-1,-1,-1,-1,-1,-1};
static struct file_ref files[HANDLES];
static struct description *description(int fd){if(fd<0||fd>=SLOTS||descriptors[fd]<0){errno=EBADF;return 0;}return descriptions+descriptors[fd];}
static int slot(void){int i;for(i=0;i<SLOTS;i++)if(descriptors[i]<0)return i;return fail(EMFILE);}
static int description_slot(void){int i;for(i=0;i<SLOTS;i++)if(!descriptions[i].refs)return i;return fail(EMFILE);}
static int sync_file(struct handle *h){unsigned char *e;unsigned last;if(!h->write)return 0;if(dirsector(h->drive,h->entry))return -1;e=direntry(h->entry);last=(unsigned)h->size&255;if(!last&&h->size)last=256;e[14]=last>>8;e[15]=last;return transfer(3,h->drive,17,3+h->entry/8,sector);}
static struct handle *file_handle(struct description *d){return handles+files[d->file].legacy-3;}
static int position(struct handle *h,unsigned long pos,int writing){unsigned g=h->first,skip=(unsigned)(pos/2304),n=0;
 if(pos>MAXFILE)return fail(EFBIG);
 while(skip--){unsigned next=fat[g];if(next>=0xc0){int fresh;if(!writing)return fail(EIO);fresh=freegranule();if(fresh<0)return -1;fat[g]=fresh;next=fresh;}if(next>=68||n++>=67)return fail(EIO);g=next;}
 h->g=g;h->sec=(unsigned)(pos%2304)/256;h->offset=(unsigned)pos&255;h->pos=pos;return 0;
}
static int write_at(struct handle *h,const unsigned char *in,unsigned count){unsigned done=0;if(getfat(h->drive))return -1;
 while(done<count){unsigned n=256-((unsigned)h->pos&255);unsigned old;if(n>count-done)n=count-done;if(h->pos+n>MAXFILE){errno=ENOSPC;break;}
  if(position(h,h->pos,1))break;
  old=fat[h->g];
  if(h->offset||h->pos<h->size){if(data_sector(2,h->drive,h->g,h->sec))break;}else memset(sector,0,256);
  memcpy(sector+h->offset,in+done,n);if(data_sector(3,h->drive,h->g,h->sec))break;
  if(old>=0xc0 && old<0xc1+h->sec)fat[h->g]=0xc1+h->sec;
  h->pos+=n;if(h->pos>h->size)h->size=h->pos;done+=n;
 }
 if(putfat(h->drive)||sync_file(h))return -1;
 return done?done:(count?-1:0);
}
static int resize(struct handle *h,unsigned long size){unsigned long saved=h->pos;
 if(size>MAXFILE)return fail(EFBIG);
 if(size>h->size){unsigned char zero[64]={0};h->pos=h->size;while(h->size<size){unsigned n=size-h->size>64?64:(unsigned)(size-h->size);if(write_at(h,zero,n)!=(int)n){h->pos=saved;return -1;}}}
 else if(size<h->size){unsigned g=h->first,n=(unsigned)((size?size-1:0)/2304),next,sectors;
  if(getfat(h->drive))return -1;
  while(n--){if(fat[g]>=68)return fail(EIO);g=fat[g];}
  next=fat[g];if(next<68&&release(next))return -1;
  sectors=size?(unsigned)(((size-1)%2304)/256)+1:0;fat[g]=0xc0+sectors;
  h->size=size;if(putfat(h->drive)||sync_file(h))return -1;
 }
 h->pos=saved;return 0;
}
int coco_std_open(const char *path,int mode){unsigned char name[11];unsigned drive,entry,i;int found,fd,ds,fi=-1,legacy;
 if((mode&(APP|TRUNC))==(APP|TRUNC)&&!(mode&EXCL))return fail(EINVAL);
 if(!(mode&(R|W|APP))||((mode&(CREATE|EXCL|TRUNC))&&!(mode&(W|APP))))return fail(EINVAL);
 if(name83(path,name,&drive)||getfat(drive))return -1;found=find(drive,name,&entry);if(found<0)return -1;
 if(found&&(mode&EXCL))return fail(EEXIST);if(!found&&!(mode&(CREATE|EXCL)))return fail(ENOENT);
 fd=slot();ds=description_slot();if(fd<0||ds<0)return -1;
 if(found)for(i=0;i<HANDLES;i++)if(files[i].refs){struct handle *h=handles+files[i].legacy-3;if(h->drive==drive&&h->entry==entry){fi=i;break;}}
 if(fi<0){for(i=0;i<HANDLES&&files[i].refs;i++);if(i==HANDLES)return fail(EMFILE);fi=i;
  legacy=coco_decb_open(path,!found);if(legacy<0)return -1;files[fi].legacy=legacy;
 }
 if(mode&(W|APP)){struct handle *h=handles+files[fi].legacy-3;h->write=1;if((mode&TRUNC)&&resize(h,0)){
  if(!files[fi].refs){coco_decb_close(files[fi].legacy);}return -1;
 }}
 files[fi].refs++;descriptors[fd]=ds;descriptions[ds].refs=1;descriptions[ds].kind=0;descriptions[ds].mode=mode;descriptions[ds].file=fi;descriptions[ds].pos=0;return fd;
}
int coco_std_close(int fd){struct description *d=description(fd);int result=0;if(!d)return -1;
 descriptors[fd]=-1;if(--d->refs)return 0;
 if(!d->kind){struct file_ref *f=files+d->file;if(!--f->refs){struct handle *h=handles+f->legacy-3;if(sync_file(h))result=-1;h->used=0;}}
 return result;
}
int coco_std_dup(int fd){struct description *d=description(fd);int dest;if(!d)return -1;dest=slot();if(dest<0)return -1;descriptors[dest]=descriptors[fd];d->refs++;return dest;}
int coco_std_read(int fd,void *out,unsigned count){struct description *d=description(fd);struct handle *h;int n,write;
 if(!d)return -1;if(!(d->mode&R))return fail(EBADF);if(!count)return 0;if(d->kind)return read(d->file,out,count);
 h=file_handle(d);if(d->pos>=h->size)return 0;if(getfat(h->drive)||position(h,d->pos,0))return -1;write=h->write;h->write=0;n=coco_decb_read(files[d->file].legacy,out,count);h->write=write;if(n>0)d->pos+=n;return n;
}
int coco_std_write(int fd,const void *in,unsigned count){struct description *d=description(fd);struct handle *h;int n;
 if(!d)return -1;if(!(d->mode&(W|APP)))return fail(EBADF);if(!count)return 0;if(d->kind)return write(d->file,in,count);
 h=file_handle(d);if(d->mode&APP)d->pos=h->size;
 if(d->pos>h->size&&resize(h,d->pos))return -1;
 h->pos=d->pos;n=write_at(h,in,count);if(n>0)d->pos+=n;return n;
}
int coco_std_seek(int fd,unsigned long pos){struct description *d=description(fd);if(!d)return -1;if(d->kind)return fail(ESPIPE);if(pos>MAXFILE)return fail(EFBIG);d->pos=pos;return 0;}
int coco_std_tell(int fd,unsigned long *pos){struct description *d=description(fd);if(!d)return -1;if(d->kind)return fail(ESPIPE);*pos=d->pos;return 0;}
int coco_std_sync(int fd){struct description *d=description(fd);if(!d)return -1;if(d->kind)return 0;return sync_file(file_handle(d));}
int coco_std_set_len(int fd,unsigned long size){struct description *d=description(fd);if(!d)return -1;if(d->kind||!(d->mode&(W|APP)))return fail(EBADF);return resize(file_handle(d),size);}
int coco_std_file_size(int fd,unsigned long *size){struct description *d=description(fd);if(!d)return -1;if(d->kind)return fail(ENOTSUP);*size=file_handle(d)->size;return 0;}
static int root_directory(const char *path){return !strcmp(path,"/")||!strcmp(path,".")||!strcmp(path,":")||(path[0]>='0'&&path[0]<='3'&&path[1]==':'&&!path[2]);}
int coco_std_stat(const char *path,unsigned long *size,int *kind){unsigned char name[11];unsigned drive,slot,i,last;int found;
 if(root_directory(path)){if(getfat(path[0]>='0'&&path[0]<='3'?path[0]-'0':0))return -1;*size=72UL*32;*kind=2;return 0;}
 if(name83(path,name,&drive)||getfat(drive))return -1;found=find(drive,name,&slot);if(found<0)return -1;if(!found)return fail(ENOENT);
 for(i=0;i<HANDLES;i++)if(files[i].refs){struct handle *h=handles+files[i].legacy-3;if(h->drive==drive&&h->entry==slot){*size=h->size;*kind=1;return 0;}}
 last=((unsigned)direntry(slot)[14]<<8)|direntry(slot)[15];if(chain(direntry(slot)[13],last,size))return -1;*kind=1;return 0;
}
int coco_std_rename(const char *from,const char *to){unsigned char a[11],b[11];unsigned da,db,sa,sb;int fa,fb;
 if(name83(from,a,&da)||name83(to,b,&db))return -1;if(da!=db)return fail(EXDEV);
 if(getfat(da))return -1;fa=find(da,a,&sa);if(fa<0)return -1;if(!fa)return fail(ENOENT);if(!memcmp(a,b,11))return 0;if(busy(da,sa))return fail(EBUSY);
 fb=find(da,b,&sb);if(fb<0)return -1;if(fb&&coco_decb_remove(to))return -1;
 if(dirsector(da,sa))return -1;memcpy(direntry(sa),b,11);return transfer(3,da,17,3+sa/8,sector);
}
int coco_std_remove(const char *path){return coco_decb_remove(path);}
int coco_std_is_terminal(int fd){struct description *d=description(fd);return d?d->kind!=0:0;}
#ifdef DECB_FS_TEST
void coco_std_reset(void){unsigned i;coco_test_reset();memset(descriptions,0,sizeof descriptions);memset(files,0,sizeof files);for(i=0;i<SLOTS;i++)descriptors[i]=-1;for(i=0;i<3;i++){descriptors[i]=i;descriptions[i].refs=1;descriptions[i].kind=i?2:1;descriptions[i].mode=i?W:R;descriptions[i].file=i;}}
#endif
