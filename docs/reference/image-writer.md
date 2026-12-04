# Object files and disassembly

Two shared tables keep the native backends' bytes in one place:
`compiler/image_writer.fd` writes every executable and object file (TG13),
and the encoding table in `compiler/disasm.fd` describes every machine
instruction form for both the disassembler and the encoders (TG5).

## The image writer (TG13)

`compiler/image_writer.fd` knows the records of ELF, PE/COFF and Mach-O
(headers, program and section headers, symbols, relocations, string
tables, PE data directories and base relocations, Mach-O load commands and
dyld opcodes, the big-endian code signature and fat header) and nothing
about the machine layer, pe_ir or the assembler. Each format writer is a
layout over it: which records go where, and where the bytes come from.

| Writer | File | Format |
|---|---|---|
| `nat_elf` → `nat_elf_img` | nat_obj.fd | ELF executable (machine layer, Linux) |
| `nat_elf_debug`, `nat_elf_eh_frame` | nat_dwarf.fd | ELF with `.symtab`, DWARF and `.eh_frame` (the default `emit --target <arch>-linux`) |
| `nat_elf_object` → `nat_elf_object_img` | nat_obj.fd | ELF ET_REL (`emit --obj`, TG12) |
| `nat_coff_object`, `nat_macho_object` | nat_obj.fd | COFF and Mach-O objects (`emit --obj --nat`, `codegen --coff/--macho`) |
| `nat_pe` / `nat_pe_aslr` → `nat_pe_img`, `nat_pe_symbols`, `nat_pe_efi` | nat_obj.fd | PE32+ (`emit --nat`), UEFI |
| `nat_macho` → `nat_macho_img`, `nat_macho_fat` | nat_obj.fd | Mach-O executable, fat binary |
| `pe_build_file` → `pe_build_file_img` | pe_ir_enc.fd | PE32+ (pe_ir, the Windows default) |
| `pe_build_efi` → `pe_build_efi_img`, `pe_efi_relocs` | pe_ir_enc.fd | UEFI application |
| `pe_append_coff_symbols_pre`, `pe_put_debug_section` | pe_ir_enc.fd | COFF symbols and DWARF sections of a PE |
| `ElfEmitter_build_elf`, `Linker_build_executable` | elf64.fd, linker.fd | ELF object and executable of `fid build-x86` only |

`fid codegen --elf|--coff|--macho` writes the machine layer's objects
(main.fd `codegen_target`). COFF and Mach-O objects keep the runtime's and
the program's dynamic imports as undefined symbols with relocations (and a
`/DEFAULTLIB:` per DLL in COFF); an ELF object has no dynamic section, so
it takes none (`ng_ldyn_ok`).

### ELF details

- **Dynamic linking** (CI2, TG15): an image that calls C has PT_INTERP and
  PT_DYNAMIC; `nat_elf_debug` also names those bytes in section headers
  (`.interp`, `.dynstr`, `.dynamic` with `sh_link` the `.dynstr`), so
  `readelf -S` reads them.
- **Position-independent executables** (TG14): PIE (ET_DYN) is the default
  on Linux targets (`--pie` / `--no-pie`; `FID_NAT_OFF=pie` to compare).
  A PIE with a loader, and every OpenBSD image, starts its program headers
  with PT_PHDR: glibc's ld.so takes the load bias as AT_PHDR minus PT_PHDR's
  `p_vaddr`, and OpenBSD refuses an ET_DYN without one.
  `nat_elf_eh_frame` keeps PT_PHDR when it adds PT_GNU_EH_FRAME. The
  loader's tables are not in the program's self-relocation table
  (`ng_gen_pie_table` runs before `ng_gen_ldyn`), so nothing is biased
  twice. Checks: `tests/nattools/pie_ldyn_prog.fd`,
  `tests/nattools/elf_segments_check.py --dyn`.
