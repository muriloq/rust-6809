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
pub struct Fields { pub visible: u16, secret: u8 }
pub struct Tuple(pub u8, u8);
pub type FieldAlias = Fields;
impl Fields { pub fn get(&self)->u16 { self.visible } }
pub enum Payload { Named { code:u8 }, Tuple(u16), #[doc(hidden)] Hidden{secret:u8}, #[cfg(any())] Disabled{secret:u8} }

pub fn bounded<T:Clone>(_:&T) {}

pub const fn constant_api()->u16 { 1 }

pub type Byte=u8;
