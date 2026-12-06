# Fides Security Hardening Guide

> How Fides eliminates entire classes of binary-level and language-level exploits
> — without sacrificing the power of C, Rust, or Zig.
>
> A reference, not a roadmap. The rules `fid` enforces, each with its
> tests: [safety-rules.md](../reference/safety-rules.md). The external review
> package: [review-index.md](review-index.md). The safety-critical plan:
> [safety-critical.md](safety-critical.md). Open work is in
> [roadmap.md](../roadmap/roadmap.md). The crypto modules are not for
> production use until the review (release J9) has happened.

## Design Philosophy

Fides is designed to be **as flexible and powerful as C, Rust, or Zig** while
**eliminating as many exploit classes as possible**. The approach is layered:

1. **Compile-time prevention** — the type system rejects unsafe code before it runs
2. **Runtime prevention** — bounds checks, overflow checks, region tracking
3. **Binary hardening** — stack canaries, PIE, RELRO, NX stack on all compiled output
4. **Opt-in hardening** — annotations like `@constant_time` and `@tainted` for
   domain-specific security requirements

Memory-safety defects are a major source of C vulnerabilities. Rust and Fides
address them through a mixture of compile-time and run-time checks in their
safe subsets. Fides keeps bounds and integer-overflow checks enabled in every
build and enables the documented C-backend hardening flags by default.

---

## Exploit Class Coverage

### Language and annotation coverage

Here "Safe" means that safe Fides code receives the stated check, subject to
the limits in [safety-rules.md](../reference/safety-rules.md); it is not a
guarantee for `unsafe` code or a certification.

| Exploit Class | How Prevented | C | Rust | Fides |
|--------------|---------------|---|------|-------|
| Buffer overflow | Bounds checking always on (F62) | Vulnerable | Safe | Safe |
| Integer overflow | Checked arithmetic always on (F64) | Vulnerable | Debug only | Safe |
| Use-after-free | One owner per value, dropped once (proposal 0004); borrow checker and escape check | Vulnerable | Safe (borrow ck) | Safe (ownership) |
| Double-free | The ownership pass drops each owner once | Vulnerable | Safe (borrow ck) | Safe (ownership) |
| Dangling pointers | References are second-class (escape check); region escape detection | Vulnerable | Safe (lifetimes) | Safe |
| Type confusion | Strong type system | Vulnerable | Safe | Safe |
| Uninitialized memory | Init guarantee (F63: `var` keyword (without initializer)) | Vulnerable | Safe | Safe |
| Format string | No C format strings; f-strings are compile-time | Vulnerable | N/A | N/A |
| SQL injection | Typed strings (F67: SQLString) + parameterized queries (F68) | Vulnerable | Partial | Safe |
| Shell injection | Typed strings (F67: ShellString) | Vulnerable | Partial | Safe |
| HTML injection | Typed strings (F67: HTMLString) | Vulnerable | Partial | Safe |
| Path traversal | Typed strings (F67: PathString) | Vulnerable | Partial | Safe |
| Money creation/destruction | `@conserve` + linear types | N/A | N/A | Safe |
| Non-determinism | `@deterministic` (no IO/Net/floating-point) | N/A | N/A | Safe |
| Unbounded computation | `@gas(N)` compile-time gas budget | N/A | N/A | Safe |
| Unbounded loops | `@no-unbounded` (no while loops) | N/A | N/A | Safe |
| Recursion (stack overflow) | `@no-recursion` | N/A | N/A | Safe |
| Dynamic dispatch (vtable) | `@no-indirect` (no function pointers) | N/A | N/A | Safe |
| Dynamic allocation | `@no-alloc` (stack-only) | N/A | N/A | Safe |
| Panic in safety-critical code | `@crashfree` (no unwrap, no div/mod) | N/A | N/A | Safe |
| Timing side channels | `@constant_time` (no early returns, no IO) | Vulnerable | Vulnerable | Safe |
| Tainted input injection | `@tainted` data flow to sinks, with sanitizers and unsanitized-return checks | Vulnerable | N/A | Checked, with limits |

