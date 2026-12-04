# Fides Syntax at a Glance

A one-page summary of how Fides is written. The rules are in
[reference.md](reference.md) (section numbers below); a guided tour with
examples is [language-guide.md](language-guide.md).

```
// Items (§2)
fn name(a: T, b: U = d) -> R !{Effects} { body }   // default arg, effects
pub fn name<T: A + B>(x: T) -> T where T: C { }    // generic, bounds
async fn name(x: T) -> Future<R> { }               // body returns R
comptime fn name(n: i64) -> i64 { }
fn never() -> ! { }
struct Name<T> { field: T, port: i64 = 8080 }      // field default
struct Tuple(u8, pub str);   struct Unit;
enum Name { A, B(T), C(x: T), D { x: T }, E = 5 }
impl<T> Name<T> { fn m(&self) { } fn new() -> Name<T> { } }
cap Trait: Super { type Item; fn m(&mut self) -> Self::Item; }
impl Trait for Type { type Item = i64; fn m(&mut self) -> i64 { } }
const NAME: T = expr;    var GLOBAL: T = expr;    @thread_local var t: T = e;
type Alias = fn(i64) -> i64;
module a::b;
use m;  use a::b as j;  use m { f, g };  use m with { IO, FS };
extern "C" link "lib" { fn c_name(x: i64) -> i64; }

// Statements (§5)
val x = e;   var y: T = e;   var z: T;   val (a, b) = pair;
x = e;  x += e;  v[i] = e;  s.f = e;  *r = e;
if c { } else if d { } else { }
for x in v { }   for i, x in v { }   for i in 0..n { }   for i in 0..=n { }
while c { }   loop { break; }   'l: for .. { continue 'l; }
val r: T = loop { break v; };
defer { }   errdefer { }   guard c => return 0;
match e { Pat => { }, _ => { } }               // statement: block arms
region r with budget(1024) { }   unsafe { }   sandbox { }   txn { abort; }
spawn scope { }   parallel { | a = f(); | b = g(); }
handle { do E.op(x); } with { E.op(v) => { resume(cont, 0); } }

// Expressions (§4)
if c { a } else { b }        match e { P if g => a, A | B => b, _ => d }
f(x)  f(b: 1, a: 2)  f::<i64>(x)  x.m()  T::new()  x |> f(a)
e?   e ?? d   e?.field   e is Some   e as T   v as dyn Trait
fn(x: i64) => x * 2          fn(x: i64) -> i64 { return x; }
try { a?; b }                spawn f(x)   await fut   spawn detached f(x)
&x  &mut x  *r               Point { x: 1, y: 2 }  Point { x: 5, ..p }
comptime e   comptime { }    comptime type_name(T)   inline for i in 0..4 { }

// Patterns (§6)
_  name  1  0..=9  "s"  true  Enum::V(a, b)  V(a)  (a, b)  Point { x, .. }
Some(Ok(x))  A | B  pat if guard

// Literals (§1)
42  1_000  0xFF  0b1010  0o17  3.14  1e5  'c'  "s\n"  r"raw"  r#"raw"#
f"{x} {y:.2} {n:5} {m:#x}"   [1, 2, 3]   (a, b)

// Types (§3)
i8..i64  u8..u64  usize isize  f32 f64  bool  char  str  &str  void  !
[T; N]  (A, B)  fn(A) -> R  &T  &mut T  *mut T  *const T  dyn Trait  _
Vec<T>  HashMap<K, V>  Option<T>  Result<T, E>  Box<T>  Rc<T>  Arc<T>  Future<T>

// Annotations (§11) and conditional compilation (§12)
@no-alloc  @crashfree  @deterministic  @linear  @send  @secret  @zeroize
@derive(Debug, Clone)  @repr(C)  @cfg(linux)  @test  @unsafe  @wrapping

// Comments (§1.2)
//  line    /* block */    /// item doc    //! module doc
```

Source files end in `.fd`. Semicolons are optional (§1.10).
