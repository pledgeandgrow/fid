#!/usr/bin/env python3
"""OM189: executable ABI oracle for the generated-FFI shapes the existing
oracle does not cover (Windows x64 through `ccompile` on this host).

The existing tests/tooling/om189-abi-oracle.py compares whole bootstrap
tests against the interpreter; the Dec 17 note leaves "generated FFI
scalar/record shape cases" open. This check generates them: a C oracle
(written as a header the fixture pulls in with extern "C" include, built by
the same C compiler ccompile drives) calls Fides functions through C function
pointers and verifies each result against a value computed in C alone. Every
probe prints 1 on agreement or a negative code identifying the broken leg;
the Fides main turns that into ok/FAIL lines checked against the fixture's
Expected output block.

Shapes: i8/i16/i32/i64, u8/u16/u32/u64 (wrapping and reinterpretation),
f32 (bit-exact), f64, bool in and out, char, pointers (read and write-back),
arrays as data pointers, structs by value from C to Fides and a struct
returned by value (C -> Fides -> C roundtrip). A shape the language refuses
with an error code is reported as "not applicable" and does not count as a
failure; a shape the language accepts whose call then breaks is a failure.

    python3 tests/tooling/om189-more-shapes-check.py --fid <fid>
    python3 tests/tooling/om189-more-shapes-check.py --self-test
"""
import argparse
import os
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from opt_gate_common import ROOT, EXE, find_fid, no_fid, run, expected_output, clean_text

CC = os.environ.setdefault('CC', 'zig cc')

SCALARS_FD = r'''// OM189 more shapes: the C oracle (om189_oracle_a.h) calls each Fides
// function through a C function pointer and verifies the values it gets
// back against C's own arithmetic. A probe prints 1, or a negative code
// naming the broken leg of the marshalling.
// Needs native FFI: `fid ccompile` (the interpreter cannot resolve the
// oracle's functions).
// Expected output:
// ok i8
// ok i16
// ok i32
// ok i64
// ok u8
// ok u16
// ok u32
// ok u64
// ok f32
// ok f64
// ok bool_in
// ok bool_out
// ok char
// ok ptr_read
// ok ptr_write
// ok array3
// mismatches 0
extern "C" include "om189_oracle_a.h" {
    fn probe_i8(f: fn(i8) -> i8) -> i64;
    fn probe_i16(f: fn(i16) -> i16) -> i64;
    fn probe_i32(f: fn(i32) -> i32) -> i64;
    fn probe_i64(f: fn(i64) -> i64) -> i64;
    fn probe_u8(f: fn(u8) -> u8) -> i64;
    fn probe_u16(f: fn(u16) -> u16) -> i64;
    fn probe_u32(f: fn(u32) -> u32) -> i64;
    fn probe_u64(f: fn(u64) -> i64) -> i64;
    fn probe_f32(f: fn(f32) -> f32) -> i64;
    fn probe_f64(f: fn(f64) -> f64) -> i64;
    fn probe_bin(f: fn(bool) -> i64) -> i64;
    fn probe_bout(f: fn(i64) -> bool) -> i64;
    fn probe_ch(f: fn(char) -> i64) -> i64;
    fn probe_ptr(f: fn(*i64) -> i64) -> i64;
    fn probe_ptrw(f: fn(*mut i64) -> i64) -> i64;
    fn probe_arr(f: fn(*i64) -> i64) -> i64;
}

@wrapping
fn m_i8(a: i8) -> i8 { return a + 1; }
@wrapping
fn m_i16(a: i16) -> i16 { return a + 1; }
@wrapping
fn m_i32(a: i32) -> i32 { return a + 1; }
@wrapping
fn m_i64(a: i64) -> i64 { return a + 1; }
@wrapping
fn m_u8(a: u8) -> u8 { return a + 1; }
@wrapping
fn m_u16(a: u16) -> u16 { return a + 1; }
@wrapping
fn m_u32(a: u32) -> u32 { return a + 1; }
@unsafe
fn m_u64(a: u64) -> i64 { return a as i64; }
@unsafe
fn m_f32(a: f32) -> f32 { return a * 2.0 + 1.0; }
@unsafe
fn m_f64(a: f64) -> f64 { return a * 4.0 + 0.5; }
@unsafe
fn m_bin(a: bool) -> i64 {
    if a {
        return 7;
    }
    return 3;
}
@unsafe
fn m_bout(a: i64) -> bool { return a > 0; }
@unsafe
fn m_ch(a: char) -> i64 { return a as i64; }
@unsafe
fn m_get(p: *i64) -> i64 { return *p; }
@unsafe
fn m_set42(p: *mut i64) -> i64 {
    *p = 42;
    return 0;
}
@unsafe
fn m_arr3(p: *i64) -> i64 {
    return *p + *((p as i64 + 8) as *i64) + *((p as i64 + 16) as *i64);
}

@unsafe
fn show(name: str, r: i64, bad: &mut i64) {
    if r == 1 {
        println("ok " + name);
    } else {
        println("FAIL " + name + " " + int_to_str(r));
        *bad = *bad + 1;
    }
}

@unsafe
fn main() -> i64 {
    var bad: i64 = 0;
    show("i8", probe_i8(m_i8), &mut bad);
    show("i16", probe_i16(m_i16), &mut bad);
    show("i32", probe_i32(m_i32), &mut bad);
    show("i64", probe_i64(m_i64), &mut bad);
    show("u8", probe_u8(m_u8), &mut bad);
    show("u16", probe_u16(m_u16), &mut bad);
    show("u32", probe_u32(m_u32), &mut bad);
    show("u64", probe_u64(m_u64), &mut bad);
    show("f32", probe_f32(m_f32), &mut bad);
    show("f64", probe_f64(m_f64), &mut bad);
    show("bool_in", probe_bin(m_bin), &mut bad);
    show("bool_out", probe_bout(m_bout), &mut bad);
    show("char", probe_ch(m_ch), &mut bad);
    show("ptr_read", probe_ptr(m_get), &mut bad);
    show("ptr_write", probe_ptrw(m_set42), &mut bad);
    show("array3", probe_arr(m_arr3), &mut bad);
    println("mismatches " + int_to_str(bad));
    return 0;
}
'''

