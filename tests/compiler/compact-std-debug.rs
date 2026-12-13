//! Application ownership must survive optimization of upstream monomorphizations.
#![no_std]
#![feature(optimize_attribute)]

#[inline(always)]
fn local_generic<T: Copy>(value: T) -> T { value }

#[unsafe(no_mangle)]
pub fn debug_application(mut value: u16, mut count: u16) -> u16 {
    while count != 0 {
        value = local_generic(value.wrapping_mul(3).wrapping_add(count));
        count -= 1;
    }
    value
}

#[unsafe(no_mangle)]
pub fn debug_dependency(values: &[u16], needle: u16) -> usize {
    values.binary_search(&needle).unwrap_or_else(|index| index)
}

// This combination used to create invalid minsize+optnone attributes.
#[unsafe(no_mangle)]
#[optimize(size)]
pub fn debug_explicit_size(value: u16) -> u16 { local_generic(value) }