### Fully Prevented (Runtime)

| Exploit Class | How Prevented |
|--------------|---------------|
| Division by zero | Always panics (even in `@wrapping`) |
| Modulo by zero | Always panics |
| Null pointer deref | Raw pointers only in `unsafe {}` |

### Binary Hardening (C Codegen)

All C codegen output is compiled with these flags (no opt-in required):

| Protection | Flag | Effect |
|-----------|------|--------|
| Stack canaries | `-fstack-protector-strong` | Detects stack smashing |
| Position-independent code | `-fPIE -pie` | Enables ASLR |
| Full RELRO | `-Wl,-z,relro -Wl,-z,now` | Prevents GOT overwrites |
| Non-executable stack | `-Wl,-z,noexecstack` | Prevents shellcode on stack |
| No strict overflow | `-fno-strict-overflow` | Compiler doesn't assume no overflow |

### Partially Prevented

| Exploit Class | Status | Gap |
|--------------|--------|-----|
| ROP chains | Partial | Fewer gadgets (no unused code with `--caps`), but no CFI |
| Spectre/Meltdown | Partial | `@constant_time` helps, but hardware-level issue |
| Heap spraying | Partial | No `eval()` or dynamic code exec, but no heap hardening |
| Stack overflow (deep recursion) | **Prevented** (SH-12) | C path: the OS guard page, with a handler on reserved stack that prints the trace (`SetThreadStackGuarantee`, `sigaltstack`; the old 10,000-call counter is gone); interpreter `--max-recursion` |
| Infinite loops | **Prevented** (SH-12) | Interpreter `--max-steps N` panics with trace; test runner uses 50M limit |
| Out-of-memory | **Prevented** (SH-12) | C codegen `p_malloc` aborts with size on alloc failure (no silent NULL) |

### Not Yet Prevented

| Exploit Class | Status | Planned |
|--------------|--------|---------|
| CFI (Control Flow Integrity) | Not implemented | Forward-edge CFI for indirect calls |
| Data race prevention | Partial: every argument of a spawned call must be `@send` and is copied; a global read or written by concurrent code needs a lock or an atomic (E082) | Races through `unsafe` code and FFI |
| Taint propagation | Partial: `fid` tracks values to sinks and returns, with sanitizers; closure bodies, impl methods and recursion past the first level are not tracked | Close those analysis gaps |
| Runtime sandbox | The interpreter revokes every capability for the block; compiled programs rely on the transitive compile-time check | Runtime revocation for compiled programs |
| Runtime resource limits | `FID_MEM_LIMIT` and `FID_CPU_LIMIT` at run time (C, pe_ir, machine-layer runtimes) | Per-task limits |

---

## Security Annotations

