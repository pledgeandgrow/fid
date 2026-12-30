# Safety-critical status

Four areas matter before Fides can be considered for safety-critical domains
(medical, automotive, avionics, financial or cryptographic). Fides is not
certified and is not suitable for medical, automotive or avionics use.

This page owns only the current status of those areas. Annotation rules and
their tests live in [safety-rules.md](../reference/safety-rules.md); language
semantics live in the [language reference](../reference/reference.md#11-annotations);
open work belongs to the [roadmap](../roadmap/roadmap.md). The Nov 6 frozen-`fidesc`
implementation plans remain available in Git history rather than being repeated
here as current guidance.

| # | Area | Current status | Implementation |
|---|------|----------------|----------------|
| 17 | Certified toolchain | Not certified. `fid qualify <file.fd> [-o out.json]` writes compiler and source hashes, the check result, annotated functions, and each rule with its requirement and tests. `QUALIFIED` requires every check to hold, no reached `unsafe` code outside the stdlib, and no open lint warning (CN56). Either result is review evidence, not certification. The 21 rules each have a negative test in [safety-rules.md](../reference/safety-rules.md). | `compiler/main.fd` `cmd_qualify`; frozen `src/main.rs` `generate_qualification_manifest` |
| 18 | Information-flow control | `@tainted` tracks values through expressions, containers, fields and calls. Sanitizers clean values; unsanitized sinks and returns are errors (SR-12, with limits in [positioning.md](../reference/positioning.md#taint-flow-and-lock-order)). `@secret` tracks confidentiality to outputs, globals, branches and unmarked returns (SR-13). The old `fidesc` implementation is frozen. | `compiler/typechecker.fd` `TypeChecker_verify_tainted`; `compiler/secrecy.fd` |
| 19 | SBOM export | `fidesc sbom` is a frozen stub; `fid` has no `sbom` command. | `src/main.rs` `generate_sbom` (frozen) |
| 20 | Post-codegen constant-time verification | `@constant_time` code is checked on pe_ir's and nat_ir's final machine code. The C path checks the IR handed to the C generator, not the machine code the C compiler subsequently emits. `FID_PE_CT_OFF` and `FID_C_CT_OFF` disable the pe_ir and C checks. The frozen `fidesc` x86-64 ELF implementation is retained in [ct-verify-salvage/](ct-verify-salvage/). | `compiler/nat_ir.fd` `ng_ct_check`; `compiler/pe_ir.fd`; `compiler/checks.fd` `peir_ct_*` |

See the [external review package](review-index.md) and the [security hardening
guide](security-roadmap.md) for review scope, exploit coverage and binary
hardening.