ORACLE_A = r'''/* OM189 more shapes: the C oracle. Each probe calls a Fides function
   through a function pointer with fixed inputs and checks the result
   against a value computed here, in C alone. 1 = agree; negative = which
   leg broke. WRONGORACLE flips one expectation so --self-test can show
   the report the check would give if the ABI broke. */
#include <stdint.h>
#include <stdbool.h>

static int64_t probe_i8(int8_t (*f)(int8_t)) {
    if (f(0 - 5) != 0 - 4) return 0 - 1;
    return f(127) == (int8_t)(0 - 128) ? 1 : 0 - 2;
}
static int64_t probe_i16(int16_t (*f)(int16_t)) {
    if (f(0 - 300) != 0 - 299) return 0 - 1;
    return f(32767) == (int16_t)(0 - 32768) ? 1 : 0 - 2;
}
static int64_t probe_i32(int32_t (*f)(int32_t)) {
    if (f(70000) != 70001) return 0 - 1;
    return f(2147483647) == (int32_t)(2147483647LL + 1LL) ? 1 : 0 - 2;
}
static int64_t probe_i64(int64_t (*f)(int64_t)) {
    return f(0 - 1234567890123LL) == 0 - 1234567890122LL ? 1 : 0 - 1;
}
static int64_t probe_u8(uint8_t (*f)(uint8_t)) {
    if (f(250) != 251) return 0 - 1;
    return f(255) == 0 ? 1 : 0 - 2;
}
static int64_t probe_u16(uint16_t (*f)(uint16_t)) {
    return f(65535) == 0 ? 1 : 0 - 1;
}
static int64_t probe_u32(uint32_t (*f)(uint32_t)) {
    return f(4294967295u) == 0 ? 1 : 0 - 1;
}
static int64_t probe_u64(int64_t (*f)(uint64_t)) {
    if (f(18446744073709551615ULL) != 0 - 1LL) return 0 - 1;
    return f(1) == 1 ? 1 : 0 - 2;
}
static int64_t probe_f32(float (*f)(float)) {
    union { float f; int32_t i; } u;
    u.f = f(2.5f);
    return u.i == (int32_t)0x40C00000 ? 1 : 0 - 1;   /* 6.0f */
}
static int64_t probe_f64(double (*f)(double)) {
    return f(1.25) == 5.5 ? 1 : 0 - 1;
}
static int64_t probe_bin(int64_t (*f)(bool)) {
    if (f(true) != 7) return 0 - 1;
    return f(false) == 3 ? 1 : 0 - 2;
}
static int64_t probe_bout(bool (*f)(int64_t)) {
    if (f(5) != true) return 0 - 1;
    return f(0 - 1) == false ? 1 : 0 - 2;
}
static int64_t probe_ch(int64_t (*f)(uint32_t)) {
    if (f((uint32_t)'A') != 65) return 0 - 1;
    return f(0x1F600u) == 128512 ? 1 : 0 - 2;
}
static int64_t probe_ptr(int64_t (*f)(const void*)) {
    int64_t x = 42;
    return f(&x) == 42 ? 1 : 0 - 1;
}
static int64_t probe_ptrw(int64_t (*f)(void*)) {
    int64_t x = 1;
    int64_t r = f(&x);
    if (x != 42) return 0 - 2;
    return r == 0 ? 1 : 0 - 1;
}
static int64_t probe_arr(int64_t (*f)(const void*)) {
    const int64_t a[3] = { 5, 6, 7 };
    return f(a) == 18 ? 1 : 0 - 1;
}
'''

