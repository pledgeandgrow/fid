# Fides Quick Start

<!-- CI follows this guide step by step (scripts/guide-check.py, release
roadmap N2): each fides code block is saved under the file name its
"Create" line gives, each bash block of fid/fides commands is run, and an
"Output:" block must match what the step before it printed. Keep every
step runnable. -->

## Installation

### Windows

1. Download the newest `Fid-Setup-<version>.exe` from the
   [releases page](https://github.com/pledgeandgrow/fid/releases)
   ([status.md](status.md) names the current release).
2. Run the installer (it installs into `C:\Program Files\Fid`).
3. Open a new Command Prompt or PowerShell window and check:
   ```
   fid version
   ```

The installer puts `fid.exe` (the self-hosted compiler) on PATH with
`fidesc.exe`, `ark.exe`, `scribe.exe` and `veil.exe` beside it, installs the
standard library, associates `.fd` files (`fid run`) and adds Start Menu
shortcuts. Optional parts: C runtime files, documentation, examples,
prebuilt standard library objects. Uninstall from **Add/Remove Programs** or
with `"C:\Program Files\Fid\uninstall.exe"`. Installers up to 0.8.0 were
named `Fides-Setup` and installed `fides.exe`; the new installer removes
such an install first.

### Build from Source

```bash
git clone https://github.com/pledgeandgrow/fid.git
cd fid
cargo build --release
```

This produces `target/release/fidesc`, the frozen Rust compiler that builds
stage 1 of the self-hosted compiler. Then build `fid`, the release compiler:

```bash
RELEASE=1 CC="zig cc" ./scripts/bootstrap.sh    # 3 stages, fixpoint checked
./release/fid ccompile hello.fd -o hello
./hello
```

See [selfhost.md](selfhost.md) § Build Pipeline. `fid` defines the language
([reference.md](reference.md)); `fidesc` checks less.

## Your First Program

Create `hello.fd`:

```fides
fn main() -> void {
    print("Hello, Fides!");
}
```

Compile through C and run:

```bash
fid ccompile hello.fd -o hello.exe
./hello.exe
```

Output:
```
Hello, Fides!
```

`ccompile` generates C and compiles it with a C compiler (zig cc, clang,
gcc or cl; `CC` picks one).

## Native Windows Executable

```bash
fid emit hello.fd -o hello.exe
```

This writes the executable directly, with no C compiler.

## Run in the Interpreter

```bash
fid run hello.fd
```

## Your First Project and Test

`ark init` starts a small project in the current directory: a manifest, a
program, a test and a CI skeleton. Existing files are not overwritten.

```bash
fid ark init hello
```

Output:
```
Created src/main.fd
Created tests/test_add.fd
Created .github/workflows/ci.yml
Created ark.toml for package 'hello'
Edit ark.toml to add pacts.
```

Run its test:

```bash
fid test tests/test_add.fd
```

Output:
```
ok    test_add
1 passed, 0 failed
```

## Use the Standard Library

Create `vec.fd`:

```fides
fn main() -> void {
    var v: Vec<i64> = Vec::new();
    v.push(1);
    v.push(2);
    v.push(3);

    println("Vec size: " + int_to_str(v.len()));
    println("Sum: " + int_to_str(v.get(0) + v.get(1) + v.get(2)));
}
```

`print` writes its text as it is; `println` ends it with a new line. Run it:

```bash
fid run vec.fd
```

Output:
```
Vec size: 3
Sum: 6
```

## Next Steps

- [language-guide.md](language-guide.md): a tour of the language
- [reference.md](reference.md): the specification
- the [standard library](../../stdlib/) ([docs/stdlib](../stdlib/README.md))
- [selfhost.md](selfhost.md): building the compiler
