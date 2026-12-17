"""Independent bounded integer/list models for no_std API execution vectors.

Only tests use this module. It neither parses Rust nor generates compiler output.
"""
MASK=65535

def digest(values):
    value=0
    for x in values:value=(value*33+x)&0xffffffff
    return value

def string(a,b,c):
    data=b''
    for r in range(1+(c&3)):
        data+='λé'.encode()+bytes([65+((a+r)&15),97+((b^r)&15)])
    return digest(data)

def btree(a,b,c):
    table={((((a+i*5)&MASK)^b)&15):(((a+i*17)&MASK)^b)for i in range(20)}
    table[c&15]^=c
    other=(c&15)^15;table[other]=(table[other]+b)&MASK
    return digest([(k<<16)|v for k,v in sorted(table.items())if k&1!=c&1])^20

def btree_retain(a,b,c):
    table={((a+i)&255):((a+i*257)&MASK)^b for i in range(8)}
    kept={k:v for k,v in table.items()if (k^v^c)&1==0}
    return digest([(k<<16)|v for k,v in sorted(kept.items())])^len(kept)

def inline_asm(a,b,c):
    total=(a+b)&MASK;shift=c&15
    rotated=((total<<shift)|(total>>(16-shift)))&MASK if shift else total
    return ((rotated^b)<<16)|(a^c)

def deque_heap(a,b,c):
    queue=[((a+i*17)&MASK)^b for i in range(8)]
    queue=queue[3:]+[((b+i)&MASK)^c for i in range(3)]
    queue=[c]+queue[:-1];heap=[x^b for x in queue]
    index=max(range(8),key=lambda i:heap[i]);heap[index]=(heap[index]+(a^c))&MASK
    return digest(sorted(heap,reverse=True))

def iterators(a,b,c):
    values=[((a+i*17)&MASK)^b for i in range(12)];values=values[:min(c&15,12)]
    total=sum((x*257)^c for i,x in enumerate(values)if(i^b)&1==0)&0xffffffff
    for x,y in zip(values,values[::-1]):total=(total*33+(x^y))&0xffffffff
    optional=((a+b)&MASK)if a&1==0 else None
    mapped=optional if optional is not None and optional&1==0 else c
    result=(mapped^a)if b&1==0 else 0x10000|((b+c)&MASK)
    return total^result

def bits_values(a,b,c):
    reverse=int(f'{a:016b}'[::-1],2)
    return [((a+b)&MASK),int(a+b>MASK),(a-b)&MASK,int(a<b),(a*b)&MASK,int(a*b>MASK),reverse,((b&255)<<8)|(b>>8),16-a.bit_length(),16 if b==0 else (b&-b).bit_length()-1,((a<<(c&15))|(a>>(16-(c&15))))&MASK]

def bits(a,b,c):return digest(bits_values(a,b,c))

def memory(a,b,c):
    source=[((a+i*257)&MASK)^b for i in range(8)]
    dest=[0xa55a]+[((a^b)&255)*257]*8+[0x5aa5]
    n=min(c&15,8);dest[1:1+n]=source[:n];length=min(n,7)
    if c&16:dest[1:1+length]=dest[2:2+length]
    else:dest[2:2+length]=dest[1:1+length]
    return digest(dest)

def niches(a,b,c):
    message=[('empty',),('byte',a&255),('word',b),('pair',a,(b<<16)|c)][c&3]
    for i in range(c&7):
        seed=(a+i)&MASK
        if message[0]=='empty':message=('word',seed)
        elif message[0]=='byte':message=('pair',message[1],seed*257)
        elif message[0]=='word':message=('pair',seed,(message[1]<<16)|seed)
        else:message=('word',message[1]^(message[2]&MASK)^seed)
    if message[0]=='empty':value=0
    elif message[0]=='byte':value=0x10000|message[1]
    elif message[0]=='word':value=0x20000|message[1]
    else:value=message[2]^(message[1]<<16)^0x30000
    return value^(a if a else b)^(a if b&1==0 else c)

def uninit_drop(a,b,c):return ((a<<16)|(((b^a)+c)&MASK))^c^4

def packed(a,b,c):
    word=(a<<16)|b;word=(((word<<7)|(word>>25))+b)&0xffffffff
    return word^(((c-b)&MASK)<<8)^((a^b)&255)

def atomic_trace(a,b,c,width):
    mask=(1<<width)-1
    if width==8:
        add,sub,and_mask,or_mask,xor_mask,nand_mask=1,2,0xf3,0x28,0x55,0x0f
    else:
        add,sub,and_mask,or_mask,xor_mask,nand_mask=0x0101,0x0203,0xf3f3,0x2828,0x5555,0x0f0f
    value=a&mask;out=[value]
    value=b&mask;out.append(value)
    value=c&mask
    out.append(value);value=(value+add)&mask
    out.append(value);value=(value-sub)&mask
    out.append(value);value&=and_mask
    out.append(value);value|=or_mask
    out.append(value);value^=xor_mask
    out.append(value);value=(~(value&nand_mask))&mask
    out.append(value) # successful compare_exchange returns the observed value
    out.append(b&mask) # failed compare_exchange returns the value stored by CAS
    return out

