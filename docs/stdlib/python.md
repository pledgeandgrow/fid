[All modules](index.md)

# python -- calling Python from Fides

`stdlib/python.fd` (aiml-roadmap AI53) embeds CPython through its C API.
The library is not linked at build time: `py_init()` finds it at run time
through the OS loader (`p_dl_load` / `p_dl_find`, as `stdlib/dynlib.fd` and
`stdlib/blas.fd` do), so the same executable runs on a machine without
Python and says why (`py_backend()`, the `Err` of `py_init()`).

Only functions of the stable ABI (PEP 384) are bound, so one program works
with every CPython from 3.8 on, and on Windows with `python3.dll`.

```fides
use python;

fn main() {
    match py_init() {
        Result::Ok(lib) => { println("python: " + lib); }
        Result::Err(why) => { println("no python: " + why); return; }
    }
    match py_import("numpy") {
        Result::Ok(m) => {
            var np: PyObj = m;
            var xs: Vec<f64> = Vec::new();
            xs.push(1.0);
            xs.push(2.0);
            var l: PyObj = py_list_f64(&xs);
            match py_call_method(np, "sum", py_args1(l)) {
                Result::Ok(s) => {
                    var sum: PyObj = s;
                    println(float_to_str(py_to_f64(sum).unwrap()));   // 3
                    sum.release();
                }
                Result::Err(e) => { println(e); }
            }
            l.release();
            np.release();
        }
        Result::Err(e) => { println(e); }   // "import numpy: ModuleNotFoundError: ..."
    }
}
```

## API

| Function | What |
|---|---|
| `py_init() -> Result<str, str>` | Find the library, start the interpreter (once). Ok: the library's name. |
| `py_available()`, `py_backend()` | Whether Python is ready; `"python (<lib>)"` or `"none (<why>)"`. |
| `py_finalize() -> bool` | `Py_FinalizeEx` when `py_init` started Python. It cannot be started again (NumPy forbids it). |
| `py_import(name)` | `import name` (`"matplotlib.pyplot"` gives the submodule). |
| `py_attr(o, name)`, `py_has_attr(o, name)` | `o.name`, `hasattr(o, name)`. |
| `py_call(f, args)`, `py_call_kw(f, args, kwargs)` | `f(*args)`, `f(*args, **kwargs)` (`kwargs` from `py_dict`). |
| `py_call_method(o, name, args)` | `o.name(*args)`. |
| `py_args0()` .. `py_args3(a, b, c)` | Argument lists. |
| `py_int`, `py_float`, `py_bool`, `py_str`, `py_none` | Fides values to Python. |
| `py_list_f64(&v)`, `py_list_i64(&v)`, `py_list(objs)` | Lists. |
| `py_dict()`, `py_dict_set(d, key, v)` | A dict, `d[key] = v`. |
| `py_to_i64`, `py_to_f64`, `py_to_str` | `int(o)`, `float(o)` (NumPy scalars too), `str(o)`, as `Result`. |
| `py_to_vec_f64(o)` | `[float(x) for x in o]`: a list, a tuple, a 1-D NumPy array. |
| `py_len(o)` | `len(o)`. |
| `py_to_vec_i64(o)` | `[int(x) for x in o]`. |
| `py_nd_view(a)`, `py_nd_from_dlpack(a)`, `py_nd_view_numpy(&v)` | A NumPy array's memory in Fides, no copy, and back ([NumPy arrays without a copy](#numpy-arrays-without-a-copy)). |
| `py_nd_buf(kind, shape)`, `py_nd_buf_numpy(&b)`, `py_nd_collect()`, `py_nd_pending()` | A Fides buffer NumPy sees, no copy. |
| `py_run(code)`, `py_eval(expr)` | `exec` / `eval` in `__main__` (`PyRun_SimpleString` is not in the stable ABI). |
| `py_dup(o)`, `py_release(o)`, `o.release()`, `py_release_all(v)` | References (below). |
| `py_from_raw(p, take)`, `o.raw()`, `py_error()` | For calling other C API functions through `p_dl_find`. |
| `py_save_thread()`, `py_restore_thread(ts)` | Release / take back the GIL on the thread that holds it. |
| `py_gil_ensure()`, `py_gil_release(state)`, `py_with_gil(f)` | Take the GIL on any thread. |

Every Python exception comes back as `Err("<what>: <Type>: <message>")`,
for example `import numpy: ModuleNotFoundError: No module named 'numpy'`.

## References

