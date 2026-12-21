# Remaining Fides roadmap goals

Generated from the live `docs/roadmap/*.md` files. Completed `[x]` entries,
archived files under `docs/roadmap/done/`, and move pointers `[>]` are excluded.
The source line after each entry locates the current text. Goal text is the
first source line; an appended ellipsis means the entry continues in source.

**States:** Open = `[ ]`; Partial = `[~]`. ID-bearing top-level goals are listed
first. Indented checklist actions are listed separately for completeness; the
generated project counts use column-zero entries and therefore exclude them.

## Summary

| Roadmap | Partial goals | Open goals | Partial actions | Open actions | Total entries |
|---|---:|---:|---:|---:|---:|
| `aiml-roadmap.md` | 41 | 17 | 0 | 0 | 58 |
| `compiler-roadmap.md` | 44 | 24 | 0 | 0 | 68 |
| `end-roadmap.md` | 42 | 27 | 0 | 15 | 84 |
| `evolution-roadmap.md` | 1 | 24 | 0 | 0 | 25 |
| `llvm-roadmap.md` | 33 | 5 | 0 | 0 | 38 |
| `mature-roadmap.md` | 0 | 90 | 0 | 0 | 90 |
| `optimisation-roadmap.md` | 51 | 99 | 0 | 0 | 150 |
| `target-roadmap.md` | 37 | 43 | 0 | 0 | 80 |

**Total: 249 partial goals + 329 open goals = 578 ID-bearing goals.** Including nested actions, there are **249 partial + 344 open = 593 entries**.

## `aiml-roadmap.md`

### Partial goals (41)

- AI2. The tensor core written in Fides (M). — `docs/roadmap/aiml-roadmap.md:89`
- AI3. One type parameter: `Tensor<f32>` and `Tensor<f64>` (M). — `docs/roadmap/aiml-roadmap.md:113`
- AI8. Integer and quantized tensors (M). — `docs/roadmap/aiml-roadmap.md:133`
- AI12. The same bits on every path (M). — `docs/roadmap/aiml-roadmap.md:150`
- AI14. BLAS through FFI (M). — `docs/roadmap/aiml-roadmap.md:191`
- AI15. A blocked f32 GEMM written in Fides (L). — `docs/roadmap/aiml-roadmap.md:214`
- AI18. A work pool for tensors (M). — `docs/roadmap/aiml-roadmap.md:263`
- AI20. Fused kernels (M). — `docs/roadmap/aiml-roadmap.md:313`
- AI21. Flash attention on a CPU (L). — `docs/roadmap/aiml-roadmap.md:333`
- AI22. Convolution (L). — `docs/roadmap/aiml-roadmap.md:365`
- AI23. Quantized matmul (L). — `docs/roadmap/aiml-roadmap.md:393`
- AI24. Weights in one arena, read once (M). — `docs/roadmap/aiml-roadmap.md:424`
- AI27. GGUF (M). — `docs/roadmap/aiml-roadmap.md:456`
- AI28. ONNX, read (M). — `docs/roadmap/aiml-roadmap.md:497`
- AI30. ONNX to Fides source (L). — `docs/roadmap/aiml-roadmap.md:523`
- AI35. TensorFlow Lite models (L). — `docs/roadmap/aiml-roadmap.md:568`
- AI42. Quantized inference, end to end (M). — `docs/roadmap/aiml-roadmap.md:608`
- AI43. Speculative decoding (L). — `docs/roadmap/aiml-roadmap.md:633`
- AI44. Embeddings and retrieval (M-L). — `docs/roadmap/aiml-roadmap.md:647`
- AI47. Production behaviour (M). — `docs/roadmap/aiml-roadmap.md:669`
- AI48. A hard memory ceiling (M). — `docs/roadmap/aiml-roadmap.md:862`
- AI49. One call to load a model (M). — `docs/roadmap/aiml-roadmap.md:891`
- AI52. NumPy arrays without a copy (M). — `docs/roadmap/aiml-roadmap.md:969`
- AI53. Calling Python from Fides (M). — `docs/roadmap/aiml-roadmap.md:1022`
- AI54. A Jupyter kernel (M). — `docs/roadmap/aiml-roadmap.md:1051`
- AI55. Plots without Python (S-M). — `docs/roadmap/aiml-roadmap.md:1087`
- AI57. `fid profile` for operations (M). — `docs/roadmap/aiml-roadmap.md:1109`
- AI58. `fid audit --model` (M). — `docs/roadmap/aiml-roadmap.md:1133`
- AI60. Shapes checked at compile time (L). — `docs/roadmap/aiml-roadmap.md:1178`
- AI61. Differential privacy that means something (M-L). — `docs/roadmap/aiml-roadmap.md:1216`
- AI64. The same output bytes everywhere (M). — `docs/roadmap/aiml-roadmap.md:1234`
- AI66. Gradient rules for the whole operation set (L). — `docs/roadmap/aiml-roadmap.md:1272`
- AI69. The gradient of a function, as a value (M-L). — `docs/roadmap/aiml-roadmap.md:1335`
- AI71. Checkpointing, measured (M). — `docs/roadmap/aiml-roadmap.md:1355`
- AI76. Mixed precision on a CPU (M). — `docs/roadmap/aiml-roadmap.md:1389`
- AI78. Modules with state (M). — `docs/roadmap/aiml-roadmap.md:1422`
- AI84. Classical machine learning (L). — `docs/roadmap/aiml-roadmap.md:1444`
- AI85. The data pipeline (L). — `docs/roadmap/aiml-roadmap.md:1502`
- AI87. Floats in `fid gpu` (M). — `docs/roadmap/aiml-roadmap.md:1546`
- AI97. Inference without an operating system (L). — `docs/roadmap/aiml-roadmap.md:1655`
- AI98. A robot policy beside the stack that exists (M-L). — `docs/roadmap/aiml-roadmap.md:1691`

### Open goals (17)

- AI17. AVX-512 (M). — `docs/roadmap/aiml-roadmap.md:253`
- AI19. `@simd` on f32 loops (M). — `docs/roadmap/aiml-roadmap.md:295`
- AI31. The PyTorch exporter (L). — `docs/roadmap/aiml-roadmap.md:556`
- AI50. Shared libraries (M). — `docs/roadmap/aiml-roadmap.md:945`
- AI51. A CPython extension (L). — `docs/roadmap/aiml-roadmap.md:955`
- AI67. Training on several processes and machines (M-L). — `docs/roadmap/aiml-roadmap.md:1308`
- AI68. Autograd at compile time (L). — `docs/roadmap/aiml-roadmap.md:1320`
- AI88. Running a kernel: Vulkan (L). — `docs/roadmap/aiml-roadmap.md:1558`
- AI89. Running a kernel: Metal (L). — `docs/roadmap/aiml-roadmap.md:1567`
- AI90. Running a kernel: CUDA (L). — `docs/roadmap/aiml-roadmap.md:1575`
- AI91. Running a kernel: WebGPU (M-L). — `docs/roadmap/aiml-roadmap.md:1586`
- AI92. Running a kernel: D3D12 (L). — `docs/roadmap/aiml-roadmap.md:1593`
- AI93. GPU kernels for the engine (L). — `docs/roadmap/aiml-roadmap.md:1601`
- AI94. Devices: `cpu` and `gpu` blocks, device regions (L). — `docs/roadmap/aiml-roadmap.md:1609`
- AI95. Kernel checks (M). — `docs/roadmap/aiml-roadmap.md:1635`
- AI96. A training step on the GPU (L). — `docs/roadmap/aiml-roadmap.md:1643`
- AI100. The proof, written down (M). — `docs/roadmap/aiml-roadmap.md:1728`

## `compiler-roadmap.md`

### Partial goals (44)