- `elf64.fd`'s object (64-byte section headers, `r_info = symbol << 32 |
  type`, locals first with `sh_info` the first global, `.rodata` labels
  defined) and `Linker_build_executable` (`e_shentsize` 0, as it always
  wrote) serve `build-x86` only.

### Checks

Unit tests pin each writer's bytes by digest (`golden()` in each test).
`CHANGED: digest N` is a layout change: check the new bytes with the system
tools, then put N in `golden()`.

```
$FID run tests/nattools/image_writer_unit.fd       # machine-layer writers
$FID run tests/nattools/image_writer_obj_unit.fd   # pe_ir_enc, elf64, linker
```

`image_writer_obj_unit.fd` still imports `compiler::coff` and
`compiler::macho`, which were deleted (bc77691f): it does not compile until
those parts are removed. `$FID ccompile <test> -o t.exe && ./t.exe` is much
faster than `run`. Expected output: the comment at the top of each file.

Real programs, every format reachable from the command line: each image
built twice must be identical, `readelf -W -h -l -S` (here or in WSL) must
accept the ELF ones without a warning, `llvm-objdump --macho -h` the Mach-O
ones when installed; `REF=<an older fid>` also compares with that
compiler's output:

```
FID=$FID bash tests/nattools/image_same_check.sh
```

## The encoding table (TG5)

`fid disasm` (compiler/disasm.fd) and the machine layer's encoders
(compiler/nat_enc.fd) describe the same instructions. The description is
one table in compiler/disasm.fd, section "The encoding forms: one table".
The decoders read only the table. The encoders write their own words, and
`tests/nattools/enc_table_unit.fd` checks each one against its row (the
encoder's word must be the row's word for the same operands, and decode to
the expected text), so a form cannot change on one side only.

### A row

| Target | What the row fixes | Operands |
|---|---|---|
| AArch64, RISC-V 64 | `base`, `mask`: word `w` is the form when `(w & mask) == base` | the template's `{fields}`, in the bits `mask` leaves free |
| x86-64 | mandatory prefix (none, any, 66, F2, F3), opcode map (one byte, 0F, 0F 38, 0F 3A), opcode, ModRM.reg digit (or /r, none, +r), REX.W / VEX.W rule, VEX or not | the template's `{fields}`: ModRM operands, VEX.vvvv, immediates |

The template is the assembler text with each operand written as a field:

```
ef_w(a, EFW_A64_ADD, 0xFF200000, "add {xd}, {xn}, {xm}{shift}");
ef_w(r, EFW_RV_LD, 0x0000707F, "ld {rd}, {immi}({rs1})");
ef_x(0xF2, 1, 0x58, -1, -1, "addsd {x}, {xrm}");
ef_vx(0x66, 2, 0xF7, -1, -1, "shlx {r64}, {rm64}, {gv}");
```

`ef_field_code` lists the fields; each has an encode half (`ef_put`) and a
decode half (`ef_field_text` / `x64_field_text`). Fields cover registers
(`xd`, `xns` for sp, `wn`, `dd`, `qd`, `vd`, `rd`, `fs1`, `rvs2`, `r`, `rm`,
`x`, `xrm`, `v`, `vv`, ...), immediates (`imm12`, `imm16`, `immi`, `immst`,
`shamt6`, `ib`, `sb`, `sz`, `iq`, ...), shifts and conditions (`shift`,
`sh12`, `hw`, `cond`, `ncond`, `rsc`), branch targets (`b26`, `b19`, `b14`,
`boff`, `joff`) and a few with their own rules (`lsl6`: UBFM with
imms + 1 == immr; `fsame`: rs1 == rs2; `rmd`: the rounding mode, shown
when not dyn).

**Matching order**: aliases (`ef_alias`, priority 0: `mov`, `cmp`, `neg`,
`cset`, `li`, `mv`, `ret`, `beqz`, ...) before the general forms they are
cases of; within a priority, table order. An x86-64 row with an exact
mandatory prefix wins over one that takes any prefix.

| Function | Use |
|---|---|
| `ef_init()` | builds the table once (every other function calls it) |
| `ef_id(arch, template)` | the row of a template, -1 when none |
| `ef_word(id, a, b, c, d)` | AArch64 / RISC-V: the word of a row, operands in template order |
| `ef_x64_rr(id, reg, rm, v, w, l256)` | x86-64: the bytes of a row between registers (prefix, REX or VEX, opcode, ModRM); immediates follow |
| `ef_decode_word(arch, w, pc)` | the text of a word, "" when no row has it |
| `ef_check()` | the table's own problems: unknown fields, a field on fixed bits, overlapping fields, base bits outside the mask, a row no word reaches |
| `EFW_*` | the rows' base words (AArch64, RISC-V) |

### Adding a form

1. Add the `EFW_*` constant (AArch64 / RISC-V) and the row; an alias of an
   existing form with `ef_alias`.
2. Write the encoder in compiler/nat_enc.fd.
3. Add a line to tests/nattools/enc_table_unit.fd: the encoder's word
   against `ef_word` of its row, and the text it decodes to.
4. Run the checks.

### Checks

```bash
$FID run tests/nattools/enc_table_unit.fd      # table ok / a64 ok / rv64 ok / x64 ok
FID=$FID bash scripts/disasm-check.sh          # objdump + assembler round trip
python3 scripts/enc-oracle.py --fid $FID       # the encoders against clang
```

`scripts/disasm-check.sh` emits each test program for x86_64-linux,
aarch64-linux and riscv64-linux, lists it with `fid disasm`, then:

- x86-64: compares instruction start addresses with `objdump -d -z`
  (llvm-objdump or GNU, `OBJDUMP=...`) on a copy of the image whose padding
  is nops (`tests/nattools/disasm_pad.py`). `fid disasm` shows alignment
  padding (zeros after a `jmp`/`ret`/`ud2` up to a loop head or function
  start) as one `(N zero bytes of padding)` line;
- AArch64 / RISC-V: no word left undecoded that objdump decodes;
- every target: `tests/nattools/disasm_roundtrip.py` assembles each listed
  instruction with `zig cc -c` and requires its own bytes back, which
  checks operands, not only lengths.
