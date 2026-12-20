/* Bounded raw DEFLATE (RFC 1951), MIT OR Apache-2.0.
 * No allocator or separate LZ77 window: back-references use the output.
 * The 6809 has 16-bit unsigned int; all arithmetic below fits that width.
 */
#include <stdint.h>
struct packet { const uint8_t *source; uint16_t size; const uint8_t *tail; uint16_t tail_size; uint8_t *output; uint16_t capacity; };
struct bits { const uint8_t *next,*end,*tail,*tail_end; unsigned byte,left,error; };
struct tree { unsigned counts[16]; unsigned *symbols; };
#ifdef __mc6809__
#include <stddef.h>
_Static_assert(sizeof(unsigned)==2 && offsetof(struct bits,left)==10 && offsetof(struct bits,error)==12 && offsetof(struct tree,symbols)==32,"inflate.S layout mismatch");
extern unsigned tiny_inflate_get(struct bits *,unsigned);
#define get tiny_inflate_get
#else
static unsigned get(struct bits *b,unsigned count) {
 unsigned value=0,shift;
 for(shift=0;shift<count;shift++) {
  if(!b->left) {
   if(b->next==b->end && b->tail){b->next=b->tail;b->end=b->tail_end;b->tail=0;}
   if(b->next==b->end){b->error=1;return 0;}b->byte=*b->next++;b->left=8;
  }
  value|=(b->byte&1U)<<shift;b->byte>>=1;b->left--;
 }
 return value;
}
#endif
static int build(struct tree *t,const uint8_t *lengths,unsigned count) {
 unsigned offsets[16],i,total=0,available=1;
 for(i=0;i<16;i++)t->counts[i]=0;
 for(i=0;i<count;i++){if(lengths[i]>15)return -1;t->counts[lengths[i]]++;}
 for(i=1;i<16;i++) {
  available*=2;if(t->counts[i]>available)return -1;available-=t->counts[i];
  offsets[i]=total;total+=t->counts[i];
 }
 if((total>1 && available)||(total==1 && t->counts[1]!=1))return -1;
 for(i=0;i<count;i++)if(lengths[i])t->symbols[offsets[lengths[i]]++]=i;
 return 0;
}
#ifdef __mc6809__
extern int tiny_inflate_symbol(struct bits *,const struct tree *);
#define symbol tiny_inflate_symbol
#else
static int symbol(struct bits *b,const struct tree *t) {
 unsigned code=0,first=0,index=0,length,count;
 for(length=1;length<16;length++) {
  code|=get(b,1);if(b->error)return -1;count=t->counts[length];
  if(code>=first && code-first<count)return t->symbols[index+code-first];
  index+=count;first=(first+count)<<1;code<<=1;
 }
 return -1;
}
#endif
int tiny_inflate(const struct packet *p) {
 struct bits b={p->source,p->source+p->size,p->tail,p->tail+p->tail_size,0,0,0};
 unsigned literal_symbols[288],distance_symbols[32],code_symbols[19];
 struct tree literal={{0},literal_symbols},distance={{0},distance_symbols},codes={{0},code_symbols};
 uint8_t lengths[320];unsigned written=0,last,kind,i;
 do {
  last=get(&b,1);kind=get(&b,2);if(b.error)return -1;
  if(!kind) {
   unsigned count,inverse;b.left=0;count=get(&b,16);inverse=get(&b,16);
   if(b.error||(count^inverse)!=65535U||count>p->capacity-written)return -1;
   while(count--){p->output[written++]=get(&b,8);if(b.error)return -1;}
  }else{
   if(kind==1) {
    for(i=0;i<288;i++)lengths[i]=i<144?8:i<256?9:i<280?7:8;
    if(build(&literal,lengths,288))return -1;
    for(i=0;i<32;i++)lengths[i]=5;
    if(build(&distance,lengths,32))return -1;
   }else if(kind==2){
    static const uint8_t order[19]={16,17,18,0,8,7,9,6,10,5,11,4,12,3,13,2,14,1,15};
    unsigned nl=get(&b,5)+257,nd=get(&b,5)+1,nc=get(&b,4)+4,at=0;
    if(b.error||nl>286)return -1;
    for(i=0;i<19;i++)lengths[i]=0;
    for(i=0;i<nc;i++)lengths[order[i]]=get(&b,3);
    if(b.error||build(&codes,lengths,19))return -1;
    while(at<nl+nd){
     int s=symbol(&b,&codes);unsigned value,count;
     if(s<0)return -1;
     if(s<16){value=s;count=1;}
     else if(s==16){if(!at)return -1;value=lengths[at-1];count=get(&b,2)+3;}
     else if(s==17){value=0;count=get(&b,3)+3;}
     else if(s==18){value=0;count=get(&b,7)+11;}
     else return -1;
     if(b.error||count>nl+nd-at)return -1;
     while(count--)lengths[at++]=value;
    }
    if(!lengths[256]||build(&literal,lengths,nl)||build(&distance,lengths+nl,nd))return -1;
   }else return -1;
   for(;;){
    int s=symbol(&b,&literal);
    if(s<0)return -1;
    if(s<256){if(written==p->capacity)return -1;p->output[written++]=s;}
    else if(s==256)break;
    else if(s<=285){
     unsigned index=s-257,extra,base,count,back;int d;
     if(index<8){base=index+3;extra=0;}
     else if(index==28){base=258;extra=0;}
     else {extra=(index-4)/4;base=((4+(index&3))<<extra)+3;}
     count=base+get(&b,extra);d=symbol(&b,&distance);if(d<0||d>29)return -1;
     extra=d<4?0:d/2-1;base=d<4?d+1:((2+(d&1))<<extra)+1;
     back=base+get(&b,extra);
     if(b.error||!back||back>written||count>p->capacity-written)return -1;
     while(count--){p->output[written]=p->output[written-back];written++;}
    }else return -1;
   }
  }
 }while(!last);
 return b.error||b.next!=b.end||(b.tail && b.tail!=b.tail_end)||written!=p->capacity?-1:0;
}