RECORDS_FD = r'''// OM189 more shapes: record shapes across the C boundary, Windows x64.
// Fides calls the C oracle with structs by value (one to four scalars, a
// struct with a float, a struct over 8 bytes) and takes a struct back by
// value, passing it straight through a second call (C -> Fides -> C).
// Each C probe verifies the fields it sees and prints 1 or a negative
// code. Needs native FFI: `fid ccompile`.
// Expected output:
// ok sb1
// ok sb2
// ok sb3
// ok sb4
// ok sbf
// ok sbg
// ok sb3_roundtrip
// mismatches 0
extern "C" include "om189_oracle_b.h" {
    fn sb1_check(s: SB1) -> i64;
    fn sb2_check(s: SB2) -> i64;
    fn sb3_check(s: SB3) -> i64;
    fn sb4_check(s: SB4) -> i64;
    fn sbf_check(s: SBF) -> i64;
    fn sbg_check(s: SBG) -> i64;
    fn sb3_make(k: i64) -> SB3;
    fn sb3_echo(s: SB3) -> i64;
}

struct SB1 { a: i64 }
struct SB2 { a: i32, b: i32 }
struct SB3 { a: i64, b: i64, c: i64 }
struct SB4 { a: i64, b: i64, c: i64, d: i64 }
struct SBF { x: f64, n: i64 }
struct SBG { n: i64, f: f32 }

@unsafe
fn show(name: str, r: i64, bad: &mut i64) {
    if r == 1 {
        println("ok " + name);
    } else {
        println("FAIL " + name + " " + int_to_str(r));
        *bad = *bad + 1;
    }
}

@unsafe
fn main() -> i64 {
    var bad: i64 = 0;
    show("sb1", sb1_check(SB1 { a: 42 }), &mut bad);
    show("sb2", sb2_check(SB2 { a: 0x1234, b: 0x5678 }), &mut bad);
    show("sb3", sb3_check(SB3 { a: 1, b: 2, c: 3 }), &mut bad);
    show("sb4", sb4_check(SB4 { a: 1, b: 2, c: 3, d: 4 }), &mut bad);
    show("sbf", sbf_check(SBF { x: 2.5, n: 9 }), &mut bad);
    show("sbg", sbg_check(SBG { n: 0 - 7, f: 0.25 }), &mut bad);
    val s: SB3 = sb3_make(5);
    show("sb3_roundtrip", sb3_echo(s), &mut bad);
    println("mismatches " + int_to_str(bad));
    return 0;
}
'''

