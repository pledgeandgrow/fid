# robot_policy: a policy at 50 Hz beside the robotics stack

aiml-roadmap AI98. One process, one loop at a fixed 50 Hz (a 20 ms
period). Each iteration:

1. **sense**: a simulated position sensor with 0.05 m of noise. The
   noise comes from `particle_filter.fd`'s seeded generator, so a run
   repeats exactly.
2. **estimate**: two constant-velocity Kalman filters (`kalman.fd`), one
   per axis. Their control input is the last commanded acceleration.
3. **plan**: the next waypoint of a route that `planner.fd` found before
   the loop (A* on a 16 x 10 occupancy grid, 4-connected, every cell centre a
   waypoint).
   The robot drives to the end of the route and back.
4. **act**: the policy is a 4-16-2 MLP read from `policy.onnx` with
   `onnx.fd`. Its input is the waypoint minus the estimated position,
   plus the estimated velocity. Its output is an acceleration.
   `rp_infer` runs the network under `@realtime`. That annotation forbids
   allocation, `while` loops, recursion and blocking calls, so the hidden
   and output buffers are made before the loop. At startup, `rp_infer` is
   checked against `onnx_run.fd`'s interpreter of the same file, to within
   1e-6.
5. **publish**: the velocity command is serialised as a
   `geometry_msgs/Twist` in CDR (`ros2_msg.fd`). A reliable RTPS writer
   (`dds.fd`) sends it to a reader in memory (DATA, HEARTBEAT and ACKNACK;
   no network). The simulated robot moves with the command the reader
   delivered.

Every iteration's time is recorded, and `--times FILE` writes the times
out. At the end the program reports the maximum (and which iteration),
the mean and the 99th percentile. An iteration that takes longer than its
budget (0.5 ms by default) is a missed deadline: it is counted, and the
first eight are listed with their times. With `--strict`, any miss makes
the program exit 1.

## Files

- `main.fd`: the program.
- `gen_policy.py`: trains the MLP and writes `policy.onnx`. It needs
  numpy and onnx. Training is behaviour cloning of a saturated PD
  controller, with Adam and a fixed seed, so it writes the same file on
  every run.
- `policy.onnx`: the trained model (725 bytes, float32 weights).

## Running

From the repository root:

```
python examples/robot_policy/gen_policy.py      # only to retrain
fid run examples/robot_policy/main.fd --iters 300
fid ccompile examples/robot_policy/main.fd -o robot_policy.exe
robot_policy.exe                 # 2,000 iterations, free-running
robot_policy.exe --million       # 1,000,000 iterations
robot_policy.exe --paced         # wait for each 20 ms tick (2,000 = 40 s)
```

Flags:

| Flag | Effect |
|------|--------|
| `--iters N` | number of iterations (default 2,000) |
| `--million` | 1,000,000 iterations |
| `--budget-us N` | the deadline of one iteration (default 500 us) |
| `--paced` | wait for each 20 ms tick, and report period overruns and start jitter |
| `--strict` | exit 1 on a missed deadline or a period overrun |
| `--model PATH` | another ONNX file of the same form (Gemm, Relu, Gemm) |
| `--times PATH` | write each iteration's time in nanoseconds, one per line |
| `--seed N` | the seed of the simulated noise |

By default the loop is free-running: the next iteration starts at once,
and the simulation advances 20 ms each time. This measures the work of an
iteration against its budget without waiting. A million paced iterations
would take 5.6 hours.

The 0.5 ms budget is meant for a compiled build. Under the interpreter
(`fid run`), an iteration takes many milliseconds, and the report lists
the misses.

## What `@realtime` checks here

`rp_infer`, `rp_saturate` and `rp_stats_record` (which records an
iteration's time inside the timed loop) are `@realtime`. The checks are
in `compiler/typechecker.fd`, `TypeChecker_verify_realtime`:

- no `IO`, `Net` or `Spawn` effect;
- no `while` or `loop`, so the loops are `for` over the layer sizes;
- no recursion;
- no allocating call: no `push`, no `Vec::new`, no string `+`;
- no `dyn` call.

The rest of the iteration allocates: the Kalman filters' `DMat`s, the CDR
buffer and the RTPS messages. Those parts are timed, but not checked by
`@realtime`.
