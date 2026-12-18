[Português](../pt-BR/swap.md) · [English](../en/swap.md)

# Disk-backed storage

Enable `coco-runtime` feature `swap`. It has no graphics dependency and does not allocate a heap. `SwapFile` uses the runtime filesystem; `PageCache` also accepts custom `BackingStore` implementations.

This is explicit storage. Saving a buffer lets your application reuse its RAM; it does not deallocate that buffer or move ordinary Rust objects. File offsets and page numbers are u32 identifiers, not dereferenceable pointers. Encode data explicitly instead of saving Rust pointers or collection headers.

## Whole-buffer save and restore

```rust
use coco_runtime::swap::SwapFile;
fn checkpoint() -> Result<(), coco_runtime::io::Error> {
    let mut swap = SwapFile::create_new("DATA.SWP", 32768)?;
    let mut work = [0x5a; 1024];
    swap.save(0, &work)?;
    work.fill(0); // RAM may now be reused for another task.
    swap.restore(0, &mut work)?;
    assert_eq!(work, [0x5a; 1024]);
    swap.close()
}
```

`create_new` refuses existing names and initializes the entire fixed-size file to zero. Disk-full and I/O failures propagate; failed creation may leave a partial file for the caller to remove. `open` reopens existing data without truncation. `len` reports the file size. `save`/`restore` transfer the entire slice at a byte offset; crossing the end returns `InvalidInput`. `restore` returns `UnexpectedEof` on premature EOF. File access is exclusive to this owner while in use.

Call `flush` when a checkpoint needs committing under the filesystem contract. `close` attempts both flush and close and reports the first error. Files are not automatically deleted. There is no added transaction/journal or power-loss atomicity guarantee. On OS-9 the runtime's flush contract differs from disk synchronization; the new file-backed implementation is currently execution-qualified on Disk BASIC/HDB-DOS.

## A bounded page cache

```rust
use coco_runtime::swap::{SwapFile, PageCache, CacheSlot};
fn cached() -> Result<(), coco_runtime::io::Error> {
    let mut swap = SwapFile::open("DATA.SWP")?;
    let mut ram = [0; 8192];
    let mut slots = [CacheSlot::EMPTY; 32];
    {
        let mut cache = PageCache::<_, 256>::new(&mut swap, &mut ram, &mut slots)?;
        cache.page_mut(100)?[7] = 42;
        assert_eq!(cache.page(100)?[7], 42);
        cache.flush()?;
    }
    swap.close()
}
```

For a 6 KiB data cache use `ram=[0;6144]` and 24 slots. With 256-byte pages, 8 KiB uses 32 slots. Metadata is extra: the current 16-bit target uses six bytes per slot, or 144/192 bytes for those two configurations, plus the cache header. Check `size_of` for another compiler/target. Application examples keep large arrays in BSS instead of placing them on the stack.

The cache uses FIFO replacement. A hit reuses the resident page; a miss loads one complete page. Dirty pages are written before eviction. A live slice borrowed from `page` or `page_mut` prevents another cache call from evicting it. Page size is a const generic from 1 to 32767 bytes; the store size must be a positive multiple, and RAM/slot counts must agree. Invalid page identifiers return `InvalidInput`.

`page_mut` marks a page dirty. `flush` writes all dirty pages and flushes the store. `invalidate` flushes and empties the cache. **Flush before dropping the cache: its drop performs no I/O.** To switch to whole-buffer access, flush and release the cache borrow, then use `SwapFile` directly. Reconstruct the cache afterward so it cannot retain stale pages. A failed write leaves that page dirty for retry; a failed/partial page read invalidates the slot so corrupt data is not exposed as a successful read.

The filesystem bounds the virtual capacity. A logical RS-DOS volume shares its free granules between the executable and swap files; a larger IDE device does not turn one file into an unlimited swap space. The current native file layer caps file size at 156672 bytes, and available space is usually lower. Choose a size that fits the selected virtual volume. No asynchronous disk worker, compression, transparent heap swapping or demand-paged Rust address space is provided.

## Complete program and tests

The [all-RAM example](../../examples/all-ram/src/lib.rs) creates 40 KiB, edits 32 KiB through a cache, saves/restores the whole RAM buffer in the remaining 8 KiB, closes/reopens the file and returns to BASIC. Build it with `--all-ram`; select `--features cache6` for the 6 KiB variant. See [launch commands](all-ram.md).

```sh
CARGO_HOME="$PWD/.tools/cargo" RUSTC="$PWD/.tools/bootstrap/bin/rustc" RUSTDOC="$PWD/.tools/bootstrap/bin/rustdoc" .tools/bootstrap/bin/cargo test --offline --manifest-path crates/coco-runtime/Cargo.toml --features swap
python3 tools/test_all_ram.py --output build/all-ram-check
```

Host tests cover eviction, write/read/flush failure recovery and bounds. A compile-fail doctest rejects keeping a page reference across another mutable cache access. Emulator tests compare every persisted byte independently of the guest readback.

The `large-swap` example feature increases the file to 96 KiB (88 KiB paged data plus an 8 KiB checkpoint), larger than physical RAM. Combine it with `cache6` if desired.

```sh
python3 tools/cargo_coco.py --manifest-path examples/all-ram/Cargo.toml --target decb --all-ram --release --features large-swap --output build/all-ram-large
```
