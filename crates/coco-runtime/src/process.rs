//! Allocation-free panic/OOM diagnostics followed by abort. No unwinding.
use core::{alloc::Layout,panic::PanicInfo};
#[cfg(target_arch="mc6809")]
unsafe extern "C" {fn coco_service_exit(status:i16)->!;}
/// Terminate the application. DECB restores BASIC's entry stack and DP; OS-9
/// exits the process. Destructors do not run; explicitly close files first.

#[doc = "PT: Operação `exit`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `exit`; arguments and return follow the signature under the type contract in the library guide."]
pub fn exit(status:u8)->! {
 #[cfg(target_arch="mc6809")] unsafe{coco_service_exit(status as i16)}
 #[cfg(not(target_arch="mc6809"))] {let _=status;core::panic!("CoCo process termination is unavailable on the host");}
}

#[doc = "PT: Operação `panic`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `panic`; arguments and return follow the signature under the type contract in the library guide."]
pub fn panic(info:&PanicInfo)->! {
 let _=crate::io::print_error(format_args!("panic: {}",info.message()));
 if let Some(loc)=info.location(){let _=crate::io::print_error(format_args!(" at {}:{}:{}",loc.file(),loc.line(),loc.column()));}
 let _=crate::io::print_error(format_args!("\n"));exit(101)
}

#[doc = "PT: Operação `out_of_memory`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.\n\nEN: Operation `out_of_memory`; arguments and return follow the signature under the type contract in the library guide."]
pub fn out_of_memory(layout:Layout)->! {
 let _=crate::io::print_error(format_args!("allocation failed: {} bytes, alignment {}\n",layout.size(),layout.align()));exit(102)
}
/// Install one fixed, reclaimable heap and allocation/panic handlers in a
/// no_std application. Caller needs #![feature(alloc_error_handler)]. IRQ and
/// signal handlers must never allocate or call the global console functions.
#[macro_export]
macro_rules! application_runtime {
 ($bytes:expr,$slots:expr) => {
  #[global_allocator]
  static COCO_HEAP:$crate::arena::GlobalArena<$bytes,$slots>=unsafe{$crate::arena::GlobalArena::new()};
  #[alloc_error_handler] fn coco_oom(layout:core::alloc::Layout)->! {$crate::process::out_of_memory(layout)}
  #[panic_handler] fn coco_panic(info:&core::panic::PanicInfo)->! {$crate::process::panic(info)}
 };
}

#[cfg(test)] mod tests {
 #[test] #[should_panic(expected="CoCo process termination is unavailable")]
 fn host_exit_reports_unsupported(){super::exit(0);}
}

#[cfg(target_os="os9")]#[path="os9_process.rs"]
#[doc = "PT: Interface pública `os9`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `os9`; see the module contract and bilingual reference."]
pub mod os9;