ORACLE_B = r'''/* OM189 more shapes, records: the C side of the by-value boundary. The
   struct layouts here are C's own natural layouts - what an external C
   library would write for these shapes. WRONGORACLE flips one field
   check so --self-test can show the report a break would give. */
#include <stdint.h>

typedef struct { int64_t a; } SB1;
typedef struct { int32_t a; int32_t b; } SB2;
typedef struct { int64_t a; int64_t b; int64_t c; } SB3;
typedef struct { int64_t a; int64_t b; int64_t c; int64_t d; } SB4;
typedef struct { double x; int64_t n; } SBF;
typedef struct { int64_t n; float f; } SBG;

static int64_t sb1_check(SB1 s) { return s.a == 42 ? 1 : 0 - 1; }
static int64_t sb2_check(SB2 s) {
#if defined(WRONGORACLE)
    return (s.a == 0x1234 && s.b == 1) ? 1 : 0 - 2;
#else
    return (s.a == 0x1234 && s.b == 0x5678) ? 1 : 0 - 2;
#endif
}
static int64_t sb3_check(SB3 s) { return (s.a == 1 && s.b == 2 && s.c == 3) ? 1 : 0 - 3; }
static int64_t sb4_check(SB4 s) { return (s.a == 1 && s.b == 2 && s.c == 3 && s.d == 4) ? 1 : 0 - 4; }
static int64_t sbf_check(SBF s) { return (s.x == 2.5 && s.n == 9) ? 1 : 0 - 5; }
static int64_t sbg_check(SBG s) { return (s.n == 0 - 7 && s.f == 0.25f) ? 1 : 0 - 6; }
static SB3 sb3_make(int64_t k) { SB3 s; s.a = k; s.b = k * 2; s.c = k * 3; return s; }
static int64_t sb3_echo(SB3 s) { return (s.a == 5 && s.b == 10 && s.c == 15) ? 1 : 0 - 7; }
'''

# A struct as a by-value callback argument: C's view of `fn(S2) -> i64` is a
# struct passed by value, and the adapter must hand the target what its IR
# signature says (a pointer). Built in its own fixture: a break here must not
# mask the other cases.
CB_STRUCT_ARG_FD = r'''// OM189 more shapes, isolated case: a struct passed by value through a
// callback parameter (C calls Fides with `fn(S2) -> i64`).
// Expected output:
// 33
extern "C" include "om189_oracle_c.h" {
    fn probe_s2arg(f: fn(S2) -> i64) -> i64;
}

struct S2 { a: i64, b: i64 }

@unsafe
fn sum_s2(s: S2) -> i64 { return s.a + s.b; }

@unsafe
fn main() -> i64 {
    println(probe_s2arg(sum_s2));
    return 0;
}
'''

ORACLE_C = r'''#include <stdint.h>
typedef struct { int64_t a; int64_t b; } S2;
static int64_t probe_s2arg(int64_t (*f)(S2)) { S2 s; s.a = 11; s.b = 22; return f(s); }
'''

# A struct returned by value through a callback: the language refuses this
# with an error code (expected E079), reported as "not applicable".
CB_STRUCT_RET_FD = r'''// OM189 more shapes, isolated case: a struct returned by value through a
// callback parameter. The language refuses the callback with an error.
// Expected output:
// 0
extern "C" include "om189_oracle_d.h" {
    fn probe_s1ret(f: fn() -> S1) -> i64;
}

struct S1 { a: i64 }

@unsafe
fn make_s1() -> S1 { return S1 { a: 99 }; }

@unsafe
fn main() -> i64 {
    println(probe_s1ret(make_s1));
    return 0;
}
'''

ORACLE_D = r'''#include <stdint.h>
typedef struct { int64_t a; } S1;
static int64_t probe_s1ret(S1 (*f)(void)) { S1 s = f(); return s.a; }
'''


def ccompile(fid, src, work, name):
    # cwd=work: a local `extern "C" include` header is emitted only when
    # the compiler sees the file (codegen_c.fd emit_extern_decls checks
    # p_file_exists against the process's working directory), and the C
    # compiler resolves the quoted include against the generated C.
    exe = work / (name + EXE)
    stamp = work / (name + EXE + '.fides-stamp')
    for stale in (exe, stamp):
        if stale.exists():
            stale.unlink()
    rc, out, err, ms = run([fid, 'ccompile', src, '--no-cache', '-o', exe],
                           env={'FID_HOME': str(ROOT)}, cwd=work)
    return rc, out, err, exe


