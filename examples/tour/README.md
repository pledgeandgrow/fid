# A tour of Fides in five programs

Five small programs, each under 300 lines and commented for someone who
has not read Fides before. They use only the standard library (no SDL, no
C library to install), and each runs a demo with fixed output when given
no arguments, so you can compare what you see with the `// Expected
output:` block at the top of the file. Read them in order: each one uses
a little more of the language.

Run one with the interpreter, or build a native executable with `fid emit`
(no C compiler needed):

```
fid run examples/tour/01_cli.fd
fid emit examples/tour/01_cli.fd -o wordfreq.exe
./wordfreq.exe
```

Arguments for the program go after the file (or after `--`):
`fid run examples/tour/01_cli.fd -- --top 3 notes.txt`.

**1. A command-line tool — `01_cli.fd`.** `wordfreq` counts the lines,
words and bytes of text files and lists the words used most often. It
reads options (`--top N`, `--ignore-case`, `--help`) and file names with
the `args` module and reads files with `file`; with no file it counts a
built-in text. Shows functions, structs, loops, `Vec`, `HashMap`, strings
and exit codes.

**2. An HTTP service and its test client — `02_http.fd`.** A notes
service (`GET /hello`, `GET /notes`, `POST /notes`) and a client that
calls it, in one program: the server listens on 127.0.0.1 on a port the
system picks and runs as tasks, the client is an `async fn` that main
awaits, and the program exits when the client is done. Shows the `http`
and `http_client` modules, a handler passed as a function value, tasks
and `await`. `fid run` cannot open sockets, so there the same requests
reach the same handler through module `world`'s test network; a built
executable uses a real socket. (To keep a server running for `curl`, see
`examples/http_server.fd`.)

**3. A file-format converter — `03_convert.fd`.** Converts CSV to JSON
(one object per row, numbers as numbers, empty fields as `null`, quotes
and newlines escaped), reads values back out of the JSON, converts the
JSON back to CSV and checks the result equals the input. Give it a CSV
file to convert yours: `fid run examples/tour/03_convert.fd -- data.csv`.
Shows the `csv` and `json` modules.

**4. A small game — `04_game.fd`.** 2048 in the terminal. The demo plays
a fixed list of moves and prints the boards (the new tiles come from a
generator with a fixed seed, so every machine sees the same game);
`fid run examples/tour/04_game.fd -- --play` lets you play with
`w a s d` and Enter. Shows a struct with methods (`impl`, `&mut self`),
`match`, and reading standard input.

**5. Effects, capabilities and a safety annotation — `05_effects.fd`.**
Prices a shopping cart while the compiler checks what each part may do:
`use core with { IO }` grants the program printing and nothing else,
`!{}` and `!{IO, Alloc}` declare what a function does, `sandbox { }` runs
only effect-free code, `@crashfree` promises a function cannot panic, and
a user effect `Log` is handled by a `handle { } with { }` block. The
comments say what to change to see each check reject the program.

`scripts/tour-check.sh` runs all five and compares their output with the
expected blocks (`FID=path/to/fid bash scripts/tour-check.sh`; `EMIT=1`
also builds each with `fid emit` and runs the executable).
