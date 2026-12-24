#!/usr/bin/env python3
"""OM144 focused oracle for signed power-of-two division and remainder.

The fixture exhausts i8 and covers extrema/sign transitions for i16/i32/i64.
Separate dynamic-zero and signed-overflow/remainder cases prove that the
rewrite does not remove a panic or change MIN % -1.  --self-test exhaustively
checks the bias formula and shows that the two naive rewrites are rejected.
"""
import argparse
import importlib.util
import sys
from pathlib import Path

from opt_gate_common import ROOT, find_fid

_spec = importlib.util.spec_from_file_location(
    "om124_ir_oracle", ROOT / "tests/tooling/om124-ir-oracle.py")
_oracle = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_oracle)

SOURCE = ROOT / "tests/tooling/om144_signed_divpow.fd"
PANIC_SOURCE = ROOT / "tests/midend/om124_ir_oracle.fd"


def trunc_div(x, divisor):
    magnitude = abs(x) // abs(divisor)
    return -magnitude if (x < 0) != (divisor < 0) else magnitude


def model_values(bits):
    if bits == 8:
        return range(-128, 128)
    lo = -(1 << (bits - 1))
    hi = (1 << (bits - 1)) - 1
    values = {lo, lo + 1, -1073741824, -1025, -1024, -1023, -17, -16,
              -15, -3, -2, -1, 0, 1, 2, 3, 15, 16, 17, 1023, 1024,
              1025, 1073741824, hi - 1, hi}
    return sorted(x for x in values if lo <= x <= hi)


def self_test():
    checked = 0
    for bits in (8, 16, 32, 64):
        for shift in range(1, bits):
            magnitude = 1 << shift
            mask = magnitude - 1
            for x in model_values(bits):
                magnitude_q = (x + ((x >> (bits - 1)) & mask)) >> shift
                for divisor in (magnitude, -magnitude):
                    quotient = -magnitude_q if divisor < 0 else magnitude_q
                    remainder = x - magnitude_q * magnitude
                    want_q = trunc_div(x, divisor)
                    want_r = x - want_q * divisor
                    assert (quotient, remainder) == (want_q, want_r), (
                        bits, shift, x, divisor, quotient, remainder, want_q, want_r)
                    checked += 1
                    if divisor > 0 and x < 0 and x % divisor:
                        assert (x >> shift) != want_q
                        assert (x & mask) != want_r
    # The implementation must use the operation's signed width and retain a
    # positive-power-of-two guard. This catches accidental removal of either
    # semantic precondition even if the Python model remains correct.
    text = (ROOT / "compiler/iropt.fd").read_text(encoding="utf-8")
    for needle in ("ir_type_is_signed(t) && sh2 > 0",
                   "Inst::ConstInt(bits2 - 1, t)",
                   "Inst::BinOp(BinOp::Sub, l, product2, t)",
                   "Inst::UnaryOp(UnaryOp::Neg, positive_q, t)",
                   "negative_div: bool = ir_type_is_signed(t)",
                   "fn iro_log2(c: i64) -> i64"):
        if needle not in text:
            raise AssertionError("missing signed-division guard/sequence: " + needle)
    print("ok: %d exhaustive/boundary model cases; naive shifts/masks rejected" % checked)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fid", help="compiler (default: FID or release/fid.exe)")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args(argv)
    self_test()
    if args.self_test:
        return 0
    fid = find_fid(args.fid)
    if not fid.is_file():
        print("FAIL: compiler not found: %s" % fid)
        return 2
    failures = 0
    for mode in ("i8", "i16", "i32", "i64"):
        problems, original, optimized = _oracle.check_case(fid, SOURCE, (mode,))
        if original.rc != 0:
            problems.append("reference %s lane failed with rc=%d\n%s" %
                            (mode, original.rc, original.stderr))
        if problems:
            failures += 1
            print("FAIL %s:\n%s" % (mode, "\n".join(problems)))
        else:
            print("ok %s: %d bytes, original == optimized" %
                  (mode, len(original.stdout)))
    minimum = "-9223372036854775808"
    for case, want_rc in ((('div', '7', '0'), 1),
                          (('rem', '7', '0'), 1),
                          (('div', minimum, '-1'), 1),
                          (('rem', minimum, '-1'), 0)):
        problems, original, optimized = _oracle.check_case(fid, PANIC_SOURCE, case)
        if original.rc != want_rc:
            problems.append("reference status %d, wanted %d\n%s" %
                            (original.rc, want_rc, original.stderr))
        if problems:
            failures += 1
            print("FAIL %s:\n%s" % (" ".join(case), "\n".join(problems)))
        else:
            print("ok %s: panic/result preserved (rc=%d)" %
                  (" ".join(case), original.rc))
    print("OM144: %d differences" % failures)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