def core_atomics(a,b,c):
    values=atomic_trace(a,b,c,8)+atomic_trace(a,b,c,16)+[1,1,1,1]
    return digest(values)

def core_slice_transpose(a,b,c):
    base=a&0x0fff
    values=[base+i*5 for i in range(12)]
    index=(c>>2)%12;key=values[index]
    prefix=sum(values[:index])&0xffffffff
    mode=c&3
    if mode==0:option_value=0
    elif mode==1:option_value=0x10000|key
    elif mode==2:option_value=0x20000|key
    else:option_value=0x10000|(key^b)
    if c&0x10:result_value=0x40000|(key^b)
    elif c&0x20:result_value=0
    else:result_value=0x30000|key
    value=(((index*33+prefix)&0xffffffff)<<0)&0xffffffff
    value=((value<<5)|(value>>27))&0xffffffff
    value^=((key<<16)|index)&0xffffffff
    value=(value*33+option_value)&0xffffffff
    value=((value<<7)|(value>>25))&0xffffffff
    return value^result_value

def vec_mutation_matrix(a,b,c):
    a,b,c=a&255,b&255,c&255
    values=[a,b,c,a^b,c,a]
    values=[(value+(c&3))&255 for value in values if (((value+(c&3))&255)^b)&1==0]
    dedup=[]
    for value in values:
        if not dedup or (dedup[-1]>>1)!=(value>>1):dedup.append(value)
    midpoint=len(dedup)//2
    values=dedup[:midpoint]+dedup[midpoint:]
    removed=values.pop(a%len(values)) if values else 0xff
    result=removed
    for value in values:result=(result*33+value)&0xffffffff
    return result

def btreeset_algebra(a,b,c):
    left=sorted({(a+i*3)&63 for i in range(12)})
    right=sorted({(b+i*5)&63 for i in range(12)})
    def digest32(values):
        result=0
        for value in values:result=(result*33+value)&0xffffffff
        return result
    union=digest32(sorted(set(left)|set(right)))
    intersection=digest32(sorted(set(left)&set(right)))
    counts=(len(left)<<24)|(len(right)<<16)
    return ((union*257)&0xffffffff)^intersection^counts^c

def btreeset_difference(a,b,c):
    left={(a+i*3)&63 for i in range(12)}
    right={(b+i*5)&63 for i in range(12)}
    value=digest(sorted(left-right))
    return value^((len(left)<<24)|(len(right)<<16))^c

def btreeset_symmetric_difference(a,b,c):
    left={(a+i*3)&63 for i in range(12)}
    right={(b+i*5)&63 for i in range(12)}
    value=digest(sorted(left^right))
    return value^((len(left)<<24)|(len(right)<<16))^c

def btreeset_range(a,b,c):
    values=sorted({(a+i*3)&63 for i in range(12)})
    low=c&63;high=min(low+(b&15),64)
    selected=[x for x in values if low<=x<high]
    return digest(selected)^((len(selected)<<24)|(len(values)<<16))^c

def btreeset_retain(a,b,c):
    base=a&7; parity=(b^c)&1
    count=min(c&7,6)
    kept=[base+i for i in range(count) if ((base+i)&1)==parity]
    mask=sum(1<<i for i in range(count) if base+i in kept)
    return mask^((len(kept)<<24)^(a<<8)^b^c)

def btreeset_split_append(a,b,c):
    values=list(range(a&7,(a&7)+((a>>3)&7)))
    split_at=(b^c)&255
    lower=[x for x in values if x<split_at]
    upper=[x for x in values if x>=split_at]
    return len(lower)|(len(upper)<<8)|(int((a&7) in lower)<<16)|(int((a&7)+5 in upper)<<17)|(split_at<<24)

def btreeset_append(a,b,c):
    left=a&31;right=b&31
    merged=set(left+i for i in range((a>>5)&3))|set(right+i for i in range((b>>5)&3))
    return (len(merged)|(0<<8)|(int(left in merged)<<16)|(int(right in merged)<<17))^((c&255)<<24)

def btreeset_remove(a,b,c):
    base=a&7;values=list(range(base,base+min(c&7,6)))
    key=base+(b&3);removed=key in values
    if removed:values.remove(key)
    return len(values)|(int(removed)<<8)|(int(key in values)<<9)|(key<<16)^c

def btreeset_pop_extremes(a,b,c):
    values=list(range(a&7,(a&7)+min(c&7,6)))
    first=values.pop(0) if values else 0xfe
    last=values.pop() if values else 0xfd
    first_some=bool(c&7);last_some=(c&7)>=2
    return (first|(last<<8)|(len(values)<<16)|(int(first_some)<<24)|(int(last_some)<<25))^(a^b)

