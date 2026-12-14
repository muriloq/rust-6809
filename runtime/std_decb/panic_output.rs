// Default hooks ignore the final I/O error. Discard it after each write_str,
// preserving std write_all's retries/short writes without a stored io::Error
// in the formatting adapter's character path.
pub(super) fn report_to<W:crate::io::Write+?Sized>(out:&mut W,args:core::fmt::Arguments<'_>){
 struct Sink<'a,T:?Sized>(&'a mut T);
 impl<T:crate::io::Write+?Sized> core::fmt::Write for Sink<'_,T>{
  fn write_str(&mut self,s:&str)->core::fmt::Result{self.0.write_all(s.as_bytes()).map_err(|_|core::fmt::Error)}
 }
 let _=core::fmt::Write::write_fmt(&mut Sink(out),args);
}
