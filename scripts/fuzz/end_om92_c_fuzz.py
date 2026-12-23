#!/usr/bin/env python3
"""OM92: differential fuzzing of whole, unoptimized versus optimized C.

    python scripts/fuzz/end_om92_c_fuzz.py --fid release/fid.exe \
        --seed 1 --count 100 --passes fold,gvn,dce,inline --reduce

Each seed is the deterministic program produced by gen_programs.py.  Both
lanes use FID_C_PRUNE=0 and the same C compiler optimization level; the only
normal difference is FID_C_IROPT=0 versus `--iropt` (FID_C_IROPT=1).  Thus a
finding names a Fides mid-end/C-codegen difference, not linker GC or a C
compiler's -O level.  Program stdout and exit status are the behavior oracle;
stderr and complete build logs are retained but are not compared because
panic paths, addresses and native stack traces legitimately vary.

A difference is rerun with each name in --passes in FID_IROPT_OFF.  "masked"
means that disabling the pass restores the reference behavior, "reproduces"
means the original difference remains, and "different" means another failure
replaces it.  --reduce deletes statements and whole blocks while preserving
the reference and optimized behaviors.  Every finding keeps its source,
mode results, exact commands, pass attribution and optional reduced source.

Exit status: 0 for no finding, 1 for at least one behavioral/build difference,
2 for a reference timeout or other harness-level error.  A program rejected
in the reference lane is invalid generator input, not a miscompile.
"""

import argparse
import concurrent.futures
import dataclasses
import json
import os
import random
import re
import shlex
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import gen_programs  # noqa: E402
from reduce import failure_key, units as reduction_units  # noqa: E402


@dataclasses.dataclass
class Settings:
    fid: str
    cc_opt: str = "0"
    build_timeout: int = 300
    run_timeout: int = 60


@dataclasses.dataclass
class ModeResult:
    stage: str
    returncode: object
    stdout: str = ""
    stderr: str = ""
    build_stdout: str = ""
    build_stderr: str = ""
    command: list = dataclasses.field(default_factory=list)
    env: dict = dataclasses.field(default_factory=dict)
    optimized: bool = False
    pass_off: str = ""

    def behavior(self):
        if self.stage != "run":
            return None
        return self.returncode, clean_text(self.stdout)

    def as_dict(self):
        return dataclasses.asdict(self)


@dataclasses.dataclass
class Evaluation:
    verdict: str
    reference: ModeResult
    optimized: ModeResult
    pass_results: dict = dataclasses.field(default_factory=dict)
    pass_attribution: dict = dataclasses.field(default_factory=dict)


def clean_text(text):
    return text.replace("\r\n", "\n").replace("\r", "\n")


def mode_command(settings, src, exe, optimized):
    cmd = [settings.fid, "ccompile", src, "--no-cache", "--cc-opt", settings.cc_opt]
    if optimized:
        cmd.append("--iropt")
    return cmd + ["-o", exe]


def mode_env(optimized, pass_off=""):
    """An isolated C-mode environment, without inherited pass switches."""
    env = dict(os.environ)
    env["FID_C_PRUNE"] = "0"
    env["FIDES_NO_CACHE"] = "1"
    env["FID_C_IROPT"] = "1" if optimized else "0"
    env.pop("FID_IROPT_OFF", None)
    env.pop("FID_IROPT_ON", None)
    if pass_off:
        env["FID_IROPT_OFF"] = pass_off
    return env


def recorded_env(env):
    keys = ("CC", "FID_C_PRUNE", "FID_C_IROPT", "FID_IROPT_OFF", "FIDES_NO_CACHE")
    return {key: env[key] for key in keys if key in env}


def _run(cmd, timeout, cwd, env):
    """Run with an isolated environment and kill the whole tree on timeout."""
    options = {"start_new_session": True} if os.name != "nt" else {}
    process = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               text=True, errors="replace", cwd=cwd, env=env, **options)
    try:
        out, err = process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        if os.name == "nt":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(process.pid)],
                           capture_output=True)
        else:
            import signal
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except OSError:
                process.kill()
        process.communicate()
        raise
    return gen_programs._Done(process.returncode, out, err)