def btreemap_items(a,b,count=12,base=None):
    base=(a&31) if base is None else base
    return {base+i:((a+i*257)^b)&65535 for i in range(count)}

def btreemap_range(a,b,c):
    items={((a+i*3)&63):((a+i*257)^b)&65535 for i in range(12)};low=c&63;high=min(low+(b&15),64)
    selected=[(k,v)for k,v in sorted(items.items())if low<=k<high]
    value=digest([((k<<16)|v)for k,v in selected])
    return value^((len(selected)<<24)|(len(items)<<16))^c

def btreemap_retain(a,b,c):
    items=btreemap_items(a,b);items={k:v for k,v in items.items()if ((k^(c&255))&1)==(b&1)}
    value=digest([((k<<16)|v)for k,v in sorted(items.items())])
    return value^((len(items)<<24)|((a&31)<<8)|c)

def btreemap_split_off(a,b,c):
    items=btreemap_items(a,b);pivot=c&63
    low={k:v for k,v in items.items()if k<pivot};high={k:v for k,v in items.items()if k>=pivot}
    value=digest([((k<<16)|v)for k,v in sorted({**low,**high}.items())])
    return value^((len(low)<<24)|(len(high)<<16)|(pivot<<8)|c)

def btreemap_append(a,b,c):
    left={((a&31)+i):(((a&255)+i*3)&255)for i in range(4)}
    right={((b&31)+i):(((b&255)+i*5)&255)for i in range(4)}
    left.update(right)
    first=left.get(a&31,255);second=left.get(b&31,255)
    return ((len(left)<<24)|(1<<16)|(first<<8)|second)^c

def btreemap_remove_entry(a,b,c):
    items=btreemap_items(a,b);key=c&63;removed=items.pop(key,None)
    word=0xffffffff if removed is None else (key<<16)|removed
    value=digest([((k<<16)|v)for k,v in sorted(items.items())])
    return value^word^(len(items)<<24)^c

def btreemap_pop_extremes(a,b,c):
    items=btreemap_items(a,b);first=items.pop(min(items));last=items.pop(max(items))
    value=digest([((k<<16)|v)for k,v in sorted(items.items())])
    first_word=((a&31)<<16)|first
    last_word=((a&31)+11)<<16|last
    return value^(((first_word<<3)|(first_word>>29))&0xffffffff)^(((last_word<<11)|(last_word>>21))&0xffffffff)^(len(items)<<24)^c

MODELS=dict(combo_api_string=string,combo_api_btree=btree,combo_api_btree_retain=btree_retain,combo_api_inline_asm=inline_asm,combo_api_deque_heap=deque_heap,combo_api_iterators=iterators,combo_api_intrinsics_bits=bits,combo_api_intrinsics_memory=memory,combo_api_enum_niches=niches,combo_api_uninit_drop=uninit_drop,combo_api_packed_aggregate=packed)

def alloc_dst_tasks(a,b,c):
    mask=65535
    values=[a,b,c,a^b]
    digest=0
    for x in values:digest=(digest*33+x)&0xffffffff
    trait=(c*3+a)&mask
    shift=c&15
    rotate=((a<<shift)|(a>>(16-shift)))&mask if shift else a
    ready=rotate^b
    return digest^((trait<<16)&0xffffffff)^ready^(2<<8)^1

MODELS['combo_api_alloc_dst_tasks']=alloc_dst_tasks
MODELS['core_api_slice_transpose']=core_slice_transpose
MODELS['alloc_api_vec_mutation_matrix']=vec_mutation_matrix
MODELS['alloc_api_btreeset_algebra']=btreeset_algebra
MODELS['alloc_api_btreeset_difference']=btreeset_difference
MODELS['alloc_api_btreeset_symmetric_difference']=btreeset_symmetric_difference
MODELS['alloc_api_btreeset_range']=btreeset_range
MODELS['alloc_api_btreeset_retain']=btreeset_retain
MODELS['alloc_api_btreeset_split_off']=btreeset_split_append
MODELS['alloc_api_btreeset_append']=btreeset_append
MODELS['alloc_api_btreeset_remove']=btreeset_remove
MODELS['alloc_api_btreeset_pop_extremes']=btreeset_pop_extremes
MODELS.update(alloc_api_btreemap_range=btreemap_range,alloc_api_btreemap_retain=btreemap_retain,alloc_api_btreemap_split_off=btreemap_split_off,alloc_api_btreemap_append=btreemap_append,alloc_api_btreemap_remove_entry=btreemap_remove_entry,alloc_api_btreemap_pop_extremes=btreemap_pop_extremes)

def btreemap_append_large(a,b,salt):
    value=0x811c9dc5
    for key in range(128):
        index=key//2
        item=((a+index*257)&MASK if key%2==0 else (b+index*521)&MASK)^salt
        value=((value*0x01000193)&0xffffffff)^((key<<16)|item)
    return value

MODELS['alloc_api_btreemap_append_large_os9']=btreemap_append_large
MODELS['combo_api_core_atomics']=core_atomics