- FC12. Add a thumbv7m-linux suite lane under qemu-arm (M, test). — `docs/roadmap/compiler-roadmap.md:79`
- FC14. Make `reach_keep_set` a worklist instead of a rescan per round (S, perf). — `docs/roadmap/compiler-roadmap.md:86`
- FC23. One IR verifier that checks types and terminators too (M, test). — `docs/roadmap/compiler-roadmap.md:96`
- FC49. Replace the type checker's linear name scans with indexes (M, perf). — `docs/roadmap/compiler-roadmap.md:119`
- FC50. Prove counted loops through ownership helpers and pure calls (M, perf). — `docs/roadmap/compiler-roadmap.md:139`
- FC61. Save the CN73 trace-frame chain across task switches, and measure its cost (M, bug). — `docs/roadmap/compiler-roadmap.md:150`
- FC65. Dispatch `dyn` calls through a type-id table, not a strcmp chain (M, perf). — `docs/roadmap/compiler-roadmap.md:159`
- FC74. Make `fid run` task interleaving independent of how fid itself was built (M, bug). — `docs/roadmap/compiler-roadmap.md:177`
- FC85. Dispatch interpreter builtins through a table resolved once (M, perf). — `docs/roadmap/compiler-roadmap.md:184`
- FC92. Teach `fid fmt` to wrap long lines (L, feature). — `docs/roadmap/compiler-roadmap.md:196`
- FC95. ASLR and NX for Windows executables from both PE writers (M, feature). — `docs/roadmap/compiler-roadmap.md:231`
- FC100. Branch relaxation (short jumps) in pe_ir (M, perf). — `docs/roadmap/compiler-roadmap.md:282`
- FC107. Correct the PE import directory size and import only used names (S, bug). — `docs/roadmap/compiler-roadmap.md:323`
- FC110. Split nat_enc.fd and move the selection evaluator out (M, health). — `docs/roadmap/compiler-roadmap.md:339`
- FC114. Run rules and the e-graph on the default Windows `emit` (M, perf). — `docs/roadmap/compiler-roadmap.md:346`
- FC116. Prove counted loops over a Vec reached through a struct field (M, perf). — `docs/roadmap/compiler-roadmap.md:356`
- FC120. Cut the cost of paramrange (about 30% of the optimizer) (M, perf). — `docs/roadmap/compiler-roadmap.md:386`
- FC121. Cover the remaining optimizer passes with translation validation (M, test). — `docs/roadmap/compiler-roadmap.md:418`
- FC122. Evaluate floats and u64 mul/div in the translation validator (M, test). — `docs/roadmap/compiler-roadmap.md:434`
- FC123. Settle the six passes marked done but still opt-in (M, health). — `docs/roadmap/compiler-roadmap.md:452`
- FC127. Emit structured control flow in SPIR-V (M, feature). — `docs/roadmap/compiler-roadmap.md:517`
- FC137. Run the LSP, debugger and coverage checks in CI (S, test). — `docs/roadmap/compiler-roadmap.md:525`
- FC144. Sign and verify the ark registry index (M, feature). — `docs/roadmap/compiler-roadmap.md:530`
- LG3. Lifetimes the borrow checker can prove across functions, without … — `docs/roadmap/compiler-roadmap.md:563`
- LG4. Traits: bounds checked, associated types, default methods, trait objects … — `docs/roadmap/compiler-roadmap.md:643`
- LG16. C++ interop for the common cases (XL). — `docs/roadmap/compiler-roadmap.md:696`
- SL2. HTTP/3 and QUIC (XL). — `docs/roadmap/compiler-roadmap.md:732`
- SL6. JSON at simdjson-class speed (L). — `docs/roadmap/compiler-roadmap.md:749`
- SL17. Files, paths and processes complete on every platform (M). — `docs/roadmap/compiler-roadmap.md:780`
- SL18. Crypto through reviewed libraries, the set of release J5 (L). — `docs/roadmap/compiler-roadmap.md:809`
- TL6. Cross-compilation out of the box: `fid build --target linux-arm64` from … — `docs/roadmap/compiler-roadmap.md:842`
- TL10. Editor support beyond VS Code: Neovim, JetBrains, Zed (M). — `docs/roadmap/compiler-roadmap.md:882`
- CB2. **"I wait for the whole build to see one type error"** (Rust, C++). — `docs/roadmap/compiler-roadmap.md:929`
- CB4. **"CMake, Makefiles, build.rs: a second language just to build"** (C, … — `docs/roadmap/compiler-roadmap.md:943`
- CE8. **"A crash report without the values that caused it"** (most). A panic … — `docs/roadmap/compiler-roadmap.md:966`
- CO5. **"Profiling production needs another tool"** (most). `fid profile` … — `docs/roadmap/compiler-roadmap.md:993`
- CI4. **"Windows is a second-class platform"** (many Unix-first languages). — `docs/roadmap/compiler-roadmap.md:1008`
- B5. Backend split: C codegen and PE codegen emit one object per … — `docs/roadmap/compiler-roadmap.md:1034`
- B8. Output equality verified … — `docs/roadmap/compiler-roadmap.md:1075`
- BG243. **`tests/tooling/dbg_decl_lines_check` fails: an inlined … — `docs/roadmap/compiler-roadmap.md:1113`
- CN48. Capability grants follow calls (M). — `docs/roadmap/compiler-roadmap.md:1205`
- CN51. Nothing is accepted and ignored (M). — `docs/roadmap/compiler-roadmap.md:1234`
- CN55. The `unsafe` rules hold in the standard library too (M). — `docs/roadmap/compiler-roadmap.md:1417`
- CN82. From zero to a passing test in under a minute (S). — `docs/roadmap/compiler-roadmap.md:1499`

### Open goals (24)

- FC3. Give each failure of the Dec 1 `--nat` Windows lane a bug entry, then fix them (M, bug). — `docs/roadmap/compiler-roadmap.md:66`
- FC6. Give x86-64 a caller-saved register pool (r10, r11) on the machine layer (L, perf). — `docs/roadmap/compiler-roadmap.md:69`
- FC8. Run MIR passes and allocation in parallel by default, with the function cache (L, perf). — `docs/roadmap/compiler-roadmap.md:72`
- FC10. Delete nat_ir's direct (non-MIR) path and `ng_regalloc` (M, health). — `docs/roadmap/compiler-roadmap.md:75`
- FC13. Give Cortex-M floats, and make `--cpu cortex-m4/m7` mean something (L, feature). — `docs/roadmap/compiler-roadmap.md:83`
- FC26. Lower from the type checker's expression types instead of re-inferring them (L, health). — `docs/roadmap/compiler-roadmap.md:101`
- FC27. Close the leaks lowering documents as deliberate (M, bug). — `docs/roadmap/compiler-roadmap.md:104`
- FC33. Make lowering re-entrant so functions can be lowered in parallel (L, perf). — `docs/roadmap/compiler-roadmap.md:108`
- FC48. Merge the two lock-order analyses (M, health). — `docs/roadmap/compiler-roadmap.md:116`
- FC67. Carry error codes and spans as data, not text to re-parse (L, health). — `docs/roadmap/compiler-roadmap.md:167`
- FC70. Move the C runtime out of `wln` strings into C files, compiled and cached once (L, perf). — `docs/roadmap/compiler-roadmap.md:171`
- FC78. Call `extern "C"` functions under `fid run` through the host loader (L, feature). — `docs/roadmap/compiler-roadmap.md:181`
- FC103. Retire `fid build-x86` and its x86.fd, elf64.fd and linker.fd (M, health). — `docs/roadmap/compiler-roadmap.md:320`
- FC109. Pass debug info to the DWARF and PDB writers as typed records (M, health). — `docs/roadmap/compiler-roadmap.md:336`
- FC124. Keep one inliner, one forwarder and one induction-variable pass (L, health). — `docs/roadmap/compiler-roadmap.md:514`
- FC149. Split the giant functions that dominate compile time and review risk (L, health). — `docs/roadmap/compiler-roadmap.md:545`
- CN52. Threads share only what is `@send`; locks are typed (M). — `docs/roadmap/compiler-roadmap.md:1330`
- CN54. What leaks today is freed, and the leak gate covers it (M). — `docs/roadmap/compiler-roadmap.md:1397`
- CN87. The playground runs `fid` (M). — `docs/roadmap/compiler-roadmap.md:1512`
- CN92. `fid run` runs every suite program (M). Finishes BG229. — `docs/roadmap/compiler-roadmap.md:1529`
- CN93. The interpreter is ten times faster (L). — `docs/roadmap/compiler-roadmap.md:1540`
- BG514. A comparison of two integer literals is typed by the … — `docs/roadmap/compiler-roadmap.md:1566`
- BG515. A file read into bytes costs one word per byte in a … — `docs/roadmap/compiler-roadmap.md:1580`
- BG516. A panic inside a chain of one-line functions is placed … — `docs/roadmap/compiler-roadmap.md:1612`

## `end-roadmap.md`

### Partial goals (42)

- ST4. A release every six weeks, on a date, whatever is ready (M). — `docs/roadmap/end-roadmap.md:29`
- ST5. Long-term support releases with security fixes (M). — `docs/roadmap/end-roadmap.md:37`
- FC17. Run the machine-layer gate scripts in CI (M, test). — `docs/roadmap/end-roadmap.md:119`
- CN91. Every standard-library module is tested on every backend (M). — `docs/roadmap/end-roadmap.md:218`
- RL22. Two independent paths kept on purpose: our backend and the C path. A … — `docs/roadmap/end-roadmap.md:253`
- VF2. Random programs compared with an equivalent C program, built by Clang and … — `docs/roadmap/end-roadmap.md:260`
- VF3. Coverage-guided fuzzing of the lexer, parser, typechecker and every … — `docs/roadmap/end-roadmap.md:317`
- VF4. Run every optimizer pass on and off over the whole suite: output must not … — `docs/roadmap/end-roadmap.md:336`
- VF7. Mutation testing of the compiler: a broken pass must fail a test (L). — `docs/roadmap/end-roadmap.md:364`
- VF8. Line and branch coverage of `compiler/*.fd` over 90%, reported in CI (L). — `docs/roadmap/end-roadmap.md:392`
- VF14. AddressSanitizer, UBSan and ThreadSanitizer through the C path, in CI … — `docs/roadmap/end-roadmap.md:421`
- VF18. Sharded tests on thousands of task and thread interleavings (L). — `docs/roadmap/end-roadmap.md:470`
- CN11. Conformance on every backend, in CI (M). — `docs/roadmap/end-roadmap.md:488`
- CN18. The miscompile log has no open row (M). — `docs/roadmap/end-roadmap.md:529`
- CN39. Compile memory is measured and bounded (M). — `docs/roadmap/end-roadmap.md:588`
- OM10. Optimization performance is measured, not assumed (M). — `docs/roadmap/end-roadmap.md:620`
- OM91. Optimization correctness tests are first-class (M). — `docs/roadmap/end-roadmap.md:637`
- OM130. Pass-order interactions are matrix-tested (M). — `docs/roadmap/end-roadmap.md:680`
- OM179. Every hot runtime helper has an inline-versus-call audit (S). — `docs/roadmap/end-roadmap.md:713`
- PL2. Tier 1: Windows x64, Linux x64, macOS ARM64, Linux ARM64 (release F4–F8) … — `docs/roadmap/end-roadmap.md:750`
- ST6. Before each release, build every known public Fides project, as Rust's … — `docs/roadmap/end-roadmap.md:954`
- ST10. Signed checksums for every download (S). — `docs/roadmap/end-roadmap.md:972`
- BM9. CI fails on a slowdown over 5%, per benchmark (release D7, tighter) (M). — `docs/roadmap/end-roadmap.md:1010`
- BM10. A public page of results over time, losses included (M). — `docs/roadmap/end-roadmap.md:1020`
- AD13. Publish the benchmarks (BM10), and invite corrections (S). — `docs/roadmap/end-roadmap.md:1037`
- SL19. Every public function documented with an example that runs in CI (L). — `docs/roadmap/end-roadmap.md:1045`
- VF16. Week-long soak tests of a service under load, with flat memory (release … — `docs/roadmap/end-roadmap.md:1085`
- G4. `fides-os` builds with the released compiler, in its own CI (M). — `docs/roadmap/end-roadmap.md:1109`
- I6. A sample service survives a 24-hour load test (M). A short run: … — `docs/roadmap/end-roadmap.md:1127`
- BM5. Service benchmarks in the TechEmpower style: plaintext, JSON, database, … — `docs/roadmap/end-roadmap.md:1151`
- BM6. Compile-speed benchmarks: hello world, 10k, 100k and 1M lines, clean and … — `docs/roadmap/end-roadmap.md:1167`
- BM8. Runs on Windows and Linux, on a quiet machine, several runs, with spread … — `docs/roadmap/end-roadmap.md:1177`
- AD3. `fides-os` as a standing test of bare-metal work (release G4) (M). — `docs/roadmap/end-roadmap.md:1188`
- AD4. Every internal tool that can be in Fides is (M). — `docs/roadmap/end-roadmap.md:1214`
- A4. The suite runs on the self-hosted compiler too, not only `fidesc` (M). — `docs/roadmap/end-roadmap.md:1299`
- A11. `verify-selfhost.sh` baseline restored (S). Saved at 36/47 on all three … — `docs/roadmap/end-roadmap.md:1317`
- D9. `emit` of hello world under 0.5 s: stop re-checking the stdlib on each … — `docs/roadmap/end-roadmap.md:1330`
- CN1. A stage 0 that builds the current source, on every host (M). — `docs/roadmap/end-roadmap.md:1418`
- CN5. A release says only what its artifacts show (S). — `docs/roadmap/end-roadmap.md:1469`
- CN9. A clean clone builds `fid` with one command, in CI (M). — `docs/roadmap/end-roadmap.md:1534`
- CN21. A quiet-machine scoreboard, kept current (S). — `docs/roadmap/end-roadmap.md:1559`
- CN97. Five examples a newcomer can read and run end to end (M). — `docs/roadmap/end-roadmap.md:1592`

### Open goals (27)

- CN3. Every workflow green on one commit (M). — `docs/roadmap/end-roadmap.md:43`
- CN89. The formatter and the linter are clean on the tree (M). — `docs/roadmap/end-roadmap.md:147`
- CN16. The backends agree on every program of the suite (M). — `docs/roadmap/end-roadmap.md:518`
- OM92. Differential fuzzing covers optimized C output (L). — `docs/roadmap/end-roadmap.md:658`
- OM93. Every optimization has a proof or validator story (L). — `docs/roadmap/end-roadmap.md:665`
- OM95. Optimization does not explode compile time or memory (M). — `docs/roadmap/end-roadmap.md:672`
- OM195. Whole-program compile time has a hard regression budget (M). — `docs/roadmap/end-roadmap.md:740`
- OM196. Optimization memory has a hard budget (M). — `docs/roadmap/end-roadmap.md:744`
- **AD18. A bug bounty** (from competitive "Set aside"). — `docs/roadmap/end-roadmap.md:785`
- **AD19. A qualified toolchain process** per IEC 62304, ISO 26262 or DO-178C, … — `docs/roadmap/end-roadmap.md:787`
- **AD5. A real production service of ours**, on Fides, with its incidents … — `docs/roadmap/end-roadmap.md:791`
- **AD20. A community forum** (Discourse or similar) and **Discord/Matrix** for … — `docs/roadmap/end-roadmap.md:794`
- **AD23. A foundation, full-time staff, conferences** (from competitive "Set … — `docs/roadmap/end-roadmap.md:799`
- **AD17. Independent security review** of the compiler and the runtime before … — `docs/roadmap/end-roadmap.md:812`
- CN20. Twenty-four hours of fuzzing, nothing found (M). — `docs/roadmap/end-roadmap.md:828`
- OM220. Optimized Fides has public end-state evidence (L). — `docs/roadmap/end-roadmap.md:841`
- **AD16. A first company running Fides in production** (from competitive … — `docs/roadmap/end-roadmap.md:853`
- **AD14. Ten external projects** built on Fides (from competitive AD14; XL, … — `docs/roadmap/end-roadmap.md:863`
- **AD15. Ten contributors** outside the core (from competitive AD15; XL, … — `docs/roadmap/end-roadmap.md:875`
- **AD12. A public launch** once the beta gate is met, with honest limits … — `docs/roadmap/end-roadmap.md:878`
- **AD21. University course** (from roadmap.md L10I): … — `docs/roadmap/end-roadmap.md:893`
- **AD22. The book in print**: free online, paid print and ebook (from … — `docs/roadmap/end-roadmap.md:906`
- AD24. Dedicated benchmark and fuzzing machines (from competitive "Set aside"). — `docs/roadmap/end-roadmap.md:912`
- CN99. A contributor who is not the author gets a patch merged (M). — `docs/roadmap/end-roadmap.md:918`
- CN4. The suite completes on every lane, with the release compiler (L). — `docs/roadmap/end-roadmap.md:1458`
- CN101. Version-chain bootstrapping: a release builds the next release (L). — `docs/roadmap/end-roadmap.md:1501`
- CN100. The weaknesses are measured gone (S). — `docs/roadmap/end-roadmap.md:1602`

### Nested or unlabelled remaining actions (15)

- **Open** under **AD20**: Exit criterion (roadmap.md L10): an active community, forum and chat. — `docs/roadmap/end-roadmap.md:797`
- **Open** under **AD17**: External security audit of the compiler (from roadmap.md L10G). — `docs/roadmap/end-roadmap.md:817`
- **Open** under **AD17**: Audit region safety: can it be bypassed? Our own evidence: competitive … — `docs/roadmap/end-roadmap.md:818`
- **Open** under **AD17**: Audit capability security: can unprivileged code reach IO/FS/Net? … — `docs/roadmap/end-roadmap.md:820`
- **Open** under **AD17**: Audit the effect system: can effects be hidden? … — `docs/roadmap/end-roadmap.md:821`
- **Open** under **AD17**: Audit FFI: can unsafe C code bypass Fides safety? `fid audit` lists what … — `docs/roadmap/end-roadmap.md:822`
- **Open** under **AD17**: Publish the audit report. — `docs/roadmap/end-roadmap.md:824`
- **Open** under **AD16**: Find 3 companies willing to pilot Fides in production (from roadmap.md … — `docs/roadmap/end-roadmap.md:855`
- **Open** under **AD16**: Document use case, results, lessons learned. — `docs/roadmap/end-roadmap.md:857`
- **Open** under **AD16**: Publish the case studies. — `docs/roadmap/end-roadmap.md:858`
- **Open** under **AD16**: Exit criterion (roadmap.md L10): at least 3 production case studies. — `docs/roadmap/end-roadmap.md:859`
- **Open** under **AD21**: Course materials at university level. — `docs/roadmap/end-roadmap.md:894`
- **Open** under **AD21**: Topics: systems programming, memory safety, capability security, effect … — `docs/roadmap/end-roadmap.md:895`
- **Open** under **AD21**: Lab exercises, using the playground. — `docs/roadmap/end-roadmap.md:897`
- **Open** under **AD21**: Partner with at least one university to teach it (also the L10 exit … — `docs/roadmap/end-roadmap.md:898`

## `evolution-roadmap.md`

### Partial goals (1)

- EV6. Isolated values across threads (M-L). From Swift (region-based … — `docs/roadmap/evolution-roadmap.md:66`

### Open goals (24)

- EV4. Generators (M). From Python, C#. — `docs/roadmap/evolution-roadmap.md:43`
- EV5. Proved contracts (M, then L). From Dafny, Liquid Haskell, SPARK. — `docs/roadmap/evolution-roadmap.md:53`
- EV29. Sandboxed FFI: native libraries in a memory sandbox (L). — `docs/roadmap/evolution-roadmap.md:125`
- EV7. Projections (L). From Hylo (`subscript` with `yield`). — `docs/roadmap/evolution-roadmap.md:158`
- EV9. Struct-of-arrays layout (M-L). From Jai, Odin, Zig's … — `docs/roadmap/evolution-roadmap.md:171`
- EV10. Supervised tasks (L). From Erlang, Gleam. — `docs/roadmap/evolution-roadmap.md:179`
- EV11. Generational references (L). From Vale. — `docs/roadmap/evolution-roadmap.md:202`
- EV12. Slices (S-M). `T[:]`, a view of part of a Vec or array that … — `docs/roadmap/evolution-roadmap.md:218`
- EV14. Variable-size enums (M-L). Each value takes the size of its … — `docs/roadmap/evolution-roadmap.md:356`
- EV15. Returning an error several frames up (M). `return err from … — `docs/roadmap/evolution-roadmap.md:361`
- EV17. The compiler writes the OS sandbox (M-L). — `docs/roadmap/evolution-roadmap.md:380`
- EV18. Diverse redundancy (M, then L). — `docs/roadmap/evolution-roadmap.md:398`
- EV19. Proof-carrying binaries (L). — `docs/roadmap/evolution-roadmap.md:411`
- EV20. Exact stack and time bounds from the machine code (M, then L). — `docs/roadmap/evolution-roadmap.md:423`
- EV23. Verified secret wiping (M). — `docs/roadmap/evolution-roadmap.md:436`
- EV24. Deterministic simulation of whole systems (M). — `docs/roadmap/evolution-roadmap.md:450`
- EV25. Typed user-defined abilities (L). From Unison; closest also … — `docs/roadmap/evolution-roadmap.md:490`
- EV26. Hash-addressed semantic artifacts (M-L). From Unison. — `docs/roadmap/evolution-roadmap.md:511`
- EV28. Typed service boundaries (M-L). From Unison's typed service … — `docs/roadmap/evolution-roadmap.md:535`
- EV30. A loop-independence contract (surface S, vectorizer M-L). — `docs/roadmap/evolution-roadmap.md:566`
- EV31. Range types (M). From Ada (`type Percent is range 0..100`). — `docs/roadmap/evolution-roadmap.md:590`
- CN57. Operator precedence as everywhere else, in edition 2027 (M). — `docs/roadmap/evolution-roadmap.md:629`
- CN71. Every keyword earns its place (M). — `docs/roadmap/evolution-roadmap.md:654`
- CN72. `fid fix` carries a 2026 program to 2027 (M). — `docs/roadmap/evolution-roadmap.md:665`

## `llvm-roadmap.md`

### Partial goals (33)

- MI5. One lowering IR -> MIR for every language rule now written twice in … — `docs/roadmap/llvm-roadmap.md:135`
- MI9. Struct values as several MIR values when small (scalar replacement at … — `docs/roadmap/llvm-roadmap.md:183`
- MI14. Port Windows x64 to MIR, keeping every optimization `pe_ir.fd` has … — `docs/roadmap/llvm-roadmap.md:196`
- MI16. A macOS AArch64 target: the AArch64 selection and a Mach-O writer … — `docs/roadmap/llvm-roadmap.md:303`
- MI17. Retire `pe_ir.fd`'s and `nat_ir.fd`'s own lowerings once their MIR … — `docs/roadmap/llvm-roadmap.md:319`
- RA1. Today: `nat_ir.fd` allocates callee-saved registers over live-range … — `docs/roadmap/llvm-roadmap.md:353`
- RA9. Second-chance or backtracking allocation in the style of regalloc2 / … — `docs/roadmap/llvm-roadmap.md:386`
- TG5. A disassembler for our own output (`fid disasm`), table-driven from the … — `docs/roadmap/llvm-roadmap.md:398`
- TG11. SIMD as MIR vector operations: SSE2/AVX2, NEON, RVV, for the `simd` … — `docs/roadmap/llvm-roadmap.md:429`
- TG16. A WASM target on MIR: structured control flow from MIR's CFG … — `docs/roadmap/llvm-roadmap.md:462`
- WP6. Custom conventions for internal functions: arguments in the registers … — `docs/roadmap/llvm-roadmap.md:627`
- LF13. Escape analysis: a `Vec`, `str` or struct that never leaves its function … — `docs/roadmap/llvm-roadmap.md:680`
- LF21. Regions freed in one step instead of object by object (release C6) (M). — `docs/roadmap/llvm-roadmap.md:766`
- SP8. A one-line edit rebuilds in under 100 ms (with SP4–SP7) (L). — `docs/roadmap/llvm-roadmap.md:809`
- SP9. Front end in parallel per module where modules do not depend on each … — `docs/roadmap/llvm-roadmap.md:845`
- SP12. Self-compile under 60 s, then under 10 s (M, then L). — `docs/roadmap/llvm-roadmap.md:937`
- SP13. A debug mode with no mid-end and the fast allocator (RA14): 5x faster … — `docs/roadmap/llvm-roadmap.md:953`
- RL3. A pass on/off matrix: the suite with each mid-end pass and each rule … — `docs/roadmap/llvm-roadmap.md:1011`
- RL9. Image files checked by the system tools: `llvm-readobj`, `dumpbin`, … — `docs/roadmap/llvm-roadmap.md:1025`
- RL14. The fixpoint built by our own backend: stage 2 == stage 3 through … — `docs/roadmap/llvm-roadmap.md:1079`
- RL25. Every target's ABI tested against C: calls into C and callbacks from C … — `docs/roadmap/llvm-roadmap.md:1162`
- CS1. `emit` of hello world under 0.5 s (release D9), then under 0.1 s (L). — `docs/roadmap/llvm-roadmap.md:1239`
- CS3. Borrow checking linear in program size (release D8) (M). On the … — `docs/roadmap/llvm-roadmap.md:1308`
- CS4. Self-compile under 60 s (release), then under 10 s (L). Nov 9: 74 s … — `docs/roadmap/llvm-roadmap.md:1369`
- CS5. Parallel front end and code generation on all cores (L). — `docs/roadmap/llvm-roadmap.md:1432`
- CS6. Incremental native builds per function, under 100 ms for a one-line … — `docs/roadmap/llvm-roadmap.md:1471`
- VF6. Translation validation: a checker proves each optimized function matches … — `docs/roadmap/llvm-roadmap.md:1585`
- VF9. A written formal semantics of the core language (XL). — `docs/roadmap/llvm-roadmap.md:1620`
- VF11. A proof of the memory-safety claim on a small core calculus (XL). — `docs/roadmap/llvm-roadmap.md:1634`
- VF17. Chaos tests: dropped connections, full disks, out of memory, clock jumps … — `docs/roadmap/llvm-roadmap.md:1650`
- TL5. Debugger support with line tables on every platform (release N9) (L). — `docs/roadmap/llvm-roadmap.md:1697`
- CN37. The compiler builds itself in 20 s to C, 2 min natively (L). — `docs/roadmap/llvm-roadmap.md:1782`
- CN42. Diagnostics after an edit in under 200 ms at 100k lines (M). — `docs/roadmap/llvm-roadmap.md:1833`

### Open goals (5)

- TG21. `Vec<f32>` as contiguous IEEE f32 storage (L). — `docs/roadmap/llvm-roadmap.md:506`
- TG22. Scalar locals in registers on the C path (M). — `docs/roadmap/llvm-roadmap.md:563`
- TG23. f32 vector lanes: MIR operations, a hardware F32x8, and the … — `docs/roadmap/llvm-roadmap.md:598`
- CN41. Stage 1 fits the CI runner (M). — `docs/roadmap/llvm-roadmap.md:1818`
- CN88. Debugging native builds with the standard tools (M). — `docs/roadmap/llvm-roadmap.md:1859`

## `mature-roadmap.md`

### Open goals (90)

- MM2. Lifecycle stage 2: design a compact canonical representation with explicit ownership and lifetime rules (M). — `docs/roadmap/mature-roadmap.md:74`
- MM3. Lifecycle stage 3: prototype the hottest compiler path without changing output (M). — `docs/roadmap/mature-roadmap.md:76`
- MM4. Lifecycle stage 4: integrate the mechanism into the main copy/string/scan-heavy path (L). — `docs/roadmap/mature-roadmap.md:78`
- MM5. Lifecycle stage 5: enforce correctness invariants with verifier, leak, race and conformance gates (M). — `docs/roadmap/mature-roadmap.md:80`
- MM6. Lifecycle stage 6: make serialization or deterministic ordering stable across processes and platforms (M). — `docs/roadmap/mature-roadmap.md:82`
- MM7. Lifecycle stage 7: measure memory on hello, 100k-line and compiler-sized inputs (M). — `docs/roadmap/mature-roadmap.md:84`
- MM8. Lifecycle stage 8: make incremental caches and dependency keys account for the representation (M). — `docs/roadmap/mature-roadmap.md:86`
- MM9. Lifecycle stage 9: add a blocking regression gate that preserves the measured improvement (M). — `docs/roadmap/mature-roadmap.md:88`
- MM10. Lifecycle stage 10: prove the mechanism end-to-end in self-hosting with byte-identical output (L). — `docs/roadmap/mature-roadmap.md:90`
- MM12. Lifecycle stage 2: design a compact canonical representation with explicit ownership and lifetime rules (M). — `docs/roadmap/mature-roadmap.md:94`
- MM13. Lifecycle stage 3: prototype the hottest compiler path without changing output (M). — `docs/roadmap/mature-roadmap.md:96`
- MM14. Lifecycle stage 4: integrate the mechanism into the main copy/string/scan-heavy path (L). — `docs/roadmap/mature-roadmap.md:98`
- MM15. Lifecycle stage 5: enforce correctness invariants with verifier, leak, race and conformance gates (M). — `docs/roadmap/mature-roadmap.md:100`
- MM16. Lifecycle stage 6: make serialization or deterministic ordering stable across processes and platforms (M). — `docs/roadmap/mature-roadmap.md:102`
- MM17. Lifecycle stage 7: measure memory on hello, 100k-line and compiler-sized inputs (M). — `docs/roadmap/mature-roadmap.md:104`
- MM18. Lifecycle stage 8: make incremental caches and dependency keys account for the representation (M). — `docs/roadmap/mature-roadmap.md:106`
- MM19. Lifecycle stage 9: add a blocking regression gate that preserves the measured improvement (M). — `docs/roadmap/mature-roadmap.md:108`
- MM20. Lifecycle stage 10: prove the mechanism end-to-end in self-hosting with byte-identical output (L). — `docs/roadmap/mature-roadmap.md:110`
- MM22. Lifecycle stage 2: design a compact canonical representation with explicit ownership and lifetime rules (M). — `docs/roadmap/mature-roadmap.md:114`
- MM23. Lifecycle stage 3: prototype the hottest compiler path without changing output (M). — `docs/roadmap/mature-roadmap.md:116`
- MM24. Lifecycle stage 4: integrate the mechanism into the main copy/string/scan-heavy path (L). — `docs/roadmap/mature-roadmap.md:118`
- MM25. Lifecycle stage 5: enforce correctness invariants with verifier, leak, race and conformance gates (M). — `docs/roadmap/mature-roadmap.md:120`
- MM26. Lifecycle stage 6: make serialization or deterministic ordering stable across processes and platforms (M). — `docs/roadmap/mature-roadmap.md:137`
- MM27. Lifecycle stage 7: measure memory on hello, 100k-line and compiler-sized inputs (M). — `docs/roadmap/mature-roadmap.md:139`
- MM28. Lifecycle stage 8: make incremental caches and dependency keys account for the representation (M). — `docs/roadmap/mature-roadmap.md:141`
- MM29. Lifecycle stage 9: add a blocking regression gate that preserves the measured improvement (M). — `docs/roadmap/mature-roadmap.md:143`
- MM30. Lifecycle stage 10: prove the mechanism end-to-end in self-hosting with byte-identical output (L). — `docs/roadmap/mature-roadmap.md:145`
- MM32. Lifecycle stage 2: design a compact canonical representation with explicit ownership and lifetime rules (M). — `docs/roadmap/mature-roadmap.md:149`
- MM33. Lifecycle stage 3: prototype the hottest compiler path without changing output (M). — `docs/roadmap/mature-roadmap.md:151`
- MM34. Lifecycle stage 4: integrate the mechanism into the main copy/string/scan-heavy path (L). — `docs/roadmap/mature-roadmap.md:153`
- MM35. Lifecycle stage 5: enforce correctness invariants with verifier, leak, race and conformance gates (M). — `docs/roadmap/mature-roadmap.md:155`
- MM36. Lifecycle stage 6: make serialization or deterministic ordering stable across processes and platforms (M). — `docs/roadmap/mature-roadmap.md:157`
- MM37. Lifecycle stage 7: measure memory on hello, 100k-line and compiler-sized inputs (M). — `docs/roadmap/mature-roadmap.md:159`
- MM38. Lifecycle stage 8: make incremental caches and dependency keys account for the representation (M). — `docs/roadmap/mature-roadmap.md:161`
- MM39. Lifecycle stage 9: add a blocking regression gate that preserves the measured improvement (M). — `docs/roadmap/mature-roadmap.md:163`
- MM40. Lifecycle stage 10: prove the mechanism end-to-end in self-hosting with byte-identical output (L). — `docs/roadmap/mature-roadmap.md:165`
- MM42. Lifecycle stage 2: design a compact canonical representation with explicit ownership and lifetime rules (M). — `docs/roadmap/mature-roadmap.md:169`
- MM43. Lifecycle stage 3: prototype the hottest compiler path without changing output (M). — `docs/roadmap/mature-roadmap.md:171`
- MM44. Lifecycle stage 4: integrate the mechanism into the main copy/string/scan-heavy path (L). — `docs/roadmap/mature-roadmap.md:173`
- MM45. Lifecycle stage 5: enforce correctness invariants with verifier, leak, race and conformance gates (M). — `docs/roadmap/mature-roadmap.md:175`
- MM46. Lifecycle stage 6: make serialization or deterministic ordering stable across processes and platforms (M). — `docs/roadmap/mature-roadmap.md:177`
- MM47. Lifecycle stage 7: measure memory on hello, 100k-line and compiler-sized inputs (M). — `docs/roadmap/mature-roadmap.md:179`
- MM48. Lifecycle stage 8: make incremental caches and dependency keys account for the representation (M). — `docs/roadmap/mature-roadmap.md:181`
- MM49. Lifecycle stage 9: add a blocking regression gate that preserves the measured improvement (M). — `docs/roadmap/mature-roadmap.md:183`
- MM50. Lifecycle stage 10: prove the mechanism end-to-end in self-hosting with byte-identical output (L). — `docs/roadmap/mature-roadmap.md:185`
- MM52. Lifecycle stage 2: design a compact canonical representation with explicit ownership and lifetime rules (M). — `docs/roadmap/mature-roadmap.md:189`
- MM53. Lifecycle stage 3: prototype the hottest compiler path without changing output (M). — `docs/roadmap/mature-roadmap.md:191`
- MM54. Lifecycle stage 4: integrate the mechanism into the main copy/string/scan-heavy path (L). — `docs/roadmap/mature-roadmap.md:193`
- MM55. Lifecycle stage 5: enforce correctness invariants with verifier, leak, race and conformance gates (M). — `docs/roadmap/mature-roadmap.md:195`
- MM56. Lifecycle stage 6: make serialization or deterministic ordering stable across processes and platforms (M). — `docs/roadmap/mature-roadmap.md:197`
- MM57. Lifecycle stage 7: measure memory on hello, 100k-line and compiler-sized inputs (M). — `docs/roadmap/mature-roadmap.md:199`
- MM58. Lifecycle stage 8: make incremental caches and dependency keys account for the representation (M). — `docs/roadmap/mature-roadmap.md:201`
- MM59. Lifecycle stage 9: add a blocking regression gate that preserves the measured improvement (M). — `docs/roadmap/mature-roadmap.md:203`
- MM60. Lifecycle stage 10: prove the mechanism end-to-end in self-hosting with byte-identical output (L). — `docs/roadmap/mature-roadmap.md:205`
- MM62. Lifecycle stage 2: design a compact canonical representation with explicit ownership and lifetime rules (M). — `docs/roadmap/mature-roadmap.md:209`
- MM63. Lifecycle stage 3: prototype the hottest compiler path without changing output (M). — `docs/roadmap/mature-roadmap.md:211`
- MM64. Lifecycle stage 4: integrate the mechanism into the main copy/string/scan-heavy path (L). — `docs/roadmap/mature-roadmap.md:213`
- MM65. Lifecycle stage 5: enforce correctness invariants with verifier, leak, race and conformance gates (M). — `docs/roadmap/mature-roadmap.md:215`
- MM66. Lifecycle stage 6: make serialization or deterministic ordering stable across processes and platforms (M). — `docs/roadmap/mature-roadmap.md:217`
- MM67. Lifecycle stage 7: measure memory on hello, 100k-line and compiler-sized inputs (M). — `docs/roadmap/mature-roadmap.md:219`
- MM68. Lifecycle stage 8: make incremental caches and dependency keys account for the representation (M). — `docs/roadmap/mature-roadmap.md:221`
- MM69. Lifecycle stage 9: add a blocking regression gate that preserves the measured improvement (M). — `docs/roadmap/mature-roadmap.md:223`
- MM70. Lifecycle stage 10: prove the mechanism end-to-end in self-hosting with byte-identical output (L). — `docs/roadmap/mature-roadmap.md:225`
- MM72. Lifecycle stage 2: design a compact canonical representation with explicit ownership and lifetime rules (M). — `docs/roadmap/mature-roadmap.md:229`
- MM73. Lifecycle stage 3: prototype the hottest compiler path without changing output (M). — `docs/roadmap/mature-roadmap.md:231`
- MM74. Lifecycle stage 4: integrate the mechanism into the main copy/string/scan-heavy path (L). — `docs/roadmap/mature-roadmap.md:233`
- MM75. Lifecycle stage 5: enforce correctness invariants with verifier, leak, race and conformance gates (M). — `docs/roadmap/mature-roadmap.md:235`
- MM76. Lifecycle stage 6: make serialization or deterministic ordering stable across processes and platforms (M). — `docs/roadmap/mature-roadmap.md:237`
- MM77. Lifecycle stage 7: measure memory on hello, 100k-line and compiler-sized inputs (M). — `docs/roadmap/mature-roadmap.md:239`
- MM78. Lifecycle stage 8: make incremental caches and dependency keys account for the representation (M). — `docs/roadmap/mature-roadmap.md:241`
- MM79. Lifecycle stage 9: add a blocking regression gate that preserves the measured improvement (M). — `docs/roadmap/mature-roadmap.md:243`
- MM80. Lifecycle stage 10: prove the mechanism end-to-end in self-hosting with byte-identical output (L). — `docs/roadmap/mature-roadmap.md:245`
- MM82. Lifecycle stage 2: design a compact canonical representation with explicit ownership and lifetime rules (M). — `docs/roadmap/mature-roadmap.md:249`
- MM83. Lifecycle stage 3: prototype the hottest compiler path without changing output (M). — `docs/roadmap/mature-roadmap.md:251`
- MM84. Lifecycle stage 4: integrate the mechanism into the main copy/string/scan-heavy path (L). — `docs/roadmap/mature-roadmap.md:253`
- MM85. Lifecycle stage 5: enforce correctness invariants with verifier, leak, race and conformance gates (M). — `docs/roadmap/mature-roadmap.md:255`
- MM86. Lifecycle stage 6: make serialization or deterministic ordering stable across processes and platforms (M). — `docs/roadmap/mature-roadmap.md:278`
- MM87. Lifecycle stage 7: measure memory on hello, 100k-line and compiler-sized inputs (M). — `docs/roadmap/mature-roadmap.md:280`
- MM88. Lifecycle stage 8: make incremental caches and dependency keys account for the representation (M). — `docs/roadmap/mature-roadmap.md:282`
- MM89. Lifecycle stage 9: add a blocking regression gate that preserves the measured improvement (M). — `docs/roadmap/mature-roadmap.md:284`
- MM90. Lifecycle stage 10: prove the mechanism end-to-end in self-hosting with byte-identical output (L). — `docs/roadmap/mature-roadmap.md:286`
- MM92. Lifecycle stage 2: design a compact canonical representation with explicit ownership and lifetime rules (M). — `docs/roadmap/mature-roadmap.md:290`
- MM93. Lifecycle stage 3: prototype the hottest compiler path without changing output (M). — `docs/roadmap/mature-roadmap.md:292`
- MM94. Lifecycle stage 4: integrate the mechanism into the main copy/string/scan-heavy path (L). — `docs/roadmap/mature-roadmap.md:294`
- MM95. Lifecycle stage 5: enforce correctness invariants with verifier, leak, race and conformance gates (M). — `docs/roadmap/mature-roadmap.md:296`
- MM96. Lifecycle stage 6: make serialization or deterministic ordering stable across processes and platforms (M). — `docs/roadmap/mature-roadmap.md:298`
- MM97. Lifecycle stage 7: measure memory on hello, 100k-line and compiler-sized inputs (M). — `docs/roadmap/mature-roadmap.md:300`
- MM98. Lifecycle stage 8: make incremental caches and dependency keys account for the representation (M). — `docs/roadmap/mature-roadmap.md:302`
- MM99. Lifecycle stage 9: add a blocking regression gate that preserves the measured improvement (M). — `docs/roadmap/mature-roadmap.md:304`
- MM100. Lifecycle stage 10: prove the mechanism end-to-end in self-hosting with byte-identical output (L). — `docs/roadmap/mature-roadmap.md:306`

## `optimisation-roadmap.md`

### Partial goals (51)

- OM3. The language comparison baseline is automated (S). — `docs/roadmap/optimisation-roadmap.md:96`
- OM7. Optimized and unoptimized C outputs are semantically compared (M). — `docs/roadmap/optimisation-roadmap.md:104`
- OM8. Panic and trace fidelity are gated under optimization (M). — `docs/roadmap/optimisation-roadmap.md:118`
- OM9. Dynamic and indirect reachability behavior is gated (M). — `docs/roadmap/optimisation-roadmap.md:146`
- OM12. Language functions and handwritten runtime functions are separated (S). — `docs/roadmap/optimisation-roadmap.md:168`
- OM13. Core functions are no longer blanket roots (M). — `docs/roadmap/optimisation-roadmap.md:184`
- OM14. Runtime features form an explicit dependency graph (M). — `docs/roadmap/optimisation-roadmap.md:190`
- OM17. Trait and closure reachability is precise (M). — `docs/roadmap/optimisation-roadmap.md:205`
- OM21. The C path can run iropt behind a flag (S). — `docs/roadmap/optimisation-roadmap.md:235`
- OM35. Dead types, vtables and forwarders are pruned (M). — `docs/roadmap/optimisation-roadmap.md:328`
- OM36. Dead extern declarations, stubs and libraries are pruned (M). — `docs/roadmap/optimisation-roadmap.md:336`
- OM37. Reachability has one implementation and one meaning (M). — `docs/roadmap/optimisation-roadmap.md:344`
- OM43. Runtime implementations are emitted on demand (M). — `docs/roadmap/optimisation-roadmap.md:356`
- OM44. Networking is a separately selected feature (M). — `docs/roadmap/optimisation-roadmap.md:396`
- OM45. Concurrency is a separately selected feature (M). — `docs/roadmap/optimisation-roadmap.md:450`
- OM49. The always-required runtime core is minimal (M). — `docs/roadmap/optimisation-roadmap.md:473`
- OM52. ELF GCC/clang builds use section GC correctly (S). — `docs/roadmap/optimisation-roadmap.md:491`
- OM53. Windows GNU/lld builds use section GC correctly (S). — `docs/roadmap/optimisation-roadmap.md:525`
- OM54. MSVC uses the equivalent stripping mechanism (S). — `docs/roadmap/optimisation-roadmap.md:546`
- OM55. macOS dead stripping is correct when that target is built (S). — `docs/roadmap/optimisation-roadmap.md:560`
- OM56. WASI/WebAssembly dead stripping is correct (M). — `docs/roadmap/optimisation-roadmap.md:574`
- OM64. Redundant casts and integer widening/narrowing are removed (M). — `docs/roadmap/optimisation-roadmap.md:627`
- OM65. Control-flow generation is simplified (M). — `docs/roadmap/optimisation-roadmap.md:635`
- OM76. Size mode can omit nonessential introspection (S). — `docs/roadmap/optimisation-roadmap.md:700`
- OM86. Optimization artifacts are reproducible and cache-safe (M). — `docs/roadmap/optimisation-roadmap.md:760`
- OM108. Global initializer observability uses effects, not shape (M). — `docs/roadmap/optimisation-roadmap.md:874`
- OM113. Incremental and cached C builds prune identically (M). — `docs/roadmap/optimisation-roadmap.md:890`
- OM126. Optimization reaches deterministic fixed points (M). — `docs/roadmap/optimisation-roadmap.md:935`
- OM133. SSA promotion coverage is complete and reported (M). — `docs/roadmap/optimisation-roadmap.md:971`
- OM136. Loads forward values across simple CFG joins (M). — `docs/roadmap/optimisation-roadmap.md:976`
- OM146. CFG canonicalization is a separate verified pass (M). — `docs/roadmap/optimisation-roadmap.md:1017`
- OM147. Jump threading is semantics-preserving (M). — `docs/roadmap/optimisation-roadmap.md:1022`
- OM181. Print locking is conditional and composable (M). — `docs/roadmap/optimisation-roadmap.md:1147`
- OM184. Panic paths are physically cold (S). — `docs/roadmap/optimisation-roadmap.md:1193`
- OM189. ABI behavior has executable oracle tests (M). — `docs/roadmap/optimisation-roadmap.md:1235`
- OM194. Cross-target codegen has a semantic oracle corpus (M). — `docs/roadmap/optimisation-roadmap.md:1283`
- OM200. Duplicate generic instances are coalesced when legal (M). — `docs/roadmap/optimisation-roadmap.md:1308`
- OM213. Generated C is audited for undefined behavior (M). — `docs/roadmap/optimisation-roadmap.md:1376`
- OP15. Block layout for hot paths, using likely branches (M). Native: no jump to … — `docs/roadmap/optimisation-roadmap.md:1486`
- CN22. Calls: fib(40) native within 1.25x of Rust (M). — `docs/roadmap/optimisation-roadmap.md:1528`
- CN23. Float loops: n-body and spectral-norm within 1.5x (M). — `docs/roadmap/optimisation-roadmap.md:1560`
- CN24. `Vec` index loops and checked arithmetic: within 1.5x (M). — `docs/roadmap/optimisation-roadmap.md:1586`
- CN25. `HashMap<i64, i64>`: k-nucleotide within 2x (M). — `docs/roadmap/optimisation-roadmap.md:1614`
- CN26. Big integers: pidigits within 3x (M). — `docs/roadmap/optimisation-roadmap.md:1637`
- CN27. Sorting within 2x (M). — `docs/roadmap/optimisation-roadmap.md:1659`
- CN28. File reading within 2x (M). — `docs/roadmap/optimisation-roadmap.md:1684`
- CN29. String building within 2x (M). — `docs/roadmap/optimisation-roadmap.md:1702`
- CN30. Windows `emit` as fast as through C, or replaced (L). — `docs/roadmap/optimisation-roadmap.md:1719`
- CN31. The passes that remove the most overhead are on by default (M). — `docs/roadmap/optimisation-roadmap.md:1750`
- CN32. Profile-guided builds pay, measured (M). — `docs/roadmap/optimisation-roadmap.md:1798`
- CN38. Smaller generated C and through-C binaries (M). — `docs/roadmap/optimisation-roadmap.md:1845`

### Open goals (99)

- OM18. Threads, tasks and async roots are feature-dependent (M). — `docs/roadmap/optimisation-roadmap.md:220`
- OM19. Dead monomorphized instances are pruned (M). — `docs/roadmap/optimisation-roadmap.md:227`
- OM22. Mid-end passes are audited for C-backend assumptions (M). — `docs/roadmap/optimisation-roadmap.md:262`
- OM23. Checked-arithmetic semantics survive optimization (M). — `docs/roadmap/optimisation-roadmap.md:270`
- OM24. C-path inlining is safe and profitable (M). — `docs/roadmap/optimisation-roadmap.md:277`
- OM25. Constant and branch optimization work on the C path (M). — `docs/roadmap/optimisation-roadmap.md:284`
- OM26. IR dead code, dead stores and dead functions run before C generation (M). — `docs/roadmap/optimisation-roadmap.md:291`
- OM27. Closure and dynamic-call devirtualization benefit the C path (M). — `docs/roadmap/optimisation-roadmap.md:298`
- OM28. Effect-driven optimization is available to the C path (L). — `docs/roadmap/optimisation-roadmap.md:305`
- OM29. Loop optimizations are validated for C output (M). — `docs/roadmap/optimisation-roadmap.md:312`
- OM30. The C mid-end becomes default (L). — `docs/roadmap/optimisation-roadmap.md:319`
- OM57. Unwinding, exceptions and panic metadata survive GC (M). — `docs/roadmap/optimisation-roadmap.md:585`
- OM60. Linker GC delivers a sustained size reduction (M). — `docs/roadmap/optimisation-roadmap.md:592`
- OM61. Scalar locals stop going through fake memory slots (L). — `docs/roadmap/optimisation-roadmap.md:613`
- OM63. C types carry more precise information (L). — `docs/roadmap/optimisation-roadmap.md:620`
- OM66. Wrapper chains and runtime indirection are reduced (L). — `docs/roadmap/optimisation-roadmap.md:653`
- OM67. Copy/drop/ownership code is optimized before C generation (L). — `docs/roadmap/optimisation-roadmap.md:660`
- OM68. Functions and data get useful C annotations (M). — `docs/roadmap/optimisation-roadmap.md:667`
- OM69. Match/switch lowering is efficient (S). — `docs/roadmap/optimisation-roadmap.md:674`
- OM70. C-codegen quality is benchmarked independently of pruning (M). — `docs/roadmap/optimisation-roadmap.md:685`
- OM71. CN73 moves from line stores to compact static line tables (L). — `docs/roadmap/optimisation-roadmap.md:693`
- OM79. Panic/unwind dependencies are minimized (M). — `docs/roadmap/optimisation-roadmap.md:737`
- OM80. CN73 byte overhead is reduced by at least 80% (M). — `docs/roadmap/optimisation-roadmap.md:744`
- OM85. Incremental units participate in pruning correctly (L). — `docs/roadmap/optimisation-roadmap.md:753`
- OM87. Profile-guided optimization has a coherent C story (L). — `docs/roadmap/optimisation-roadmap.md:793`
- OM88. Cross-target optimization is matrix-tested (M). — `docs/roadmap/optimisation-roadmap.md:800`
- OM89. Packages and libraries do not defeat pruning (L). — `docs/roadmap/optimisation-roadmap.md:807`
- OM96. Self-hosting uses the optimized pipeline safely (L). — `docs/roadmap/optimisation-roadmap.md:824`
- OM97. Stdlib modularization supports pruning (L). — `docs/roadmap/optimisation-roadmap.md:831`
- OM98. Minimal hello reaches the size target (L). — `docs/roadmap/optimisation-roadmap.md:838`
- OM99. Optimized C performance is not sacrificed for size (L). — `docs/roadmap/optimisation-roadmap.md:846`
- OM100. The optimized C path becomes the trustworthy default (L). — `docs/roadmap/optimisation-roadmap.md:854`
- OM110. Reachability has one shared implementation (L). — `docs/roadmap/optimisation-roadmap.md:882`
- OM118. Pruning is tier-one cross-platform (M). — `docs/roadmap/optimisation-roadmap.md:911`
- OM120. OM31–OM40 close only on evidence (S). — `docs/roadmap/optimisation-roadmap.md:917`
- OM123. Checked arithmetic has one semantic lattice (M). — `docs/roadmap/optimisation-roadmap.md:927`
- OM124. The IR interpreter is the optimization oracle (M). — `docs/roadmap/optimisation-roadmap.md:931`
- OM127. Pass memory use is bounded by design (M). — `docs/roadmap/optimisation-roadmap.md:957`
- OM129. Inlining uses one cost model everywhere (M). — `docs/roadmap/optimisation-roadmap.md:961`
- OM137. Stores sink toward their last use-free interval (M). — `docs/roadmap/optimisation-roadmap.md:981`
- OM138. Memory idioms are recognized (M). — `docs/roadmap/optimisation-roadmap.md:985`
- OM139. Stack slots are lifetime-colored (M). — `docs/roadmap/optimisation-roadmap.md:989`
- OM141. Enum payload access avoids generic memory paths (M). — `docs/roadmap/optimisation-roadmap.md:993`
- OM142. Bounds-check elimination is generalized (M). — `docs/roadmap/optimisation-roadmap.md:997`
- OM143. Integer range analysis exists as a reusable analysis (L). — `docs/roadmap/optimisation-roadmap.md:1001`
- OM144. Division and remainder lowering is systematically optimized (M). — `docs/roadmap/optimisation-roadmap.md:1005`
- OM145. Zero-initialization elimination is control-flow aware (M). — `docs/roadmap/optimisation-roadmap.md:1009`
- OM148. Branch probabilities are explicit metadata (M). — `docs/roadmap/optimisation-roadmap.md:1027`
- OM149. Match lowering uses a density-aware cost model (M). — `docs/roadmap/optimisation-roadmap.md:1031`
- OM152. Trait-object calls are devirtualized when closed (L). — `docs/roadmap/optimisation-roadmap.md:1035`
- OM153. Closure direct calls are propagated (M). — `docs/roadmap/optimisation-roadmap.md:1039`
- OM155. Structured control flow is recovered for C when safe (L). — `docs/roadmap/optimisation-roadmap.md:1045`
- OM156. The ownership transfer contract is machine-checked (M). — `docs/roadmap/optimisation-roadmap.md:1053`
- OM157. Owned-call rewriting is complete and validated (L). — `docs/roadmap/optimisation-roadmap.md:1057`
- OM158. Drops sink toward last use (M). — `docs/roadmap/optimisation-roadmap.md:1061`
- OM159. Adjacent drops are merged into bulk operations (M). — `docs/roadmap/optimisation-roadmap.md:1065`
- OM160. Reference-count operations cancel across simple call boundaries (M). — `docs/roadmap/optimisation-roadmap.md:1069`
- OM161. Copy-on-write uniqueness checks are minimized (M). — `docs/roadmap/optimisation-roadmap.md:1073`
- OM162. Region escape proofs become more precise (L). — `docs/roadmap/optimisation-roadmap.md:1077`
- OM163. Region bulk allocation and release are optimized (M). — `docs/roadmap/optimisation-roadmap.md:1081`
- OM164. Small collection representations have written semantics (L). — `docs/roadmap/optimisation-roadmap.md:1085`
- OM165. Allocation reuse is recognized safely (M). — `docs/roadmap/optimisation-roadmap.md:1089`
- OM166. Allocator size-class selection is compile-time assisted (M). — `docs/roadmap/optimisation-roadmap.md:1093`
- OM167. Leak checking has a zero-cost release architecture (M). — `docs/roadmap/optimisation-roadmap.md:1097`
- OM168. Ownership metadata in runtime objects is minimized (L). — `docs/roadmap/optimisation-roadmap.md:1101`
- OM170. Narrow integer arithmetic is exact and economical (M). — `docs/roadmap/optimisation-roadmap.md:1109`
- OM172. Signed and unsigned comparisons are simplified correctly (M). — `docs/roadmap/optimisation-roadmap.md:1113`
- OM173. Dead environment parameters are eliminated (L). — `docs/roadmap/optimisation-roadmap.md:1117`
- OM174. Internal calling conventions are deliberately chosen (L). — `docs/roadmap/optimisation-roadmap.md:1121`
- OM175. Constants propagate through runtime wrapper boundaries (M). — `docs/roadmap/optimisation-roadmap.md:1125`
- OM176. Function references avoid tables when statically exact (M). — `docs/roadmap/optimisation-roadmap.md:1129`
- OM177. Hot string operations have typed fast paths (M). — `docs/roadmap/optimisation-roadmap.md:1133`
- OM178. Printing lowers without generic dispatch where typed (M). — `docs/roadmap/optimisation-roadmap.md:1137`
- OM182. Allocation fast paths are inlined selectively (M). — `docs/roadmap/optimisation-roadmap.md:1189`
- OM185. Thread runtime initialization is lazy but deterministic (M). — `docs/roadmap/optimisation-roadmap.md:1219`
- OM186. OS service wrappers cache only provably stable state (S). — `docs/roadmap/optimisation-roadmap.md:1223`
- OM187. Target-independent lowering primitives are shared (M). — `docs/roadmap/optimisation-roadmap.md:1231`
- OM190. Backend peepholes run after semantic optimization (S). — `docs/roadmap/optimisation-roadmap.md:1260`
- OM191. SIMD lowering has a portable abstraction (L). — `docs/roadmap/optimisation-roadmap.md:1271`
- OM192. WASM memory and type lowering is precise (M). — `docs/roadmap/optimisation-roadmap.md:1275`
- OM193. AArch64 and RISC-V optimization reaches x86 parity (L). — `docs/roadmap/optimisation-roadmap.md:1279`
- OM197. Optimization results participate safely in incremental caching (L). — `docs/roadmap/optimisation-roadmap.md:1300`
- OM198. Parallel optimization is deterministic and race-free (L). — `docs/roadmap/optimisation-roadmap.md:1304`
- OM201. Comptime evaluation is memory-disciplined (M). — `docs/roadmap/optimisation-roadmap.md:1317`
- OM202. PGO can select pass intensity (M). — `docs/roadmap/optimisation-roadmap.md:1332`
- OM204. The self-host fixpoint includes optimized output (L). — `docs/roadmap/optimisation-roadmap.md:1336`
- OM205. Purity inference is interprocedural and conservative-correct (M). — `docs/roadmap/optimisation-roadmap.md:1344`
- OM206. Capability checks are eliminated after proof (M). — `docs/roadmap/optimisation-roadmap.md:1348`
- OM207. Constant-time annotations constrain every optimization (M). — `docs/roadmap/optimisation-roadmap.md:1352`
- OM208. Secret and zeroize values are optimization barriers by contract (M). — `docs/roadmap/optimisation-roadmap.md:1356`
- OM209. Concurrency effects bound reordering precisely (L). — `docs/roadmap/optimisation-roadmap.md:1360`
- OM210. Async and task lowering exposes optimization structure (L). — `docs/roadmap/optimisation-roadmap.md:1364`
- OM211. Allocator observability is formally defined (M). — `docs/roadmap/optimisation-roadmap.md:1368`
- OM212. Panic observability is formally defined (M). — `docs/roadmap/optimisation-roadmap.md:1372`
- OM215. Rewrite rules are mined from real missed optimizations (L). — `docs/roadmap/optimisation-roadmap.md:1386`
- OM216. Egraph optimization is terminating and measurable (L). — `docs/roadmap/optimisation-roadmap.md:1390`
- OM217. Solver-proven rewrite coverage expands beyond arithmetic (M). — `docs/roadmap/optimisation-roadmap.md:1394`
- OM218. Speculative optimization uses guards deliberately (L). — `docs/roadmap/optimisation-roadmap.md:1398`
- OM219. Cross-module optimization uses a stable Fides-IR interface (L). — `docs/roadmap/optimisation-roadmap.md:1402`

## `target-roadmap.md`

### Partial goals (37)

- XT5. Thread-local storage on Darwin (M): the TLS slot the runtime … — `docs/roadmap/target-roadmap.md:42`
- XT6. Signals and panics with traces (S-M): stack overflow from the … — `docs/roadmap/target-roadmap.md:63`
- XT7. Code signing that Gatekeeper and `codesign --verify` accept … — `docs/roadmap/target-roadmap.md:67`
- XT8. Universal binaries tier 1 (S): `--target universal` fat files … — `docs/roadmap/target-roadmap.md:91`
- XT9. Linking system frameworks (M): `extern "C"` against … — `docs/roadmap/target-roadmap.md:103`
- XT12. CI blocks on the macOS native suite (S): macos-native.yml … — `docs/roadmap/target-roadmap.md:123`
- XT13. Installer and release archive for macOS (S-M): release.yml … — `docs/roadmap/target-roadmap.md:131`
- XT14. PE/COFF headers for ARM64 (M): machine type 0xAA64, the … — `docs/roadmap/target-roadmap.md:143`
- XT23. A CI runner for Windows ARM64 (M): GitHub's windows-11-arm … — `docs/roadmap/target-roadmap.md:177`
- XT39. Size (S-M): dead code removed (reach.fd), a hello world … — `docs/roadmap/target-roadmap.md:219`
- XT40. Debug info (M): DWARF custom sections (or source maps) that … — `docs/roadmap/target-roadmap.md:236`
- XT41. A CI lane per runtime (S): wasmtime, Node and a headless … — `docs/roadmap/target-roadmap.md:251`
- XT51. CI in a FreeBSD VM (M): the suite under a FreeBSD image … — `docs/roadmap/target-roadmap.md:323`
- XT52. Tier 1 (S): platforms.md, cross-compilation.md updated. — `docs/roadmap/target-roadmap.md:373`
- XT59. A NetBSD runtime file (M): NetBSD system calls (direct calls … — `docs/roadmap/target-roadmap.md:393`
- XT60. Threads on NetBSD (M): `_lwp_create`, `_lwp_park`. — `docs/roadmap/target-roadmap.md:419`
- XT61. Sockets and kqueue on NetBSD (S-M). — `docs/roadmap/target-roadmap.md:432`
- XT64. An Android target (S): `--target aarch64-android` with the … — `docs/roadmap/target-roadmap.md:448`
- XT66. An Android runtime file (M). — `docs/roadmap/target-roadmap.md:475`
- XT69. Shared libraries (M): `fid build --shared` writes a `.so` … — `docs/roadmap/target-roadmap.md:513`
- XT70. JNI entry points (M): `@jni` (or `extern "jni"`) exports … — `docs/roadmap/target-roadmap.md:547`
- XT72. APK packaging without the SDK build tools (L): `fid apk` … — `docs/roadmap/target-roadmap.md:568`
- XT77. An iOS target (S): `--target aarch64-ios` and … — `docs/roadmap/target-roadmap.md:595`
- XT80. Running on the simulator (M): `xcrun simctl spawn` runs a … — `docs/roadmap/target-roadmap.md:632`
- XT82. App bundles (M): `fid app` writes `.app` with Info.plist, … — `docs/roadmap/target-roadmap.md:645`
- XT84. Static libraries and frameworks for Xcode projects (M): a … — `docs/roadmap/target-roadmap.md:671`
- XT87. CI on a macOS runner with the simulator (S). — `docs/roadmap/target-roadmap.md:701`
- XT88. Tier 2 (S): platforms.md (PL6) updated; App Store rules … — `docs/roadmap/target-roadmap.md:710`
- XT96. MMU setup helpers (M): page tables for ARM64 and Sv39/Sv48 … — `docs/roadmap/target-roadmap.md:735`
- XT97. Device access (S-M): MMIO with volatile loads and stores, … — `docs/roadmap/target-roadmap.md:746`
- XT99. A RISC-V board example (M): VisionFive 2 or qemu virt. — `docs/roadmap/target-roadmap.md:769`
- XT100. CI for both (S): bare-metal.yml boots the ARM64 and … — `docs/roadmap/target-roadmap.md:779`
- PL3. Tier 2: Windows ARM64, macOS x64, FreeBSD, RISC-V (L). — `docs/roadmap/target-roadmap.md:813`
- PL4. WebAssembly with WASI (release F9) (L). — `docs/roadmap/target-roadmap.md:841`
- PL5. Freestanding and embedded: Cortex-M, RISC-V boards, with no OS (release G) … — `docs/roadmap/target-roadmap.md:913`
- PL6. Android and iOS (XL). — `docs/roadmap/target-roadmap.md:958`
- PL7. Native backends for ELF and Mach-O, sharing one encoder (L). — `docs/roadmap/target-roadmap.md:975`

### Open goals (43)

- XT1. Run the whole bootstrap suite natively on macOS ARM64 (M). — `docs/roadmap/target-roadmap.md:30`
- XT2. The same on macOS x64 (M). The macos-15-intel runner; … — `docs/roadmap/target-roadmap.md:34`
- XT3. Fix the darwin runtime gaps the suite finds (L). — `docs/roadmap/target-roadmap.md:36`
- XT4. Threads and green tasks on Darwin (M). pthread-free threads … — `docs/roadmap/target-roadmap.md:39`
- XT10. Debug info on macOS (M): DWARF in the Mach-O (or a … — `docs/roadmap/target-roadmap.md:117`
- XT11. Native self-host on macOS (M): `fid emit compiler/main.fd` … — `docs/roadmap/target-roadmap.md:119`
- XT15. The Windows ARM64 calling convention in nat_ir (M): … — `docs/roadmap/target-roadmap.md:159`
- XT16. Exception and unwind data for ARM64 (L): `.pdata`/`.xdata` … — `docs/roadmap/target-roadmap.md:162`
- XT17. Imports on ARM64 (M): the import table and thunks through … — `docs/roadmap/target-roadmap.md:165`
- XT18. stdlib/linux_runtime/win.fd on ARM64 (L): the `--nat` … — `docs/roadmap/target-roadmap.md:167`
- XT19. Structured exception handling and the vectored handler (M): … — `docs/roadmap/target-roadmap.md:170`
- XT20. Thread-local storage on Windows ARM64 (S-M): the TEB through … — `docs/roadmap/target-roadmap.md:173`
- XT21. Floats and SIMD (M): NEON for `@simd` and float registers, … — `docs/roadmap/target-roadmap.md:175`
- XT24. PDB debug info for ARM64 (M): compiler/pdb.fd's records for … — `docs/roadmap/target-roadmap.md:187`
- XT25. C callbacks on Windows ARM64 (S): BG166's entry adapters for … — `docs/roadmap/target-roadmap.md:189`
- XT26. The native `fid` for Windows ARM64 (M): `fid` built with … — `docs/roadmap/target-roadmap.md:191`
- XT27. Tier 1 (S): the suite blocking in CI; platforms.md and the … — `docs/roadmap/target-roadmap.md:193`
- XT29. Green tasks that interleave on WASM (L): today tasks run to … — `docs/roadmap/target-roadmap.md:198`
- XT33. WASI preview 2 / the component model (L): a `--target … — `docs/roadmap/target-roadmap.md:205`
- XT34. Sockets and HTTP on WASI 0.2 (L): stdlib/net.fd and http.fd … — `docs/roadmap/target-roadmap.md:208`
- XT35. A browser target (L): `--target wasm32-browser` with a JS … — `docs/roadmap/target-roadmap.md:210`
- XT36. Calling JS from Fides and Fides from JS (M): exported … — `docs/roadmap/target-roadmap.md:213`
- XT37. Threads on WASM (L): shared memory and atomics (wasm … — `docs/roadmap/target-roadmap.md:216`
- XT42. Tier 1 (S): platforms.md moves `fid wasm` to tier 1; the C … — `docs/roadmap/target-roadmap.md:318`
- XT53. Dynamic libc on OpenBSD (L): OpenBSD only accepts system … — `docs/roadmap/target-roadmap.md:383`
- XT55. An OpenBSD runtime file over libc (M): files, processes, … — `docs/roadmap/target-roadmap.md:387`
- XT56. Threads and waits on OpenBSD (M): `__tfork` / pthread from … — `docs/roadmap/target-roadmap.md:389`
- XT58. Sockets and kqueue on OpenBSD (M). — `docs/roadmap/target-roadmap.md:392`
- XT62. ARM64 for both (M): `aarch64-openbsd`, `aarch64-netbsd`. — `docs/roadmap/target-roadmap.md:440`
- XT63. CI VMs for both, then tier 2 (M): the suite in qemu images; … — `docs/roadmap/target-roadmap.md:441`
- XT65. Dynamic linking against bionic (L): DT_NEEDED libc.so, … — `docs/roadmap/target-roadmap.md:472`
- XT67. TLS on Android (M): bionic's TLS layout (the `TPIDR_EL0` … — `docs/roadmap/target-roadmap.md:511`
- XT71. NativeActivity apps (L): `android_main` through … — `docs/roadmap/target-roadmap.md:565`
- XT74. Debugging on Android (M): DWARF that `lldb` through … — `docs/roadmap/target-roadmap.md:590`
- XT79. An iOS runtime (M): darwin.fd over libSystem calls only … — `docs/roadmap/target-roadmap.md:630`
- XT81. Code signing for devices (L): a real signature (not ad-hoc) … — `docs/roadmap/target-roadmap.md:641`
- XT83. Calling UIKit (L): stdlib/objc.fd's message sending for an … — `docs/roadmap/target-roadmap.md:669`
- XT85. Threads, TLS and GCD (M): pthread from libSystem; … — `docs/roadmap/target-roadmap.md:698`
- XT86. Debug info for lldb on iOS (M). — `docs/roadmap/target-roadmap.md:700`
- XT98. Raspberry Pi 4/5 (ARM64) bare-metal example (M): boots on … — `docs/roadmap/target-roadmap.md:767`
- CN13. Linux runs, not only builds (M). — `docs/roadmap/target-roadmap.md:1040`
- CN14. macOS confirmed (M). — `docs/roadmap/target-roadmap.md:1049`
- CN15. Real hardware (M). — `docs/roadmap/target-roadmap.md:1057`
