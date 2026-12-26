#!/usr/bin/env python3
"""OM67: current-source soleown A/B plus generated-C behavior and leak checks."""
import argparse
import json
from pathlib import Path
import sys

from om_c_fixture import ROOT, compile_c, run

OM67_UNIT = ROOT / "tests/tooling/om67_sole_owner_cast_unit.fd"

# The IR fixture deliberately leaves these four operations external. This
# single-file shim implements only the code-0/word Vec cases the fixture uses;
# Vec_new, Vec_push, Vec_len and every optimization under test remain generated.
RUNTIME_SHIM = r'''
int64_t rg_vec_fit(int64_t env, int64_t v, int64_t x) {
    (void)env; (void)v; return x;
}

int64_t Vec_share(int64_t env, int64_t v) {
    (void)env;
    if (!v) return 0;
    int64_t* h = (int64_t*)(intptr_t)v;
    if (h[2] >= 0) {
        int64_t* box = (int64_t*)p_malloc(16);
        box[0] = 2;
        box[1] = h[2];
        h[2] = -(int64_t)(intptr_t)box - 1;
    } else {
        int64_t* box = (int64_t*)(intptr_t)(-h[2] - 1);
        box[0] += 1;
    }
    int64_t* shared = (int64_t*)p_malloc(40);
    memcpy(shared, h, 40);
    return (int64_t)(intptr_t)shared;
}

void vec_own(int64_t env, int64_t v) {
    (void)env;
    int64_t* h = (int64_t*)(intptr_t)v;
    if (h[2] >= 0) return;
    int64_t* box = (int64_t*)(intptr_t)(-h[2] - 1);
    int64_t owners = box[0];
    int64_t cap = box[1];
    if (owners <= 1) {
        h[2] = cap;
        p_free(box);
        return;
    }
    box[0] = owners - 1;
    int64_t* old_data = (int64_t*)(intptr_t)h[0];
    int64_t* new_data = (int64_t*)p_malloc(cap * 8);
    memcpy(new_data, old_data, (size_t)(h[1] * 8));
    h[0] = (int64_t)(intptr_t)new_data;
    h[2] = cap;
}

void Vec_drop(int64_t env, int64_t v) {
    (void)env;
    if (!v) return;
    int64_t* h = (int64_t*)(intptr_t)v;
    int64_t* data = (int64_t*)(intptr_t)h[0];
    if (h[2] < 0) {
        int64_t* box = (int64_t*)(intptr_t)(-h[2] - 1);
        box[0] -= 1;
        if (box[0] == 0) {
            if (data) __p_vbuf_free(data);
            p_free(box);
        }
    } else if (data) {
        __p_vbuf_free(data);
    }
    p_free(h);
}
'''


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fid", required=True)
    parser.add_argument("--zig", required=True)
    parser.add_argument("--work", required=True)
    args = parser.parse_args()
    fid = Path(args.fid).resolve()
    zig = Path(args.zig).resolve()
    work = Path(args.work).resolve()
    work.mkdir(parents=True, exist_ok=True)
    failures = []
    observations = {}
    sources = {}
    for mode in ("on", "off"):
        source = work / f"{mode}.c"
        off = "inline,inline2,deadf" if mode == "on" else "soleown,inline,inline2,deadf"
        made = run(
            [fid, "run", OM67_UNIT],
            env={
                "FID_IROPT_ON": "soleown",
                "FID_IROPT_OFF": off,
                "FID_OM67_EXPECT": mode,
                "FID_OM67_SAVE": "1",
                "FID_OM67_C": str(source),
            },
            timeout=180,
        )
        observations[f"generation_{mode}"] = {
            "status": made.returncode,
            "stdout": made.stdout.replace("\r", ""),
            "stderr": made.stderr.replace("\r", ""),
        }
        if made.returncode != 0 or not source.is_file():
            failures.append(f"{mode} generation: {(made.stdout + made.stderr)[-3000:]}")
        else:
            sources[mode] = source
    for mode, source in sources.items():
        exe = work / f"{mode}.exe"
        harness = work / f"{mode}-harness.c"
        harness.write_text(
            '#include <stdint.h>\n'
            'int64_t Vec_share(int64_t, int64_t);\n'
            'void vec_own(int64_t, int64_t);\n'
            'void Vec_drop(int64_t, int64_t);\n'
            'int64_t rg_vec_fit(int64_t, int64_t, int64_t);\n'
            f'#define main om67_generated_main\n#include "{source.as_posix()}"\n#undef main\n'
            + RUNTIME_SHIM
            + '\nint main(int argc, char** argv) { return om67_generated_main(argc, argv); }\n',
            encoding="utf-8",
        )
        built = compile_c(zig, harness, exe, extra=("-DP_LEAKS",))
        if built.returncode != 0:
            failures.append(f"{mode} C compile: {(built.stdout + built.stderr)[-3000:]}")
            continue
        ran = run([exe], timeout=60)
        output = (ran.stdout + ran.stderr).replace("\r", "")
        observations[f"c_{mode}"] = {"status": ran.returncode, "output": output}
        if ran.returncode != 3:
            failures.append(f"{mode} generated C returned {ran.returncode}, expected 3")
        if "every block was freed" not in output:
            failures.append(f"{mode} generated C did not report that every block was freed")
    if "c_on" in observations and "c_off" in observations:
        if observations["c_on"] != observations["c_off"]:
            failures.append("generated-C on/off status or output differs")
    report = {
        "observations": observations,
        "failures": failures,
        "scope": "generated optimized functions plus a focused code-0/word Vec share/drop shim; not whole-core ownership evidence",
    }
    (work / "results.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    if failures:
        for failure in failures:
            print(f"FAIL {failure}", file=sys.stderr)
        return 1
    print("om67 sole-owner generated C: PASS; on/off return 3 and every block was freed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