def first_error_line(blob):
    """The first Fides error[E..] line, else the first C `error:` line."""
    for line in blob.splitlines():
        s = line.strip()
        if s.startswith('error['):
            return s
    for line in blob.splitlines():
        if 'error:' in line:
            return line.strip()
    return blob.strip().splitlines()[-1] if blob.strip() else '<no error text>'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--fid')
    ap.add_argument('--work', default='build/om189-more-shapes')
    ap.add_argument('--self-test', action='store_true')
    a = ap.parse_args()
    if os.name != 'nt':
        print('SKIP om189-more-shapes: this oracle is Windows x64 only '
              '(run it on the Windows host)')
        return 0
    fid = find_fid(a.fid)
    if no_fid(fid):
        return 0
    work = Path(a.work)
    if not work.is_absolute():
        work = ROOT / work
    work.mkdir(parents=True, exist_ok=True)

    wrong = []
    if a.self_test:
        # Flip one expectation in the records oracle and one in the scalar
        # oracle: the run must report FAIL lines, or the check is blind.
        wrong = [('sb', ORACLE_B.replace('(s.a == 0x1234 && s.b == 0x5678)',
                                         '(s.a == 0x1234 && s.b == 1)')),
                 ('a', ORACLE_A.replace('u.i == (int32_t)0x40C00000',
                                        'u.i == (int32_t)0x40000000'))]
        for tag, text in wrong:
            hf = work / ('om189_oracle_%s.h' % ('b' if tag == 'sb' else 'a'))
            hf.write_text('#define WRONGORACLE 1\n' + text, encoding='utf-8', newline='\n')
            name = 'selfsb' if tag == 'sb' else 'selfa'
            src = work / (name + '.fd')
            src.write_text(RECORDS_FD if tag == 'sb' else SCALARS_FD,
                           encoding='utf-8', newline='\n')
            rc, out, err, exe = ccompile(fid, src, work, name)
            if rc != 0:
                print('FAIL om189-more-shapes selftest: the wrong-oracle build of %s failed' % name)
                return 1
            rc2, out2, err2, _ = run([exe], env={'FID_HOME': str(ROOT)})
            if rc2 != 0 or 'FAIL' not in clean_text(out2):
                print('FAIL om189-more-shapes selftest: a wrong oracle expectation '
                      'was not reported (stdout: %r)' % clean_text(out2)[:200])
                return 1
        print('om189-more-shapes selftest: PASS (a wrong oracle expectation is reported)')
        return 0

    cases = [
        ('scalars', 'a', SCALARS_FD, ORACLE_A),
        ('records', 'b', RECORDS_FD, ORACLE_B),
        ('cb_struct_arg', 'c', CB_STRUCT_ARG_FD, ORACLE_C),
        ('cb_struct_ret', 'd', CB_STRUCT_RET_FD, ORACLE_D),
    ]
    failed = notapp = okcount = 0
    for name, htag, fd_text, header_text in cases:
        src = work / (name + '.fd')
        header = work / ('om189_oracle_%s.h' % htag)
        header.write_text(header_text, encoding='utf-8', newline='\n')
        src.write_text(fd_text, encoding='utf-8', newline='\n')
        rc, out, err, exe = ccompile(fid, src, work, name)
        blob = out + err
        if rc != 0:
            is_c = ('C compilation failed' in blob or 'error generated' in blob
                    or 'errors generated' in blob)
            if 'error[E' in blob and not is_c:
                code = first_error_line(blob).split(' (')[0]
                notapp += 1
                print('not applicable %s: the language refuses it (%s)' % (name, code))
            else:
                failed += 1
                print('FAIL %s: Fides accepted the case but the generated C did not '
                      'compile: %s' % (name, first_error_line(blob)))
            continue
        rc2, out2, err2, _ = run([exe], env={'FID_HOME': str(ROOT)})
        got = clean_text(out2)
        if rc2 != 0:
            failed += 1
            print('FAIL %s: the executable failed (rc=%s)' % (name, rc2))
            continue
        want = expected_output(src)
        if want is None:
            failed += 1
            print('FAIL %s: the fixture has no Expected output block' % name)
            continue
        if got != clean_text(want):
            failed += 1
            for g, w in zip(got.splitlines(), clean_text(want).splitlines()):
                if g != w:
                    print('FAIL %s: %r, want %r' % (name, g, w))
                    break
        else:
            okcount += 1
            print('ok   %s (%d probe lines agree)' % (name, got.count('\n')))
    print('om189-more-shapes: %d case(s), %d agreed, %d failed, %d not applicable'
          % (len(cases), okcount, failed, notapp))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
