#[macro_use]mod support;
fn main(){let k=support::input();let x=Box::new(k);assert_eq!(*x,75);assert_eq!(std::backtrace::Backtrace::capture().status(),support::backtrace_expected());assert_eq!(std::backtrace::Backtrace::disabled().status(),std::backtrace::BacktraceStatus::Disabled);support::done("platform");}
