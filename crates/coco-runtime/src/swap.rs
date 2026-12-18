//! PT: Arquivo de troca explícito e cache de páginas sem heap.
//! EN: Explicit swap files and a page cache without heap allocation.
//!
//! PT: Salvar permite reutilizar um buffer; não move alocações ou referências.
//! EN: Saving lets the application reuse a buffer; allocations/references do not move.
//! Call `flush` before releasing a cache or its file. Cache drop performs no I/O.
use crate::{fs::{File,OpenOptions,SeekFrom},io::{Error,Read,Result,Write}};

/// PT: Armazenamento binário de tamanho fixo. EN: Fixed-size binary backing store.
pub trait BackingStore {
    fn len(&self)->u32;
    fn is_empty(&self)->bool{self.len()==0}
    fn read_at(&mut self,offset:u32,out:&mut[u8])->Result<()>;
    fn write_at(&mut self,offset:u32,data:&[u8])->Result<()>;
    fn flush(&mut self)->Result<()>;
}
/// PT: Arquivo exclusivo; tamanho fixo e offsets em bytes.
/// EN: Exclusively owned file; fixed size and byte offsets. No automatic deletion.
pub struct SwapFile { file:File,bytes:u32 }
impl SwapFile {
    /// PT: Cria somente se não existir e preenche com zeros; disco cheio retorna erro.
    /// EN: Create only if absent and initialize to zero; disk-full errors propagate.
    /// A failed creation may leave a partial file, which the caller can remove.
    pub fn create_new(path:&str,bytes:u32)->Result<Self>{
        if bytes==0{return Err(Error::InvalidInput);}
        let mut file=OpenOptions::new().read(true).write(true).create_new(true).open(path)?;
        let zeros=[0;256];let mut left=bytes;
        while left!=0{let n=left.min(256)as usize;file.write_all(&zeros[..n])?;left-=n as u32;}
        file.flush()?;Ok(Self{file,bytes})
    }
    /// PT: Reabre um arquivo existente sem truncar. EN: Reopen an existing file without truncation.
    pub fn open(path:&str)->Result<Self>{
        let file=OpenOptions::new().read(true).write(true).open(path)?;
        let bytes=u32::try_from(file.metadata()?.len()).map_err(|_|Error::TooLarge)?;
        if bytes==0{return Err(Error::InvalidInput);}Ok(Self{file,bytes})
    }
    pub fn len(&self)->u32{self.bytes}
    pub fn is_empty(&self)->bool{self.bytes==0}
    fn bounds(&self,offset:u32,len:usize)->Result<()>{
        let len=u32::try_from(len).map_err(|_|Error::TooLarge)?;
        if offset.checked_add(len).is_none_or(|end|end>self.bytes){Err(Error::InvalidInput)}else{Ok(())}
    }
    /// PT: Salva o buffer inteiro no offset sem alterar seu tamanho.
    /// EN: Save the whole buffer at the byte offset without resizing the store.
    pub fn save(&mut self,offset:u32,data:&[u8])->Result<()>{
        self.bounds(offset,data.len())?;self.file.seek(SeekFrom::Start(offset as u64))?;self.file.write_all(data)
    }
    /// PT: Restaura exatamente o tamanho do buffer. EN: Restore exactly the buffer's length.
    pub fn restore(&mut self,offset:u32,out:&mut[u8])->Result<()>{
        self.bounds(offset,out.len())?;self.file.seek(SeekFrom::Start(offset as u64))?;self.file.read_exact(out)
    }
    /// PT: Confirma escritas pelo contrato do filesystem. EN: Commit writes under the filesystem's flush contract.
    pub fn flush(&mut self)->Result<()>{self.file.flush()}
    /// PT: Tenta flush e fechamento, retornando o primeiro erro.
    /// EN: Attempt both flush and close, returning the first error.
    pub fn close(mut self)->Result<()>{let flushed=self.flush();let closed=self.file.close();flushed.and(closed)}
}
impl BackingStore for SwapFile {
    fn len(&self)->u32{self.bytes}
    fn read_at(&mut self,offset:u32,out:&mut[u8])->Result<()>{self.restore(offset,out)}
    fn write_at(&mut self,offset:u32,data:&[u8])->Result<()>{self.save(offset,data)}
    fn flush(&mut self)->Result<()>{SwapFile::flush(self)}
}
/// PT: Metadados de uma posição do cache; fornecidos pelo chamador.
/// EN: Metadata for one cache slot, supplied by the caller.
#[derive(Clone,Copy)]
pub struct CacheSlot { page:u32,valid:bool,dirty:bool }
impl CacheSlot { pub const EMPTY:Self=Self{page:0,valid:false,dirty:false}; }
/// PT: Cache FIFO de páginas; offsets virtuais u32 não são ponteiros Rust.
/// EN: FIFO page cache; u32 virtual offsets are not Rust pointers.
/// The store size must be a multiple of PAGE_BYTES. Cache storage and metadata
/// are caller-owned. A borrowed page prevents another cache access until released.
/// Flush explicitly before dropping: dropping does not write dirty pages.
///
/// PT: Uma página emprestada impede trocá-la. EN: A borrowed page cannot be evicted.
/// ```compile_fail
/// use coco_runtime::swap::{BackingStore,PageCache};
/// fn invalid<S:BackingStore>(cache:&mut PageCache<'_, '_, S,256>){
///     let page=cache.page(0).unwrap();
///     let _other=cache.page_mut(1).unwrap();
///     assert_eq!(page[0],0);
/// }
/// ```
#[must_use="flush dirty pages before releasing the cache"]
pub struct PageCache<'a,'s,S:BackingStore,const PAGE_BYTES:usize>{
    store:&'s mut S,bytes:&'a mut[u8],slots:&'a mut[CacheSlot],next:usize,pages:u32,
}
impl<'a,'s,S:BackingStore,const PAGE_BYTES:usize> PageCache<'a,'s,S,PAGE_BYTES>{
    /// PT: Inicializa metadados; não aloca nem lê o arquivo.
    /// EN: Initialize metadata without allocation or backing-store reads.
    pub fn new(store:&'s mut S,bytes:&'a mut[u8],slots:&'a mut[CacheSlot])->Result<Self>{
        if PAGE_BYTES==0||PAGE_BYTES>32767||bytes.is_empty()||bytes.len()%PAGE_BYTES!=0||bytes.len()/PAGE_BYTES!=slots.len()||store.is_empty()||store.len()%PAGE_BYTES as u32!=0{return Err(Error::InvalidInput);}
        slots.fill(CacheSlot::EMPTY);let pages=store.len()/PAGE_BYTES as u32;
        Ok(Self{store,bytes,slots,next:0,pages})
    }
    pub fn page_count(&self)->u32{self.pages}
    pub fn capacity_pages(&self)->usize{self.slots.len()}
    fn writeback(&mut self,index:usize)->Result<()>{
        let slot=self.slots[index];
        if slot.valid&&slot.dirty{
            self.store.write_at(slot.page*PAGE_BYTES as u32,&self.bytes[index*PAGE_BYTES..(index+1)*PAGE_BYTES])?;
            self.slots[index].dirty=false;
        }Ok(())
    }
    fn load(&mut self,page:u32)->Result<usize>{
        if page>=self.pages{return Err(Error::InvalidInput);}
        if let Some(index)=self.slots.iter().position(|slot|slot.valid&&slot.page==page){return Ok(index);}
        let index=self.slots.iter().position(|slot|!slot.valid).unwrap_or(self.next);
        self.writeback(index)?;
        // A short/failed read may overwrite the destination. Never expose it
        // as the old page or as a successfully loaded new page.
        self.slots[index]=CacheSlot::EMPTY;
        self.store.read_at(page*PAGE_BYTES as u32,&mut self.bytes[index*PAGE_BYTES..(index+1)*PAGE_BYTES])?;
        self.slots[index]=CacheSlot{page,valid:true,dirty:false};self.next=(index+1)%self.slots.len();Ok(index)
    }
    /// PT: Lê uma página, carregando-a se necessário. EN: Read a page, loading it on a miss.
    pub fn page(&mut self,page:u32)->Result<&[u8]>{let i=self.load(page)?;Ok(&self.bytes[i*PAGE_BYTES..(i+1)*PAGE_BYTES])}
    /// PT: Empresta página mutável e marca como suja. EN: Borrow a mutable page and mark it dirty.
    pub fn page_mut(&mut self,page:u32)->Result<&mut[u8]>{let i=self.load(page)?;self.slots[i].dirty=true;Ok(&mut self.bytes[i*PAGE_BYTES..(i+1)*PAGE_BYTES])}
    /// PT: Escreve páginas sujas e confirma o armazenamento; permite repetir após erro.
    /// EN: Write dirty pages and flush the store; retry is possible after an error.
    pub fn flush(&mut self)->Result<()>{for i in 0..self.slots.len(){self.writeback(i)?;}self.store.flush()}
    /// PT: Confirma e invalida o cache antes de acessar dados pelo arquivo diretamente.
    /// EN: Flush and invalidate before accessing the backing file directly.
    pub fn invalidate(&mut self)->Result<()>{self.flush()?;self.slots.fill(CacheSlot::EMPTY);self.next=0;Ok(())}
}