A `PyObj` holds one strong reference. Every function returning a `PyObj`
gives a new one, which the caller gives back with `o.release()` (which also
clears the variable, so a second release does nothing) or `py_release(o)`;
`py_dup(o)` takes another. Arguments are borrowed: what you pass to
`py_call`, `py_list` or `py_dict_set` is still yours to release (the binding
takes its own reference where the C API steals one, `PyTuple_SetItem` and
`PyList_SetItem`).

`PyObj` has no `drop` method on purpose. The compiler calls a struct's
`drop` at function exit (reference.md §8.3), not at the end of a loop body
and not only once per value: a `PyObj` made in a loop would keep all but its
last reference, and one returned from a function would be released by it.
Releasing by hand keeps 1e5 calls at a constant memory
(`tests/ml/test_python_embed.fd` checks `sys.getallocatedblocks()`).

## NumPy arrays without a copy

(aiml-roadmap AI52.) Both directions share the memory; no element is
copied.

```fides
// NumPy to Fides
match py_nd_view(arr) {                       // arr: a PyObj holding an ndarray
    Result::Ok(vv) => {
        var v: PyNdView = vv;
        v.set(0, 42.0);                       // arr[0, 0] is 42 in Python too
        println(float_to_str(v.get(5)));      // row-major index
        v.release();                          // gives back the reference to arr
    }
    Result::Err(e) => { println(e); }         // strided, int32, a masked array ...
}

// Fides to NumPy
var b: PyNdBuf = py_nd_buf(PY_ND_F64, py_nd_shape2(3, 4));   // zeroed, owners 1
match py_nd_buf_numpy(&b) {
    Result::Ok(aa) => {
        var a: PyObj = aa;                    // a float64 ndarray of shape (3, 4); owners 2
        // ... hand `a` to NumPy, PyTorch (torch.from_dlpack(a)) ...
        a.release();                          // owners 1 once Python frees the array
    }
    Result::Err(e) => { println(e); }
}
b.release();                                  // freed now, or when the last array goes
```

