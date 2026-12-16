use core::sync::atomic::{compiler_fence, fence, AtomicPtr, AtomicU8, AtomicU16, Ordering};

#[inline(always)]
fn push(digest: &mut u32, value: u32) {
    *digest = digest.wrapping_mul(33).wrapping_add(value);
}

#[inline(never)]
fn byte_ops(a: u8, b: u8, c: u8, digest: &mut u32) {
    let x = AtomicU8::new(a);
    push(digest, x.load(Ordering::SeqCst) as u32);
    x.store(b, Ordering::SeqCst);
    push(digest, x.swap(c, Ordering::SeqCst) as u32);
    push(digest, x.fetch_add(1, Ordering::SeqCst) as u32);
    push(digest, x.fetch_sub(2, Ordering::SeqCst) as u32);
    push(digest, x.fetch_and(0xf3, Ordering::SeqCst) as u32);
    push(digest, x.fetch_or(0x28, Ordering::SeqCst) as u32);
    push(digest, x.fetch_xor(0x55, Ordering::SeqCst) as u32);
    push(digest, x.fetch_nand(0x0f, Ordering::SeqCst) as u32);
    let current = x.load(Ordering::SeqCst);
    let success = match x.compare_exchange(current, b, Ordering::SeqCst, Ordering::SeqCst) {
        Ok(old) | Err(old) => old,
    };
    push(digest, success as u32);
    let failure = match x.compare_exchange(b ^ 1, a, Ordering::SeqCst, Ordering::SeqCst) {
        Ok(old) | Err(old) => old,
    };
    push(digest, failure as u32);
}

#[inline(never)]
fn word_ops(a: u16, b: u16, c: u16, digest: &mut u32) {
    let x = AtomicU16::new(a);
    push(digest, x.load(Ordering::SeqCst) as u32);
    x.store(b, Ordering::SeqCst);
    push(digest, x.swap(c, Ordering::SeqCst) as u32);
    push(digest, x.fetch_add(0x0101, Ordering::SeqCst) as u32);
    push(digest, x.fetch_sub(0x0203, Ordering::SeqCst) as u32);
    push(digest, x.fetch_and(0xf3f3, Ordering::SeqCst) as u32);
    push(digest, x.fetch_or(0x2828, Ordering::SeqCst) as u32);
    push(digest, x.fetch_xor(0x5555, Ordering::SeqCst) as u32);
    push(digest, x.fetch_nand(0x0f0f, Ordering::SeqCst) as u32);
    let current = x.load(Ordering::SeqCst);
    let success = match x.compare_exchange(current, b, Ordering::SeqCst, Ordering::SeqCst) {
        Ok(old) | Err(old) => old,
    };
    push(digest, success as u32);
    let failure = match x.compare_exchange(b ^ 1, a, Ordering::SeqCst, Ordering::SeqCst) {
        Ok(old) | Err(old) => old,
    };
    push(digest, failure as u32);
}

pub fn run(a: u16, b: u16, c: u16) -> u32 {
    let mut digest = 0;
    fence(Ordering::SeqCst);
    byte_ops(a as u8, b as u8, c as u8, &mut digest);
    compiler_fence(Ordering::SeqCst);
    word_ops(a, b, c, &mut digest);
    fence(Ordering::SeqCst);
    let mut left = a as u8;
    let mut right = b as u8;
    let left_ptr = &mut left as *mut u8;
    let right_ptr = &mut right as *mut u8;
    let pointer = AtomicPtr::new(left_ptr);
    push(&mut digest, (pointer.load(Ordering::SeqCst) == left_ptr) as u32);
    push(&mut digest, (pointer.swap(right_ptr, Ordering::SeqCst) == left_ptr) as u32);
    let exchanged = pointer.compare_exchange(right_ptr, left_ptr, Ordering::SeqCst, Ordering::SeqCst);
    push(&mut digest, exchanged.is_ok() as u32);
    push(&mut digest, (pointer.load(Ordering::SeqCst) == left_ptr) as u32);
    digest
}
