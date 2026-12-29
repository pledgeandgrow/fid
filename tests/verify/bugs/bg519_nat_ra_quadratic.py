"""BG519: the machine layer's register allocator is quadratic in one function.

Writes a Fides program whose main is N `Vec::push` calls in a row, the
shape of the runner AI31's model comparison generated on Dec 29 (61,440
statements for ResNet-18), so the compile can be timed and measured:

    python tests/verify/bugs/bg519_nat_ra_quadratic.py build/bg519.fd 16000
    fid emit build/bg519.fd --target x86_64-linux --no-cache -o build/bg519.elf

Measured Dec 29 (fid-dev built that day, Windows host, cold), peak commit
of the compiler process:

    N       x86_64-linux (machine layer)      Windows x64 (pe_ir)
    4,000   3.4 s    0.89 GiB                  1.1 s   0.11 GiB
    8,000   8.6 s    1.62 GiB                  1.4 s   0.18 GiB
    16,000  28.3 s   4.36 GiB                  2.2 s   0.25 GiB
    61,440  48 s, 34 GiB, then
            "Panic: out of memory (17179869192 bytes requested)"
            (one block of 16 GiB; GitHub's 16 GB runner lost its agent)

For N = 16,000 the compiler's own profile puts 23.7 s of the 27.9 s in
"native allocation: default allocator"; lexing, parsing, checking and the
mid-end take under 1.5 s. Not a test of the gate: 16,000 statements cost
28 s and 4.3 GiB until the allocator changes.
"""
import sys

n = int(sys.argv[2])
out = [
    "fn main() -> i64 {",
    "    var d: Vec<f64> = Vec::new();",
]
for i in range(n):
    out.append(f"    d.push({(i % 997) * 0.001});")
out.extend((
    "    val s: f64 = d.get(0) + d.get(1);",
    "    print(s);",
    "    return 0;",
    "}",
))
with open(sys.argv[1], "w", encoding="utf-8", newline="\n") as handle:
    handle.write("\n".join(out) + "\n")
print(f"{sys.argv[1]}: main with {n} push statements")