def execute_mode(src, work, tag, settings, optimized, pass_off=""):
    """Build and run one lane; stale executables can never count as success."""
    exe = os.path.abspath(os.path.join(work, tag + (".exe" if os.name == "nt" else "")))
    for path in (exe, exe + ".pdb", os.path.splitext(exe)[0] + ".pdb"):
        try:
            os.remove(path)
        except FileNotFoundError:
            pass
    cmd = mode_command(settings, os.path.abspath(src), exe, optimized)
    env = mode_env(optimized, pass_off)
    used_env = recorded_env(env)
    base = dict(returncode=None, command=cmd, env=used_env,
                optimized=optimized, pass_off=pass_off)
    try:
        built = _run(cmd, settings.build_timeout, work, env)
    except subprocess.TimeoutExpired:
        return ModeResult(stage="build-timeout", **base)
    if built.returncode != 0 or not os.path.exists(exe):
        return ModeResult(stage="build-failed", returncode=built.returncode,
                          build_stdout=built.stdout, build_stderr=built.stderr,
                          command=cmd, env=used_env, optimized=optimized,
                          pass_off=pass_off)
    try:
        ran = _run([exe], settings.run_timeout, work, env)
        result = ModeResult(stage="run", returncode=ran.returncode,
                            stdout=ran.stdout, stderr=ran.stderr,
                            build_stdout=built.stdout, build_stderr=built.stderr,
                            command=cmd, env=used_env, optimized=optimized,
                            pass_off=pass_off)
    except subprocess.TimeoutExpired:
        result = ModeResult(stage="run-timeout", build_stdout=built.stdout,
                            build_stderr=built.stderr, **base)
    for path in (exe, exe + ".pdb", os.path.splitext(exe)[0] + ".pdb"):
        try:
            os.remove(path)
        except FileNotFoundError:
            pass
    return result


def classify(reference, optimized):
    if reference.stage == "build-failed":
        return "invalid"
    if reference.stage != "run":
        return "error"
    if optimized.stage != "run":
        return "diff"
    return "ok" if reference.behavior() == optimized.behavior() else "diff"


def mode_signature(result):
    if result.stage == "run":
        return "run", result.behavior()
    if result.stage == "build-failed":
        text = result.build_stdout + "\n" + result.build_stderr
        return result.stage, failure_key(text)
    return result.stage,


def failure_signature(reference, optimized):
    return mode_signature(reference), mode_signature(optimized)