| Function | What |
|---|---|
| `py_nd_view(a) -> Result<PyNdView, str>` | Reads `a.__array_interface__`: data pointer, shape, strides, typestr. C-contiguous `<f8`, `<f4`, `<i8` only; anything else is an `Err` that says why (`numpy.ascontiguousarray(a, dtype=...)` makes a copy that fits, the caller's choice). |
| `py_nd_from_dlpack(a) -> Result<PyNdView, str>` | The same through `a.__dlpack__()` (a `"dltensor"` capsule; CPU memory, float64/float32/int64, contiguous). |
| `py_nd_view_numpy(&v) -> Result<PyObj, str>` | A NumPy array over a view's memory (`np.shares_memory` with the original is True). |
| `v.ptr()`, `len()`, `ndim()`, `dim(d)`, `kind()`, `is_readonly()` | The view. `kind()` is `PY_ND_F64`, `PY_ND_F32` or `PY_ND_I64`. |
| `v.get(i)`, `v.set(i, x)`, `v.get_i64(i)`, `v.set_i64(i, x)`, `v.release()` | Element `i` in row-major order, read or written in place; bounds checked; `set` on a read-only array panics. |
| `py_nd_buf(kind, shape) -> PyNdBuf` | A zeroed Fides buffer (`py_nd_shape1(n)`, `py_nd_shape2(r, c)`); needs no Python. Same accessors as the view, plus `owners()`. |
| `py_nd_buf_numpy(&b) -> Result<PyObj, str>` | A NumPy array over the buffer. |
| `b.release()`, `py_nd_collect()`, `py_nd_pending()` | Fides lets go; free the released buffers NumPy no longer holds; how many wait. |

**How the view keeps NumPy's memory alive.** A `PyNdView` holds a strong
reference to the array (or to the DLPack capsule). An ndarray's memory
lives as long as the array, and with the extra reference NumPy also refuses
`a.resize()`, the one call that would move it. `v.release()` gives the
reference back and clears the view's pointer: `get`/`set` after it panic
("of a released array"). A DLPack capsule is held unconsumed (its name stays
`"dltensor"`), so the producer's destructor calls the tensor's deleter when
the view gives it back, as the DLPack protocol says for a capsule nobody
consumed.

**How the buffer's owner count works.** A `PyNdBuf` is one block, two
header words then the data: `[owners][next] data...`. `owners` starts at 1,
Fides's. `py_nd_buf_numpy` runs, in a module `_fides_nd` the binding makes
once (`py_nd_source` in python.fd), `numpy.asarray(Holder(...))`: the
`Holder`'s `__array_interface__` gives the data address, shape and typestr,
and NumPy makes an array whose `base` is the holder. Every array, slice or
DLPack capsule NumPy makes from it keeps the holder alive. The holder adds 1
to `owners` when made and takes 1 off when Python frees it, writing the
word at its address through `ctypes.c_int64.from_address`. `b.release()`
takes Fides's 1 off: at 0 the block is freed at once; above 0 it goes on a
pending list (linked through the `next` word), and `py_nd_collect()` frees
each pending block whose count reached 0. Every `release`, every
`py_nd_buf` and `py_finalize` call it; a program that hands a buffer to
NumPy for good can call it when convenient. The count is only touched under
the GIL (Python's finalizer runs with it; a thread other than `py_init`'s
takes it with `py_gil_ensure()` before calling these), so it needs no atomic
operation. The Python side needs `ctypes`, part of the standard library.

**DLPack.** Consuming works with any producer of a CPU `"dltensor"` capsule
(NumPy 1.22 and later, PyTorch, JAX). Producing goes through the NumPy view:
`np.from_dlpack(a)` and `torch.from_dlpack(a)` of the array from
`py_nd_buf_numpy` share the Fides buffer, and their capsule holds the array,
hence the holder, hence an owner. A capsule made by Fides itself is not
written: its `DLManagedTensor.deleter` must be a C function the consumer
calls, and a Fides function cannot be handed to a library loaded at run time
as a C function pointer (a named function can only be passed to an `extern
"C"` declaration's callback parameter, reference.md §2.10). Versioned
capsules (`"dltensor_versioned"`, `max_version=(1, 0)`) are not asked for.

Not done: strided (non-contiguous) arrays, other dtypes (float16, int32,
uint8, complex), big-endian typestrs, and the zero-copy path into
`stdlib/tensor.fd`'s `Tensor`, whose data lives in a Fides `Vec` (the
`PyNdView` accessors are the way in today). Only `fid ccompile` and the
Windows `fid emit` run it, as for the rest of the module.

## The GIL

`py_init()` leaves the GIL held by the thread that called it, which is all a
one-thread program needs. For threads: the main thread calls
`py_save_thread()` after `py_init()`; every thread that calls Python wraps
its calls in `py_gil_ensure()` / `py_gil_release(state)` (or
`py_with_gil(f)`); the main thread calls `py_restore_thread(ts)` before
`py_finalize()`.

## Which library, per platform

`FIDES_PYTHON_LIB=<file>` (a path or a name the loader searches for) is
tried first; `FIDES_PYTHON_LIB=none` turns Python off. Otherwise:

**Windows.** `python3.dll` (the stable ABI; it forwards to `python3XY.dll`
in the same folder), then `python314.dll` down to `python38.dll`. The
python.org installer puts both beside `python.exe`; when that folder is on
`PATH` they are found. Python finds its standard library from the DLL's
folder; when it does not (an embeddable or relocated install,
`Py_InitializeEx failed`), set `PYTHONHOME` to that folder. A virtual
environment's packages are not seen by an embedded Python: put its
`Lib\site-packages` in `PYTHONPATH`.

**Linux.** `libpython3.14.so.1.0` down to `libpython3.8.so.1.0` (and the
`.so` names, then `libpython3.so`). Distribution packages ship it as
`libpython3.X` (Debian/Ubuntu: `libpython3.X`, `libpython3.X-dev` for the
`.so` link); `python3 -c "import sysconfig as s;
print(s.get_config_var('LIBDIR'), s.get_config_var('INSTSONAME'))"` names
it. A statically linked python (some pyenv builds, without
`--enable-shared`) has no library to load. `p_dl_load` opens a library
`RTLD_LOCAL`; extension modules (NumPy's) are not linked with libpython and
need its symbols global, so `py_init` opens it a second time through the C
library's `dlopen` with `RTLD_NOW | RTLD_GLOBAL`. A static `fid emit` Linux
executable has no loader: build with `fid ccompile`.

**macOS.** `libpython3.14.dylib` down to `3.8`, then the frameworks
`/Library/Frameworks/Python.framework/Versions/3.X/Python` (python.org) and
`/opt/homebrew/opt/python@3.X/...` / `/usr/local/opt/python@3.X/...`
(Homebrew). The library is promoted to `RTLD_GLOBAL` as on Linux.

**Backends.** `fid ccompile` everywhere and `fid emit` on Windows load the
library. `fid run` loads libraries but cannot call a C function through a
pointer, so `py_init()` gives `Err` there.

## Checks

```bash
# needs python3 with numpy and matplotlib and its shared library
FID=release/fid.exe bash tests/tooling/python-embed-check.sh
bash tests/ml/check.sh python_embed      # skips (PASS ... skipped) without Python
FID=release/fid.exe bash tests/tooling/numpy-bridge-check.sh   # AI52, needs numpy
bash tests/ml/check.sh numpy_bridge
```