The [language reference](../reference/reference.md#11-annotations) owns
annotation syntax, composition and enforcement semantics.
[Safety rules](../reference/safety-rules.md#annotation-rules-and-their-evidence)
owns the SR-1–SR-21 requirements, positive and negative tests, and known
analysis limits. This includes `@constant_time`, `@tainted`, `@secret`,
`@crashfree`, `@safety-critical`, `@medical`, `@deterministic`, `@conserve`,
`@gas(N)`, `@linear`, `@wrapping` and the composable `@no-*` primitives.

These checks apply within their documented scope; annotations are not proofs
of security, domain certification, or protection for `unsafe` code and FFI.

---

## Unsafe Blocks

The `unsafe { }` block is the escape hatch for low-level operations:

```fides
fn raw_access(buf: *mut u8, idx: i64) -> u8 {
    unsafe {
        // Bounds checks skipped here
        // Raw pointer dereference allowed
        *(buf + idx)
    }
}
```

**What `unsafe` allows:**
- Raw pointer dereference (`*ptr`, `*mut T`)
- Skipping bounds checks
- FFI calls without capability checks

**What `unsafe` does NOT allow:**
- Bypassing the borrow checker (still enforced)
- Bypassing the type checker (still enforced)
- Bypassing integer overflow checks (still checked)

---

## Binary Hardening Verification

Verify that compiled binaries have the correct security features:

```bash
# Compile a Fides program
fidesc ccompile my_program.fd -o my_program

# Check for PIE (ASLR)
readelf -h my_program | grep "Type:"
# Should show: DYN (Position-Independent Executable file)

# Check for RELRO + BIND_NOW
readelf -d my_program | grep "BIND_NOW"
# Should show: FLAGS: BIND_NOW

# Check for NX stack
readelf -l my_program | grep "GNU_STACK"
# Should show: GNU_STACK with no E flag

# Check for stack canaries
objdump -d my_program | grep -c "stack_chk"
# Should show: > 0 (number of canary checks)
```

---

## Comparison with Other Languages

| Feature | C | Rust | Zig | Fides |
|---------|---|------|-----|-------|
| Bounds checking | Manual | Always on | Optional | Always on |
| Integer overflow | UB | Debug only | Optional | Always on |
| Use-after-free | Vulnerable | Borrow ck | Manual | Region tracking |
| Stack canaries | Optional (-fstack-protector) | Optional | Optional | **Always on** |
| PIE/ASLR | Optional (-fPIE) | Optional | Optional | **Always on** |
| RELRO | Optional (-Wl,-z,relro) | Optional | Optional | **Always on** |
| NX stack | Optional (-z,noexecstack) | Optional | Optional | **Always on** |
| Constant-time | N/A | N/A | N/A | `@constant_time` |
| Taint tracking | N/A | N/A | N/A | `@tainted` |
| Gas budget | N/A | N/A | N/A | `@gas(N)` |
| Crash-free | N/A | N/A | N/A | `@crashfree` |
| Safety-critical | N/A | N/A | N/A | `@safety-critical` |
| Medical (IEC 62304) | N/A | N/A | N/A | `@medical` |
| Money conservation | N/A | N/A | N/A | `@conserve` |
| Deterministic | N/A | N/A | N/A | `@deterministic` |
| Linear types | N/A | N/A | N/A | `@linear` |
| Typed strings | N/A | N/A | N/A | SQLString, ShellString, etc. |

**Key advantage:** Fides enables binary hardening by default (no opt-in required)
and provides domain-specific security annotations that no other language offers.

---

## Historical Exploit Examples Prevented

### Morris Worm (1988) — Buffer Overflow
- **Exploit:** `gets()` buffer overflow in `fingerd`
- **How Fides prevents:** Bounds checking always on. No `gets()` equivalent.
  String operations are length-checked. `unsafe {}` required to bypass.

### OpenSSH CVE-2002-0390 — Integer Overflow
- **Exploit:** Integer overflow in challenge-response auth → remote root
- **How Fides prevents:** Checked arithmetic always on. Overflow = panic.
  `@wrapping` is the explicit escape hatch.

### Internet Explorer CVE-2013-3893 — Use-After-Free
- **Exploit:** UAF in `CButton` object → remote code execution
- **How Fides prevents:** Region tracking marks freed regions. Use-after-free
  is a compile-time error.

### WU-FTPD CVE-1999-0129 — Format String
- **Exploit:** `printf(user_input)` with `%n` → remote root
- **How Fides prevents:** No C format strings. F-strings are compile-time.
  No `%n` equivalent.

### Spectre (CVE-2017-5753) — Side Channel
- **Exploit:** Speculative execution + cache timing → memory leak
- **How Fides prevents:** `@constant_time` eliminates timing variations
  from data-dependent branches and early returns.

### Code Red (2001) — Buffer Overflow → ROP
- **Exploit:** IIS buffer overflow → ROP chain → 359,000 servers infected
- **How Fides prevents:** Bounds checking prevents initial overflow.
  Stack canaries detect corruption. PIE randomizes memory layout.
  `--caps` strips unused code (fewer ROP gadgets).