def run_pair(source, work, settings, runner=None):
    runner = runner or execute_mode
    os.makedirs(work, exist_ok=True)
    src = os.path.join(work, "case.fd")
    with open(src, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(source)
    reference = runner(src, work, "reference", settings, False)
    optimized = runner(src, work, "optimized", settings, True)
    return reference, optimized


def attribute_passes(source, work, settings, reference, optimized, passes, runner=None):
    runner = runner or execute_mode
    results, labels = {}, {}
    signature = failure_signature(reference, optimized)
    for pass_name in passes:
        candidate = runner(os.path.join(work, "case.fd"), work,
                           "pass-off-" + pass_name, settings, True, pass_name)
        results[pass_name] = candidate
        if candidate.stage == "run" and candidate.behavior() == reference.behavior():
            labels[pass_name] = "masked"
        elif failure_signature(reference, candidate) == signature:
            labels[pass_name] = "reproduces"
        else:
            labels[pass_name] = "different"
    return results, labels


def evaluate(source, work, settings, passes=(), runner=None):
    reference, optimized = run_pair(source, work, settings, runner)
    verdict = classify(reference, optimized)
    result = Evaluation(verdict, reference, optimized)
    if verdict == "diff" and passes:
        result.pass_results, result.pass_attribution = attribute_passes(
            source, work, settings, reference, optimized, passes, runner)
    return result


def reduce_failure(source, work, settings, evaluation, max_steps, runner=None):
    """Shrink while both sides keep the original result, not merely any diff."""
    lines = source.split("\n")
    reference, optimized = evaluation.reference, evaluation.optimized
    wanted = failure_signature(reference, optimized)
    steps = 0
    changed = True
    while changed and steps < max_steps:
        changed = False
        chunks = sorted(reduction_units(lines), key=lambda pair: -(pair[1] - pair[0]))
        for start, end in chunks:
            if steps >= max_steps or end > len(lines):
                break
            candidate_lines = lines[:start] + lines[end:]
            candidate_source = "\n".join(candidate_lines)
            candidate_ref, candidate_opt = run_pair(
                candidate_source, os.path.join(work, "reduction"), settings, runner)
            steps += 1
            if (classify(candidate_ref, candidate_opt) == "diff" and
                    failure_signature(candidate_ref, candidate_opt) == wanted):
                lines = candidate_lines
                reference, optimized = candidate_ref, candidate_opt
                changed = True
                break
    return "\n".join(lines), reference, optimized, steps


def command_text(result):
    """A POSIX-shell rendering; the JSON manifest also has the exact argv."""
    prefix = " ".join(f"{key}={shlex.quote(value)}"
                      for key, value in sorted(result.env.items()))
    command = shlex.join(str(part) for part in result.command)
    return (prefix + " " if prefix else "") + command


def write_mode(path, result):
    text = [f"stage: {result.stage}", f"exit: {result.returncode}",
            f"optimized: {str(result.optimized).lower()}",
            f"pass_off: {result.pass_off or '-'}",
            "", "--- program stdout ---", result.stdout,
            "", "--- program stderr ---", result.stderr,
            "", "--- build stdout ---", result.build_stdout,
            "", "--- build stderr ---", result.build_stderr, ""]
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write("\n".join(text))


def save_case(out, seed, source, evaluation, reduced=None):
    case_dir = os.path.join(out, "failures", str(seed))
    os.makedirs(case_dir, exist_ok=True)
    with open(os.path.join(case_dir, "original.fd"), "w", encoding="utf-8", newline="\n") as handle:
        handle.write(source)
    write_mode(os.path.join(case_dir, "reference.out"), evaluation.reference)
    write_mode(os.path.join(case_dir, "optimized.out"), evaluation.optimized)
    for name, result in evaluation.pass_results.items():
        write_mode(os.path.join(case_dir, "pass-off-" + name + ".out"), result)
    manifest = {
        "seed": seed,
        "verdict": evaluation.verdict,
        "oracle": "program stdout and exit status",
        "reference": evaluation.reference.as_dict(),
        "optimized": evaluation.optimized.as_dict(),
        "pass_attribution": evaluation.pass_attribution,
        "pass_results": {key: value.as_dict()
                         for key, value in evaluation.pass_results.items()},
    }
    lines = [f"seed: {seed}", "source: original.fd",
             "behavior oracle: program stdout and exit status",
             "", "reference:", command_text(evaluation.reference),
             "", "optimized:", command_text(evaluation.optimized)]
    for name, result in evaluation.pass_results.items():
        lines += ["", f"pass off {name} ({evaluation.pass_attribution[name]}):",
                  command_text(result)]
    if reduced is not None:
        reduced_source, reduced_ref, reduced_opt, steps = reduced
        with open(os.path.join(case_dir, "reduced.fd"), "w", encoding="utf-8", newline="\n") as handle:
            handle.write(reduced_source)
        write_mode(os.path.join(case_dir, "reduced.reference.out"), reduced_ref)
        write_mode(os.path.join(case_dir, "reduced.optimized.out"), reduced_opt)
        manifest["reduced"] = {
            "steps": steps,
            "reference": reduced_ref.as_dict(),
            "optimized": reduced_opt.as_dict(),
        }
        lines += ["", f"reduced source: reduced.fd ({steps} successful/failed probes)"]
    with open(os.path.join(case_dir, "manifest.json"), "w", encoding="utf-8") as handle:
        json.dump(manifest, handle, indent=2, sort_keys=True)
        handle.write("\n")
    with open(os.path.join(case_dir, "repro.txt"), "w", encoding="utf-8", newline="\n") as handle:
        handle.write("\n".join(lines) + "\n")
    return case_dir


def process_seed(seed, rich, out, settings, passes, do_reduce, reduce_steps):
    source = gen_programs.Gen(random.Random(seed), rich).program()
    work_root = os.path.join(out, "work")
    os.makedirs(work_root, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=f"seed-{seed}-", dir=work_root) as work:
        evaluation = evaluate(source, work, settings, passes)
        reduced = None
        if evaluation.verdict == "diff" and do_reduce:
            reduced = reduce_failure(source, work, settings, evaluation, reduce_steps)
        case_dir = ""
        if evaluation.verdict == "diff":
            case_dir = save_case(out, seed, source, evaluation, reduced)
    return {
        "seed": seed,
        "verdict": evaluation.verdict,
        "case": case_dir,
        "pass_attribution": evaluation.pass_attribution,
        "reduction_steps": reduced[3] if reduced is not None else 0,
    }


def valid_passes(text):
    passes = [name.strip() for name in text.split(",") if name.strip()]
    if len(set(passes)) != len(passes) or any(not re.fullmatch(r"[A-Za-z0-9_]+", p) for p in passes):
        raise argparse.ArgumentTypeError("passes must be unique compiler switch names separated by commas")
    return passes


def cc_program(text):
    parts = shlex.split(text, posix=os.name != "nt")
    return parts[0].strip('"') if parts else ""


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n", 1)[0])
    parser.add_argument("--fid", default=os.path.join("release", "fid.exe" if os.name == "nt" else "fid"))
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--count", type=int, default=100)
    parser.add_argument("--rich", action="store_true", help="use structs, enums, strings and floats")
    parser.add_argument("--out", default=os.path.join("build", "end-om92-c-fuzz"))
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--passes", type=valid_passes, default=[],
                        help="comma-separated FID_IROPT_OFF names used to attribute a failure")
    parser.add_argument("--reduce", action="store_true", help="shrink each difference while preserving it")
    parser.add_argument("--reduce-steps", type=int, default=200)
    parser.add_argument("--cc-opt", choices=("0", "1", "2", "3"), default="0")
    parser.add_argument("--build-timeout", type=int, default=300)
    parser.add_argument("--run-timeout", type=int, default=60)
    args = parser.parse_args(argv)
    if args.count <= 0 or args.jobs <= 0 or args.reduce_steps <= 0:
        parser.error("--count, --jobs and --reduce-steps must be positive")
    if args.build_timeout <= 0 or args.run_timeout <= 0:
        parser.error("timeouts must be positive")
    if not os.path.isfile(args.fid) and not shutil.which(args.fid):
        parser.error(f"compiler not found: {args.fid}")
    os.environ.setdefault("CC", "zig cc")
    cc = cc_program(os.environ["CC"])
    if not cc or not (os.path.isfile(cc) or shutil.which(cc)):
        parser.error(f"C compiler not found from CC={os.environ['CC']!r}")
    os.makedirs(args.out, exist_ok=True)
    settings = Settings(args.fid, args.cc_opt, args.build_timeout, args.run_timeout)
    seeds = list(range(args.seed, args.seed + args.count))
    print(f"OM92: seeds {seeds[0]}..{seeds[-1]}, rich={args.rich}, "
          f"whole C -O{args.cc_opt}, passes={','.join(args.passes) or '-'}", flush=True)

    def one(seed):
        return process_seed(seed, args.rich, args.out, settings, args.passes,
                            args.reduce, args.reduce_steps)

    records = []
    if args.jobs == 1:
        for seed in seeds:
            record = one(seed)
            records.append(record)
            print(f"seed {seed}: {record['verdict']}", flush=True)
    else:
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
            futures = {pool.submit(one, seed): seed for seed in seeds}
            for future in concurrent.futures.as_completed(futures):
                record = future.result()
                records.append(record)
                print(f"seed {record['seed']}: {record['verdict']}", flush=True)
    records.sort(key=lambda record: record["seed"])
    counts = {name: sum(record["verdict"] == name for record in records)
              for name in ("ok", "diff", "invalid", "error")}
    summary = {
        "seed": args.seed,
        "count": args.count,
        "rich": args.rich,
        "cc_opt": args.cc_opt,
        "passes": args.passes,
        "counts": counts,
        "results": records,
    }
    with open(os.path.join(args.out, "summary.json"), "w", encoding="utf-8") as handle:
        json.dump(summary, handle, indent=2, sort_keys=True)
        handle.write("\n")
    print("summary: " + ", ".join(f"{key}={value}" for key, value in counts.items()) +
          f" -> {os.path.join(args.out, 'summary.json')}")
    if counts["error"]:
        return 2
    return 1 if counts["diff"] else 0


if __name__ == "__main__":
    sys.exit(main())
