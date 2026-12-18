#![no_std]
#![doc = include_str!("../README.md")]

#[doc = "PT: Interface pública `wide`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `wide`; see the module contract and bilingual reference."]
pub mod wide;

#[doc = "PT: Interface pública `fp09`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `fp09`; see the module contract and bilingual reference."]
pub mod fp09;

#[doc = "PT: Interface pública `arena`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `arena`; see the module contract and bilingual reference."]
pub mod arena;
#[cfg(target_os="os9")]

#[doc = "PT: Interface pública `os9`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `os9`; see the module contract and bilingual reference."]
pub mod os9;
#[cfg(all(target_arch="mc6809",not(target_os="os9")))]

#[doc = "PT: Interface pública `hardware`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `hardware`; see the module contract and bilingual reference."]
pub mod hardware;
#[cfg(all(target_arch="mc6809",not(target_os="os9")))]

#[doc = "PT: Interface pública `critical`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `critical`; see the module contract and bilingual reference."]
pub mod critical;
#[cfg(all(target_arch="mc6809",not(target_os="os9")))]

#[doc = "PT: Interface pública `basic`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `basic`; see the module contract and bilingual reference."]
pub mod basic;
#[cfg(all(target_arch="mc6809",not(target_os="os9")))]

#[doc = "PT: Interface pública `interrupts`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `interrupts`; see the module contract and bilingual reference."]
pub mod interrupts;

#[doc = "PT: Interface pública `io`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `io`; see the module contract and bilingual reference."]
pub mod io;
#[cfg(target_os="os9")]

#[doc = "PT: Interface pública `device`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `device`; see the module contract and bilingual reference."]
pub mod device;

#[doc = "PT: Interface pública `fs`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `fs`; see the module contract and bilingual reference."]
pub mod fs;
#[doc(hidden)]
#[doc = "PT: Interface pública `platform`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `platform`; see the module contract and bilingual reference."]
pub mod platform;
#[cfg(target_os="os9")]
#[doc = "PT: Interface pública `env`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `env`; see the module contract and bilingual reference."]
pub mod env;

#[doc = "PT: Interface pública `time`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `time`; see the module contract and bilingual reference."]
pub mod time;

#[cfg(feature="alloc")]
extern crate alloc;
#[cfg(feature="alloc")]

#[doc = "PT: Interface pública `collections`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `collections`; see the module contract and bilingual reference."]
pub mod collections;

#[doc = "PT: Interface pública `process`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `process`; see the module contract and bilingual reference."]
pub mod process;

#[cfg(any(target_os="os9",target_os="decb"))]
#[link(name="coco_platform",kind="static")]unsafe extern "C"{}

#[cfg(all(feature="atomics",target_arch="mc6809",not(any(target_os="decb",target_os="os9"))))]
compile_error!("CoCo software atomics require HDB-DOS/DECB or the OS-9 private-process signal provider; ROM is outside current scope");
#[cfg(feature="atomics")]
#[doc = "PT: Interface pública `atomic`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `atomic`; see the module contract and bilingual reference."]
pub mod atomic;
#[cfg(feature="arc")]
#[doc = "PT: Interface pública `sync`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `sync`; see the module contract and bilingual reference."]
pub mod sync;

#[cfg(all(feature="atomics",target_os="os9"))]
#[doc = "PT: Interface pública `os9_signals`; consulte o contrato do módulo e a referência bilíngue.\n\nEN: Public interface `os9_signals`; see the module contract and bilingual reference."]
pub mod os9_signals;

/// PT: Arquivos de troca e cache explícito. EN: Swap files and explicit page caching.
#[cfg(feature="swap")]
pub mod swap;
