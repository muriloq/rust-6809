#![no_std]
#![allow(dead_code)]
mod private {
    pub struct Widget;
    impl Widget {
        pub fn visible(&self) {}
        fn secret(&self) {}
    }
}
pub use private::Widget as Alias;
pub trait IteratorFactory {
    fn values(&self) -> impl Iterator<Item = u8>;
}
#[cfg(any())]
pub fn disabled() {}
#[cfg_attr(all(), allow(dead_code))]
pub fn ordinary_attribute() {}
#[cfg_attr(all(), cfg(any()))]
pub fn conditional_attribute() {}
#[doc(hidden)]
pub fn hidden() {}
fn private_function() {}
macro_rules! generate { () => {pub fn generated() {}}; }
generate!();
#[macro_export]
macro_rules! env { () => { 0u8 }; }
#[cfg(any())]
pub mod env {}
pub mod cycle { pub use crate::cycle as again; }
