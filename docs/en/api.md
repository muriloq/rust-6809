[Português](../pt-BR/api.md) · [English](../en/api.md)

# API reference

Catalog generated from public sources of all four crates, including conditional declarations. Signatures retain Rust names and types. Read type contracts and guides for units, ownership, errors and platform support. Full source references preserve `cfg` attributes, variants and safety details.

Public traits also expose the methods without a `pub` keyword shown inside their blocks. Macro-generated types, including mode markers, are described in the graphics guide and HTML reference.

## coco-runtime

### src/arena.rs

#### `Arena`

PT: Interface pública `Arena`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `Arena`; see the module contract and bilingual reference.

```rust
pub struct Arena<const BYTES:usize,const SLOTS:usize>{data:Storage<BYTES>,runs:[u16;SLOTS],used:usize,peak:usize,allocations:usize,failures:usize}
```

[Source](../../crates/coco-runtime/src/arena.rs#L8)

#### `new`

PT: Constrói o valor; consulte as validações e os efeitos de inicialização no contrato do tipo.

EN: Construct the value; see the type contract for validation and initialization effects.

```rust
pub const fn new()->Self { … }
```

[Source](../../crates/coco-runtime/src/arena.rs#L12)

#### `allocate`

PT: Operação `allocate`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `allocate`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn allocate(&mut self,layout:Layout)->Option<NonNull<u8>> { … }
```

[Source](../../crates/coco-runtime/src/arena.rs#L17)

#### `deallocate`

# Safety
`pointer` must be a live allocation returned by this arena; never move the
arena while allocations exist. All accesses to freed storage must cease.
PT: Operação `deallocate`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `deallocate`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub unsafe fn deallocate(&mut self,pointer:NonNull<u8>) { … }
```

[Source](../../crates/coco-runtime/src/arena.rs#L46)

#### `GlobalArena`

Global allocator for a single-threaded application whose IRQ handlers never allocate.
PT: Interface pública `GlobalArena`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `GlobalArena`; see the module contract and bilingual reference.

```rust
pub struct GlobalArena<const BYTES:usize,const SLOTS:usize>{inner:UnsafeCell<Arena<BYTES,SLOTS>>}
```

[Source](../../crates/coco-runtime/src/arena.rs#L57)

#### `unsafe`

# Safety
Keep this object at a fixed address. All allocation/deallocation must be
serialized: no threads, signal handlers, or IRQ handlers may allocate.
PT: Interface pública `unsafe`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `unsafe`; see the module contract and bilingual reference.

```rust
pub const unsafe fn new()->Self;
```

[Source](../../crates/coco-runtime/src/arena.rs#L65)

#### `used_bytes`

# Safety
Exclude allocation/deallocation while inspecting metadata, including IRQs.
PT: Operação `used_bytes`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `used_bytes`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub unsafe fn used_bytes(&self)->usize { … }
```

[Source](../../crates/coco-runtime/src/arena.rs#L70)

#### `metrics`

# Safety
Serialize access with every allocator operation, including IRQs.
PT: Operação `metrics`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `metrics`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub unsafe fn metrics(&self)->[usize;5] { … }
```

[Source](../../crates/coco-runtime/src/arena.rs#L75)

#### `reset_metrics`

# Safety
Serialize access. Existing live allocations remain counted.
PT: Operação `reset_metrics`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `reset_metrics`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub unsafe fn reset_metrics(&self) { … }
```

[Source](../../crates/coco-runtime/src/arena.rs#L80)

#### `capacity`

PT: Operação `capacity`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `capacity`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub const fn capacity(&self)->usize { … }
```

[Source](../../crates/coco-runtime/src/arena.rs#L83)

### src/basic.rs

#### `Error`

PT: Interface pública `Error`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `Error`; see the module contract and bilingual reference.

```rust
pub enum Error{NotInitialized,OutOfRange,Busy,UnsupportedSource,FloatDivisionByZero,FloatDomain,FloatOutOfRange}
```

[Source](../../crates/coco-runtime/src/basic.rs#L17)

#### `Firmware`

PT: Interface pública `Firmware`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `Firmware`; see the module contract and bilingual reference.

```rust
pub struct Firmware{_local:PhantomData<*mut ()>}
```

[Source](../../crates/coco-runtime/src/basic.rs#L20)

#### `Joysticks`

PT: Interface pública `Joysticks`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `Joysticks`; see the module contract and bilingual reference.

```rust
pub struct Joysticks{pub right_x:u8,pub right_y:u8,pub left_x:u8,pub left_y:u8,pub buttons:u8}
```

[Source](../../crates/coco-runtime/src/basic.rs#L23)

#### `BasicFloat`

A packed five-byte Color BASIC floating-point value, not IEEE-754.
The bytes are the format stored in BASIC numeric variables: biased exponent,
sign in the high bit of the first mantissa byte, and 31 stored fraction bits.
The normalized leading significand bit is implicit.
PT: Interface pública `BasicFloat`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `BasicFloat`; see the module contract and bilingual reference.

```rust
pub struct BasicFloat([u8;5]) { … }
```

[Source](../../crates/coco-runtime/src/basic.rs#L32)

#### `ZERO`

PT: Interface pública `ZERO`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `ZERO`; see the module contract and bilingual reference.

```rust
pub const ZERO:Self;
```

[Source](../../crates/coco-runtime/src/basic.rs#L36)

#### `ONE`

PT: Interface pública `ONE`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `ONE`; see the module contract and bilingual reference.

```rust
pub const ONE:Self;
```

[Source](../../crates/coco-runtime/src/basic.rs#L39)

#### `PI`

Color BASIC packed representation of pi (not an IEEE constant).
PT: Interface pública `PI`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `PI`; see the module contract and bilingual reference.

```rust
pub const PI:Self;
```

[Source](../../crates/coco-runtime/src/basic.rs#L43)

#### `E`

Color BASIC packed representation of e (not an IEEE constant).
PT: Interface pública `E`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `E`; see the module contract and bilingual reference.

```rust
pub const E:Self;
```

[Source](../../crates/coco-runtime/src/basic.rs#L47)

#### `from_packed_bytes`

Construct from five packed Color BASIC bytes. This does not convert IEEE values.
PT: Operação `from_packed_bytes`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `from_packed_bytes`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub const fn from_packed_bytes(bytes:[u8;5])->Self { … }
```

[Source](../../crates/coco-runtime/src/basic.rs#L51)

#### `packed_bytes`

PT: Operação `packed_bytes`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `packed_bytes`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub const fn packed_bytes(self)->[u8;5] { … }
```

[Source](../../crates/coco-runtime/src/basic.rs#L54)

#### `is_zero`

PT: Operação `is_zero`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `is_zero`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub const fn is_zero(self)->bool { … }
```

[Source](../../crates/coco-runtime/src/basic.rs#L57)

#### `claim`

# Safety
BASIC ROM/RAM must be live; own its console, keyboard, analog mux and PIAs
exclusively. Do not use from IRQ/FIRQ/NMI callbacks. Banked applications
require the supported coco_all_ram launch profile and its ROM gates.
Installed callbacks/guards must finish before returning to BASIC.
PT: Adquire o recurso sob o contrato de exclusividade e estado inicial descrito no tipo.

EN: Acquire the resource under the exclusivity and initial-state contract described by its type.

```rust
pub unsafe fn claim()->Result<Self,Error> { … }
```

[Source](../../crates/coco-runtime/src/basic.rs#L68)

#### `float_math`

Enable Color BASIC's ROM floating-point routines when the mapped ROM has
the expected 1.2/1.3 entry-point signatures. Disk BASIC must remain mapped.
PT: Operação `float_math`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `float_math`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn float_math(&mut self)->Result<FloatMath<'_>,Error> { … }
```

[Source](../../crates/coco-runtime/src/basic.rs#L83)

#### `extended_float_math`

Open Extended Color BASIC's transcendental function package. This checks
the mapped ECB 1.1 ROM as well as Color BASIC before exposing its entrypoints.
PT: Operação `extended_float_math`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `extended_float_math`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn extended_float_math(&mut self)->Result<ExtendedFloatMath<'_>,Error> { … }
```

[Source](../../crates/coco-runtime/src/basic.rs#L100)

#### `write`

PT: Escreve bytes/texto sob o contrato do transporte; a contagem pode ser parcial.

EN: Write bytes/text under the transport contract; the count may be partial.

```rust
pub fn write(&mut self,bytes:&[u8]) { … }
```

[Source](../../crates/coco-runtime/src/basic.rs#L116)

#### `poll_key`

PT: Operação `poll_key`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `poll_key`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn poll_key(&mut self)->Option<u8> { … }
```

[Source](../../crates/coco-runtime/src/basic.rs#L119)

#### `clear`

PT: Limpa o destino conforme o contrato do tipo; não seleciona outro modo de vídeo.

EN: Clear the destination under its type contract; does not select a different video mode.

```rust
pub fn clear(&mut self) { … }
```

[Source](../../crates/coco-runtime/src/basic.rs#L122)

#### `cursor`

PT: Atualiza/oculta o cursor conforme o backend, sem rolagem implícita.

EN: Update/hide the backend cursor without implicit scrolling.

```rust
pub fn cursor(&mut self,row:u8,col:u8)->Result<(),Error> { … }
```

[Source](../../crates/coco-runtime/src/basic.rs#L125)

#### `joysticks`

PT: Operação `joysticks`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `joysticks`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn joysticks(&mut self)->Joysticks { … }
```

[Source](../../crates/coco-runtime/src/basic.rs#L131)

#### `audio`

Own the shared analog mux until the guard is dropped. This temporarily
excludes joystick/keyboard firmware calls through this Firmware token.
PT: Operação `audio`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `audio`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn audio(&mut self)->Audio<'_> { … }
```

[Source](../../crates/coco-runtime/src/basic.rs#L136)

#### `FloatMath`

A borrowed handle to the Color BASIC software floating-point package.
Calls mask IRQ/FIRQ, switch DP to BASIC's direct page, and restore both on return.
PT: Interface pública `FloatMath`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `FloatMath`; see the module contract and bilingual reference.

```rust
pub struct FloatMath<'a>{_firmware:&'a mut Firmware}
```

[Source](../../crates/coco-runtime/src/basic.rs#L151)

#### `from_i16`

Convert a signed 16-bit integer using BASIC's GIVABF routine.
PT: Operação `from_i16`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `from_i16`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn from_i16(&mut self,value:i16)->BasicFloat { … }
```

[Source](../../crates/coco-runtime/src/basic.rs#L156)

#### `to_i16`

Convert a BASIC float to i16 by truncating its fractional part toward zero.
Values outside [-32768,32767] return `FloatOutOfRange` without entering BASIC's error handler.
PT: Operação `to_i16`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `to_i16`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn to_i16(&mut self,value:BasicFloat)->Result<i16,Error> { … }
```

[Source](../../crates/coco-runtime/src/basic.rs#L165)

#### `add`

PT: Operação `add`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `add`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn add(&mut self,left:&BasicFloat,right:&BasicFloat)->Result<BasicFloat,Error> { … }
```

[Source](../../crates/coco-runtime/src/basic.rs#L171)

#### `sub`

PT: Operação `sub`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `sub`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn sub(&mut self,left:&BasicFloat,right:&BasicFloat)->Result<BasicFloat,Error> { … }
```

[Source](../../crates/coco-runtime/src/basic.rs#L174)

#### `mul`

PT: Operação `mul`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `mul`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn mul(&mut self,left:&BasicFloat,right:&BasicFloat)->Result<BasicFloat,Error> { … }
```

[Source](../../crates/coco-runtime/src/basic.rs#L177)

#### `div`

PT: Operação `div`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `div`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn div(&mut self,left:&BasicFloat,right:&BasicFloat)->Result<BasicFloat,Error> { … }
```

[Source](../../crates/coco-runtime/src/basic.rs#L180)

#### `ExtendedFloatMath`

Extended Color BASIC's transcendental functions. Angles use radians and
`log` is BASIC LOG (natural logarithm). Arithmetic/conversions are inherited.
PT: Interface pública `ExtendedFloatMath`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `ExtendedFloatMath`; see the module contract and bilingual reference.

```rust
pub struct ExtendedFloatMath<'a>{inner:FloatMath<'a>}
```

[Source](../../crates/coco-runtime/src/basic.rs#L203)

#### `sin`

PT: Calcula seno; observe representação, domínio e faixa do tipo numérico.

EN: Compute sine; observe the numeric type representation, domain and range.

```rust
pub fn sin(&mut self,x:&BasicFloat)->Result<BasicFloat,Error> { … }
```

[Source](../../crates/coco-runtime/src/basic.rs#L209)

#### `cos`

PT: Calcula cosseno; observe representação, domínio e faixa do tipo numérico.

EN: Compute cosine; observe the numeric type representation, domain and range.

```rust
pub fn cos(&mut self,x:&BasicFloat)->Result<BasicFloat,Error> { … }
```

[Source](../../crates/coco-runtime/src/basic.rs#L212)

#### `tan`

PT: Calcula tangente; observe representação, domínio e faixa do tipo numérico.

EN: Compute tangent; observe the numeric type representation, domain and range.

```rust
pub fn tan(&mut self,x:&BasicFloat)->Result<BasicFloat,Error> { … }
```

[Source](../../crates/coco-runtime/src/basic.rs#L215)

#### `atan`

PT: Calcula arco tangente; observe representação, domínio e faixa do tipo numérico.

EN: Compute arctangent; observe the numeric type representation, domain and range.

```rust
pub fn atan(&mut self,x:&BasicFloat)->Result<BasicFloat,Error> { … }
```

[Source](../../crates/coco-runtime/src/basic.rs#L218)

#### `exp`

PT: Calcula exponencial natural; observe representação, domínio e faixa do tipo numérico.

EN: Compute natural exponential; observe the numeric type representation, domain and range.

```rust
pub fn exp(&mut self,x:&BasicFloat)->Result<BasicFloat,Error> { … }
```

[Source](../../crates/coco-runtime/src/basic.rs#L221)

#### `log`

PT: Calcula logaritmo natural; observe representação, domínio e faixa do tipo numérico.

EN: Compute natural logarithm; observe the numeric type representation, domain and range.

```rust
pub fn log(&mut self,x:&BasicFloat)->Result<BasicFloat,Error> { … }
```

[Source](../../crates/coco-runtime/src/basic.rs#L224)

#### `sqrt`

PT: Calcula raiz quadrada; observe representação, domínio e faixa do tipo numérico.

EN: Compute square root; observe the numeric type representation, domain and range.

```rust
pub fn sqrt(&mut self,x:&BasicFloat)->Result<BasicFloat,Error> { … }
```

[Source](../../crates/coco-runtime/src/basic.rs#L227)

#### `fix`

PT: Operação `fix`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `fix`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn fix(&mut self,x:&BasicFloat)->Result<BasicFloat,Error> { … }
```

[Source](../../crates/coco-runtime/src/basic.rs#L230)

#### `Audio`

PT: Interface pública `Audio`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `Audio`; see the module contract and bilingual reference.

```rust
pub struct Audio<'a>{_firmware:&'a mut Firmware,saved:[u8;6]}
```

[Source](../../crates/coco-runtime/src/basic.rs#L249)

#### `sample`

PT: Operação `sample`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `sample`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn sample(&mut self,value:u8)->Result<(),Error> { … }
```

[Source](../../crates/coco-runtime/src/basic.rs#L252)

### src/collections.rs

#### `HashMap`

PT: Interface pública `HashMap`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `HashMap`; see the module contract and bilingual reference.

```rust
pub type HashMap<K,V> = hashbrown::HashMap<K,V,core::hash::BuildHasherDefault<Fnv1a>>;
```

[Source](../../crates/coco-runtime/src/collections.rs#L7)

#### `Fnv1a`

FNV-1a 32-bit. write_u* retain the core Hasher byte encoding (native endian),
so hash values must not be serialized as a portable data format.
PT: Interface pública `Fnv1a`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `Fnv1a`; see the module contract and bilingual reference.

```rust
pub struct Fnv1a(u32) { … }
```

[Source](../../crates/coco-runtime/src/collections.rs#L12)

### src/critical.rs

#### `CriticalSection`

A non-Send/non-Sync proof, constructible only for the duration of `with`.
PT: Interface pública `CriticalSection`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `CriticalSection`; see the module contract and bilingual reference.

```rust
pub struct CriticalSection<'cs>{_scope:PhantomData<&'cs ()>,_local:PhantomData<*mut ()>}
```

[Source](../../crates/coco-runtime/src/critical.rs#L7)

#### `with`

Masks both IRQ/FIRQ, supports nesting and restores the previous CC state.
No protection against NMI. IRQ/FIRQ callbacks must obey the runtime contract.
Abort-on-panic does not return; this does not provide unwinding.
PT: Operação `with`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `with`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn with<R>(f:impl for<'cs> FnOnce(CriticalSection<'cs>)->R)->R { … }
```

[Source](../../crates/coco-runtime/src/critical.rs#L15)

#### `masks`

PT: Operação `masks`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `masks`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn masks()->u8 { … }
```

[Source](../../crates/coco-runtime/src/critical.rs#L21)

#### `Mutex`

Use Cell/RefCell inside this mutex. Never access it from NMI or foreign
handlers which bypass the IRQ/FIRQ mask discipline.
PT: Interface pública `Mutex`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `Mutex`; see the module contract and bilingual reference.

```rust
pub struct Mutex<T>{value:UnsafeCell<T>}
```

[Source](../../crates/coco-runtime/src/critical.rs#L26)

#### `new`

PT: Constrói o valor; consulte as validações e os efeitos de inicialização no contrato do tipo.

EN: Construct the value; see the type contract for validation and initialization effects.

```rust
pub const fn new(value:T)->Self { … }
```

[Source](../../crates/coco-runtime/src/critical.rs#L31)

#### `borrow`

PT: Operação `borrow`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `borrow`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn borrow<'cs>(&'cs self,_:CriticalSection<'cs>)->&'cs T { … }
```

[Source](../../crates/coco-runtime/src/critical.rs#L34)

### src/device.rs

#### `coco_console_os9_graphics`

```rust
pub fn coco_console_os9_graphics(packet: *const u8) -> u16 { … }
```

[Source](../../crates/coco-runtime/src/device.rs#L10)

#### `Os9Level`

PT: Interface pública `Os9Level`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `Os9Level`; see the module contract and bilingual reference.

```rust
pub enum Os9Level { One, Two }
```

[Source](../../crates/coco-runtime/src/device.rs#L15)

#### `Mappings`

PT: Interface pública `Mappings`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `Mappings`; see the module contract and bilingual reference.

```rust
pub struct Mappings { before: Option<[u16; 8]>, owned: u8 }
```

[Source](../../crates/coco-runtime/src/device.rs#L28)

#### `new`

PT: Constrói o valor; consulte as validações e os efeitos de inicialização no contrato do tipo.

EN: Construct the value; see the type contract for validation and initialization effects.

```rust
pub fn new(level: Os9Level) -> Result<Self> { … }
```

[Source](../../crates/coco-runtime/src/device.rs#L32)

#### `record`

PT: Operação `record`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `record`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn record(&mut self) -> Result<()> { … }
```

[Source](../../crates/coco-runtime/src/device.rs#L37)

#### `release`

PT: Operação `release`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `release`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn release(&mut self) -> Result<()> { … }
```

[Source](../../crates/coco-runtime/src/device.rs#L49)

#### `status`

PT: Operação `status`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `status`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn status(code: u16) -> Result<()> { … }
```

[Source](../../crates/coco-runtime/src/device.rs#L64)

#### `stat`

PT: Operação `stat`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `stat`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn stat(path: u8, set: bool, code: u8, x: u16, y: u16) -> Result<[u8; 8]> { … }
```

[Source](../../crates/coco-runtime/src/device.rs#L69)

#### `word`

PT: Operação `word`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `word`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn word(p: &[u8], i: usize) -> u16 { … }
```

[Source](../../crates/coco-runtime/src/device.rs#L75)

#### `output`

PT: Operação `output`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `output`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn output(path: u8, mut bytes: &[u8]) -> Result<()> { … }
```

[Source](../../crates/coco-runtime/src/device.rs#L78)

#### `Session`

Own an SCF path and restore its complete option packet before closing it.
PT: Interface pública `Session`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `Session`; see the module contract and bilingual reference.

```rust
pub struct Session { file: Option<File>, saved: [u8; 34], _local: PhantomData<*mut ()> }
```

[Source](../../crates/coco-runtime/src/device.rs#L90)

#### `new`

PT: Constrói o valor; consulte as validações e os efeitos de inicialização no contrato do tipo.

EN: Construct the value; see the type contract for validation and initialization effects.

```rust
pub fn new(file: File, raw_input: bool) -> Result<Self> { … }
```

[Source](../../crates/coco-runtime/src/device.rs#L94)

#### `path`

PT: Operação `path`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `path`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn path(&self) -> Result<u8> { … }
```

[Source](../../crates/coco-runtime/src/device.rs#L115)

#### `restore`

PT: Operação `restore`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `restore`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn restore(&mut self) -> Result<()> { … }
```

[Source](../../crates/coco-runtime/src/device.rs#L118)

#### `close`

PT: Encerra explicitamente e retorna falhas de liberação; prefira isto a depender de drop.

EN: Close explicitly and report cleanup failures; prefer this to relying on drop.

```rust
pub fn close(&mut self) -> Result<()> { … }
```

[Source](../../crates/coco-runtime/src/device.rs#L127)

#### `read`

PT: Leitura binária do caminho. EN: Binary path read.

```rust
pub fn read(&mut self, bytes:&mut[u8])->Result<usize> { … }
```

[Source](../../crates/coco-runtime/src/device.rs#L138)

### src/env.rs

#### `init_args`

Capture once before application code; repeated identical capture is allowed.
# Safety
argv and its argc non-null NUL-terminated strings must remain immutable and
live for the entire process. No signal/IRQ handler may initialize arguments.
PT: Operação `init_args`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `init_args`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub unsafe fn init_args(argc:isize,argv:*const *const u8)->Result<()> { … }
```

[Source](../../crates/coco-runtime/src/env.rs#L10)

#### `Args`

PT: Interface pública `Args`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `Args`; see the module contract and bilingual reference.

```rust
pub struct Args{front:usize,back:usize,_local:PhantomData<*mut ()>}
```

[Source](../../crates/coco-runtime/src/env.rs#L13)

#### `args`

PT: Operação `args`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `args`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn args()->Result<Args> { … }
```

[Source](../../crates/coco-runtime/src/env.rs#L25)

#### `current_dir`

PT: Operação `current_dir`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `current_dir`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn current_dir(buffer:&mut[u8])->Result<&str> { … }
```

[Source](../../crates/coco-runtime/src/env.rs#L28)

#### `set_current_dir`

PT: Operação `set_current_dir`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `set_current_dir`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn set_current_dir(path:&str)->Result<()> { … }
```

[Source](../../crates/coco-runtime/src/env.rs#L37)

### src/fp09.rs

#### `BCD_RECORD_LEN`

Length of an MC6839 BCD record.
PT: Interface pública `BCD_RECORD_LEN`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `BCD_RECORD_LEN`; see the module contract and bilingual reference.

```rust
pub const BCD_RECORD_LEN: usize;
```

[Source](../../crates/coco-runtime/src/fp09.rs#L20)

#### `Bcd26`

MC6839 decimal record: exponent sign, four exponent digits, significand
sign, nineteen significand digits, then the fractional-place count.
Digits are unpacked (one decimal digit per byte), not packed BCD or ASCII.
PT: Interface pública `Bcd26`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `Bcd26`; see the module contract and bilingual reference.

```rust
pub struct Bcd26([u8; BCD_RECORD_LEN]) { … }
```

[Source](../../crates/coco-runtime/src/fp09.rs#L28)

#### `BcdError`

PT: Interface pública `BcdError`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `BcdError`; see the module contract and bilingual reference.

```rust
pub enum BcdError { InvalidPrecision, InvalidRecord, SpecialValue }
```

[Source](../../crates/coco-runtime/src/fp09.rs#L33)

#### `from_bytes`

Wrap raw bytes. They are checked before conversion back to FP09.
PT: Importa bytes sem alterá-los; superfícies SG exigem representação canônica.

EN: Import bytes unchanged; SG surfaces require canonical representation.

```rust
pub const fn from_bytes(bytes: [u8; BCD_RECORD_LEN]) -> Self { … }
```

[Source](../../crates/coco-runtime/src/fp09.rs#L39)

#### `as_bytes`

PT: Operação `as_bytes`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `as_bytes`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub const fn as_bytes(&self) -> &[u8; BCD_RECORD_LEN] { … }
```

[Source](../../crates/coco-runtime/src/fp09.rs#L42)

#### `into_bytes`

PT: Operação `into_bytes`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `into_bytes`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub const fn into_bytes(self) -> [u8; BCD_RECORD_LEN] { … }
```

[Source](../../crates/coco-runtime/src/fp09.rs#L45)

#### `exponent_sign`

Exponent sign byte: `0` positive, `15` negative, `10..=12` special.
PT: Operação `exponent_sign`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `exponent_sign`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub const fn exponent_sign(&self) -> u8 { … }
```

[Source](../../crates/coco-runtime/src/fp09.rs#L49)

#### `exponent_digits`

Four unpacked decimal exponent digits, most significant first.
PT: Operação `exponent_digits`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `exponent_digits`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn exponent_digits(&self) -> &[u8] { … }
```

[Source](../../crates/coco-runtime/src/fp09.rs#L53)

#### `significand_sign`

Significand sign byte: `0` positive or `15` negative.
PT: Operação `significand_sign`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `significand_sign`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub const fn significand_sign(&self) -> u8 { … }
```

[Source](../../crates/coco-runtime/src/fp09.rs#L57)

#### `significand_digits`

Nineteen unpacked significand digits, most significant first.
PT: Operação `significand_digits`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `significand_digits`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn significand_digits(&self) -> &[u8] { … }
```

[Source](../../crates/coco-runtime/src/fp09.rs#L61)

#### `fractional_digits`

Number of significand digits to the right of the decimal point.
PT: Operação `fractional_digits`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `fractional_digits`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub const fn fractional_digits(&self) -> u8 { … }
```

[Source](../../crates/coco-runtime/src/fp09.rs#L65)

#### `to_fp32`

Convert a finite decimal record with MC6839 DECBIN.
PT: Operação `to_fp32`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `to_fp32`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn to_fp32(&self) -> Result<Fp32, BcdError> { … }
```

[Source](../../crates/coco-runtime/src/fp09.rs#L84)

#### `to_fp64`

Convert a finite decimal record with MC6839 DECBIN.
PT: Operação `to_fp64`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `to_fp64`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn to_fp64(&self) -> Result<Fp64, BcdError> { … }
```

[Source](../../crates/coco-runtime/src/fp09.rs#L95)

#### `Fp32`

MC6839 single precision (IEEE binary32) value.
PT: Interface pública `Fp32`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `Fp32`; see the module contract and bilingual reference.

```rust
pub struct Fp32(f32) { … }
```

[Source](../../crates/coco-runtime/src/fp09.rs#L138)

#### `Fp64`

MC6839 double precision (IEEE binary64) value.
PT: Interface pública `Fp64`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `Fp64`; see the module contract and bilingual reference.

```rust
pub struct Fp64(f64) { … }
```

[Source](../../crates/coco-runtime/src/fp09.rs#L145)

#### `ZERO`

PT: Interface pública `ZERO`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `ZERO`; see the module contract and bilingual reference.

```rust
pub const ZERO: Self;
```

[Source](../../crates/coco-runtime/src/fp09.rs#L156)

#### `ONE`

PT: Interface pública `ONE`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `ONE`; see the module contract and bilingual reference.

```rust
pub const ONE: Self;
```

[Source](../../crates/coco-runtime/src/fp09.rs#L159)

#### `INFINITY`

PT: Interface pública `INFINITY`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `INFINITY`; see the module contract and bilingual reference.

```rust
pub const INFINITY: Self;
```

[Source](../../crates/coco-runtime/src/fp09.rs#L162)

#### `NEG_INFINITY`

PT: Interface pública `NEG_INFINITY`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `NEG_INFINITY`; see the module contract and bilingual reference.

```rust
pub const NEG_INFINITY: Self;
```

[Source](../../crates/coco-runtime/src/fp09.rs#L165)

#### `NAN`

PT: Interface pública `NAN`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `NAN`; see the module contract and bilingual reference.

```rust
pub const NAN: Self;
```

[Source](../../crates/coco-runtime/src/fp09.rs#L168)

#### `new`

PT: Constrói o valor; consulte as validações e os efeitos de inicialização no contrato do tipo.

EN: Construct the value; see the type contract for validation and initialization effects.

```rust
pub const fn new(value: $primitive) -> Self { … }
```

[Source](../../crates/coco-runtime/src/fp09.rs#L172)

#### `get`

PT: Operação `get`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `get`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub const fn get(self) -> $primitive { … }
```

[Source](../../crates/coco-runtime/src/fp09.rs#L175)

#### `from_bits`

PT: Operação `from_bits`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `from_bits`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub const fn from_bits(bits: $bits) -> Self { … }
```

[Source](../../crates/coco-runtime/src/fp09.rs#L178)

#### `to_bits`

PT: Operação `to_bits`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `to_bits`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub const fn to_bits(self) -> $bits { … }
```

[Source](../../crates/coco-runtime/src/fp09.rs#L181)

#### `is_nan`

PT: Operação `is_nan`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `is_nan`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub const fn is_nan(self) -> bool { … }
```

[Source](../../crates/coco-runtime/src/fp09.rs#L184)

#### `is_infinite`

PT: Operação `is_infinite`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `is_infinite`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub const fn is_infinite(self) -> bool { … }
```

[Source](../../crates/coco-runtime/src/fp09.rs#L187)

#### `is_finite`

PT: Operação `is_finite`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `is_finite`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub const fn is_finite(self) -> bool { … }
```

[Source](../../crates/coco-runtime/src/fp09.rs#L190)

#### `is_sign_negative`

PT: Operação `is_sign_negative`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `is_sign_negative`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub const fn is_sign_negative(self) -> bool { … }
```

[Source](../../crates/coco-runtime/src/fp09.rs#L193)

#### `abs`

PT: Operação `abs`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `abs`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn abs(self) -> Self { … }
```

[Source](../../crates/coco-runtime/src/fp09.rs#L196)

#### `copysign`

PT: Operação `copysign`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `copysign`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn copysign(self, sign: Self) -> Self { … }
```

[Source](../../crates/coco-runtime/src/fp09.rs#L199)

#### `partial_cmp`

PT: Operação `partial_cmp`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `partial_cmp`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn partial_cmp(self, rhs: Self) -> Option<Ordering> { … }
```

[Source](../../crates/coco-runtime/src/fp09.rs#L202)

#### `sin`

Sine, with `x` measured in radians.
PT: Calcula seno; observe representação, domínio e faixa do tipo numérico.

EN: Compute sine; observe the numeric type representation, domain and range.

```rust
pub fn sin(self) -> Self { … }
```

[Source](../../crates/coco-runtime/src/fp09.rs#L206)

#### `cos`

Cosine, with `x` measured in radians.
PT: Calcula cosseno; observe representação, domínio e faixa do tipo numérico.

EN: Compute cosine; observe the numeric type representation, domain and range.

```rust
pub fn cos(self) -> Self { … }
```

[Source](../../crates/coco-runtime/src/fp09.rs#L210)

#### `tan`

Tangent, with `x` measured in radians.
PT: Calcula tangente; observe representação, domínio e faixa do tipo numérico.

EN: Compute tangent; observe the numeric type representation, domain and range.

```rust
pub fn tan(self) -> Self { … }
```

[Source](../../crates/coco-runtime/src/fp09.rs#L214)

#### `asin`

PT: Calcula arco seno; observe representação, domínio e faixa do tipo numérico.

EN: Compute arcsine; observe the numeric type representation, domain and range.

```rust
pub fn asin(self) -> Self { … }
```

[Source](../../crates/coco-runtime/src/fp09.rs#L217)

#### `acos`

PT: Calcula arco cosseno; observe representação, domínio e faixa do tipo numérico.

EN: Compute arccosine; observe the numeric type representation, domain and range.

```rust
pub fn acos(self) -> Self { … }
```

[Source](../../crates/coco-runtime/src/fp09.rs#L220)

#### `atan`

PT: Calcula arco tangente; observe representação, domínio e faixa do tipo numérico.

EN: Compute arctangent; observe the numeric type representation, domain and range.

```rust
pub fn atan(self) -> Self { … }
```

[Source](../../crates/coco-runtime/src/fp09.rs#L223)

#### `sqrt`

PT: Calcula raiz quadrada; observe representação, domínio e faixa do tipo numérico.

EN: Compute square root; observe the numeric type representation, domain and range.

```rust
pub fn sqrt(self) -> Self { … }
```

[Source](../../crates/coco-runtime/src/fp09.rs#L226)

#### `exp`

PT: Calcula exponencial natural; observe representação, domínio e faixa do tipo numérico.

EN: Compute natural exponential; observe the numeric type representation, domain and range.

```rust
pub fn exp(self) -> Self { … }
```

[Source](../../crates/coco-runtime/src/fp09.rs#L229)

#### `exp2`

PT: Operação `exp2`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `exp2`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn exp2(self) -> Self { … }
```

[Source](../../crates/coco-runtime/src/fp09.rs#L232)

#### `exp_m1`

PT: Operação `exp_m1`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `exp_m1`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn exp_m1(self) -> Self { … }
```

[Source](../../crates/coco-runtime/src/fp09.rs#L235)

#### `ln`

PT: Operação `ln`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `ln`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn ln(self) -> Self { … }
```

[Source](../../crates/coco-runtime/src/fp09.rs#L238)

#### `log2`

PT: Operação `log2`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `log2`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn log2(self) -> Self { … }
```

[Source](../../crates/coco-runtime/src/fp09.rs#L241)

#### `log10`

PT: Operação `log10`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `log10`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn log10(self) -> Self { … }
```

[Source](../../crates/coco-runtime/src/fp09.rs#L244)

#### `ln_1p`

PT: Operação `ln_1p`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `ln_1p`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn ln_1p(self) -> Self { … }
```

[Source](../../crates/coco-runtime/src/fp09.rs#L247)

#### `pow`

PT: Operação `pow`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `pow`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn pow(self, rhs:Self) -> Self { … }
```

[Source](../../crates/coco-runtime/src/fp09.rs#L250)

#### `atan2`

PT: Operação `atan2`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `atan2`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn atan2(self, x:Self) -> Self { … }
```

[Source](../../crates/coco-runtime/src/fp09.rs#L253)

#### `sinh`

PT: Operação `sinh`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `sinh`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn sinh(self) -> Self { … }
```

[Source](../../crates/coco-runtime/src/fp09.rs#L256)

#### `cosh`

PT: Operação `cosh`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `cosh`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn cosh(self) -> Self { … }
```

[Source](../../crates/coco-runtime/src/fp09.rs#L259)

#### `tanh`

PT: Operação `tanh`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `tanh`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn tanh(self) -> Self { … }
```

[Source](../../crates/coco-runtime/src/fp09.rs#L262)

#### `asinh`

PT: Operação `asinh`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `asinh`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn asinh(self) -> Self { … }
```

[Source](../../crates/coco-runtime/src/fp09.rs#L265)

#### `acosh`

PT: Operação `acosh`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `acosh`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn acosh(self) -> Self { … }
```

[Source](../../crates/coco-runtime/src/fp09.rs#L268)

#### `atanh`

PT: Operação `atanh`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `atanh`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn atanh(self) -> Self { … }
```

[Source](../../crates/coco-runtime/src/fp09.rs#L271)

#### `cbrt`

PT: Operação `cbrt`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `cbrt`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn cbrt(self) -> Self { … }
```

[Source](../../crates/coco-runtime/src/fp09.rs#L274)

#### `hypot`

PT: Calcula norma euclidiana; observe representação, domínio e faixa do tipo numérico.

EN: Compute Euclidean norm; observe the numeric type representation, domain and range.

```rust
pub fn hypot(self, rhs:Self) -> Self { … }
```

[Source](../../crates/coco-runtime/src/fp09.rs#L277)

#### `sin_cos`

PT: Operação `sin_cos`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `sin_cos`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn sin_cos(self) -> (Self,Self) { … }
```

[Source](../../crates/coco-runtime/src/fp09.rs#L280)

#### `to_bcd`

Convert to MC6839 BCD with 1..=9 significant digits and current rounding.
PT: Operação `to_bcd`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `to_bcd`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn to_bcd(self, digits: u8) -> Result<Bcd26, BcdError> { … }
```

[Source](../../crates/coco-runtime/src/fp09.rs#L305)

#### `to_bcd_trunc`

Convert to MC6839 BCD with truncation and 1..=9 significant digits.
PT: Operação `to_bcd_trunc`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `to_bcd_trunc`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn to_bcd_trunc(self, digits: u8) -> Result<Bcd26, BcdError> { … }
```

[Source](../../crates/coco-runtime/src/fp09.rs#L309)

#### `to_bcd`

Convert to MC6839 BCD with 1..=17 significant digits and current rounding.
PT: Operação `to_bcd`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `to_bcd`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn to_bcd(self, digits: u8) -> Result<Bcd26, BcdError> { … }
```

[Source](../../crates/coco-runtime/src/fp09.rs#L317)

#### `to_bcd_trunc`

Convert to MC6839 BCD with truncation and 1..=17 significant digits.
PT: Operação `to_bcd_trunc`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `to_bcd_trunc`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn to_bcd_trunc(self, digits: u8) -> Result<Bcd26, BcdError> { … }
```

[Source](../../crates/coco-runtime/src/fp09.rs#L321)

#### `Precision`

Indicates which IEEE precision is available from the linked FP09 runtime.
PT: Interface pública `Precision`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `Precision`; see the module contract and bilingual reference.

```rust
pub enum Precision { Binary32, Binary64 }
```

[Source](../../crates/coco-runtime/src/fp09.rs#L328)

#### `target_precision`

Runtime selection used by the LLVM MC6809 toolchain.

This is descriptive only: the link driver includes `Float09.bin` for
freestanding/DECB targets and uses the `FPO9` OS-9 module for OS-9.
PT: Operação `target_precision`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `target_precision`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub const fn target_precision() -> &'static [Precision] { … }
```

[Source](../../crates/coco-runtime/src/fp09.rs#L336)

### src/fs.rs

#### `PathBuffer`

NUL-terminated native path, with the same RS-DOS drive translation as std.
PT: Interface pública `PathBuffer`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `PathBuffer`; see the module contract and bilingual reference.

```rust
pub struct PathBuffer{bytes:[u8;128],len:usize}
```

[Source](../../crates/coco-runtime/src/fs.rs#L12)

#### `new`

PT: Constrói o valor; consulte as validações e os efeitos de inicialização no contrato do tipo.

EN: Construct the value; see the type contract for validation and initialization effects.

```rust
pub fn new(input:&[u8])->Result<Self> { … }
```

[Source](../../crates/coco-runtime/src/fs.rs#L16)

#### `to_str`

PT: Operação `to_str`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `to_str`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn to_str(&self)->core::result::Result<&str,core::str::Utf8Error> { … }
```

[Source](../../crates/coco-runtime/src/fs.rs#L32)

#### `as_ptr`

PT: Operação `as_ptr`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `as_ptr`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn as_ptr(&self)->*const u8 { … }
```

[Source](../../crates/coco-runtime/src/fs.rs#L35)

#### `as_bytes`

PT: Operação `as_bytes`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `as_bytes`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn as_bytes(&self)->&[u8] { … }
```

[Source](../../crates/coco-runtime/src/fs.rs#L38)

#### `OpenOptions`

PT: Interface pública `OpenOptions`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `OpenOptions`; see the module contract and bilingual reference.

```rust
pub struct OpenOptions{mode:i16}
```

[Source](../../crates/coco-runtime/src/fs.rs#L42)

#### `new`

PT: Constrói o valor; consulte as validações e os efeitos de inicialização no contrato do tipo.

EN: Construct the value; see the type contract for validation and initialization effects.

```rust
pub const fn new()->Self { … }
```

[Source](../../crates/coco-runtime/src/fs.rs#L46)

#### `read`

PT: Lê até a capacidade do buffer e retorna a contagem; zero indica fim de arquivo.

EN: Read up to buffer capacity and return the count; zero indicates EOF.

```rust
pub fn read(&mut self,on:bool)->&mut Self { … }
```

[Source](../../crates/coco-runtime/src/fs.rs#L50)

#### `write`

PT: Escreve bytes/texto sob o contrato do transporte; a contagem pode ser parcial.

EN: Write bytes/text under the transport contract; the count may be partial.

```rust
pub fn write(&mut self,on:bool)->&mut Self { … }
```

[Source](../../crates/coco-runtime/src/fs.rs#L52)

#### `append`

PT: Operação `append`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `append`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn append(&mut self,on:bool)->&mut Self { … }
```

[Source](../../crates/coco-runtime/src/fs.rs#L55)

#### `create`

PT: Operação `create`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `create`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn create(&mut self,on:bool)->&mut Self { … }
```

[Source](../../crates/coco-runtime/src/fs.rs#L57)

#### `truncate`

PT: Operação `truncate`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `truncate`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn truncate(&mut self,on:bool)->&mut Self { … }
```

[Source](../../crates/coco-runtime/src/fs.rs#L60)

#### `create_new`

PT: Operação `create_new`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `create_new`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn create_new(&mut self,on:bool)->&mut Self { … }
```

[Source](../../crates/coco-runtime/src/fs.rs#L62)

#### `open`

PT: Abre o recurso com as permissões/configuração indicadas e devolve sua posse ou um erro.

EN: Open the resource with the requested permissions/configuration and return ownership or an error.

```rust
pub fn open(&self,path:&str)->Result<File> { … }
```

[Source](../../crates/coco-runtime/src/fs.rs#L65)

#### `SeekFrom`

PT: Interface pública `SeekFrom`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `SeekFrom`; see the module contract and bilingual reference.

```rust
pub enum SeekFrom{Start(u64),Current(i64),End(i64)}
```

[Source](../../crates/coco-runtime/src/fs.rs#L69)

#### `Metadata`

PT: Interface pública `Metadata`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `Metadata`; see the module contract and bilingual reference.

```rust
pub struct Metadata{size:u32,kind:i16}
```

[Source](../../crates/coco-runtime/src/fs.rs#L73)

#### `len`

PT: Operação `len`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `len`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn len(&self)->u64 { … }
```

[Source](../../crates/coco-runtime/src/fs.rs#L76)

#### `is_file`

PT: Operação `is_file`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `is_file`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn is_file(&self)->bool { … }
```

[Source](../../crates/coco-runtime/src/fs.rs#L78)

#### `is_dir`

PT: Operação `is_dir`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `is_dir`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn is_dir(&self)->bool { … }
```

[Source](../../crates/coco-runtime/src/fs.rs#L80)

#### `readonly`

PT: Operação `readonly`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `readonly`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn readonly(&self)->bool { … }
```

[Source](../../crates/coco-runtime/src/fs.rs#L82)

#### `File`

PT: Interface pública `File`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `File`; see the module contract and bilingual reference.

```rust
pub struct File{pub(crate)fd:i16}
```

[Source](../../crates/coco-runtime/src/fs.rs#L85)

#### `open`

PT: Abre o recurso com as permissões/configuração indicadas e devolve sua posse ou um erro.

EN: Open the resource with the requested permissions/configuration and return ownership or an error.

```rust
pub fn open(path:&str)->Result<Self> { … }
```

[Source](../../crates/coco-runtime/src/fs.rs#L89)

#### `create`

PT: Operação `create`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `create`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn create(path:&str)->Result<Self> { … }
```

[Source](../../crates/coco-runtime/src/fs.rs#L92)

#### `create_new`

PT: Operação `create_new`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `create_new`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn create_new(path:&str)->Result<Self> { … }
```

[Source](../../crates/coco-runtime/src/fs.rs#L95)

#### `options`

PT: Operação `options`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `options`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub const fn options()->OpenOptions { … }
```

[Source](../../crates/coco-runtime/src/fs.rs#L98)

#### `as_raw_fd`

PT: Operação `as_raw_fd`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `as_raw_fd`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn as_raw_fd(&self)->i16 { … }
```

[Source](../../crates/coco-runtime/src/fs.rs#L101)

#### `from_raw_fd`

# Safety
fd must be a valid, exclusively owned platform descriptor. No other owner
may close it. On RS-DOS it must belong to the shared descriptor table.
PT: Operação `from_raw_fd`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `from_raw_fd`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub unsafe fn from_raw_fd(fd:i16)->Self { … }
```

[Source](../../crates/coco-runtime/src/fs.rs#L107)

#### `into_raw_fd`

PT: Operação `into_raw_fd`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `into_raw_fd`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn into_raw_fd(self)->i16 { … }
```

[Source](../../crates/coco-runtime/src/fs.rs#L110)

#### `close`

PT: Encerra explicitamente e retorna falhas de liberação; prefira isto a depender de drop.

EN: Close explicitly and report cleanup failures; prefer this to relying on drop.

```rust
pub fn close(mut self)->Result<()> { … }
```

[Source](../../crates/coco-runtime/src/fs.rs#L113)

#### `try_clone`

PT: Operação `try_clone`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `try_clone`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn try_clone(&self)->Result<Self> { … }
```

[Source](../../crates/coco-runtime/src/fs.rs#L116)

#### `read_bytes`

PT: Operação `read_bytes`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `read_bytes`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn read_bytes(&self,out:&mut[u8])->Result<usize> { … }
```

[Source](../../crates/coco-runtime/src/fs.rs#L119)

#### `write_bytes`

PT: Operação `write_bytes`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `write_bytes`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn write_bytes(&self,data:&[u8])->Result<usize> { … }
```

[Source](../../crates/coco-runtime/src/fs.rs#L122)

#### `sync_all`

PT: Operação `sync_all`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `sync_all`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn sync_all(&self)->Result<()> { … }
```

[Source](../../crates/coco-runtime/src/fs.rs#L125)

#### `flush`

PT: Operação `flush`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `flush`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn flush(&self)->Result<()> { … }
```

[Source](../../crates/coco-runtime/src/fs.rs#L128)

#### `set_len`

PT: Operação `set_len`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `set_len`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn set_len(&self,size:u64)->Result<()> { … }
```

[Source](../../crates/coco-runtime/src/fs.rs#L131)

#### `metadata`

PT: Operação `metadata`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `metadata`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn metadata(&self)->Result<Metadata> { … }
```

[Source](../../crates/coco-runtime/src/fs.rs#L134)

#### `position`

PT: Operação `position`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `position`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn position(&self)->Result<u64> { … }
```

[Source](../../crates/coco-runtime/src/fs.rs#L140)

#### `seek`

PT: Operação `seek`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `seek`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn seek(&self,from:SeekFrom)->Result<u64> { … }
```

[Source](../../crates/coco-runtime/src/fs.rs#L143)

#### `set_readonly`

PT: Operação `set_readonly`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `set_readonly`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn set_readonly(&self,value:bool)->Result<()> { … }
```

[Source](../../crates/coco-runtime/src/fs.rs#L146)

#### `metadata`

PT: Operação `metadata`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `metadata`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn metadata(path:&str)->Result<Metadata> { … }
```

[Source](../../crates/coco-runtime/src/fs.rs#L156)

#### `rename`

PT: Operação `rename`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `rename`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn rename(from:&str,to:&str)->Result<()> { … }
```

[Source](../../crates/coco-runtime/src/fs.rs#L159)

#### `remove_file`

PT: Operação `remove_file`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `remove_file`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn remove_file(path:&str)->Result<()> { … }
```

[Source](../../crates/coco-runtime/src/fs.rs#L162)

#### `set_readonly`

PT: Operação `set_readonly`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `set_readonly`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn set_readonly(path:&str,value:bool)->Result<()> { … }
```

[Source](../../crates/coco-runtime/src/fs.rs#L165)

#### `create_dir`

PT: Operação `create_dir`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `create_dir`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn create_dir(path:&str)->Result<()> { … }
```

[Source](../../crates/coco-runtime/src/fs.rs#L171)

#### `remove_dir`

PT: Operação `remove_dir`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `remove_dir`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn remove_dir(path:&str)->Result<()> { … }
```

[Source](../../crates/coco-runtime/src/fs.rs#L177)

#### `DirEntry`

Flat entry name. No metadata syscall or heap allocation is implicit.
PT: Interface pública `DirEntry`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `DirEntry`; see the module contract and bilingual reference.

```rust
pub struct DirEntry {name:[u8;128],len:usize}
```

[Source](../../crates/coco-runtime/src/fs.rs#L196)

#### `file_name`

PT: Operação `file_name`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `file_name`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn file_name(&self)->&str { … }
```

[Source](../../crates/coco-runtime/src/fs.rs#L199)

#### `ReadDir`

PT: Interface pública `ReadDir`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `ReadDir`; see the module contract and bilingual reference.

```rust
pub struct ReadDir {fd:i16,done:bool}
```

[Source](../../crates/coco-runtime/src/fs.rs#L202)

#### `read_dir`

PT: Operação `read_dir`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `read_dir`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn read_dir(path:&str)->Result<ReadDir> { … }
```

[Source](../../crates/coco-runtime/src/fs.rs#L205)

#### `read`

PT: Lê até a capacidade do buffer e retorna a contagem; zero indica fim de arquivo.

EN: Read up to buffer capacity and return the count; zero indicates EOF.

```rust
pub fn read(path:&str)->Result<alloc::vec::Vec<u8>> { … }
```

[Source](../../crates/coco-runtime/src/fs.rs#L234)

#### `read_limited`

A bounded alternative to fs::read; returns TooLarge rather than a truncated
success. Allocation errors preserve the distinction from I/O and EOF.
PT: Operação `read_limited`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `read_limited`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn read_limited(path:&str,limit:usize)->Result<alloc::vec::Vec<u8>> { … }
```

[Source](../../crates/coco-runtime/src/fs.rs#L240)

#### `write`

PT: Escreve bytes/texto sob o contrato do transporte; a contagem pode ser parcial.

EN: Write bytes/text under the transport contract; the count may be partial.

```rust
pub fn write(path:&str,bytes:&[u8])->Result<()> { … }
```

[Source](../../crates/coco-runtime/src/fs.rs#L250)

### src/hardware.rs

#### `Hardware`

PT: Interface pública `Hardware`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `Hardware`; see the module contract and bilingual reference.

```rust
pub struct Hardware(()) { … }
```

[Source](../../crates/coco-runtime/src/hardware.rs#L6)

#### `new`

# Safety
Requires the ROM/DECB CoCo memory map and exclusive ownership of display
and both PIAs, including interrupt handlers and any firmware users.
PT: Constrói o valor; consulte as validações e os efeitos de inicialização no contrato do tipo.

EN: Construct the value; see the type contract for validation and initialization effects.

```rust
pub unsafe fn new()->Self { … }
```

[Source](../../crates/coco-runtime/src/hardware.rs#L14)

#### `start_vsync`

# Safety
ROM only, DP=$20, IRQ/FIRQ masked, no existing installed handler. Export
`extern "C" fn coco_irq_callback()` with no unwinding or allocation.
Link `runtime/irq.S` (`cargo_coco.py --irq`). FIRQ remains masked.
PT: Operação `start_vsync`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `start_vsync`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub unsafe fn start_vsync(&mut self) { … }
```

[Source](../../crates/coco-runtime/src/hardware.rs#L21)

#### `stop_vsync`

# Safety
A matching start_vsync must be active. Restores the vector and PIA controls;
returns with IRQ/FIRQ masked. Does not restore a previous CC value.
PT: Operação `stop_vsync`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `stop_vsync`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub unsafe fn stop_vsync(&mut self) { … }
```

[Source](../../crates/coco-runtime/src/hardware.rs#L27)

#### `text_at`

PT: Operação `text_at`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `text_at`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn text_at(&mut self,row:u8,column:u8,text:&[u8])->Result<(),()> { … }
```

[Source](../../crates/coco-runtime/src/hardware.rs#L30)

#### `keyboard_matrix`

Configure the PIA DDRs and return seven active-high row bits per column.
This is a matrix snapshot, not ASCII decoding or keyboard debouncing.
PT: Operação `keyboard_matrix`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `keyboard_matrix`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn keyboard_matrix(&mut self)->[u8;8] { … }
```

[Source](../../crates/coco-runtime/src/hardware.rs#L39)

#### `enable_dac`

Select the DAC mux, configure its output bits, and enable audio routing.
PT: Operação `enable_dac`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `enable_dac`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn enable_dac(&mut self) { … }
```

[Source](../../crates/coco-runtime/src/hardware.rs#L50)

#### `dac`

PT: Operação `dac`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `dac`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn dac(&mut self,sample:u8)->Result<(),()> { … }
```

[Source](../../crates/coco-runtime/src/hardware.rs#L58)

#### `disable_dac`

PT: Operação `disable_dac`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `disable_dac`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn disable_dac(&mut self) { … }
```

[Source](../../crates/coco-runtime/src/hardware.rs#L64)

### src/interrupts.rs

#### `Guard`

PT: Interface pública `Guard`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `Guard`; see the module contract and bilingual reference.

```rust
pub struct Guard{source:Source,_local:PhantomData<*mut ()>}
```

[Source](../../crates/coco-runtime/src/interrupts.rs#L12)

#### `vsync`

# Safety
Callback must use only interrupt-safe, bounded code, no allocation,
firmware, OS calls or unwinding. Shared Rust state needs critical::Mutex.
No foreign vector/control reconfiguration; stop before exiting the program.
Enabled unowned PIA sources return UnsupportedSource.
Installation inside critical::with returns Busy. Drop preserves an
enclosing critical section; otherwise it restores the previous CPU mask.
IRQ/FIRQ callbacks do not nest. NMI is outside this API's ownership.
PT: Operação `vsync`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `vsync`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub unsafe fn vsync(&mut self,callback:unsafe extern "C" fn())->Result<Guard,Error> { … }
```

[Source](../../crates/coco-runtime/src/interrupts.rs#L24)

#### `cartridge_firq`

# Safety
Same callback contract as vsync. Own PIA1 CB1/CART exclusively; no other
FIRQ sources may be enabled. CART wiring must supply edges. This replaces
BASIC's cartridge-restart service while active and restores it on drop.
PT: Operação `cartridge_firq`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `cartridge_firq`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub unsafe fn cartridge_firq(&mut self,callback:unsafe extern "C" fn())->Result<Guard,Error> { … }
```

[Source](../../crates/coco-runtime/src/interrupts.rs#L31)

### src/io.rs

#### `Error`

PT: Interface pública `Error`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `Error`; see the module contract and bilingual reference.

```rust
pub enum Error { Closed, Unsupported, InvalidInput, UnexpectedEof, WriteZero, OutOfMemory, TooLarge, Os(i16) }
```

[Source](../../crates/coco-runtime/src/io.rs#L6)

#### `Result`

PT: Interface pública `Result`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `Result`; see the module contract and bilingual reference.

```rust
pub type Result<T> = core::result::Result<T, Error>;
```

[Source](../../crates/coco-runtime/src/io.rs#L9)

#### `Read`

PT: Interface pública `Read`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `Read`; see the module contract and bilingual reference.

```rust
pub trait Read {
 fn read(&mut self, bytes: &mut [u8]) -> Result<usize>;
 fn read_exact(&mut self, mut bytes: &mut [u8]) -> Result<()> {
  while !bytes.is_empty() {
   let n = self.read(bytes)?;
   if n == 0 { return Err(Error::UnexpectedEof); }
   if n > bytes.len() { return Err(Error::InvalidInput); }
   bytes = &mut bytes[n..];
  }
  Ok(())
 }
}
```

[Source](../../crates/coco-runtime/src/io.rs#L12)

#### `Write`

PT: Interface pública `Write`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `Write`; see the module contract and bilingual reference.

```rust
pub trait Write {
 fn write(&mut self, bytes: &[u8]) -> Result<usize>;
 fn write_all(&mut self, mut bytes: &[u8]) -> Result<()> {
  while !bytes.is_empty() {
   let n = self.write(bytes)?;
   if n == 0 { return Err(Error::WriteZero); }
   if n > bytes.len() { return Err(Error::InvalidInput); }
   bytes = &bytes[n..];
  }
  Ok(())
 }
}
```

[Source](../../crates/coco-runtime/src/io.rs#L26)

#### `Console`

Exclusive text console. ROM uses the 32x16 text screen; DECB uses its ROM
console via libdecb; OS-9 uses inherited paths 0 and 1 (including redirection).
LF is translated to CR on DECB/OS-9. File writes remain byte-exact.
PT: Interface pública `Console`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `Console`; see the module contract and bilingual reference.

```rust
pub struct Console { row: usize, column: usize, file: Option<crate::fs::File>, error: bool }
```

[Source](../../crates/coco-runtime/src/io.rs#L43)

#### `new`

# Safety
Own the text console exclusively. ROM requires the standard text mapping
at $0400; DECB requires live BASIC firmware and no competing PIA owner.
OS-9 requires valid inherited paths; concurrent readers must be excluded.
PT: Constrói o valor; consulte as validações e os efeitos de inicialização no contrato do tipo.

EN: Construct the value; see the type contract for validation and initialization effects.

```rust
pub unsafe fn new() -> Self { … }
```

[Source](../../crates/coco-runtime/src/io.rs#L51)

#### `from_file`

Send text to an owned OS-9 file instead of inherited terminal paths.
PT: Assume posse do arquivo/caminho para I/O e mantém seu redirecionamento.

EN: Take ownership of a file/path for I/O, retaining its redirection.

```rust
pub fn from_file(file: crate::fs::File) -> Self { … }
```

[Source](../../crates/coco-runtime/src/io.rs#L56)

#### `input_ready`

Ask the OS-9 path driver without consuming input. An unsupported
GetStat remains an OS error. Regular files may merely acknowledge the
call; this service is not an EOF test.
PT: Consulta prontidão; não é teste de EOF e pode ser indisponível no transporte.

EN: Query readiness; this is not an EOF test and may be unsupported by the transport.

```rust
pub fn input_ready(&self)->Result<bool> { … }
```

[Source](../../crates/coco-runtime/src/io.rs#L65)

#### `joystick`

Read the console driver's joystick service; no direct hardware access.
PT: Operação `joystick`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `joystick`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn joystick(&self,side:crate::os9::JoystickSide)->Result<crate::os9::Joystick> { … }
```

[Source](../../crates/coco-runtime/src/io.rs#L70)

#### `count`

PT: Operação `count`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `count`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn count(n: i16) -> Result<usize> { … }
```

[Source](../../crates/coco-runtime/src/io.rs#L127)

#### `console_read`

PT: Operação `console_read`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `console_read`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn console_read(fd:i16,bytes:&mut[u8])->Result<usize> { … }
```

[Source](../../crates/coco-runtime/src/io.rs#L130)

#### `console_write`

PT: Operação `console_write`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `console_write`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn console_write(fd:i16,bytes:&[u8])->Result<usize> { … }
```

[Source](../../crates/coco-runtime/src/io.rs#L133)

#### `read`

PT: Lê até a capacidade do buffer e retorna a contagem; zero indica fim de arquivo.

EN: Read up to buffer capacity and return the count; zero indicates EOF.

```rust
pub fn read(fd: i16, bytes: &mut [u8]) -> Result<usize> { … }
```

[Source](../../crates/coco-runtime/src/io.rs#L136)

#### `write`

PT: Escreve bytes/texto sob o contrato do transporte; a contagem pode ser parcial.

EN: Write bytes/text under the transport contract; the count may be partial.

```rust
pub fn write(fd: i16, bytes: &[u8]) -> Result<usize> { … }
```

[Source](../../crates/coco-runtime/src/io.rs#L139)

#### `Stdin`

Single-process inherited standard streams. No shared Rust cursor or buffer.
PT: Interface pública `Stdin`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `Stdin`; see the module contract and bilingual reference.

```rust
pub struct Stdin { … }
```

[Source](../../crates/coco-runtime/src/io.rs#L159)

#### `Stdout`

PT: Interface pública `Stdout`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `Stdout`; see the module contract and bilingual reference.

```rust
pub struct Stdout { … }
```

[Source](../../crates/coco-runtime/src/io.rs#L162)

#### `Stderr`

PT: Interface pública `Stderr`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `Stderr`; see the module contract and bilingual reference.

```rust
pub struct Stderr { … }
```

[Source](../../crates/coco-runtime/src/io.rs#L165)

#### `stdin`

PT: Operação `stdin`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `stdin`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn stdin()->Stdin { … }
```

[Source](../../crates/coco-runtime/src/io.rs#L168)

#### `stdout`

PT: Operação `stdout`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `stdout`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn stdout()->Stdout { … }
```

[Source](../../crates/coco-runtime/src/io.rs#L171)

#### `stderr`

PT: Operação `stderr`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `stderr`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn stderr()->Stderr { … }
```

[Source](../../crates/coco-runtime/src/io.rs#L174)

#### `print`

PT: Operação `print`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `print`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn print(args:core::fmt::Arguments<'_>)->core::fmt::Result { … }
```

[Source](../../crates/coco-runtime/src/io.rs#L192)

#### `print_error`

PT: Operação `print_error`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `print_error`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn print_error(args:core::fmt::Arguments<'_>)->core::fmt::Result { … }
```

[Source](../../crates/coco-runtime/src/io.rs#L195)

#### `_print`

PT: Operação `_print`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `_print`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn _print(args:core::fmt::Arguments<'_>) { … }
```

[Source](../../crates/coco-runtime/src/io.rs#L198)

#### `_eprint`

PT: Operação `_eprint`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `_eprint`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn _eprint(args:core::fmt::Arguments<'_>) { … }
```

[Source](../../crates/coco-runtime/src/io.rs#L201)

### src/lib.rs

#### `wide`

PT: Interface pública `wide`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `wide`; see the module contract and bilingual reference.

```rust
pub mod wide;
```

[Source](../../crates/coco-runtime/src/lib.rs#L5)

#### `fp09`

PT: Interface pública `fp09`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `fp09`; see the module contract and bilingual reference.

```rust
pub mod fp09;
```

[Source](../../crates/coco-runtime/src/lib.rs#L8)

#### `arena`

PT: Interface pública `arena`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `arena`; see the module contract and bilingual reference.

```rust
pub mod arena;
```

[Source](../../crates/coco-runtime/src/lib.rs#L11)

#### `os9`

PT: Interface pública `os9`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `os9`; see the module contract and bilingual reference.

```rust
pub mod os9;
```

[Source](../../crates/coco-runtime/src/lib.rs#L15)

#### `hardware`

PT: Interface pública `hardware`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `hardware`; see the module contract and bilingual reference.

```rust
pub mod hardware;
```

[Source](../../crates/coco-runtime/src/lib.rs#L19)

#### `critical`

PT: Interface pública `critical`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `critical`; see the module contract and bilingual reference.

```rust
pub mod critical;
```

[Source](../../crates/coco-runtime/src/lib.rs#L23)

#### `basic`

PT: Interface pública `basic`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `basic`; see the module contract and bilingual reference.

```rust
pub mod basic;
```

[Source](../../crates/coco-runtime/src/lib.rs#L27)

#### `interrupts`

PT: Interface pública `interrupts`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `interrupts`; see the module contract and bilingual reference.

```rust
pub mod interrupts;
```

[Source](../../crates/coco-runtime/src/lib.rs#L31)

#### `io`

PT: Interface pública `io`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `io`; see the module contract and bilingual reference.

```rust
pub mod io;
```

[Source](../../crates/coco-runtime/src/lib.rs#L34)

#### `device`

PT: Interface pública `device`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `device`; see the module contract and bilingual reference.

```rust
pub mod device;
```

[Source](../../crates/coco-runtime/src/lib.rs#L38)

#### `fs`

PT: Interface pública `fs`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `fs`; see the module contract and bilingual reference.

```rust
pub mod fs;
```

[Source](../../crates/coco-runtime/src/lib.rs#L41)

#### `platform`

PT: Interface pública `platform`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `platform`; see the module contract and bilingual reference.

```rust
pub mod platform;
```

[Source](../../crates/coco-runtime/src/lib.rs#L44)

#### `env`

PT: Interface pública `env`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `env`; see the module contract and bilingual reference.

```rust
pub mod env;
```

[Source](../../crates/coco-runtime/src/lib.rs#L47)

#### `time`

PT: Interface pública `time`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `time`; see the module contract and bilingual reference.

```rust
pub mod time;
```

[Source](../../crates/coco-runtime/src/lib.rs#L50)

#### `collections`

PT: Interface pública `collections`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `collections`; see the module contract and bilingual reference.

```rust
pub mod collections;
```

[Source](../../crates/coco-runtime/src/lib.rs#L57)

#### `process`

PT: Interface pública `process`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `process`; see the module contract and bilingual reference.

```rust
pub mod process;
```

[Source](../../crates/coco-runtime/src/lib.rs#L60)

#### `atomic`

PT: Interface pública `atomic`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `atomic`; see the module contract and bilingual reference.

```rust
pub mod atomic;
```

[Source](../../crates/coco-runtime/src/lib.rs#L69)

#### `sync`

PT: Interface pública `sync`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `sync`; see the module contract and bilingual reference.

```rust
pub mod sync;
```

[Source](../../crates/coco-runtime/src/lib.rs#L72)

#### `os9_signals`

PT: Interface pública `os9_signals`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `os9_signals`; see the module contract and bilingual reference.

```rust
pub mod os9_signals;
```

[Source](../../crates/coco-runtime/src/lib.rs#L76)

#### `swap`

PT: Arquivos de troca e cache explícito. EN: Swap files and explicit page caching.

```rust
pub mod swap;
```

[Source](../../crates/coco-runtime/src/lib.rs#L80)

### src/os9/basic09.rs

[BASIC09 REAL API and source contracts](../../crates/coco-runtime/src/os9/basic09.rs). This math module is maintained separately from the video, graphics and console libraries.

### src/os9.rs

#### `basic09`

PT: Interface pública `basic09`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `basic09`; see the module contract and bilingual reference.

```rust
pub mod basic09;
```

[Source](../../crates/coco-runtime/src/os9.rs#L4)

#### `process_id`

PT: Operação `process_id`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `process_id`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn process_id()->u16 { … }
```

[Source](../../crates/coco-runtime/src/os9.rs#L8)

#### `sleep_ticks`

Sleep at least one OS tick. Zero would wait indefinitely, so it is rejected.
PT: Operação `sleep_ticks`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `sleep_ticks`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn sleep_ticks(ticks:u16)->Option<u16> { … }
```

[Source](../../crates/coco-runtime/src/os9.rs#L12)

#### `time`

Six OS bytes: year since 1900, month, day, hour, minute, second.
PT: Operação `time`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `time`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn time()->Result<[u8;6],u16> { … }
```

[Source](../../crates/coco-runtime/src/os9.rs#L16)

#### `input_ready`

Nonblocking console readiness through I$GetStt/SS.Ready. Redirection to a
driver without SS.Ready returns its error; NotRdy alone maps to false.
This follows the service carry bit, including older Tandy drivers which
leave B zero on success. RBF may acknowledge the call without checking
readiness/EOF: use file Read rather than treating this as an EOF test.
PT: Consulta prontidão; não é teste de EOF e pode ser indisponível no transporte.

EN: Query readiness; this is not an EOF test and may be unsupported by the transport.

```rust
pub fn input_ready(path:u8)->Result<bool,u16> { … }
```

[Source](../../crates/coco-runtime/src/os9.rs#L29)

#### `JoystickSide`

PT: Interface pública `JoystickSide`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `JoystickSide`; see the module contract and bilingual reference.

```rust
pub enum JoystickSide{Right,Left}
```

[Source](../../crates/coco-runtime/src/os9.rs#L32)

#### `Joystick`

PT: Interface pública `Joystick`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `Joystick`; see the module contract and bilingual reference.

```rust
pub struct Joystick{pub buttons:u8,pub x:u16,pub y:u16}
```

[Source](../../crates/coco-runtime/src/os9.rs#L35)

#### `joystick`

Query the console driver's SS.Joy service. Coordinate range and availability
belong to that driver (CoCo 3 VTIO supports low/high-resolution devices).
PT: Operação `joystick`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `joystick`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn joystick(path:u8,side:JoystickSide)->Result<Joystick,u16> { … }
```

[Source](../../crates/coco-runtime/src/os9.rs#L40)

### src/os9_process.rs

#### `Error`

PT: Interface pública `Error`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `Error`; see the module contract and bilingual reference.

```rust
pub enum Error{Busy,InvalidInput,Kernel(u8),UnexpectedChild{expected:u8,actual:u8,status:u8}}
```

[Source](../../crates/coco-runtime/src/os9_process.rs#L6)

#### `ExitStatus`

PT: Interface pública `ExitStatus`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `ExitStatus`; see the module contract and bilingual reference.

```rust
pub struct ExitStatus{pub pid:u8,pub code:u8}
```

[Source](../../crates/coco-runtime/src/os9_process.rs#L9)

#### `ProcessManager`

Owns the process-wide child queue. At most one child may be outstanding.
Dropping this token neither kills nor reaps children.
PT: Interface pública `ProcessManager`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `ProcessManager`; see the module contract and bilingual reference.

```rust
pub struct ProcessManager{pending:Option<u8>}
```

[Source](../../crates/coco-runtime/src/os9_process.rs#L14)

#### `claim`

# Safety
This must be the only manager for the process, and no other code or signal
handler may Fork or Wait while it exists. Do not claim it with live children.
PT: Adquire o recurso sob o contrato de exclusividade e estado inicial descrito no tipo.

EN: Acquire the resource under the exclusivity and initial-state contract described by its type.

```rust
pub unsafe fn claim()->Self { … }
```

[Source](../../crates/coco-runtime/src/os9_process.rs#L21)

#### `spawn`

Fork a program module with a CR-terminated parameter area (including CR).
OS-9 copies the area before returning. Pages are additional 256-byte pages.
PT: Operação `spawn`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `spawn`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn spawn(&mut self,module:&CStr,parameters:&[u8],pages:u8)->Result<u8,Error> { … }
```

[Source](../../crates/coco-runtime/src/os9_process.rs#L26)

#### `pending`

PT: Operação `pending`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `pending`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn pending(&self)->Option<u8> { … }
```

[Source](../../crates/coco-runtime/src/os9_process.rs#L36)

#### `wait`

PT: Operação `wait`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `wait`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn wait(&mut self)->Result<ExitStatus,Error> { … }
```

[Source](../../crates/coco-runtime/src/os9_process.rs#L39)

### src/os9_signals.rs

#### `Error`

PT: Interface pública `Error`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `Error`; see the module contract and bilingual reference.

```rust
pub enum Error{AlreadyInstalled,SectionActive,NotInitialized,Kernel(u8),InvalidSignal}
```

[Source](../../crates/coco-runtime/src/os9_signals.rs#L12)

#### `Signals`

Exclusive owner of this process's intercept and callback dispatch policy.
Dropping this token does not unregister the process-lifetime intercept.
PT: Interface pública `Signals`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `Signals`; see the module contract and bilingual reference.

```rust
pub struct Signals{next:u16,_local:PhantomData<*mut ()>}
```

[Source](../../crates/coco-runtime/src/os9_signals.rs#L17)

#### `install`

Install before the first atomic/Arc operation. Not needed for const static
initialization. Signals 2..255 are deferred; 0/1 retain kernel semantics.
# Safety
Call from normal main context, owning F$Icpt exclusively for the rest of
the process. No foreign intercept, signal handler or other process may
access these atomics. All Rust callbacks must run through this dispatcher.
There must be only one Rust execution context: no threads or a user-space
scheduler switching Rust tasks while an exclusion section is active.
Choose an explicit policy for termination signals 2..127; installation
replaces their default termination behavior. Pending events of the same
signal number coalesce. Keep polling, or deliberately accept deferral.
PT: Operação `install`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `install`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub unsafe fn install()->Result<Self,Error> { … }
```

[Source](../../crates/coco-runtime/src/os9_signals.rs#L32)

#### `poll`

Poll at most 254 flag bytes. Returns SectionActive without consuming
events when called inside the provider's critical section. Round robin
prevents a frequently delivered low signal number from starving others.
PT: Operação `poll`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `poll`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn poll(&mut self)->Result<Option<u8>,Error> { … }
```

[Source](../../crates/coco-runtime/src/os9_signals.rs#L38)

#### `dispatch`

Execute at most budget callbacks in the calling main context. Callbacks
may use atomics, Arc and the normal allocator; this is not an OS handler.
PT: Operação `dispatch`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `dispatch`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn dispatch(&mut self,budget:usize,mut callback:impl FnMut(u8))->Result<usize,Error> { … }
```

[Source](../../crates/coco-runtime/src/os9_signals.rs#L48)

#### `with_exclusion`

Exclude callback dispatch while performing a group of operations. This
is process-local exclusion, not an OS scheduler or shared-memory lock.
PT: Operação `with_exclusion`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `with_exclusion`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn with_exclusion<R>(&mut self,body:impl FnOnce(&mut Self)->R)->R { … }
```

[Source](../../crates/coco-runtime/src/os9_signals.rs#L53)

#### `send`

Send a signal through F$Send. 0 kills, 1 wakes; those do not enter our
pending table. Kernel permissions and existing-pending errors propagate.
PT: Operação `send`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `send`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn send(pid:u8,signal:u8)->Result<(),Error> { … }
```

[Source](../../crates/coco-runtime/src/os9_signals.rs#L59)

### src/platform.rs

#### `coco_std_open`

PT: Operação `coco_std_open`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `coco_std_open`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn coco_std_open(p:*const u8,mode:i16)->i16 { … }
```

[Source](../../crates/coco-runtime/src/platform.rs#L7)

#### `coco_std_close`

PT: Operação `coco_std_close`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `coco_std_close`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn coco_std_close(fd:i16)->i16 { … }
```

[Source](../../crates/coco-runtime/src/platform.rs#L10)

#### `coco_std_dup`

PT: Operação `coco_std_dup`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `coco_std_dup`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn coco_std_dup(fd:i16)->i16 { … }
```

[Source](../../crates/coco-runtime/src/platform.rs#L12)

#### `coco_std_read`

PT: Operação `coco_std_read`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `coco_std_read`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn coco_std_read(fd:i16,p:*mut u8,n:u16)->i16 { … }
```

[Source](../../crates/coco-runtime/src/platform.rs#L15)

#### `coco_std_write`

PT: Operação `coco_std_write`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `coco_std_write`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn coco_std_write(fd:i16,p:*const u8,n:u16)->i16 { … }
```

[Source](../../crates/coco-runtime/src/platform.rs#L17)

#### `coco_std_seek`

PT: Operação `coco_std_seek`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `coco_std_seek`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn coco_std_seek(fd:i16,pos:u32)->i16 { … }
```

[Source](../../crates/coco-runtime/src/platform.rs#L20)

#### `coco_std_tell`

PT: Operação `coco_std_tell`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `coco_std_tell`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn coco_std_tell(fd:i16,pos:*mut u32)->i16 { … }
```

[Source](../../crates/coco-runtime/src/platform.rs#L22)

#### `coco_std_sync`

PT: Operação `coco_std_sync`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `coco_std_sync`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn coco_std_sync(fd:i16)->i16 { … }
```

[Source](../../crates/coco-runtime/src/platform.rs#L25)

#### `coco_std_set_len`

PT: Operação `coco_std_set_len`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `coco_std_set_len`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn coco_std_set_len(fd:i16,size:u32)->i16 { … }
```

[Source](../../crates/coco-runtime/src/platform.rs#L27)

#### `coco_std_file_size`

PT: Operação `coco_std_file_size`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `coco_std_file_size`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn coco_std_file_size(fd:i16,size:*mut u32)->i16 { … }
```

[Source](../../crates/coco-runtime/src/platform.rs#L29)

#### `coco_std_stat`

PT: Operação `coco_std_stat`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `coco_std_stat`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn coco_std_stat(p:*const u8,size:*mut u32,kind:*mut i16)->i16 { … }
```

[Source](../../crates/coco-runtime/src/platform.rs#L32)

#### `coco_std_rename`

PT: Operação `coco_std_rename`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `coco_std_rename`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn coco_std_rename(a:*const u8,b:*const u8)->i16 { … }
```

[Source](../../crates/coco-runtime/src/platform.rs#L35)

#### `coco_std_remove`

PT: Operação `coco_std_remove`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `coco_std_remove`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn coco_std_remove(p:*const u8)->i16 { … }
```

[Source](../../crates/coco-runtime/src/platform.rs#L37)

#### `coco_std_is_terminal`

PT: Operação `coco_std_is_terminal`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `coco_std_is_terminal`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn coco_std_is_terminal(fd:i16)->i16 { … }
```

[Source](../../crates/coco-runtime/src/platform.rs#L40)

#### `coco_service_dir_close`

PT: Operação `coco_service_dir_close`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `coco_service_dir_close`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn coco_service_dir_close(fd:i16)->i16 { … }
```

[Source](../../crates/coco-runtime/src/platform.rs#L43)

#### `coco_std_file_kind`

PT: Operação `coco_std_file_kind`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `coco_std_file_kind`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn coco_std_file_kind(fd:i16,kind:*mut i16)->i16 { … }
```

[Source](../../crates/coco-runtime/src/platform.rs#L49)

#### `coco_std_readonly`

PT: Operação `coco_std_readonly`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `coco_std_readonly`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn coco_std_readonly(fd:i16,value:i16)->i16 { … }
```

[Source](../../crates/coco-runtime/src/platform.rs#L52)

#### `coco_std_chmod`

PT: Operação `coco_std_chmod`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `coco_std_chmod`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn coco_std_chmod(p:*const u8,value:i16)->i16 { … }
```

[Source](../../crates/coco-runtime/src/platform.rs#L54)

#### `coco_std_getcwd`

PT: Operação `coco_std_getcwd`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `coco_std_getcwd`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn coco_std_getcwd(p:*mut u8,n:u16)->i16 { … }
```

[Source](../../crates/coco-runtime/src/platform.rs#L57)

#### `coco_std_chdir`

PT: Operação `coco_std_chdir`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `coco_std_chdir`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn coco_std_chdir(p:*const u8)->i16 { … }
```

[Source](../../crates/coco-runtime/src/platform.rs#L59)

#### `coco_std_mkdir`

PT: Operação `coco_std_mkdir`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `coco_std_mkdir`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn coco_std_mkdir(p:*const u8)->i16 { … }
```

[Source](../../crates/coco-runtime/src/platform.rs#L62)

#### `coco_std_rmdir`

PT: Operação `coco_std_rmdir`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `coco_std_rmdir`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn coco_std_rmdir(p:*const u8)->i16 { … }
```

[Source](../../crates/coco-runtime/src/platform.rs#L64)

#### `coco_runtime_capture_args`

PT: Operação `coco_runtime_capture_args`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `coco_runtime_capture_args`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn coco_runtime_capture_args(argc:i16,argv:*const *const u8)->i16 { … }
```

[Source](../../crates/coco-runtime/src/platform.rs#L67)

#### `coco_runtime_argc`

PT: Operação `coco_runtime_argc`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `coco_runtime_argc`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn coco_runtime_argc()->i16 { … }
```

[Source](../../crates/coco-runtime/src/platform.rs#L70)

#### `coco_runtime_arg`

PT: Operação `coco_runtime_arg`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `coco_runtime_arg`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn coco_runtime_arg(index:i16)->*const core::ffi::c_char { … }
```

[Source](../../crates/coco-runtime/src/platform.rs#L72)

### src/process.rs

#### `exit`

Terminate the application. DECB restores BASIC's entry stack and DP; OS-9
exits the process. Destructors do not run; explicitly close files first.
PT: Operação `exit`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `exit`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn exit(status:u8)->! { … }
```

[Source](../../crates/coco-runtime/src/process.rs#L9)

#### `panic`

PT: Operação `panic`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `panic`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn panic(info:&PanicInfo)->! { … }
```

[Source](../../crates/coco-runtime/src/process.rs#L15)

#### `out_of_memory`

PT: Operação `out_of_memory`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `out_of_memory`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn out_of_memory(layout:Layout)->! { … }
```

[Source](../../crates/coco-runtime/src/process.rs#L22)

#### `os9`

PT: Interface pública `os9`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `os9`; see the module contract and bilingual reference.

```rust
pub mod os9;
```

[Source](../../crates/coco-runtime/src/process.rs#L45)

### src/swap.rs

#### `BackingStore`

PT: Armazenamento binário de tamanho fixo. EN: Fixed-size binary backing store.

```rust
pub trait BackingStore {
    fn len(&self)->u32;
    fn is_empty(&self)->bool{self.len()==0}
    fn read_at(&mut self,offset:u32,out:&mut[u8])->Result<()>;
    fn write_at(&mut self,offset:u32,data:&[u8])->Result<()>;
    fn flush(&mut self)->Result<()>;
}
```

[Source](../../crates/coco-runtime/src/swap.rs#L10)

#### `SwapFile`

PT: Arquivo exclusivo; tamanho fixo e offsets em bytes.
EN: Exclusively owned file; fixed size and byte offsets. No automatic deletion.

```rust
pub struct SwapFile { file:File,bytes:u32 }
```

[Source](../../crates/coco-runtime/src/swap.rs#L19)

#### `create_new`

PT: Cria somente se não existir e preenche com zeros; disco cheio retorna erro.
EN: Create only if absent and initialize to zero; disk-full errors propagate.
A failed creation may leave a partial file, which the caller can remove.

```rust
pub fn create_new(path:&str,bytes:u32)->Result<Self> { … }
```

[Source](../../crates/coco-runtime/src/swap.rs#L24)

#### `open`

PT: Reabre um arquivo existente sem truncar. EN: Reopen an existing file without truncation.

```rust
pub fn open(path:&str)->Result<Self> { … }
```

[Source](../../crates/coco-runtime/src/swap.rs#L32)

#### `len`

```rust
pub fn len(&self)->u32 { … }
```

[Source](../../crates/coco-runtime/src/swap.rs#L37)

#### `is_empty`

```rust
pub fn is_empty(&self)->bool { … }
```

[Source](../../crates/coco-runtime/src/swap.rs#L38)

#### `save`

PT: Salva o buffer inteiro no offset sem alterar seu tamanho.
EN: Save the whole buffer at the byte offset without resizing the store.

```rust
pub fn save(&mut self,offset:u32,data:&[u8])->Result<()> { … }
```

[Source](../../crates/coco-runtime/src/swap.rs#L45)

#### `restore`

PT: Restaura exatamente o tamanho do buffer. EN: Restore exactly the buffer's length.

```rust
pub fn restore(&mut self,offset:u32,out:&mut[u8])->Result<()> { … }
```

[Source](../../crates/coco-runtime/src/swap.rs#L49)

#### `flush`

PT: Confirma escritas pelo contrato do filesystem. EN: Commit writes under the filesystem's flush contract.

```rust
pub fn flush(&mut self)->Result<()> { … }
```

[Source](../../crates/coco-runtime/src/swap.rs#L53)

#### `close`

PT: Tenta flush e fechamento, retornando o primeiro erro.
EN: Attempt both flush and close, returning the first error.

```rust
pub fn close(mut self)->Result<()> { … }
```

[Source](../../crates/coco-runtime/src/swap.rs#L56)

#### `CacheSlot`

PT: Metadados de uma posição do cache; fornecidos pelo chamador.
EN: Metadata for one cache slot, supplied by the caller.

```rust
pub struct CacheSlot { page:u32,valid:bool,dirty:bool }
```

[Source](../../crates/coco-runtime/src/swap.rs#L67)

#### `EMPTY`

```rust
pub const EMPTY:Self;
```

[Source](../../crates/coco-runtime/src/swap.rs#L68)

#### `PageCache`

PT: Cache FIFO de páginas; offsets virtuais u32 não são ponteiros Rust.
EN: FIFO page cache; u32 virtual offsets are not Rust pointers.
The store size must be a multiple of PAGE_BYTES. Cache storage and metadata
are caller-owned. A borrowed page prevents another cache access until released.
Flush explicitly before dropping: dropping does not write dirty pages.

PT: Uma página emprestada impede trocá-la. EN: A borrowed page cannot be evicted.
```compile_fail
use coco_runtime::swap::{BackingStore,PageCache};
fn invalid<S:BackingStore>(cache:&mut PageCache<'_, '_, S,256>){
let page=cache.page(0).unwrap();
let _other=cache.page_mut(1).unwrap();
assert_eq!(page[0],0);
}
```

```rust
pub struct PageCache<'a,'s,S:BackingStore,const PAGE_BYTES:usize>{
    store:&'s mut S,bytes:&'a mut[u8],slots:&'a mut[CacheSlot],next:usize,pages:u32,
}
```

[Source](../../crates/coco-runtime/src/swap.rs#L85)

#### `new`

PT: Inicializa metadados; não aloca nem lê o arquivo.
EN: Initialize metadata without allocation or backing-store reads.

```rust
pub fn new(store:&'s mut S,bytes:&'a mut[u8],slots:&'a mut[CacheSlot])->Result<Self> { … }
```

[Source](../../crates/coco-runtime/src/swap.rs#L91)

#### `page_count`

```rust
pub fn page_count(&self)->u32 { … }
```

[Source](../../crates/coco-runtime/src/swap.rs#L96)

#### `capacity_pages`

```rust
pub fn capacity_pages(&self)->usize { … }
```

[Source](../../crates/coco-runtime/src/swap.rs#L97)

#### `page`

PT: Lê uma página, carregando-a se necessário. EN: Read a page, loading it on a miss.

```rust
pub fn page(&mut self,page:u32)->Result<&[u8]> { … }
```

[Source](../../crates/coco-runtime/src/swap.rs#L117)

#### `page_mut`

PT: Empresta página mutável e marca como suja. EN: Borrow a mutable page and mark it dirty.

```rust
pub fn page_mut(&mut self,page:u32)->Result<&mut[u8]> { … }
```

[Source](../../crates/coco-runtime/src/swap.rs#L119)

#### `flush`

PT: Escreve páginas sujas e confirma o armazenamento; permite repetir após erro.
EN: Write dirty pages and flush the store; retry is possible after an error.

```rust
pub fn flush(&mut self)->Result<()> { … }
```

[Source](../../crates/coco-runtime/src/swap.rs#L122)

#### `invalidate`

PT: Confirma e invalida o cache antes de acessar dados pelo arquivo diretamente.
EN: Flush and invalidate before accessing the backing file directly.

```rust
pub fn invalidate(&mut self)->Result<()> { … }
```

[Source](../../crates/coco-runtime/src/swap.rs#L125)

### src/sync.rs

#### `DeferredDrops`

Each handle reserves a slot before it can enter an interrupt. Dropping it
only publishes that slot, so release never allocates or overflows a queue.
PT: Interface pública `DeferredDrops`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `DeferredDrops`; see the module contract and bilingual reference.

```rust
pub struct DeferredDrops<const N:usize>{slots:UnsafeCell<[Slot;N]>}
```

[Source](../../crates/coco-runtime/src/sync.rs#L12)

#### `new`

PT: Constrói o valor; consulte as validações e os efeitos de inicialização no contrato do tipo.

EN: Construct the value; see the type contract for validation and initialization effects.

```rust
pub const fn new()->Self { … }
```

[Source](../../crates/coco-runtime/src/sync.rs#L20)

#### `available`

PT: Operação `available`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `available`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn available(&self)->usize { … }
```

[Source](../../crates/coco-runtime/src/sync.rs#L24)

#### `try_wrap`

This transfers an existing strong reference; it does not allocate. If
full, the original Arc is returned without changing its strong count.
PT: Operação `try_wrap`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `try_wrap`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn try_wrap<T:Send+Sync+'static>(&'static self,arc:Arc<T>)->Result<DeferredArc<T,N>,Arc<T>> { … }
```

[Source](../../crates/coco-runtime/src/sync.rs#L29)

#### `drain`

Release at most limit queued references, outside the critical section.
# Safety
Call only from main context, where allocation, deallocation and arbitrary
T destructors are permitted. Never call from IRQ/FIRQ/NMI/signal handlers.
PT: Operação `drain`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `drain`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub unsafe fn drain(&self,limit:usize)->usize { … }
```

[Source](../../crates/coco-runtime/src/sync.rs#L38)

#### `DeferredArc`

Clone with try_clone before or during IRQ/FIRQ. Every handle holds a queue
reservation. Its Drop defers the reference decrement and any destructor.
PT: Interface pública `DeferredArc`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `DeferredArc`; see the module contract and bilingual reference.

```rust
pub struct DeferredArc<T:Send+Sync+'static,const N:usize>{arc:ManuallyDrop<Arc<T>>,queue:&'static DeferredDrops<N>,slot:usize}
```

[Source](../../crates/coco-runtime/src/sync.rs#L49)

#### `try_clone`

PT: Operação `try_clone`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `try_clone`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn try_clone(&self)->Option<Self> { … }
```

[Source](../../crates/coco-runtime/src/sync.rs#L53)

#### `strong_count`

PT: Operação `strong_count`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `strong_count`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn strong_count(&self)->usize { … }
```

[Source](../../crates/coco-runtime/src/sync.rs#L56)

### src/time.rs

#### `calendar`

Native calendar fields: year since 1900, month, day, hour, minute, second.
OS-9 installations without a working RTC may supply unset calendar fields.
PT: Operação `calendar`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `calendar`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn calendar()->Result<[u8;6]> { … }
```

[Source](../../crates/coco-runtime/src/time.rs#L7)

#### `sleep_ticks`

Scheduler ticks, whose frequency is an OS configuration property. Zero is
rejected because OS-9 interprets it as an indefinite wait.
PT: Operação `sleep_ticks`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `sleep_ticks`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn sleep_ticks(ticks:u16)->Result<u16> { … }
```

[Source](../../crates/coco-runtime/src/time.rs#L15)

### src/wide.rs

#### `Wide`

PT: Interface pública `Wide`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `Wide`; see the module contract and bilingual reference.

```rust
pub struct Wide(pub [u8;16]) { … }
```

[Source](../../crates/coco-runtime/src/wide.rs#L6)

#### `ZERO`

PT: Interface pública `ZERO`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `ZERO`; see the module contract and bilingual reference.

```rust
pub const ZERO:Self;
```

[Source](../../crates/coco-runtime/src/wide.rs#L10)

#### `compare`

PT: Operação `compare`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `compare`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn compare(self,b:Self)->Ordering { … }
```

[Source](../../crates/coco-runtime/src/wide.rs#L13)

#### `add`

PT: Operação `add`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `add`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn add(self,b:Self)->(Self,bool) { … }
```

[Source](../../crates/coco-runtime/src/wide.rs#L19)

#### `sub`

PT: Operação `sub`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `sub`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn sub(self,b:Self)->(Self,bool) { … }
```

[Source](../../crates/coco-runtime/src/wide.rs#L26)

#### `shl1`

PT: Operação `shl1`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `shl1`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn shl1(self)->(Self,bool) { … }
```

[Source](../../crates/coco-runtime/src/wide.rs#L33)

#### `mul`

PT: Operação `mul`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `mul`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn mul(self,b:Self)->Self { … }
```

[Source](../../crates/coco-runtime/src/wide.rs#L40)

#### `div_rem`

PT: Operação `div_rem`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `div_rem`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn div_rem(self,b:Self)->Option<(Self,Self)> { … }
```

[Source](../../crates/coco-runtime/src/wide.rs#L52)

#### `write_decimal`

PT: Operação `write_decimal`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `write_decimal`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn write_decimal(self,out:&mut impl fmt::Write)->fmt::Result { … }
```

[Source](../../crates/coco-runtime/src/wide.rs#L63)

## coco-graphics

### src/canvas.rs

#### `Point`

PT: Posição lógica com sinal. EN: Signed logical position.

```rust
pub struct Point { pub x:i16,pub y:i16 }
```

[Source](../../crates/coco-graphics/src/canvas.rs#L5)

#### `new`

```rust
pub const fn new(x:i16,y:i16)->Self { … }
```

[Source](../../crates/coco-graphics/src/canvas.rs#L6)

#### `Rect`

PT: Retângulo lógico semiaberto. EN: Half-open logical rectangle.

```rust
pub struct Rect { pub origin:Point,pub width:u16,pub height:u16 }
```

[Source](../../crates/coco-graphics/src/canvas.rs#L9)

#### `new`

```rust
pub const fn new(x:i16,y:i16,width:u16,height:u16)->Self { … }
```

[Source](../../crates/coco-graphics/src/canvas.rs#L10)

#### `Canvas`

PT: Empréstimo de desenho com política explícita. EN: Drawing borrow with explicit policy.

```rust
pub struct Canvas<'s,'m,M:VideoMode>{pub(crate) surface:&'s mut Surface<'m,M>,pub(crate) policy:ColorConflictPolicy,width:u16,height:u16}
```

[Source](../../crates/coco-graphics/src/canvas.rs#L12)

#### `new`

PT: Espaço lógico quadrado 256×192. EN: Square-unit logical 256×192 space.

```rust
pub fn new(surface:&'s mut Surface<'m,M>,policy:ColorConflictPolicy)->Self { … }
```

[Source](../../crates/coco-graphics/src/canvas.rs#L36)

#### `for_display`

PT: Geometria de exibição do modo, independente da escala do emulador.
EN: Mode display geometry, independent of emulator output scaling.

```rust
pub fn for_display(surface:&'s mut Surface<'m,M>,policy:ColorConflictPolicy)->Self { … }
```

[Source](../../crates/coco-graphics/src/canvas.rs#L39)

#### `native`

PT: Sem transformação de proporção. EN: Without aspect transformation.

```rust
pub fn native(surface:&'s mut Surface<'m,M>,policy:ColorConflictPolicy)->Self { … }
```

[Source](../../crates/coco-graphics/src/canvas.rs#L41)

#### `with_logical_size`

PT: Sobrescreve as dimensões lógicas; o chamador define a proporção.
EN: Override logical dimensions; the caller defines the aspect ratio.

```rust
pub fn with_logical_size(mut self,width:u16,height:u16)->Result<Self> { … }
```

[Source](../../crates/coco-graphics/src/canvas.rs#L44)

#### `dimensions`

```rust
pub fn dimensions(&self)->(u16,u16) { … }
```

[Source](../../crates/coco-graphics/src/canvas.rs#L48)

#### `policy`

```rust
pub fn policy(&self)->ColorConflictPolicy { … }
```

[Source](../../crates/coco-graphics/src/canvas.rs#L49)

#### `clear`

PT: Limpa a superfície toda. EN: Clear the whole surface.

```rust
pub fn clear(&mut self,color:M::Color) { … }
```

[Source](../../crates/coco-graphics/src/canvas.rs#L51)

#### `pixel`

PT: Pixel lógico; coordenadas externas são recortadas. EN: Logical pixel; outside coordinates are clipped.

```rust
pub fn pixel(&mut self,p:Point,color:M::Color)->Result<()> { … }
```

[Source](../../crates/coco-graphics/src/canvas.rs#L53)

#### `fill_rect`

PT: Preenchimento recortado, transformado antes dos kernels. EN: Clipped fill transformed before kernels.

```rust
pub fn fill_rect(&mut self,r:Rect,color:M::Color)->Result<()> { … }
```

[Source](../../crates/coco-graphics/src/canvas.rs#L61)

#### `rect`

PT: Operação `rect`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `rect`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn rect(&mut self,r:Rect,color:M::Color)->Result<()> { … }
```

[Source](../../crates/coco-graphics/src/canvas.rs#L71)

#### `line`

PT: Linha Bresenham com recorte por pixel e trabalho limitado a 65536 passos.
EN: Bresenham line with pixel clipping and at most 65536 steps.

```rust
pub fn line(&mut self,from:Point,to:Point,color:M::Color)->Result<()> { … }
```

[Source](../../crates/coco-graphics/src/canvas.rs#L81)

#### `line_with_poll`

PT: Linha nativa ou com tabelas 256×192; callback a cada oito passos. true cancela.
EN: Native or 256×192 lookup line; callback every eight steps. true cancels.
Returns true on completion, false on cancellation; partial pixels remain.

```rust
pub fn line_with_poll(&mut self,from:Point,to:Point,color:M::Color,mut cancel:impl FnMut()->bool)->Result<bool> { … }
```

[Source](../../crates/coco-graphics/src/canvas.rs#L85)

#### `ellipse`

PT: Elipse com dimensões até o tamanho do canvas; posição pode ser recortada.
EN: Ellipse up to canvas size; its position may be clipped.

```rust
pub fn ellipse(&mut self,r:Rect,color:M::Color,filled:bool)->Result<()> { … }
```

[Source](../../crates/coco-graphics/src/canvas.rs#L101)

#### `ellipse_with_poll`

PT: Elipse por intervalos com lookup de quadrados; callback por linha nativa.
EN: Span ellipse with square lookup; callback once per native row.
Returns true on completion, false on cancellation; partial pixels remain.

```rust
pub fn ellipse_with_poll(&mut self,r:Rect,color:M::Color,filled:bool,mut cancel:impl FnMut()->bool)->Result<bool> { … }
```

[Source](../../crates/coco-graphics/src/canvas.rs#L105)

#### `circle`

PT: Círculo lógico corrigido para a saída 4:3. EN: Logical circle corrected for 4:3 output.

```rust
pub fn circle(&mut self,center:Point,radius:u16,color:M::Color,filled:bool)->Result<()> { … }
```

[Source](../../crates/coco-graphics/src/canvas.rs#L129)

#### `circle_with_poll`

PT: Círculo cancelável entre linhas nativas. EN: Circle cancellable between native rows.
Returns true on completion, false on cancellation; partial pixels remain.

```rust
pub fn circle_with_poll(&mut self,center:Point,radius:u16,color:M::Color,filled:bool,cancel:impl FnMut()->bool)->Result<bool> { … }
```

[Source](../../crates/coco-graphics/src/canvas.rs#L132)

#### `minimum_text_zoom`

PT: Zoom mínimo que representa cada pixel da fonte. EN: Minimum zoom retaining every font pixel.

```rust
pub fn minimum_text_zoom(&self)->u8 { … }
```

[Source](../../crates/coco-graphics/src/canvas.rs#L139)

#### `text`

PT: Texto com escala uniforme; None escolhe zoom mínimo. EN: Uniformly scaled text; None chooses minimum zoom.

```rust
pub fn text(&mut self,origin:Point,text:&str,font:&Font<'_>,foreground:M::Color,background:Option<M::Color>,zoom:Option<u8>)->Result<()> { … }
```

[Source](../../crates/coco-graphics/src/canvas.rs#L141)

#### `bitmap`

PT: Bitmap monocromático MSB, linhas com stride explícito. EN: MSB monochrome bitmap with explicit row stride.

```rust
pub fn bitmap(&mut self,origin:Point,size:(u16,u16),stride:usize,bytes:&[u8],foreground:M::Color,background:Option<M::Color>)->Result<()> { … }
```

[Source](../../crates/coco-graphics/src/canvas.rs#L155)

### src/compiled_font.rs

#### `GlyphPacket`

PT: Pacote ABI das rotinas geradas; ponteiro em X. EN: Generated routine ABI packet; pointer in X.

```rust
pub struct GlyphPacket { pub destination:*mut u8, pub foreground:u8, pub background:u8 }
```

[Source](../../crates/coco-graphics/src/compiled_font.rs#L7)

#### `GlyphRoutine`

PT: Rotina de um glifo/alinhamento. EN: One glyph/alignment routine.

```rust
pub type GlyphRoutine=unsafe extern "C" fn(*const GlyphPacket);
```

[Source](../../crates/coco-graphics/src/compiled_font.rs#L9)

#### `CompiledGlyph`

PT: Tabela de alinhamentos para um código Latin-1. EN: Alignment table for one Latin-1 code.

```rust
pub struct CompiledGlyph { pub code:u8, pub routines:&'static[GlyphRoutine] }
```

[Source](../../crates/coco-graphics/src/compiled_font.rs#L11)

#### `CompiledFont`

PT: Descritor gerado de fonte e layout físico. EN: Generated font and physical layout descriptor.

```rust
pub struct CompiledFont {
    width:u16,height:u16,bytes:usize,kind:u8,
    glyph_width:u16,glyph_height:u16,x_step:u16,
    glyphs:&'static[CompiledGlyph],
}
```

[Source](../../crates/coco-graphics/src/compiled_font.rs#L13)

#### `geometry`

PT: Geometria nativa (largura, altura, bytes, família de layout).
EN: Native geometry (width, height, bytes, layout family).

```rust
pub const fn geometry(&self)->(u16,u16,usize,u8) { … }
```

[Source](../../crates/coco-graphics/src/compiled_font.rs#L21)

#### `cell_size`

PT: Retângulo opaco de um glifo. EN: Opaque glyph rectangle.

```rust
pub const fn cell_size(&self)->(u16,u16) { … }
```

[Source](../../crates/coco-graphics/src/compiled_font.rs#L23)

#### `x_step`

PT: Alinhamento horizontal aceito. EN: Accepted horizontal alignment.

```rust
pub const fn x_step(&self)->u16 { … }
```

[Source](../../crates/coco-graphics/src/compiled_font.rs#L25)

#### `unsafe`

PT: Constrói descritor confiável gerado. EN: Construct a trusted generated descriptor.
# Safety
All routines must obey GlyphPacket's ABI, preserve Y/U/DP/S and return
normally. Their writes must be confined to the stated glyph rectangle
with correct packed layout, stride and alignment. For each code, provide
(pixels_per_byte / x_step) * vertical_phases routines, x phase first;
SG4 has two vertical phases, other modes one. Geometry/kind/bytes must
match a supported native mode. x_step divides pixels_per_byte.

```rust
pub const unsafe fn from_generated(width:u16,height:u16,bytes:usize,kind:u8,glyph_width:u16,glyph_height:u16,x_step:u16,glyphs:&'static[CompiledGlyph])->Self;
```

[Source](../../crates/coco-graphics/src/compiled_font.rs#L35)

#### `draw`

PT: Desenha um código Latin-1, validando tudo antes de escrever. EN: Draw a Latin-1 code, validating before any write.
Fore/background are native repeated bytes: monochrome 0/255, two-bit
0/85/170/255, semigraphics 0x8n0 or 0x8nf with the SAME color attribute.
SG requires RecolorGroup: untouched blocks in touched bytes may change
ink color. Margins belong to the caller; include them in source glyphs
for opaque cell clearing. Unsupported glyphs/alignment return an error.

```rust
pub fn draw(&self,memory:&mut[u8],x:u16,y:u16,code:u8,foreground:u8,background:u8,policy:ColorConflictPolicy)->Result<()> { … }
```

[Source](../../crates/coco-graphics/src/compiled_font.rs#L44)

### src/dynamic.rs

#### `DynamicColor`

PT: Cor lógica marcada; incompatibilidades são erros. EN: Tagged logical color; mismatches are errors.

```rust
pub enum DynamicColor{Binary(BinaryColor),Indexed(Index2),Semigraphics(SgColor)}
```

[Source](../../crates/coco-graphics/src/dynamic.rs#L6)

#### `AnySurface`

PT: Superfície escolhida em execução. EN: Runtime-selected surface.

```rust
pub enum AnySurface<'a>{
    Pmode0(Surface<'a,Pmode0>),
    Pmode1(Surface<'a,Pmode1>),
    Pmode2(Surface<'a,Pmode2>),
    Pmode3(Surface<'a,Pmode3>),
    Pmode4(Surface<'a,Pmode4>),
    Sg4(Surface<'a,Sg4>),
    Sg8(Surface<'a,Sg8>),
    Sg12(Surface<'a,Sg12>),
    Sg24(Surface<'a,Sg24>),
}
```

[Source](../../crates/coco-graphics/src/dynamic.rs#L11)

#### `new`

PT: Constrói o valor; consulte as validações e os efeitos de inicialização no contrato do tipo.

EN: Construct the value; see the type contract for validation and initialization effects.

```rust
pub fn new(mode:Mode,memory:&'a mut[u8])->Result<Self> { … }
```

[Source](../../crates/coco-graphics/src/dynamic.rs#L36)

#### `mode`

PT: Operação `mode`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `mode`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn mode(&self)->Mode { … }
```

[Source](../../crates/coco-graphics/src/dynamic.rs#L50)

#### `bytes`

PT: Operação `bytes`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `bytes`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn bytes(&self)->&[u8] { … }
```

[Source](../../crates/coco-graphics/src/dynamic.rs#L63)

#### `clear`

PT: Limpa o destino conforme o contrato do tipo; não seleciona outro modo de vídeo.

EN: Clear the destination under its type contract; does not select a different video mode.

```rust
pub fn clear(&mut self,color:DynamicColor)->Result<()> { … }
```

[Source](../../crates/coco-graphics/src/dynamic.rs#L66)

#### `fill_rect`

PT: Preenche um retângulo lógico semiaberto, recortado antes de acessar a superfície.

EN: Fill a half-open logical rectangle, clipped before accessing the surface.

```rust
pub fn fill_rect(&mut self,rect:Rect,color:DynamicColor,policy:ColorConflictPolicy)->Result<()> { … }
```

[Source](../../crates/coco-graphics/src/dynamic.rs#L72)

#### `circle`

PT: Desenha um círculo lógico com diâmetro 2*r+1 e correção de proporção do canvas.

EN: Draw a logical circle with diameter 2*r+1 and the canvas aspect correction.

```rust
pub fn circle(&mut self,center:Point,radius:u16,color:DynamicColor,filled:bool,policy:ColorConflictPolicy)->Result<()> { … }
```

[Source](../../crates/coco-graphics/src/dynamic.rs#L78)

### src/font/another_tiny.rs

#### `WIDTH`

PT: Largura nativa. EN: Native width.

```rust
pub const WIDTH:u8;
```

[Source](../../crates/coco-graphics/src/font/another_tiny.rs#L5)

#### `HEIGHT`

PT: Altura com descendentes; corpo de cinco pixels. EN: Height including descenders; five-pixel body.

```rust
pub const HEIGHT:u8;
```

[Source](../../crates/coco-graphics/src/font/another_tiny.rs#L7)

#### `PT_BR_HEIGHT`

PT: Altura da extensão pt-BR, incluindo acentos. EN: PT-BR extension height including accents.

```rust
pub const PT_BR_HEIGHT:u8;
```

[Source](../../crates/coco-graphics/src/font/another_tiny.rs#L9)

#### `FIRST`

PT: Primeiro código Latin-1. EN: First Latin-1 code.

```rust
pub const FIRST:u8;
```

[Source](../../crates/coco-graphics/src/font/another_tiny.rs#L11)

#### `BITMAP`

```rust
pub static BITMAP:[u8;1344];
```

[Source](../../crates/coco-graphics/src/font/another_tiny.rs#L14)

#### `PT_BR_BITMAP`

```rust
pub static PT_BR_BITMAP:[u8;1792];
```

[Source](../../crates/coco-graphics/src/font/another_tiny.rs#L103)

#### `UPPER_HEIGHT`

PT: Maiúsculas ASCII 32–95 com corpo nativo 3×5, sem descendentes. EN: ASCII uppercase 32–95, native 3×5 body without descenders.

```rust
pub const UPPER_HEIGHT:u8;
```

[Source](../../crates/coco-graphics/src/font/another_tiny.rs#L219)

#### `UPPER_BITMAP`

```rust
pub static UPPER_BITMAP:[u8;320];
```

[Source](../../crates/coco-graphics/src/font/another_tiny.rs#L221)

### src/font/tiny5_mono.rs

#### `WIDTH`

PT: Largura de tinta; acrescente uma coluna vazia. EN: Ink width; add one blank column.

```rust
pub const WIDTH:u8;
```

[Source](../../crates/coco-graphics/src/font/tiny5_mono.rs#L7)

#### `HEIGHT`

PT: Altura que preserva todos os acentos Latin-1 e descendentes. EN: Height retaining all Latin-1 accents and descenders.

```rust
pub const HEIGHT:u8;
```

[Source](../../crates/coco-graphics/src/font/tiny5_mono.rs#L9)

#### `FIRST`

PT: Primeiro código Latin-1. EN: First Latin-1 code.

```rust
pub const FIRST:u8;
```

[Source](../../crates/coco-graphics/src/font/tiny5_mono.rs#L11)

#### `BITMAP`

```rust
pub static BITMAP:[u8;2240];
```

[Source](../../crates/coco-graphics/src/font/tiny5_mono.rs#L14)

### src/font/udzu_3x3.rs

#### `WIDTH`

PT: Largura nativa. EN: Native width.

```rust
pub const WIDTH:u8;
```

[Source](../../crates/coco-graphics/src/font/udzu_3x3.rs#L6)

#### `HEIGHT`

PT: Altura nativa. EN: Native height.

```rust
pub const HEIGHT:u8;
```

[Source](../../crates/coco-graphics/src/font/udzu_3x3.rs#L8)

#### `FIRST`

PT: Primeiro código ASCII. EN: First ASCII code.

```rust
pub const FIRST:u8;
```

[Source](../../crates/coco-graphics/src/font/udzu_3x3.rs#L10)

#### `BITMAP`

```rust
pub static BITMAP:[u8;288];
```

[Source](../../crates/coco-graphics/src/font/udzu_3x3.rs#L13)

### src/font.rs

#### `Font`

PT: Interface pública `Font`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `Font`; see the module contract and bilingual reference.

```rust
pub struct Font<'a> { data: Data<'a>, first: u8, width: u8, height: u8, compact_latin1:bool, right_margin:u8, bottom_margin:u8, capabilities:u8 }
```

[Source](../../crates/coco-graphics/src/font.rs#L9)

#### `new`

PT: Constrói o valor; consulte as validações e os efeitos de inicialização no contrato do tipo.

EN: Construct the value; see the type contract for validation and initialization effects.

```rust
pub fn new(data: &'a [u8], first: u8, width: u8, height: u8) -> Result<Self> { … }
```

[Source](../../crates/coco-graphics/src/font.rs#L13)

#### `from_mut`

PT: Empresta dados mutáveis do chamador, validando as métricas da fonte.

EN: Borrow caller-owned mutable data, validating font metrics.

```rust
pub fn from_mut(data: &'a mut [u8], first: u8, width: u8, height: u8) -> Result<Self> { … }
```

[Source](../../crates/coco-graphics/src/font.rs#L19)

#### `with_margins`

PT: Reserva margens dentro da célula; glifos e atributos não podem ocupá-las.
EN: Reserve margins within the cell; glyphs and attributes cannot occupy them.

```rust
pub fn with_margins(mut self, right:u8, bottom:u8)->Result<Self> { … }
```

[Source](../../crates/coco-graphics/src/font.rs#L25)

#### `ink_width`

PT: Largura disponível para tinta, sem a margem direita.
EN: Ink width excluding the right margin.

```rust
pub fn ink_width(&self)->u8 { … }
```

[Source](../../crates/coco-graphics/src/font.rs#L31)

#### `ink_height`

PT: Altura disponível para tinta, sem a margem inferior.
EN: Ink height excluding the bottom margin.

```rust
pub fn ink_height(&self)->u8 { … }
```

[Source](../../crates/coco-graphics/src/font.rs#L34)

#### `compact_latin1`

PT: Atlas compacto: ASCII 32–127 seguido de Latin-1 192–255.
EN: Compact atlas: ASCII 32–127 followed by Latin-1 192–255.
Codes 128–191 use `?`, except NBSP which uses space. The 160 stored
glyphs retain all Portuguese letters. Data are immutable.

```rust
pub fn compact_latin1(data:&'a[u8],width:u8,height:u8)->Result<Self> { … }
```

[Source](../../crates/coco-graphics/src/font.rs#L39)

#### `for_console`

PT: Perfil do console: somente 5×7 oferece minúsculas e negrito.
EN: Console profile: only 5×7 offers lowercase and bold.
Explicitly disabled capabilities remain disabled.

```rust
pub fn for_console(mut self)->Self { … }
```

[Source](../../crates/coco-graphics/src/font.rs#L47)

#### `console_small`

PT: Fonte pequena pt-BR, maiúsculas, corpo 3×5 e marcas em oito linhas.
EN: Small uppercase PT-BR font: 3×5 body and marks within eight rows.

```rust
pub fn console_small()->Font<'static> { … }
```

[Source](../../crates/coco-graphics/src/font.rs#L51)

#### `console_standard`

PT: Fonte 5×7 pt-BR com minúsculas e negrito. EN: 5×7 PT-BR font with lowercase and bold.

```rust
pub fn console_standard()->Font<'static> { … }
```

[Source](../../crates/coco-graphics/src/font.rs#L54)

#### `with_capabilities`

PT: Capacidades explícitas da fonte. EN: Explicit font capabilities.

```rust
pub fn with_capabilities(mut self,lowercase:bool,bold:bool)->Self { … }
```

[Source](../../crates/coco-graphics/src/font.rs#L56)

#### `supports_lowercase`

PT: Fonte oferece minúsculas. EN: Font supports lowercase.

```rust
pub fn supports_lowercase(&self)->bool { … }
```

[Source](../../crates/coco-graphics/src/font.rs#L58)

#### `supports_bold`

PT: Fonte oferece negrito. EN: Font supports bold.

```rust
pub fn supports_bold(&self)->bool { … }
```

[Source](../../crates/coco-graphics/src/font.rs#L60)

#### `glyph_rows`

PT: Linhas raw do glifo/fallback; respeite ink_width/ink_height ao desenhar.
EN: Raw glyph/fallback rows; honor ink_width/ink_height when drawing.

```rust
pub fn glyph_rows(&self,mut glyph:u8)->Option<&[u8]> { … }
```

[Source](../../crates/coco-graphics/src/font.rs#L63)

#### `width`

PT: Operação `width`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `width`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn width(&self) -> u8 { … }
```

[Source](../../crates/coco-graphics/src/font.rs#L78)

#### `height`

PT: Operação `height`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `height`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn height(&self) -> u8 { … }
```

[Source](../../crates/coco-graphics/src/font.rs#L81)

#### `first`

PT: Operação `first`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `first`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn first(&self) -> u8 { … }
```

[Source](../../crates/coco-graphics/src/font.rs#L84)

#### `data`

PT: Operação `data`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `data`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn data(&self) -> &[u8] { … }
```

[Source](../../crates/coco-graphics/src/font.rs#L87)

#### `data_mut`

PT: Operação `data_mut`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `data_mut`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn data_mut(&mut self) -> Option<&mut [u8]> { … }
```

[Source](../../crates/coco-graphics/src/font.rs#L90)

#### `glyph_count`

PT: Operação `glyph_count`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `glyph_count`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn glyph_count(&self) -> usize { … }
```

[Source](../../crates/coco-graphics/src/font.rs#L93)

#### `set_glyph`

PT: Substitui as linhas de um glifo existente; exige fonte mutável e comprimento igual à altura.

EN: Replace the rows of an existing glyph; requires a mutable font and a length equal to its height.

```rust
pub fn set_glyph(&mut self, glyph: u8, rows: &[u8]) -> Result<()> { … }
```

[Source](../../crates/coco-graphics/src/font.rs#L96)

#### `row`

PT: Consulta uma linha MSB do glifo, usando o fallback documentado quando ausente.

EN: Read an MSB glyph row, using the documented fallback when absent.

```rust
pub fn row(&self, glyph: u8, row: u8) -> u8 { … }
```

[Source](../../crates/coco-graphics/src/font.rs#L107)

#### `FONT_FIRST`

PT: Primeiro código e quantidade de glifos dos presets. EN: Preset first code and glyph count.

```rust
pub const FONT_FIRST:u8;
```

[Source](../../crates/coco-graphics/src/font.rs#L216)

#### `FONT_GLYPHS`

```rust
pub const FONT_GLYPHS:usize;
```

[Source](../../crates/coco-graphics/src/font.rs#L218)

#### `FONT_5X8`

PT: 5×8, ASCII/minúsculas e acentuação pt-BR nos códigos Latin-1 de 32 a 255.
EN: 5×8, ASCII/lowercase and pt-BR accents in Latin-1 slots 32 through 255.
Unsupported extended characters use `?`; U+00A0 is a blank. Data is editable
by copying it into caller RAM and constructing Font::from_mut.

```rust
pub static FONT_5X8:[u8;1792];
```

[Source](../../crates/coco-graphics/src/font.rs#L276)

#### `FONT_6X8`

PT: Interface pública `FONT_6X8`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `FONT_6X8`; see the module contract and bilingual reference.

```rust
pub static FONT_6X8: [u8; 1792];
```

[Source](../../crates/coco-graphics/src/font.rs#L308)

#### `FONT_8X8`

PT: Interface pública `FONT_8X8`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `FONT_8X8`; see the module contract and bilingual reference.

```rust
pub static FONT_8X8: [u8; 1792];
```

[Source](../../crates/coco-graphics/src/font.rs#L312)

#### `FONT_4X8`

Compact PMODE 3 preset; custom 4-pixel fonts may improve legibility.
PT: Interface pública `FONT_4X8`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `FONT_4X8`; see the module contract and bilingual reference.

```rust
pub static FONT_4X8: [u8; 1792];
```

[Source](../../crates/coco-graphics/src/font.rs#L317)

#### `FONT_2X6`

Deliberately coarse SG bitmap preset; native VDG glyphs are more legible.
PT: Interface pública `FONT_2X6`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `FONT_2X6`; see the module contract and bilingual reference.

```rust
pub static FONT_2X6: [u8; 1344];
```

[Source](../../crates/coco-graphics/src/font.rs#L322)

#### `FONT_5X12`

PT: Interface pública `FONT_5X12`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `FONT_5X12`; see the module contract and bilingual reference.

```rust
pub static FONT_5X12: [u8; 2688];
```

[Source](../../crates/coco-graphics/src/font.rs#L326)

#### `FONT_6X12`

PT: Interface pública `FONT_6X12`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `FONT_6X12`; see the module contract and bilingual reference.

```rust
pub static FONT_6X12: [u8; 2688];
```

[Source](../../crates/coco-graphics/src/font.rs#L330)

#### `FONT_8X12`

PT: Interface pública `FONT_8X12`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `FONT_8X12`; see the module contract and bilingual reference.

```rust
pub static FONT_8X12: [u8; 2688];
```

[Source](../../crates/coco-graphics/src/font.rs#L334)

#### `FONT_4X12`

PT: Interface pública `FONT_4X12`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `FONT_4X12`; see the module contract and bilingual reference.

```rust
pub static FONT_4X12: [u8; 2688];
```

[Source](../../crates/coco-graphics/src/font.rs#L338)

#### `FONT_3X3_UPPER`

PT: Fonte original mínima 3×3, ASCII 32–95, maiúsculas; não contém acentos.
EN: Original minimal 3×3 font, ASCII 32–95, uppercase; no accents.
Add at least one blank column/row between cells. Very small glyphs sacrifice
detail: digit 0 and letter O intentionally share a shape. Unsupported
punctuation uses `?`; lowercase callers should uppercase their text first.

```rust
pub static FONT_3X3_UPPER:[u8;192];
```

[Source](../../crates/coco-graphics/src/font.rs#L346)

#### `FONT_3X5_UPPER`

PT: Fonte original 3×5, ASCII 32–95, maiúsculas; margens externas ao bitmap.
EN: Original 3×5 uppercase font, ASCII 32–95; margins are outside the bitmap.
Trim empty side columns for proportional layout; space has no ink and needs
an explicit advance. Lowercase and accents are intentionally not included.

```rust
pub static FONT_3X5_UPPER:[u8;320];
```

[Source](../../crates/coco-graphics/src/font.rs#L375)

#### `FONT_5X5_UPPER`

PT: Fonte original monoespaçada 5×5, ASCII 32–95, somente maiúsculas.
EN: Original monospaced 5×5 uppercase font, ASCII 32–95.
The bitmap is five columns wide even for narrow punctuation and spaces.
Add blank margins outside that cell; no lowercase or accented glyphs.

```rust
pub static FONT_5X5_UPPER:[u8;320];
```

[Source](../../crates/coco-graphics/src/font.rs#L408)

#### `FONT_3X8`

PT: Fonte monoespaçada estreita 3×8, com minúsculas e acentos pt-BR Latin-1.
EN: Narrow monospaced 3×8 font with lowercase and Latin-1 pt-BR accents.
Uses four-pixel cells including one blank margin, supporting even origins.
Unavailable punctuation/extended symbols use `?`; U+00A0 is blank.

```rust
pub static FONT_3X8:[u8;1792];
```

[Source](../../crates/coco-graphics/src/font.rs#L441)

#### `another_tiny`

PT: Fonte 3×5 externa e extensão pt-BR. EN: External 3×5 font and PT-BR extension.

```rust
pub mod another_tiny;
```

[Source](../../crates/coco-graphics/src/font.rs#L477)

#### `tiny5_mono`

PT: Tiny5 Mono externo, dados sob OFL-1.1. EN: External Tiny5 Mono, font data under OFL-1.1.

```rust
pub mod tiny5_mono;
```

[Source](../../crates/coco-graphics/src/font.rs#L480)

#### `udzu_3x3`

PT: Microfonte 3×3 unicase de Udzu, domínio público. EN: Udzu public-domain 3×3 unicase microfont.

```rust
pub mod udzu_3x3;
```

[Source](../../crates/coco-graphics/src/font.rs#L484)

#### `FONT_5X7`

PT: Fonte monoespaçada 5×7 Latin-1, derivada da 5×8 original; cedilha de uma linha.
EN: Monospaced 5×7 Latin-1 font derived from the original 5×8; one-row cedilla.
Margins are external: add at least one blank column and row. Uppercase
accents use compact five-row bodies, as in FONT_5X8; no resampling.

```rust
pub static FONT_5X7:[u8;1568];
```

[Source](../../crates/coco-graphics/src/font.rs#L500)

#### `ConsoleMetrics`

PT: Métricas nativas do console; inclui espaçamento e linha de sublinhado.
EN: Native console metrics, including spacing and the underline scanline.

```rust
pub struct ConsoleMetrics{pub width:u16,pub height:u16,pub scale_x:u8,pub scale_y:u8,pub underline_y:u16,pub bottom_y:u16}
```

[Source](../../crates/coco-graphics/src/font.rs#L505)

#### `new`

PT: Margem direita ≥1; abaixo do glifo: espaço, sublinhado e espaço final.
EN: Right margin >=1; below glyph: gap, underline, final blank row.

```rust
pub fn new(font:&Font<'_>,geometry:crate::PixelGeometry,pitch:u8)->Result<Self> { … }
```

[Source](../../crates/coco-graphics/src/font.rs#L509)

### src/kernels.rs

#### `fill`

PT: Operação `fill`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `fill`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn fill(bytes:&mut[u8],value:u8) { … }
```

[Source](../../crates/coco-graphics/src/kernels.rs#L7)

#### `copy`

PT: Operação `copy`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `copy`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn copy(bytes:&mut[u8],from:usize,to:usize,count:usize) { … }
```

[Source](../../crates/coco-graphics/src/kernels.rs#L15)

#### `mask_runs`

```rust
pub fn mask_runs(bytes:&mut[u8],runs:&[u8],foreground:u8,background:u8)->u16 { … }
```

[Source](../../crates/coco-graphics/src/kernels.rs#L23)

#### `remap`

```rust
pub fn remap(bytes:&mut[u8],table:&[u8;256]) { … }
```

[Source](../../crates/coco-graphics/src/kernels.rs#L29)

### src/lib.rs

#### `mode`

```rust
pub mod mode;
```

[Source](../../crates/coco-graphics/src/lib.rs#L25)

#### `surface`

```rust
pub mod surface;
```

[Source](../../crates/coco-graphics/src/lib.rs#L26)

#### `canvas`

```rust
pub mod canvas;
```

[Source](../../crates/coco-graphics/src/lib.rs#L27)

#### `dynamic`

```rust
pub mod dynamic;
```

[Source](../../crates/coco-graphics/src/lib.rs#L28)

#### `font`

```rust
pub mod font;
```

[Source](../../crates/coco-graphics/src/lib.rs#L30)

#### `packed`

```rust
pub mod packed;
```

[Source](../../crates/coco-graphics/src/lib.rs#L31)

#### `Error`

PT: Falhas explícitas de desenho. EN: Explicit drawing failures.

```rust
pub enum Error {
    /// PT: Buffer curto. EN: Buffer is too small.
    BufferTooSmall,
    /// PT: Coordenada ou parâmetro inválido. EN: Invalid coordinate or parameter.
    InvalidInput,
    /// PT: Cor compartilhada incompatível. EN: Incompatible shared color.
    ColorConflict,
    /// PT: Bytes não canônicos. EN: Noncanonical bytes.
    NonCanonical,
    /// PT: Cor incompatível com o modo. EN: Color does not match the mode.
    ColorMismatch,
    /// PT: Operação indisponível, por exemplo fonte somente leitura. EN: Unsupported operation, e.g. a read-only font.
    Unsupported,
}
```

[Source](../../crates/coco-graphics/src/lib.rs#L41)

#### `Result`

PT: Resultado de desenho. EN: Drawing result.

```rust
pub type Result<T> = core::result::Result<T, Error>;
```

[Source](../../crates/coco-graphics/src/lib.rs#L56)

#### `compiled_font`

PT: Desenho por glifos compilados. EN: Compiled glyph rendering.

```rust
pub mod compiled_font;
```

[Source](../../crates/coco-graphics/src/lib.rs#L59)

### src/mode.rs

#### `Sealed`

```rust
pub trait Sealed {}
```

[Source](../../crates/coco-graphics/src/mode.rs#L2)

#### `BinaryColor`

PT: Bit apagado/aceso. EN: Off/on bitmap bit.

```rust
pub enum BinaryColor { Off, On }
```

[Source](../../crates/coco-graphics/src/mode.rs#L5)

#### `Index2`

PT: Índice validado 0..3. EN: Validated index in 0..3.

```rust
pub struct Index2(u8) { … }
```

[Source](../../crates/coco-graphics/src/mode.rs#L8)

#### `new`

PT: Valida o índice. EN: Validate an index.

```rust
pub const fn new(value: u8) -> Option<Self> { … }
```

[Source](../../crates/coco-graphics/src/mode.rs#L11)

#### `value`

PT: Valor do índice. EN: Index value.

```rust
pub const fn value(self) -> u8 { … }
```

[Source](../../crates/coco-graphics/src/mode.rs#L13)

#### `Ink`

PT: Códigos nativos SG. EN: Native SG color codes.

```rust
pub enum Ink { Green, Yellow, Blue, Red, Buff, Cyan, Magenta, Orange }
```

[Source](../../crates/coco-graphics/src/mode.rs#L18)

#### `new`

PT: Decodifica 0..7. EN: Decode 0..7.

```rust
pub const fn new(n: u8) -> Option<Self> { … }
```

[Source](../../crates/coco-graphics/src/mode.rs#L21)

#### `SgColor`

PT: Preto ou tinta SG. EN: Black or SG ink.

```rust
pub enum SgColor { Black, Ink(Ink) }
```

[Source](../../crates/coco-graphics/src/mode.rs#L25)

#### `ModeColor`

PT: Conversão interna de cores tipadas. EN: Internal typed-color encoding.

```rust
pub trait ModeColor: Copy { fn code(self) -> u8; fn from_code(code: u8) -> Self; }
```

[Source](../../crates/coco-graphics/src/mode.rs#L27)

#### `Mode`

PT: Identificação física, incluindo texto VDG. EN: Physical ID, including VDG text.

```rust
pub enum Mode { Vdg, Pmode0, Pmode1, Pmode2, Pmode3, Pmode4, Sg4, Sg8, Sg12, Sg24 }
```

[Source](../../crates/coco-graphics/src/mode.rs#L33)

#### `pixels`

PT: Resolução nativa; VDG representa a área de saída. EN: Native resolution; VDG denotes output area.

```rust
pub const fn pixels(self)->(u16,u16) { … }
```

[Source](../../crates/coco-graphics/src/mode.rs#L36)

#### `bytes`

PT: Bytes físicos. EN: Physical byte count.

```rust
pub const fn bytes(self)->usize { … }
```

[Source](../../crates/coco-graphics/src/mode.rs#L38)

#### `sam_bits`

PT: Seleção SAM V2..V0. EN: SAM V2..V0 selection.

```rust
pub const fn sam_bits(self)->u8 { … }
```

[Source](../../crates/coco-graphics/src/mode.rs#L40)

#### `pia_bits`

PT: AG/GM no PIA; CSS separado. EN: PIA AG/GM; CSS is separate.

```rust
pub const fn pia_bits(self)->u8 { … }
```

[Source](../../crates/coco-graphics/src/mode.rs#L42)

#### `extended_sg`

PT: Semigráfico estendido. EN: Extended semigraphics.

```rust
pub const fn extended_sg(self)->bool { … }
```

[Source](../../crates/coco-graphics/src/mode.rs#L44)

#### `text_repeats`

PT: Linhas de fetch por glifo VDG. EN: Fetch rows per VDG glyph.

```rust
pub const fn text_repeats(self)->usize { … }
```

[Source](../../crates/coco-graphics/src/mode.rs#L46)

#### `PixelGeometry`

PT: Geometria dos pixels em pontos VDG; não inclui escala do emulador.
EN: Pixel geometry in VDG dots; excludes emulator output scaling.

```rust
pub struct PixelGeometry{width:u16,height:u16}
```

[Source](../../crates/coco-graphics/src/mode.rs#L51)

#### `for_mode`

PT: Consulta um modo físico. EN: Query a physical mode.

```rust
pub const fn for_mode(mode:Mode)->Self { … }
```

[Source](../../crates/coco-graphics/src/mode.rs#L56)

#### `native_size`

PT: Dimensões nativas. EN: Native dimensions.

```rust
pub const fn native_size(self)->(u16,u16) { … }
```

[Source](../../crates/coco-graphics/src/mode.rs#L58)

#### `pixel_dots`

PT: Largura/altura de um pixel em pontos da referência 256×192.
EN: Pixel width/height in 256×192 reference dots.

```rust
pub const fn pixel_dots(self)->(u16,u16) { … }
```

[Source](../../crates/coco-graphics/src/mode.rs#L61)

#### `is_square`

PT: Pixels nativos quadrados. EN: Square native pixels.

```rust
pub const fn is_square(self)->bool { … }
```

[Source](../../crates/coco-graphics/src/mode.rs#L63)

#### `logical_size`

PT: Coordenadas nativas se quadradas, senão referência 256×192.
EN: Native coordinates if square, otherwise 256×192 reference space.

```rust
pub const fn logical_size(self)->(u16,u16) { … }
```

[Source](../../crates/coco-graphics/src/mode.rs#L66)

#### `square_dot_scale`

PT: Repetições inteiras mínimas para pontos de fonte quadrados.
EN: Minimum integer repetitions giving square font dots.

```rust
pub const fn square_dot_scale(self)->(u8,u8) { … }
```

[Source](../../crates/coco-graphics/src/mode.rs#L69)

#### `VideoMode`

PT: Modo selado, com kernel escolhido na compilação. EN: Sealed mode, selecting a kernel at compile time.

```rust
pub trait VideoMode: sealed::Sealed {
    type Color: ModeColor;
    /// PT: Geometria física compartilhada por desenho e fontes. EN: Physical geometry shared by primitives and fonts.
    const GEOMETRY:PixelGeometry=PixelGeometry::new(Self::WIDTH,Self::HEIGHT);
    const WIDTH:u16; const HEIGHT:u16; const BUFFER_BYTES:usize; const MODE:Mode;
    #[doc(hidden)] const KIND:u8;
}
```

[Source](../../crates/coco-graphics/src/mode.rs#L72)

#### `BitmapMode`

PT: Modo bitmap independente por pixel. EN: Bitmap with independent pixels.

```rust
pub trait BitmapMode: VideoMode {}
```

[Source](../../crates/coco-graphics/src/mode.rs#L80)

#### `Semigraphics`

PT: Modo de atributos compartilhados. EN: Shared-attribute mode.

```rust
pub trait Semigraphics: VideoMode<Color=SgColor> { const GROUP_HEIGHT:u16; }
```

[Source](../../crates/coco-graphics/src/mode.rs#L82)

#### `ExtendedSemigraphics`

PT: Modo SG com um par por byte. EN: SG mode with one pair per byte.

```rust
pub trait ExtendedSemigraphics: Semigraphics {}
```

[Source](../../crates/coco-graphics/src/mode.rs#L84)

### src/packed.rs

#### `paint_mask_runs`

PT: Expande pares `(contagem, máscara)` sobre todo o destino. Valida antes de escrever.
EN: Expand `(count, mask)` pairs over the complete destination, validating before writing.
Each output byte is `(mask & foreground) | (!mask & background)`.
Callers supply native packed color patterns; SG needs the same ink attribute
in both patterns, with black versus ink selected by the low block bits.

```rust
pub fn paint_mask_runs(destination:&mut[u8],runs:&[u8],foreground:u8,background:u8)->Result<()> { … }
```

[Source](../../crates/coco-graphics/src/packed.rs#L9)

### src/surface.rs

#### `ColorConflictPolicy`

PT: Resolução explícita dos atributos compartilhados. EN: Explicit shared-attribute resolution.

```rust
pub enum ColorConflictPolicy { RecolorGroup, PreserveGroupColor, RejectConflict }
```

[Source](../../crates/coco-graphics/src/surface.rs#L6)

#### `Surface`

PT: Empréstimo exclusivo de uma superfície tipada. EN: Exclusive typed surface borrow.

```rust
pub struct Surface<'a,M:VideoMode>{memory:&'a mut[u8],mode:PhantomData<M>}
```

[Source](../../crates/coco-graphics/src/surface.rs#L8)

#### `new`

PT: Valida e limpa a memória. EN: Validate and clear memory.

```rust
pub fn new(memory:&'a mut[u8])->Result<Self> { … }
```

[Source](../../crates/coco-graphics/src/surface.rs#L11)

#### `filled`

PT: Inicializa toda a memória com uma cor sem validar conteúdo anterior.
EN: Initialize all memory to one color without inspecting previous contents.

```rust
pub fn filled(memory:&'a mut[u8],color:M::Color)->Result<Self> { … }
```

[Source](../../crates/coco-graphics/src/surface.rs#L18)

#### `from_bytes`

PT: Importa sem alterar bytes, validando SG. EN: Import unchanged bytes, validating SG.

```rust
pub fn from_bytes(memory:&'a mut[u8])->Result<Self> { … }
```

[Source](../../crates/coco-graphics/src/surface.rs#L23)

#### `bytes`

PT: Bytes somente para leitura. EN: Read-only native bytes.

```rust
pub fn bytes(&self)->&[u8] { … }
```

[Source](../../crates/coco-graphics/src/surface.rs#L30)

#### `into_raw`

PT: Converte para acesso raw exclusivo. EN: Convert into exclusive raw access.

```rust
pub fn into_raw(self)->RawSurface<'a> { … }
```

[Source](../../crates/coco-graphics/src/surface.rs#L32)

#### `canvas`

PT: Canvas lógico 256×192 corrigido para 4:3. EN: 4:3-corrected logical 256×192 canvas.

```rust
pub fn canvas(&mut self,policy:ColorConflictPolicy)->Canvas<'_,'a,M> { … }
```

[Source](../../crates/coco-graphics/src/surface.rs#L34)

#### `display_canvas`

PT: Canvas corrigido por modo, usando coordenadas nativas nos pixels quadrados.
EN: Per-mode corrected canvas, using native coordinates for square pixels.

```rust
pub fn display_canvas(&mut self,policy:ColorConflictPolicy)->Canvas<'_,'a,M> { … }
```

[Source](../../crates/coco-graphics/src/surface.rs#L37)

#### `native_canvas`

PT: Canvas em coordenadas nativas. EN: Native-coordinate canvas.

```rust
pub fn native_canvas(&mut self,policy:ColorConflictPolicy)->Canvas<'_,'a,M> { … }
```

[Source](../../crates/coco-graphics/src/surface.rs#L39)

#### `pixel`

PT: Lê um pixel nativo. EN: Read a native pixel.

```rust
pub fn pixel(&self,x:u16,y:u16)->Result<M::Color> { … }
```

[Source](../../crates/coco-graphics/src/surface.rs#L47)

#### `write_pixel`

PT: Escreve um pixel com política explícita; erro não modifica o grupo.
EN: Write a pixel with an explicit policy; an error leaves its group unchanged.

```rust
pub fn write_pixel(&mut self,x:u16,y:u16,color:M::Color,policy:ColorConflictPolicy)->Result<()> { … }
```

[Source](../../crates/coco-graphics/src/surface.rs#L54)

#### `try_set_pixel`

PT: Rejeita recoloração de vizinhos. EN: Reject recoloring of neighbors.

```rust
pub fn try_set_pixel(&mut self,x:u16,y:u16,color:M::Color)->Result<()> { … }
```

[Source](../../crates/coco-graphics/src/surface.rs#L69)

#### `toggle_pixel`

PT: Inverte bits sem mudar atributos; reversível inclusive no cursor SG.
EN: Invert bits without changing attributes; reversible even for an SG cursor.

```rust
pub fn toggle_pixel(&mut self,x:u16,y:u16)->Result<()> { … }
```

[Source](../../crates/coco-graphics/src/surface.rs#L72)

#### `clear`

PT: Limpa toda a superfície. EN: Clear the whole surface.

```rust
pub fn clear(&mut self,color:M::Color) { … }
```

[Source](../../crates/coco-graphics/src/surface.rs#L77)

#### `span`

PT: Preenche intervalo horizontal nativo [x,x+width). EN: Fill a native horizontal span.

```rust
pub fn span(&mut self,x:u16,y:u16,width:u16,color:M::Color,policy:ColorConflictPolicy)->Result<()> { … }
```

[Source](../../crates/coco-graphics/src/surface.rs#L82)

#### `copy_within`

PT: Cópia com sobreposição, em coordenadas nativas. EN: Overlap-safe native copy.

```rust
pub fn copy_within(&mut self,from:(u16,u16),size:(u16,u16),to:(u16,u16),policy:ColorConflictPolicy)->Result<()> { … }
```

[Source](../../crates/coco-graphics/src/surface.rs#L98)

#### `set_pixel`

PT: Pixel independente. EN: Independent bitmap pixel.

```rust
pub fn set_pixel(&mut self,x:u16,y:u16,color:M::Color)->Result<()> { … }
```

[Source](../../crates/coco-graphics/src/surface.rs#L114)

#### `write_group`

PT: Substitui um grupo inteiro: máscara 4 bits em SG4, 2 nos estendidos.
EN: Replace a complete group: 4-bit mask in SG4, 2-bit mask in extended SG.

```rust
pub fn write_group(&mut self,group_x:u16,group_y:u16,mask:u8,ink:Ink)->Result<()> { … }
```

[Source](../../crates/coco-graphics/src/surface.rs#L119)

#### `write_pair`

PT: Escreve o par completo. EN: Write the complete pair.

```rust
pub fn write_pair(&mut self,pair_x:u16,y:u16,ink:Ink,left:bool,right:bool)->Result<()> { … }
```

[Source](../../crates/coco-graphics/src/surface.rs#L128)

#### `set_pixel_recoloring_pair`

PT: Permite recolorir o vizinho. EN: Permit recoloring the neighbor.

```rust
pub fn set_pixel_recoloring_pair(&mut self,x:u16,y:u16,color:SgColor)->Result<()> { … }
```

[Source](../../crates/coco-graphics/src/surface.rs#L130)

#### `RawSurface`

PT: Memória arbitrária, inclusive caracteres alfanuméricos. EN: Arbitrary memory, including alphanumeric bytes.

```rust
pub struct RawSurface<'a>{memory:&'a mut[u8]}
```

[Source](../../crates/coco-graphics/src/surface.rs#L133)

#### `new`

PT: Empresta bytes sem interpretação. EN: Borrow uninterpreted bytes.

```rust
pub fn new(memory:&'a mut[u8])->Self { … }
```

[Source](../../crates/coco-graphics/src/surface.rs#L136)

#### `bytes_mut`

PT: Bytes arbitrários. EN: Arbitrary mutable bytes.

```rust
pub fn bytes_mut(&mut self)->&mut[u8] { … }
```

[Source](../../crates/coco-graphics/src/surface.rs#L138)

#### `remap_bytes`

PT: Transforma todos os bytes por uma tabela de 256 entradas; revalide SG antes de usar pixels tipados.
EN: Transform every byte through a 256-entry table; revalidate SG before typed pixel access.

```rust
pub fn remap_bytes(&mut self,table:&[u8;256]) { … }
```

[Source](../../crates/coco-graphics/src/surface.rs#L141)

#### `into_bytes`

PT: Entrega o empréstimo raw ao proprietário do vídeo. EN: Transfer the raw borrow to a video owner.

```rust
pub fn into_bytes(self)->&'a mut[u8] { … }
```

[Source](../../crates/coco-graphics/src/surface.rs#L143)

#### `surface`

PT: Revalida antes de desenhar pixels tipados. EN: Revalidate before drawing typed pixels.

```rust
pub fn surface<M:VideoMode>(&mut self)->Result<Surface<'_,M>> { … }
```

[Source](../../crates/coco-graphics/src/surface.rs#L145)

## coco-video

### src/display.rs

#### `ColorSet`

```rust
pub enum ColorSet{Primary,Alternate}
```

[Source](../../crates/coco-video/src/display.rs#L4)

#### `DisplayConfig`

```rust
pub struct DisplayConfig{pub color_set:ColorSet}
```

[Source](../../crates/coco-video/src/display.rs#L6)

#### `css`

```rust
pub const fn css(self)->u8 { … }
```

[Source](../../crates/coco-video/src/display.rs#L8)

#### `VideoMemory`

PT: Memória sempre emprestada do proprietário; não retorna superfície com vida estática.
EN: Memory is always borrowed from its owner; no owned static-lifetime surface escapes.

```rust
pub trait VideoMemory{
    fn mode(&self)->Mode;
    fn memory(&self)->Result<&[u8]>;
    fn memory_mut(&mut self)->Result<&mut[u8]>;
    fn set_color_set(&mut self,_:ColorSet)->Result<()>{Err(Error::Unsupported)}
    fn close(&mut self)->Result<()>{Ok(())}
}
```

[Source](../../crates/coco-video/src/display.rs#L11)

#### `MemoryBuffer`

PT: Buffer fora da tela; não configura hardware. EN: Off-screen buffer; does not configure hardware.

```rust
pub struct MemoryBuffer<'a>{memory:&'a mut[u8],mode:Mode,closed:bool}
```

[Source](../../crates/coco-video/src/display.rs#L19)

#### `new`

```rust
pub fn new(mode:Mode,memory:&'a mut[u8])->Result<Self> { … }
```

[Source](../../crates/coco-video/src/display.rs#L21)

### src/hdb.rs

#### `Machine`

```rust
pub enum Machine{Coco12,Coco3Compatibility}
```

[Source](../../crates/coco-video/src/hdb.rs#L5)

#### `VideoState`

```rust
pub struct VideoState{pub mode:Mode,pub address:u16}
```

[Source](../../crates/coco-video/src/hdb.rs#L7)

#### `BASIC`

```rust
pub const BASIC:Self;
```

[Source](../../crates/coco-video/src/hdb.rs#L8)

#### `HdbDisplay`

```rust
pub struct HdbDisplay<'a>{memory:&'a mut[u8],mode:Mode,previous:VideoState,pia:u8,config:DisplayConfig,closed:bool,_local:PhantomData<*mut()>}
```

[Source](../../crates/coco-video/src/hdb.rs#L9)

#### `claim`

PT: Seleciona memória reservada; não limpa seus bytes. EN: Select reserved memory without clearing it.
# Safety
PT: Posse exclusiva do vídeo; RAM reservada pelo linker, fora de código,
pilhas e áreas BASIC. `previous` deve ser real. CoCo 3 já em compatibilidade.
EN: Own video exclusively; linker-reserved RAM outside code, stacks and
BASIC work areas. `previous` must be accurate. CoCo 3 must already be compatible.

```rust
pub unsafe fn claim(mode:Mode,memory:&'a mut[u8],previous:VideoState,machine:Machine,config:DisplayConfig)->Result<Self> { … }
```

[Source](../../crates/coco-video/src/hdb.rs#L17)

#### `present`

PT: Apresenta uma superfície já desenhada. EN: Present an already-drawn surface.
# Safety
PT: Mesmo contrato de `claim`. EN: Same contract as `claim`.

```rust
pub unsafe fn present<M:VideoMode>(surface:coco_graphics::Surface<'a,M>,previous:VideoState,machine:Machine,config:DisplayConfig)->Result<Self> { … }
```

[Source](../../crates/coco-video/src/hdb.rs#L29)

#### `swap_buffer`

PT: Seleciona outro buffer e devolve o anterior, sem copiar pixels.
EN: Select another buffer and return the previous one without copying pixels.
# Safety
PT: A nova RAM deve cumprir a reserva e posse exclusiva exigidas por `claim`.
EN: New RAM must satisfy the reservation and exclusive ownership required by `claim`.
Call at VSYNC when a frame boundary is required; this method does not wait.

```rust
pub unsafe fn swap_buffer(&mut self,memory:&'a mut[u8])->Result<&'a mut[u8]> { … }
```

[Source](../../crates/coco-video/src/hdb.rs#L38)

### src/lib.rs

#### `display`

```rust
pub mod display;
```

[Source](../../crates/coco-video/src/lib.rs#L20)

#### `hdb`

```rust
pub mod hdb;
```

[Source](../../crates/coco-video/src/lib.rs#L22)

#### `os9`

```rust
pub mod os9;
```

[Source](../../crates/coco-video/src/lib.rs#L24)

#### `Error`

PT: Erros de vídeo. EN: Video errors.

```rust
pub enum Error{InvalidInput,BufferTooSmall,Unsupported,Closed,Io(coco_runtime::io::Error),Graphics(coco_graphics::Error)}
```

[Source](../../crates/coco-video/src/lib.rs#L28)

#### `Result`

```rust
pub type Result<T>=core::result::Result<T,Error>;
```

[Source](../../crates/coco-video/src/lib.rs#L31)

#### `surface`

PT: Empresta uma superfície do modo já selecionado, sem limpar. EN: Borrow the selected mode's surface without clearing.

```rust
pub fn surface<M:VideoMode>(video:&mut impl VideoMemory)->Result<coco_graphics::Surface<'_,M>> { … }
```

[Source](../../crates/coco-video/src/lib.rs#L33)

#### `clear_surface`

PT: Inicializa pixels canônicos do modo já selecionado. EN: Initialize canonical pixels of the selected mode.

```rust
pub fn clear_surface<M:VideoMode>(video:&mut impl VideoMemory)->Result<coco_graphics::Surface<'_,M>> { … }
```

[Source](../../crates/coco-video/src/lib.rs#L38)

### src/os9.rs

#### `Os9Display`

```rust
pub struct Os9Display{session:Session,mappings:Mappings,address:Option<u16>,mode:Mode,graphics:bool,cursor:(u16,u16),config:DisplayConfig}
```

[Source](../../crates/coco-video/src/os9.rs#L6)

#### `open`

PT: Abre a exibição do modo indicado. EN: Open the requested mode's display.
# Safety
PT: Console VDG exclusivo, inicialmente alfanumérico, sem alocação gráfica
anterior. O nível deve corresponder ao kernel. EN: Exclusive VDG console,
initially alpha, with no prior graphics allocation. Supply the real kernel level.

```rust
pub unsafe fn open(file:File,mode:Mode,level:Os9Level,config:DisplayConfig)->Result<Self> { … }
```

[Source](../../crates/coco-video/src/os9.rs#L13)

## coco-console

### src/display/bitmap.rs

#### `AnsiPalette`

PT: Tradução explícita ANSI -> cores lógicas. EN: Explicit ANSI -> logical color mapping.

```rust
pub struct AnsiPalette{pub monochrome:[u8;8],pub indexed:[u8;8],pub semigraphics:[u8;8]}
```

[Source](../../crates/coco-console/src/display/bitmap.rs#L7)

#### `TextRenderer`

PT: Texto sobre memória de vídeo ou RAM. EN: Text over video memory or ordinary RAM.

```rust
pub struct TextRenderer<'f,B:VideoMemory>{buffer:B,font:Option<Font<'f>>,size:Size,cell_width:u16,cell_height:u16,origin_x:u16,font_width:u8,font_height:u8,cursor:Option<Position>,policy:ColorConflictPolicy,palette:AnsiPalette,closed:bool}
```

[Source](../../crates/coco-console/src/display/bitmap.rs#L10)

#### `Framebuffer`

PT: Conveniência para texto em RAM. EN: Convenience type for text in RAM.

```rust
pub type Framebuffer<'m,'f>=TextRenderer<'f,MemoryBuffer<'m>>;
```

[Source](../../crates/coco-console/src/display/bitmap.rs#L12)

#### `native`

```rust
pub fn native(mode:Mode,memory:&'m mut[u8])->Result<Self> { … }
```

[Source](../../crates/coco-console/src/display/bitmap.rs#L14)

#### `bitmap`

```rust
pub fn bitmap(mode:Mode,memory:&'m mut[u8],font:Font<'f>,columns:u16,policy:ColorConflictPolicy)->Result<Self> { … }
```

[Source](../../crates/coco-console/src/display/bitmap.rs#L17)

#### `from_video`

PT: Política SG obrigatória; tamanhos de fonte são corrigidos para 4:3.
EN: Explicit SG policy; font sizes are corrected for 4:3.

```rust
pub fn from_video(mut buffer:B,font:Option<Font<'f>>,columns:u16,policy:ColorConflictPolicy)->Result<Self> { … }
```

[Source](../../crates/coco-console/src/display/bitmap.rs#L22)

#### `mode`

PT: Operação `mode`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `mode`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn mode(&self)->Mode { … }
```

[Source](../../crates/coco-console/src/display/bitmap.rs#L44)

#### `memory`

PT: Empresta bytes somente para leitura, incluindo o cursor visível; o guard deve continuar ativo.

EN: Borrow read-only bytes, including a visible cursor; the guard must remain active.

```rust
pub fn memory(&self)->Result<&[u8]> { … }
```

[Source](../../crates/coco-console/src/display/bitmap.rs#L47)

#### `font`

PT: Operação `font`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `font`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn font(&self)->Option<&Font<'f>> { … }
```

[Source](../../crates/coco-console/src/display/bitmap.rs#L50)

#### `font_mut`

PT: Empresta os glifos editáveis; substituir métricas exige reconstruir o renderizador.

EN: Borrow editable glyphs; replacing metrics requires rebuilding the renderer.

```rust
pub fn font_mut(&mut self)->Option<&mut Font<'f>> { … }
```

[Source](../../crates/coco-console/src/display/bitmap.rs#L53)

#### `set_palette`

PT: Valida a tradução das cores ANSI para as cores lógicas do modo; não cria uma paleta RGB.

EN: Validate ANSI-to-logical color translation for the mode; does not create an RGB palette.

```rust
pub fn set_palette(&mut self,p:AnsiPalette)->Result<()> { … }
```

[Source](../../crates/coco-console/src/display/bitmap.rs#L56)

### src/display/glyphs.rs

#### `NativeGlyphRenderer`

PT: Glifos VDG em texto ou SG, sem kernels bitmap. EN: VDG glyphs in text/SG without bitmap kernels.

```rust
pub struct NativeGlyphRenderer<B:VideoMemory>{buffer:B,repeats:usize,cursor:Option<Position>,closed:bool}
```

[Source](../../crates/coco-console/src/display/glyphs.rs#L5)

#### `native`

```rust
pub fn native(mode:Mode,memory:&'a mut[u8])->Result<Self> { … }
```

[Source](../../crates/coco-console/src/display/glyphs.rs#L7)

#### `from_video`

```rust
pub fn from_video(mut buffer:B)->Result<Self> { … }
```

[Source](../../crates/coco-console/src/display/glyphs.rs#L10)

#### `memory`

PT: Empresta bytes somente para leitura, incluindo o cursor visível; o guard deve continuar ativo.

EN: Borrow read-only bytes, including a visible cursor; the guard must remain active.

```rust
pub fn memory(&self)->Result<&[u8]> { … }
```

[Source](../../crates/coco-console/src/display/glyphs.rs#L19)

### src/display/raster.rs

#### `WindowGeometry`

PT: Geometria da janela, separada do documento. EN: Window geometry, separate from the document.

```rust
pub struct WindowGeometry{pub columns:u16,pub rows:u16,pub x:u16,pub y:u16,pub cell_width:u16,pub cell_height:u16,pub frame_x:u16,pub frame_y:u16,pub frame_width:u16,pub frame_height:u16,pub header_y:u16,pub scale_x:u8,pub scale_y:u8}
```

[Source](../../crates/coco-console/src/display/raster.rs#L9)

#### `RasterRenderer`

PT: Kernel selecionado pelo tipo; glifos preparados uma vez por linha fonte.
EN: Type-selected kernel; glyph bits are prepared once per source scanline.

```rust
pub struct RasterRenderer<'f,M:VideoMode,B:VideoMemory>{buffer:B,font:Font<'f>,geometry:WindowGeometry,foreground:u8,background:u8,closed:bool,#[cfg(feature="compiled-fonts")]compiled:Option<(&'f coco_graphics::compiled_font::CompiledFont,Option<&'f coco_graphics::compiled_font::CompiledFont>)>,_mode:PhantomData<M>}
```

[Source](../../crates/coco-console/src/display/raster.rs#L12)

#### `new`

PT: Margem lateral ≥1; intervalo abaixo do glifo, sublinhado e margem final têm 1 pixel nativo cada.
EN: Side margin >=1; glyph gap, underline and bottom margin each occupy one native pixel.

```rust
pub fn new(buffer:B,font:Font<'f>,pitch:u8,columns:u16)->Result<Self> { … }
```

[Source](../../crates/coco-console/src/display/raster.rs#L16)

#### `with_compiled_fonts`

PT: Acelera PMODE 4/40 com ASM; glifos ausentes usam a fonte bitmap.
EN: Accelerate PMODE 4/40 with ASM; missing glyphs use the bitmap font.
Descriptors must match this immutable 5x7 font, including a blank sixth
column. Bold is optional. Underlines and final rows retain normal rules.

```rust
pub fn with_compiled_fonts(mut self,regular:&'f coco_graphics::compiled_font::CompiledFont,bold:Option<&'f coco_graphics::compiled_font::CompiledFont>)->Result<Self> { … }
```

[Source](../../crates/coco-console/src/display/raster.rs#L35)

#### `geometry`

PT: Geometria em pixels nativos. EN: Geometry in native pixels.

```rust
pub fn geometry(&self)->WindowGeometry { … }
```

[Source](../../crates/coco-console/src/display/raster.rs#L52)

#### `blank_is_background`

PT: Indica se o glifo de espaço equivale ao fundo limpo.
EN: Whether the space glyph equals the cleared background.

```rust
pub fn blank_is_background(&self)->bool { … }
```

[Source](../../crates/coco-console/src/display/raster.rs#L55)

#### `memory`

PT: Bytes nativos para leitura e testes. EN: Native bytes for inspection and tests.

```rust
pub fn memory(&self)->Result<&[u8]> { … }
```

[Source](../../crates/coco-console/src/display/raster.rs#L57)

#### `set_text_colors`

PT: Cores lógicas; SG exige preto em uma das duas cores.
EN: Logical colors; SG requires one of the two colors to be black.

```rust
pub fn set_text_colors(&mut self,foreground:M::Color,background:M::Color)->Result<()> { … }
```

[Source](../../crates/coco-console/src/display/raster.rs#L60)

#### `recolor`

PT: Recolore cada byte físico sem redesenhar os glifos; requer uma tela já desenhada com o par atual.
EN: Recolor every physical byte without repainting glyphs; requires a screen drawn with the current pair.

```rust
pub fn recolor(&mut self,foreground:M::Color,background:M::Color)->Result<()> { … }
```

[Source](../../crates/coco-console/src/display/raster.rs#L66)

#### `set_color_set`

PT: CSS do hardware, independente dos índices. EN: Hardware CSS, independent of color indices.

```rust
pub fn set_color_set(&mut self,set:ColorSet)->Result<()> { … }
```

[Source](../../crates/coco-console/src/display/raster.rs#L76)

#### `clear_screen`

PT: Limpa todos os bytes físicos, incluindo bordas, margens e linhas parciais.
EN: Clear every physical byte, including borders, margins and partial rows.

```rust
pub fn clear_screen(&mut self)->Result<()> { … }
```

[Source](../../crates/coco-console/src/display/raster.rs#L79)

#### `frame`

PT: Moldura independente do wrap, com indicador de estado.
EN: Wrap-independent border with a state indicator.

```rust
pub fn frame(&mut self,wrap:bool)->Result<()> { … }
```

[Source](../../crates/coco-console/src/display/raster.rs#L82)

#### `update_status`

PT: Atualiza somente os dois caracteres variáveis do indicador.
EN: Update only the two changing status characters.

```rust
pub fn update_status(&mut self,wrap:bool)->Result<()> { … }
```

[Source](../../crates/coco-console/src/display/raster.rs#L92)

### src/display/typed.rs

#### `BitmapRenderer`

PT: Texto sobre memória de vídeo ou RAM. EN: Text over video memory or ordinary RAM.

```rust
pub struct BitmapRenderer<'f,M:VideoMode,B:VideoMemory>{buffer:B,font:Option<Font<'f>>,size:Size,cell_width:u16,cell_height:u16,origin_x:u16,font_width:u8,font_height:u8,cursor:Option<Position>,policy:ColorConflictPolicy,palette:AnsiPalette,closed:bool,_mode:core::marker::PhantomData<M>}
```

[Source](../../crates/coco-console/src/display/typed.rs#L9)

#### `from_video`

PT: Política SG obrigatória; tamanhos de fonte são corrigidos para 4:3.
EN: Explicit SG policy; font sizes are corrected for 4:3.

```rust
pub fn from_video(mut buffer:B,font:Font<'f>,columns:u16,policy:ColorConflictPolicy)->Result<Self> { … }
```

[Source](../../crates/coco-console/src/display/typed.rs#L13)

#### `mode`

PT: Operação `mode`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `mode`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn mode(&self)->Mode { … }
```

[Source](../../crates/coco-console/src/display/typed.rs#L37)

#### `set_color_set`

PT: Seleciona o conjunto de cores do driver. EN: Select the driver's color set.

```rust
pub fn set_color_set(&mut self,set:coco_video::ColorSet)->Result<()> { … }
```

[Source](../../crates/coco-console/src/display/typed.rs#L39)

#### `memory`

PT: Empresta bytes somente para leitura, incluindo o cursor visível; o guard deve continuar ativo.

EN: Borrow read-only bytes, including a visible cursor; the guard must remain active.

```rust
pub fn memory(&self)->Result<&[u8]> { … }
```

[Source](../../crates/coco-console/src/display/typed.rs#L45)

#### `font`

PT: Operação `font`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `font`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn font(&self)->Option<&Font<'f>> { … }
```

[Source](../../crates/coco-console/src/display/typed.rs#L48)

#### `font_mut`

PT: Empresta os glifos editáveis; substituir métricas exige reconstruir o renderizador.

EN: Borrow editable glyphs; replacing metrics requires rebuilding the renderer.

```rust
pub fn font_mut(&mut self)->Option<&mut Font<'f>> { … }
```

[Source](../../crates/coco-console/src/display/typed.rs#L51)

#### `set_palette`

PT: Valida a tradução das cores ANSI para as cores lógicas do modo; não cria uma paleta RGB.

EN: Validate ANSI-to-logical color translation for the mode; does not create an RGB palette.

```rust
pub fn set_palette(&mut self,p:AnsiPalette)->Result<()> { … }
```

[Source](../../crates/coco-console/src/display/typed.rs#L54)

#### `set_text_colors`

PT: Define a cor de fundo ANSI 0 e a tinta ANSI 1–7.
EN: Set ANSI background slot 0 and foreground slots 1–7.

```rust
pub fn set_text_colors(&mut self,foreground:M::Color,background:M::Color)->Result<()> { … }
```

[Source](../../crates/coco-console/src/display/typed.rs#L59)

### src/display.rs

#### `CellDisplay`

In-memory cell renderer, also useful as an independent terminal test oracle.
PT: Interface pública `CellDisplay`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `CellDisplay`; see the module contract and bilingual reference.

```rust
pub struct CellDisplay<'a> { cells: &'a mut [Cell], size: Size, cursor: Option<Position> }
```

[Source](../../crates/coco-console/src/display.rs#L13)

#### `new`

PT: Constrói o valor; consulte as validações e os efeitos de inicialização no contrato do tipo.

EN: Construct the value; see the type contract for validation and initialization effects.

```rust
pub fn new(cells: &'a mut [Cell], size: Size) -> Result<Self> { … }
```

[Source](../../crates/coco-console/src/display.rs#L17)

#### `cells`

PT: Operação `cells`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `cells`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn cells(&self) -> &[Cell] { … }
```

[Source](../../crates/coco-console/src/display.rs#L24)

#### `cursor_position`

PT: Operação `cursor_position`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `cursor_position`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn cursor_position(&self) -> Option<Position> { … }
```

[Source](../../crates/coco-console/src/display.rs#L27)

### src/document.rs

#### `TextLine`

PT: Uma linha original e seu atributo. EN: An original line and its style.

```rust
pub struct TextLine<'a>{text:&'a str,pub style:Style,pub wrap:bool,columns:u16}
```

[Source](../../crates/coco-console/src/document.rs#L7)

#### `text`

PT: Texto original sem cópia. EN: Original text without copying.

```rust
pub const fn text(&self)->&'a str { … }
```

[Source](../../crates/coco-console/src/document.rs#L10)

#### `new`

PT: Linha que pode quebrar por palavras. EN: Word-wrappable line.

```rust
pub const fn new(text:&'a str,style:Style)->Self { … }
```

[Source](../../crates/coco-console/src/document.rs#L12)

#### `verbatim`

PT: Bloco literal; W nunca o reorganiza. EN: Literal block; W never reflows it.

```rust
pub const fn verbatim(text:&'a str,style:Style)->Self { … }
```

[Source](../../crates/coco-console/src/document.rs#L14)

#### `TextSpan`

PT: Trecho visual referenciando os bytes originais. EN: Visual span borrowing original bytes.

```rust
pub struct TextSpan<'a>{pub text:&'a str,pub line:u16,pub column:u16,pub style:Style,pub columns:u16}
```

[Source](../../crates/coco-console/src/document.rs#L18)

#### `LineState`

PT: Estado de uma linha do cache. EN: One cached row's style and occupied columns.

```rust
pub struct LineState{key:u16,start:u16,end:u16}
```

[Source](../../crates/coco-console/src/document.rs#L41)

#### `EMPTY`

```rust
pub const EMPTY:Self;
```

[Source](../../crates/coco-console/src/document.rs#L43)

#### `BLANK`

PT: Estado após preencher com Cell::BLANK. EN: State after filling Cell::BLANK.

```rust
pub const BLANK:Self;
```

[Source](../../crates/coco-console/src/document.rs#L45)

#### `DocumentView`

PT: Janela centralizada com fonte original retida pelo chamador; sem heap.
EN: Centered viewport whose source remains owned by the caller; no heap.

```rust
pub struct DocumentView<'a,'b>{lines:&'b[TextLine<'a>],size:Size,x:u16,y:u16,unwrapped_x:u16,wrap:bool,total:u16,width:u16,anchor:Position}
```

[Source](../../crates/coco-console/src/document.rs#L48)

#### `new`

PT: Valida dimensões e comprimento representável. EN: Validate dimensions and representable lengths.

```rust
pub fn new(lines:&'b[TextLine<'a>],size:Size)->Result<Self> { … }
```

[Source](../../crates/coco-console/src/document.rs#L51)

#### `size`

PT: Dimensões visíveis. EN: Visible dimensions.

```rust
pub fn size(&self)->Size { … }
```

[Source](../../crates/coco-console/src/document.rs#L59)

#### `position`

PT: Posição da janela em linhas visuais. EN: Viewport position in visual rows.

```rust
pub fn position(&self)->Position { … }
```

[Source](../../crates/coco-console/src/document.rs#L61)

#### `word_wrap`

PT: Estado do word wrap. EN: Word-wrap state.

```rust
pub fn word_wrap(&self)->bool { … }
```

[Source](../../crates/coco-console/src/document.rs#L63)

#### `rows`

PT: Quantidade de linhas visuais, limitada a 65535. EN: Visual row count, capped at 65535.

```rust
pub fn rows(&self)->u16 { … }
```

[Source](../../crates/coco-console/src/document.rs#L65)

#### `span`

PT: Consulta um trecho sem copiar a string. EN: Query a span without copying text.

```rust
pub fn span(&self,index:u16)->Option<TextSpan<'a>> { … }
```

[Source](../../crates/coco-console/src/document.rs#L67)

#### `set_word_wrap`

PT: Alterna wrap preservando a linha/coluna original no topo e o panning horizontal anterior.
EN: Toggle wrap while preserving the top source anchor and previous horizontal panning.

```rust
pub fn set_word_wrap(&mut self,enabled:bool) { … }
```

[Source](../../crates/coco-console/src/document.rs#L70)

#### `pan`

PT: Move a janela sem alterar a fonte; linhas curtas permanecem centralizadas.
EN: Pan without modifying source; short lines remain centered.

```rust
pub fn pan(&mut self,dx:i16,dy:i16) { … }
```

[Source](../../crates/coco-console/src/document.rs#L80)

#### `reset_cache_after_clear`

PT: Inicializa o cache depois de o chamador preencher a janela com Cell::BLANK.
EN: Initialize the cache after the caller fills the viewport with Cell::BLANK.

```rust
pub fn reset_cache_after_clear(&self,glyphs:&mut[u8],styles:&mut[LineState])->Result<()> { … }
```

[Source](../../crates/coco-console/src/document.rs#L93)

#### `draw`

PT: Desenha apenas glifos/atributos alterados; caches pertencem ao chamador.
EN: Draw only changed glyphs/styles using caller-owned caches.

```rust
pub fn draw<B:CellRenderer>(&self,display:&mut B,glyphs:&mut[u8],styles:&mut[LineState])->Result<u16> { … }
```

[Source](../../crates/coco-console/src/document.rs#L100)

### src/input.rs

#### `Input`

`None` means no byte is ready, never EOF. EOF is `UnexpectedEof`.
Implementations must serialize readers of their underlying input path.
PT: Interface pública `Input`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `Input`; see the module contract and bilingual reference.

```rust
pub trait Input {
    fn try_read_byte(&mut self) -> Result<Option<u8>>;
    fn input_ready(&mut self) -> Result<bool> { Err(Error::Unsupported) }
    fn idle(&mut self) -> Result<()> { core::hint::spin_loop(); Ok(()) }
    fn read_byte(&mut self) -> Result<u8> {
        loop { if let Some(b) = self.try_read_byte()? { return Ok(b); } self.idle()?; }
    }
    fn close(&mut self) -> Result<()> { Ok(()) }
}
```

[Source](../../crates/coco-console/src/input.rs#L7)

#### `NoInput`

PT: Interface pública `NoInput`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `NoInput`; see the module contract and bilingual reference.

```rust
pub struct NoInput { … }
```

[Source](../../crates/coco-console/src/input.rs#L18)

#### `ReaderInput`

Blocking adapter for redirected files/pipes. Nonblocking readiness is
deliberately unsupported unless the underlying driver provides it.
PT: Interface pública `ReaderInput`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `ReaderInput`; see the module contract and bilingual reference.

```rust
pub struct ReaderInput<R: coco_runtime::io::Read>(pub R) { … }
```

[Source](../../crates/coco-console/src/input.rs#L27)

#### `Key`

PT: Interface pública `Key`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `Key`; see the module contract and bilingual reference.

```rust
pub enum Key {
    Char(u8), Enter, Backspace, Tab, Escape,
    Up, Down, Left, Right, Home, End, Insert, Delete, PageUp, PageDown,
    UnknownSequence,
}
```

[Source](../../crates/coco-console/src/input.rs#L42)

#### `KeyEncoding`

PT: Interface pública `KeyEncoding`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `KeyEncoding`; see the module contract and bilingual reference.

```rust
pub enum KeyEncoding { Ansi, ColorBasic, Os9 }
```

[Source](../../crates/coco-console/src/input.rs#L50)

#### `LineEnd`

PT: Interface pública `LineEnd`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `LineEnd`; see the module contract and bilingual reference.

```rust
pub enum LineEnd { Enter, Eof, Full }
```

[Source](../../crates/coco-console/src/input.rs#L54)

#### `LineRead`

PT: Interface pública `LineRead`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `LineRead`; see the module contract and bilingual reference.

```rust
pub struct LineRead { pub length: usize, pub end: LineEnd }
```

[Source](../../crates/coco-console/src/input.rs#L58)

#### `Keyboard`

Optional ANSI key decoder around any byte input. `try_read_key` retains
fragmented sequences. Call `finish_escape()` after the application's desired
escape timeout to distinguish a lone Escape from a sequence prefix.
PT: Interface pública `Keyboard`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `Keyboard`; see the module contract and bilingual reference.

```rust
pub struct Keyboard<I: Input> {
    input: I,
    sequence: [u8; 8],
    length: u8,
    closed: bool,
    skip_lf: bool,
    encoding: KeyEncoding,
    pending: Option<u8>,
}
```

[Source](../../crates/coco-console/src/input.rs#L65)

#### `new`

PT: Constrói o valor; consulte as validações e os efeitos de inicialização no contrato do tipo.

EN: Construct the value; see the type contract for validation and initialization effects.

```rust
pub fn new(input: I) -> Self { … }
```

[Source](../../crates/coco-console/src/input.rs#L77)

#### `with_encoding`

PT: Escolhe a interpretação dos códigos nativos/ANSI; leituras raw continuam disponíveis.

EN: Select native/ANSI key-code interpretation; raw reads remain available.

```rust
pub fn with_encoding(input: I, encoding: KeyEncoding) -> Self { … }
```

[Source](../../crates/coco-console/src/input.rs#L80)

#### `input`

PT: Operação `input`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `input`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn input(&self) -> &I { … }
```

[Source](../../crates/coco-console/src/input.rs#L85)

#### `try_read_byte`

Switching between byte and key reads cancels an unfinished key sequence.
PT: Tenta ler sem bloquear; None significa ausência momentânea, não EOF.

EN: Try a nonblocking read; None means temporarily unavailable, not EOF.

```rust
pub fn try_read_byte(&mut self) -> Result<Option<u8>> { … }
```

[Source](../../crates/coco-console/src/input.rs#L90)

#### `read_byte`

PT: Lê bloqueando conforme o transporte e retorna erro distinto no EOF.

EN: Read blocking according to the transport and report EOF distinctly.

```rust
pub fn read_byte(&mut self) -> Result<u8> { … }
```

[Source](../../crates/coco-console/src/input.rs#L96)

#### `input_ready`

PT: Consulta prontidão; não é teste de EOF e pode ser indisponível no transporte.

EN: Query readiness; this is not an EOF test and may be unsupported by the transport.

```rust
pub fn input_ready(&mut self) -> Result<bool> { … }
```

[Source](../../crates/coco-console/src/input.rs#L102)

#### `try_read_char`

PT: Tenta ler sem bloquear; None significa ausência momentânea, não EOF.

EN: Try a nonblocking read; None means temporarily unavailable, not EOF.

```rust
pub fn try_read_char(&mut self) -> Result<Option<char>> { … }
```

[Source](../../crates/coco-console/src/input.rs#L105)

#### `read_char`

PT: Lê bloqueando conforme o transporte e retorna erro distinto no EOF.

EN: Read blocking according to the transport and report EOF distinctly.

```rust
pub fn read_char(&mut self) -> Result<char> { … }
```

[Source](../../crates/coco-console/src/input.rs#L108)

#### `try_read_key`

Readiness via a one-byte lookahead would consume driver input. Use the
platform input's `input_ready` service for a non-consuming query.
PT: Tenta ler sem bloquear; None significa ausência momentânea, não EOF.

EN: Try a nonblocking read; None means temporarily unavailable, not EOF.

```rust
pub fn try_read_key(&mut self) -> Result<Option<Key>> { … }
```

[Source](../../crates/coco-console/src/input.rs#L113)

#### `read_key`

Blocking key read. Three idle intervals distinguish a standalone Escape;
OS-9 idle intervals are ticks. Event loops can choose their own timeout
with try_read_key/finish_escape instead.
PT: Lê bloqueando conforme o transporte e retorna erro distinto no EOF.

EN: Read blocking according to the transport and report EOF distinctly.

```rust
pub fn read_key(&mut self) -> Result<Key> { … }
```

[Source](../../crates/coco-console/src/input.rs#L127)

#### `finish_escape`

PT: Resolve uma sequência Escape pendente após o timeout escolhido pela aplicação.

EN: Resolve a pending Escape sequence after the application-selected timeout.

```rust
pub fn finish_escape(&mut self) -> Option<Key> { … }
```

[Source](../../crates/coco-console/src/input.rs#L140)

#### `read_line`

Small blocking byte-line editor: CR/LF, backspace and delete. No echo.
CRLF counts as one terminator across successive calls. `Full` leaves the
remainder unread; the caller may continue with another buffer.
PT: Edita uma linha sem eco em buffer do chamador e informa Enter, EOF ou capacidade atingida.

EN: Edit a line without echo in caller storage and report Enter, EOF or full capacity.

```rust
pub fn read_line(&mut self, buffer: &mut [u8]) -> Result<LineRead> { … }
```

[Source](../../crates/coco-console/src/input.rs#L191)

#### `close`

PT: Encerra explicitamente e retorna falhas de liberação; prefira isto a depender de drop.

EN: Close explicitly and report cleanup failures; prefer this to relying on drop.

```rust
pub fn close(&mut self) -> Result<()> { … }
```

[Source](../../crates/coco-console/src/input.rs#L211)

### src/lib.rs

#### `display`

```rust
pub mod display;
```

[Source](../../crates/coco-console/src/lib.rs#L26)

#### `native`

```rust
pub mod native;
```

[Source](../../crates/coco-console/src/lib.rs#L29)

#### `platform`

PT: Interface pública `platform`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `platform`; see the module contract and bilingual reference.

```rust
pub mod platform;
```

[Source](../../crates/coco-console/src/lib.rs#L32)

#### `Result`

PT: Interface pública `Result`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `Result`; see the module contract and bilingual reference.

```rust
pub type Result<T> = core::result::Result<T, Error>;
```

[Source](../../crates/coco-console/src/lib.rs#L38)

#### `Error`

PT: Interface pública `Error`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `Error`; see the module contract and bilingual reference.

```rust
pub enum Error {
    InvalidInput,
    Unsupported,
    BufferTooSmall,
    Closed,
    UnexpectedEof,
    Io(coco_runtime::io::Error),
    #[cfg(feature="video")]
    Video(coco_video::Error),
    #[cfg(feature="video")]
    Graphics(coco_graphics::Error),
}
```

[Source](../../crates/coco-console/src/lib.rs#L43)

#### `Position`

PT: Interface pública `Position`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `Position`; see the module contract and bilingual reference.

```rust
pub struct Position { pub column: u16, pub row: u16 }
```

[Source](../../crates/coco-console/src/lib.rs#L62)

#### `new`

PT: Constrói o valor; consulte as validações e os efeitos de inicialização no contrato do tipo.

EN: Construct the value; see the type contract for validation and initialization effects.

```rust
pub const fn new(column: u16, row: u16) -> Self { … }
```

[Source](../../crates/coco-console/src/lib.rs#L66)

#### `Size`

PT: Interface pública `Size`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `Size`; see the module contract and bilingual reference.

```rust
pub struct Size { pub columns: u16, pub rows: u16 }
```

[Source](../../crates/coco-console/src/lib.rs#L71)

#### `new`

PT: Constrói o valor; consulte as validações e os efeitos de inicialização no contrato do tipo.

EN: Construct the value; see the type contract for validation and initialization effects.

```rust
pub const fn new(columns: u16, rows: u16) -> Self { … }
```

[Source](../../crates/coco-console/src/lib.rs#L75)

#### `cells`

PT: Operação `cells`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `cells`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn cells(self) -> Result<usize> { … }
```

[Source](../../crates/coco-console/src/lib.rs#L78)

#### `Style`

ANSI colors 0..7; bold, underline and inverse occupy the flag byte.
Unsupported visual attributes are approximated by individual displays.
PT: Interface pública `Style`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `Style`; see the module contract and bilingual reference.

```rust
pub struct Style { colors: u8, flags: u8 }
```

[Source](../../crates/coco-console/src/lib.rs#L89)

#### `DEFAULT`

PT: Interface pública `DEFAULT`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `DEFAULT`; see the module contract and bilingual reference.

```rust
pub const DEFAULT: Self;
```

[Source](../../crates/coco-console/src/lib.rs#L93)

#### `new`

PT: Constrói o valor; consulte as validações e os efeitos de inicialização no contrato do tipo.

EN: Construct the value; see the type contract for validation and initialization effects.

```rust
pub const fn new(foreground: u8, background: u8) -> Self { … }
```

[Source](../../crates/coco-console/src/lib.rs#L96)

#### `foreground`

PT: Operação `foreground`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `foreground`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub const fn foreground(self) -> u8 { … }
```

[Source](../../crates/coco-console/src/lib.rs#L101)

#### `background`

PT: Operação `background`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `background`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub const fn background(self) -> u8 { … }
```

[Source](../../crates/coco-console/src/lib.rs#L104)

#### `bold`

PT: Operação `bold`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `bold`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub const fn bold(self) -> bool { … }
```

[Source](../../crates/coco-console/src/lib.rs#L107)

#### `underline`

PT: Operação `underline`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `underline`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub const fn underline(self) -> bool { … }
```

[Source](../../crates/coco-console/src/lib.rs#L110)

#### `inverse`

PT: Operação `inverse`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `inverse`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub const fn inverse(self) -> bool { … }
```

[Source](../../crates/coco-console/src/lib.rs#L113)

#### `set_foreground`

PT: Operação `set_foreground`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `set_foreground`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn set_foreground(&mut self, color: u8) { … }
```

[Source](../../crates/coco-console/src/lib.rs#L116)

#### `set_background`

PT: Operação `set_background`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `set_background`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn set_background(&mut self, color: u8) { … }
```

[Source](../../crates/coco-console/src/lib.rs#L119)

#### `set_bold`

PT: Operação `set_bold`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `set_bold`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub const fn set_bold(&mut self, enabled: bool) { … }
```

[Source](../../crates/coco-console/src/lib.rs#L122)

#### `set_underline`

PT: Operação `set_underline`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `set_underline`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub const fn set_underline(&mut self, enabled: bool) { … }
```

[Source](../../crates/coco-console/src/lib.rs#L125)

#### `dashed_underline`

PT: Sublinhado tracejado, independente do contínuo. EN: Dashed underline, distinct from solid underline.

```rust
pub const fn dashed_underline(self)->bool { … }
```

[Source](../../crates/coco-console/src/lib.rs#L127)

#### `set_dashed_underline`

PT: Ativa tracejado e desativa o contínuo. EN: Enable dashed and disable solid underline.

```rust
pub const fn set_dashed_underline(&mut self,enabled:bool) { … }
```

[Source](../../crates/coco-console/src/lib.rs#L129)

#### `set_inverse`

PT: Operação `set_inverse`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `set_inverse`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn set_inverse(&mut self, enabled: bool) { … }
```

[Source](../../crates/coco-console/src/lib.rs#L132)

#### `Cell`

Three bytes per retained character, including attributes. No heap required.
PT: Interface pública `Cell`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `Cell`; see the module contract and bilingual reference.

```rust
pub struct Cell { pub glyph: u8, pub style: Style }
```

[Source](../../crates/coco-console/src/lib.rs#L143)

#### `BLANK`

PT: Interface pública `BLANK`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `BLANK`; see the module contract and bilingual reference.

```rust
pub const BLANK: Self;
```

[Source](../../crates/coco-console/src/lib.rs#L147)

#### `new`

PT: Constrói o valor; consulte as validações e os efeitos de inicialização no contrato do tipo.

EN: Construct the value; see the type contract for validation and initialization effects.

```rust
pub const fn new(glyph: u8, style: Style) -> Self { … }
```

[Source](../../crates/coco-console/src/lib.rs#L150)

#### `CellRenderer`

Cell renderer. `copy_cells` must have memmove semantics for overlap.
Coordinates are always within `size()`. Implementations must not wrap or
scroll implicitly when drawing the bottom-right cell.
PT: Interface pública `CellRenderer`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `CellRenderer`; see the module contract and bilingual reference.

```rust
pub trait CellRenderer {
    fn size(&self) -> Size;
    fn draw_cell(&mut self, position: Position, cell: Cell) -> Result<()>;
    /// PT: Preenche a grade visível; backends podem acelerar células uniformes.
    /// EN: Fill the visible grid; backends may accelerate uniform cells.
    fn fill(&mut self, cell: Cell) -> Result<()> {
        let size=self.size();
        for row in 0..size.rows { for column in 0..size.columns {
            self.draw_cell(Position::new(column,row),cell)?;
        }}
        Ok(())
    }
    fn copy_cells(&mut self, source: Position, size: Size, destination: Position) -> Result<()>;
    fn cursor(&mut self, _position: Option<Position>) -> Result<()> { Ok(()) }
    fn bell(&mut self) -> Result<()> { Ok(()) }
    fn flush(&mut self) -> Result<()> { Ok(()) }
    fn close(&mut self) -> Result<()> { self.cursor(None)?; self.flush() }
}
```

[Source](../../crates/coco-console/src/lib.rs#L159)

#### `document`

PT: Documentos retidos sem cópia. EN: Retained documents without copying.

```rust
pub mod document;
```

[Source](../../crates/coco-console/src/lib.rs#L184)

### src/native.rs

#### `vdg_glyph`

PT: Aproxima Latin-1 no alfabeto maiúsculo do VDG nativo; não cria glifos.
EN: Approximate Latin-1 using native VDG uppercase; does not synthesize glyphs.

```rust
pub fn vdg_glyph(glyph:u8)->u8 { … }
```

[Source](../../crates/coco-console/src/native.rs#L6)

#### `TextMemory`

PT: Memória de texto emprestada do proprietário. EN: Text memory borrowed from its owner.

```rust
pub trait TextMemory{
    fn bytes(&self)->Result<&[u8]>;
    fn bytes_mut(&mut self)->Result<&mut[u8]>;
    fn close(&mut self)->Result<()>{Ok(())}
}
```

[Source](../../crates/coco-console/src/native.rs#L8)

#### `NativeVdgRenderer`

PT: Console VDG 32×16, com glifos do hardware. EN: Hardware-glyph 32×16 VDG console.

```rust
pub struct NativeVdgRenderer<B:TextMemory>{buffer:B,cursor:Option<Position>,closed:bool,reverse:bool}
```

[Source](../../crates/coco-console/src/native.rs#L15)

#### `new`

PT: Valida e limpa a tela de texto. EN: Validate and clear the text screen.

```rust
pub fn new(mut buffer:B)->Result<Self> { … }
```

[Source](../../crates/coco-console/src/native.rs#L18)

#### `set_reverse_video`

PT: Vídeo inverso global, mantendo os atributos por célula.
EN: Global inverse video while retaining per-cell attributes.

```rust
pub fn set_reverse_video(&mut self,reverse:bool)->Result<()> { … }
```

[Source](../../crates/coco-console/src/native.rs#L25)

#### `memory`

```rust
pub fn memory(&self)->Result<&[u8]> { … }
```

[Source](../../crates/coco-console/src/native.rs#L33)

#### `write_raw_cell`

PT: Byte VDG raw, para molduras nativas fora da interpretação de texto.
EN: Raw VDG byte for native borders outside text interpretation.

```rust
pub fn write_raw_cell(&mut self,p:Position,code:u8)->Result<()> { … }
```

[Source](../../crates/coco-console/src/native.rs#L38)

### src/platform/hdb.rs

#### `FirmwareInput`

Firmware keyboard input. This borrows a firmware ownership token so another
firmware client cannot read the keyboard concurrently through safe Rust.
PT: Interface pública `FirmwareInput`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `FirmwareInput`; see the module contract and bilingual reference.

```rust
pub struct FirmwareInput<'a> { firmware: &'a mut coco_runtime::basic::Firmware, pending: Option<u8> }
```

[Source](../../crates/coco-console/src/platform/hdb.rs#L7)

#### `new`

PT: Constrói o valor; consulte as validações e os efeitos de inicialização no contrato do tipo.

EN: Construct the value; see the type contract for validation and initialization effects.

```rust
pub fn new(firmware: &'a mut coco_runtime::basic::Firmware) -> Self { … }
```

[Source](../../crates/coco-console/src/platform/hdb.rs#L11)

#### `input_ready`

BASIC's poll vector consumes an ASCII key. Retain that key in a
one-byte lookahead so readiness queries never lose it to the caller.
PT: Consulta prontidão; não é teste de EOF e pode ser indisponível no transporte.

EN: Query readiness; this is not an EOF test and may be unsupported by the transport.

```rust
pub fn input_ready(&mut self) -> Result<bool> { … }
```

[Source](../../crates/coco-console/src/platform/hdb.rs#L16)

### src/platform/os9.rs

#### `Os9Input`

PT: Interface pública `Os9Input`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `Os9Input`; see the module contract and bilingual reference.

```rust
pub struct Os9Input { session: Session }
```

[Source](../../crates/coco-console/src/platform/os9.rs#L5)

#### `claim`

# Safety
Own this keyboard path exclusively, including other inherited/duplicated
readers. The file must refer to an SCF console, not a regular file/pipe.
PT: Adquire o recurso sob o contrato de exclusividade e estado inicial descrito no tipo.

EN: Acquire the resource under the exclusivity and initial-state contract described by its type.

```rust
pub unsafe fn claim(file: File) -> Result<Self> { … }
```

[Source](../../crates/coco-console/src/platform/os9.rs#L12)

#### `input_ready`

PT: Consulta prontidão; não é teste de EOF e pode ser indisponível no transporte.

EN: Query readiness; this is not an EOF test and may be unsupported by the transport.

```rust
pub fn input_ready(&self) -> Result<bool> { … }
```

[Source](../../crates/coco-console/src/platform/os9.rs#L15)

#### `Os9TextScreen`

PT: Memória VDG nativa; não depende de coco-video. EN: Native VDG memory without coco-video.

```rust
pub struct Os9TextScreen{session:Session,mappings:Mappings,address:Option<u16>,cursor:(u16,u16)}
```

[Source](../../crates/coco-console/src/platform/os9.rs#L39)

#### `claim`

# Safety
PT: Console VDG exclusivo, inicialmente alfanumérico; nível real do kernel.
EN: Exclusive VDG console, initially alpha; actual kernel level.

```rust
pub unsafe fn claim(file:File,level:Os9Level)->Result<Self> { … }
```

[Source](../../crates/coco-console/src/platform/os9.rs#L44)

### src/terminal.rs

#### `Erase`

PT: Interface pública `Erase`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `Erase`; see the module contract and bilingual reference.

```rust
pub enum Erase { ToEnd, ToStart, All }
```

[Source](../../crates/coco-console/src/terminal.rs#L7)

#### `Terminal`

Exclusive terminal with an optional retained canvas. No global cursor state.
New terminals clear their display and start with wrap/automatic scroll on.
PT: Interface pública `Terminal`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `Terminal`; see the module contract and bilingual reference.

```rust
pub struct Terminal<'a, B: CellRenderer> {
    display: B,
    canvas: Option<&'a mut [Cell]>,
    size: Size,
    columns: u16,
    rows: u16,
    position: Position,
    saved: Position,
    style: Style,
    saved_style: Style,
    top: u16,
    bottom: u16,
    viewport: u16,
    viewport_y: u16,
    word_wrap: bool,
    wrap: bool,
    auto_scroll: bool,
    visible: bool,
    pending: bool,
    clipped: bool,
    closed: bool,
    parser: Parser,
}
```

[Source](../../crates/coco-console/src/terminal.rs#L23)

#### `new`

PT: Constrói o valor; consulte as validações e os efeitos de inicialização no contrato do tipo.

EN: Construct the value; see the type contract for validation and initialization effects.

```rust
pub fn new(display: B) -> Result<Self> { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L50)

#### `with_canvas`

The canvas must hold `columns * display.size().rows` cells. Only that
prefix is used. `columns` must be at least the visible screen width.
PT: Usa a grade do chamador para reter linhas largas e permitir panning manual.

EN: Use the caller grid to retain wide lines and allow manual panning.

```rust
pub fn with_canvas(display: B, columns: u16, canvas: &'a mut [Cell]) -> Result<Self> { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L57)

#### `with_canvas_size`

PT: Retém uma grade maior que a janela em ambos os eixos, sem alocação.
EN: Retain a grid larger than the viewport in both axes without allocation.

```rust
pub fn with_canvas_size(display: B, size: Size, canvas: &'a mut [Cell]) -> Result<Self> { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L62)

#### `size`

PT: Operação `size`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `size`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn size(&self) -> Size { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L86)

#### `logical_size`

PT: Operação `logical_size`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `logical_size`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn logical_size(&self) -> Size { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L89)

#### `cursor_position`

PT: Operação `cursor_position`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `cursor_position`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn cursor_position(&self) -> Position { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L92)

#### `viewport_column`

PT: Operação `viewport_column`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `viewport_column`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn viewport_column(&self) -> u16 { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L95)

#### `line_wrap`

PT: Operação `line_wrap`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `line_wrap`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn line_wrap(&self) -> bool { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L98)

#### `auto_scroll`

PT: Operação `auto_scroll`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `auto_scroll`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn auto_scroll(&self) -> bool { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L101)

#### `style`

PT: Operação `style`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `style`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn style(&self) -> Style { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L104)

#### `display`

PT: Operação `display`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `display`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn display(&self) -> &B { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L107)

#### `display_mut`

Mutating a font through this accessor requires `redraw()` afterward.
PT: Operação `display_mut`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `display_mut`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn display_mut(&mut self) -> &mut B { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L111)

#### `cell`

PT: Operação `cell`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `cell`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn cell(&self, column: u16, row: u16) -> Option<Cell> { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L114)

#### `set_style`

PT: Operação `set_style`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `set_style`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn set_style(&mut self, style: Style) -> Result<()> { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L120)

#### `set_line_wrap`

PT: Habilita/desabilita a quebra adiada, independentemente da rolagem automática.

EN: Enable/disable deferred wrapping independently of automatic scrolling.

```rust
pub fn set_line_wrap(&mut self, enabled: bool) -> Result<()> { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L123)

#### `set_auto_scroll`

PT: Controla rolagem automática; desligada, LF na última linha permanece ali.

EN: Control automatic scrolling; when disabled, LF on the bottom row remains there.

```rust
pub fn set_auto_scroll(&mut self, enabled: bool) -> Result<()> { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L128)

#### `set_cursor_visible`

PT: Operação `set_cursor_visible`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `set_cursor_visible`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn set_cursor_visible(&mut self, visible: bool) -> Result<()> { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L131)

#### `move_to`

PT: Move o cursor lógico, limitado à grade e sem rolagem implícita.

EN: Move the logical cursor, clamped to the grid without implicit scrolling.

```rust
pub fn move_to(&mut self, column: u16, row: u16) -> Result<()> { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L151)

#### `home`

PT: Operação `home`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `home`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn home(&mut self) -> Result<()> { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L158)

#### `move_left`

PT: Move o cursor lógico, limitado à grade e sem rolagem implícita.

EN: Move the logical cursor, clamped to the grid without implicit scrolling.

```rust
pub fn move_left(&mut self, count: u16) -> Result<()> { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L161)

#### `move_right`

PT: Move o cursor lógico, limitado à grade e sem rolagem implícita.

EN: Move the logical cursor, clamped to the grid without implicit scrolling.

```rust
pub fn move_right(&mut self, count: u16) -> Result<()> { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L164)

#### `move_up`

PT: Move o cursor lógico, limitado à grade e sem rolagem implícita.

EN: Move the logical cursor, clamped to the grid without implicit scrolling.

```rust
pub fn move_up(&mut self, count: u16) -> Result<()> { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L167)

#### `move_down`

PT: Move o cursor lógico, limitado à grade e sem rolagem implícita.

EN: Move the logical cursor, clamped to the grid without implicit scrolling.

```rust
pub fn move_down(&mut self, count: u16) -> Result<()> { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L173)

#### `save_cursor`

PT: Operação `save_cursor`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `save_cursor`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn save_cursor(&mut self) -> Result<()> { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L179)

#### `restore_cursor`

PT: Operação `restore_cursor`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `restore_cursor`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn restore_cursor(&mut self) -> Result<()> { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L184)

#### `set_scroll_region`

PT: Define linhas zero-based com fim exclusivo, valida limites e leva o cursor ao início.

EN: Set zero-based rows with an exclusive end, validate bounds and home the cursor.

```rust
pub fn set_scroll_region(&mut self, rows: Range<u16>) -> Result<()> { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L189)

#### `reset_scroll_region`

PT: Operação `reset_scroll_region`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `reset_scroll_region`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn reset_scroll_region(&mut self) -> Result<()> { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L196)

#### `set_viewport_column`

PT: Define a coluna da janela horizontal; requer canvas retido.

EN: Set the horizontal viewport column; requires a retained canvas.

```rust
pub fn set_viewport_column(&mut self, column: u16) -> Result<()> { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L199)

#### `pan_left`

PT: Move apenas a janela horizontal para a esquerda, sem alterar texto ou cursor lógico.

EN: Move only the horizontal viewport left without changing text or the logical cursor.

```rust
pub fn pan_left(&mut self, count: u16) -> Result<()> { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L206)

#### `pan_right`

PT: Move apenas a janela horizontal para a direita, limitado à grade retida.

EN: Move only the horizontal viewport right, clamped to the retained grid.

```rust
pub fn pan_right(&mut self, count: u16) -> Result<()> { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L209)

#### `viewport_row`

PT: Linha superior da janela, em linhas visuais quando há word wrap.
EN: Top viewport row, measured in visual rows when word wrapping.

```rust
pub fn viewport_row(&self) -> u16 { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L213)

#### `word_wrap`

PT: Indica quebra de palavras apenas na visualização; a grade original é preservada.
EN: Whether view-only word wrapping is enabled; the source grid stays intact.

```rust
pub fn word_wrap(&self) -> bool { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L216)

#### `set_word_wrap`

PT: Alterna a quebra visual de palavras sem reescrever a grade ou mudar o cursor lógico.
EN: Toggle view-only word wrapping without rewriting the grid or logical cursor.

```rust
pub fn set_word_wrap(&mut self, enabled: bool) -> Result<()> { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L219)

#### `set_viewport_row`

PT: Move a janela verticalmente, preservando todas as células retidas.
EN: Move the vertical viewport while preserving every retained cell.

```rust
pub fn set_viewport_row(&mut self, row: u16) -> Result<()> { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L226)

#### `pan_up`

PT: Move a janela para cima sem remover texto.
EN: Pan upward without deleting text.

```rust
pub fn pan_up(&mut self, count: u16) -> Result<()> { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L238)

#### `pan_down`

PT: Move a janela para baixo sem remover texto.
EN: Pan downward without deleting text.

```rust
pub fn pan_down(&mut self, count: u16) -> Result<()> { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L241)

#### `redraw`

PT: Redesenha a janela sem alterar texto oculto ou cursor lógico.
EN: Redraw the viewport without changing hidden text or the logical cursor.

```rust
pub fn redraw(&mut self) -> Result<()> { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L276)

#### `clear_screen`

PT: Operação `clear_screen`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `clear_screen`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn clear_screen(&mut self) -> Result<()> { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L306)

#### `erase_line`

PT: Operação `erase_line`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `erase_line`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn erase_line(&mut self, how: Erase) -> Result<()> { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L319)

#### `erase_screen`

PT: Operação `erase_screen`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `erase_screen`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn erase_screen(&mut self, how: Erase) -> Result<()> { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L327)

#### `scroll_up`

PT: Operação `scroll_up`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `scroll_up`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn scroll_up(&mut self, count: u16) -> Result<()> { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L364)

#### `scroll_down`

PT: Operação `scroll_down`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `scroll_down`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn scroll_down(&mut self, count: u16) -> Result<()> { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L369)

#### `insert_lines`

PT: Operação `insert_lines`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `insert_lines`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn insert_lines(&mut self, count: u16) -> Result<()> { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L374)

#### `delete_lines`

PT: Operação `delete_lines`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `delete_lines`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn delete_lines(&mut self, count: u16) -> Result<()> { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L381)

#### `insert_chars`

PT: Operação `insert_chars`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `insert_chars`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn insert_chars(&mut self, count: u16) -> Result<()> { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L388)

#### `delete_chars`

PT: Operação `delete_chars`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `delete_chars`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn delete_chars(&mut self, count: u16) -> Result<()> { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L391)

#### `newline`

PT: Operação `newline`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `newline`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn newline(&mut self) -> Result<()> { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L412)

#### `put_char`

Raw glyph output: bypasses escape/control interpretation.
PT: Operação `put_char`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `put_char`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn put_char(&mut self, glyph: u8) -> Result<()> { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L418)

#### `write_char`

PT: Operação `write_char`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `write_char`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn write_char(&mut self, c: char) -> Result<()> { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L432)

#### `write_str`

ASCII/Latin-1 text; unmapped Unicode scalars become `?`.
PT: Operação `write_str`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `write_str`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn write_str(&mut self, text: &str) -> Result<()> { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L438)

#### `write_line`

PT: Operação `write_line`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `write_line`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn write_line(&mut self, text: &str) -> Result<()> { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L445)

#### `write_bytes`

Interpret byte-oriented text and ANSI escapes. Binary glyphs use put_char.
PT: Operação `write_bytes`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `write_bytes`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn write_bytes(&mut self, bytes: &[u8]) -> Result<()> { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L449)

#### `flush`

PT: Operação `flush`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `flush`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn flush(&mut self) -> Result<()> { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L456)

#### `close`

PT: Encerra explicitamente e retorna falhas de liberação; prefira isto a depender de drop.

EN: Close explicitly and report cleanup failures; prefer this to relying on drop.

```rust
pub fn close(&mut self) -> Result<()> { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L459)

#### `reset`

PT: Operação `reset`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `reset`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn reset(&mut self) -> Result<()> { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L465)

#### `batch`

PT: Inicia comandos imediatos, sem alocar string; finish retorna o primeiro erro.

EN: Begin immediate commands without allocating a string; finish returns the first error.

```rust
pub fn batch(&mut self) -> Batch<'_, 'a, B> { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L575)

#### `Batch`

Immediate, allocation-free command chain. The first error stops the batch.
PT: Interface pública `Batch`; consulte o contrato do módulo e a referência bilíngue.

EN: Public interface `Batch`; see the module contract and bilingual reference.

```rust
pub struct Batch<'t, 'a, B: CellRenderer> { terminal: &'t mut Terminal<'a, B>, result: Result<()> }
```

[Source](../../crates/coco-console/src/terminal.rs#L592)

#### `text`

PT: Desenha texto com escala lógica uniforme e recorte; zoom abaixo do mínimo é inválido.

EN: Draw clipped text with uniform logical scale; zoom below the minimum is invalid.

```rust
pub fn text(self, text: &str) -> Self { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L599)

#### `literal`

PT: Emite glifos UTF-8/Latin-1 sem interpretar escapes ou caracteres de controle.
EN: Emit UTF-8/Latin-1 glyphs without interpreting escapes or control characters.

```rust
pub fn literal(self, text: &str) -> Self { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L602)

#### `line`

PT: Desenha uma linha inteira sem ponto flutuante, recortando pixels externos.

EN: Draw an integer line without floating point, clipping outside pixels.

```rust
pub fn line(self, text: &str) -> Self { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L612)

#### `at`

PT: Operação `at`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `at`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn at(self, column: u16, row: u16) -> Self { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L615)

#### `up`

PT: Operação `up`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `up`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn up(self, n: u16) -> Self { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L618)

#### `down`

PT: Operação `down`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `down`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn down(self, n: u16) -> Self { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L621)

#### `left`

PT: Operação `left`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `left`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn left(self, n: u16) -> Self { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L624)

#### `right`

PT: Operação `right`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `right`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn right(self, n: u16) -> Self { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L627)

#### `style`

PT: Operação `style`; argumentos e retorno seguem a assinatura, sob o contrato do tipo no guia da biblioteca.

EN: Operation `style`; arguments and return follow the signature under the type contract in the library guide.

```rust
pub fn style(self, style: Style) -> Self { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L630)

#### `clear`

PT: Limpa o destino conforme o contrato do tipo; não seleciona outro modo de vídeo.

EN: Clear the destination under its type contract; does not select a different video mode.

```rust
pub fn clear(self) -> Self { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L633)

#### `finish`

PT: Devolve o primeiro erro acumulado ou sucesso; não há buffer de saída intermediário.

EN: Return the first accumulated error or success; there is no intermediate output buffer.

```rust
pub fn finish(self) -> Result<()> { … }
```

[Source](../../crates/coco-console/src/terminal.rs#L636)
