# Training on MNIST in Fides: the measured bars (AI86)

What `stdlib/train.fd` + `stdlib/idx.fd` (the MNIST IDX reader) achieve
today, against the two bars of aiml-roadmap **AI86** ("Train, validate, and
the two bars"): an MLP on MNIST above 97% test accuracy in under 5 minutes,
and a small CNN above 99% in under 15 minutes. Measured Nov 29, 2026 with
`fid-cn78d` (a build of the current tree) on this machine; the training is
bit-for-bit identical on `emit` and `ccompile` — the backends train the
same model — the wall time is what differs.

| Model | Backend | Test accuracy | Bar | Wall time | Bar | Result |
|---|---|---|---|---|---|---|
| MLP, 5 epochs | `fid emit` | 0.9759 | > 0.97 | 87 s | < 5 min | **pass** |
| MLP, 5 epochs | `fid ccompile` | 0.9759 (identical) | > 0.97 | 510 s | < 5 min | accuracy passes, time over the bar |
| MLP, 8 epochs (Dec 18, a one-stage compiler of that day's tree) | `fid ccompile` | 0.9803 | > 0.97 | 128.6 s | < 5 min | **pass** |
| small CNN, 6 epochs, 8 threads | `fid emit` | 0.9903 | > 0.99 | 322 s | < 15 min | **pass** |
| small CNN, 6 epochs, 8 threads | `fid ccompile` | 0.9903 (identical) | > 0.99 | 814.5 s (13.6 min) | < 15 min | **pass** |

Dec 18: the `ccompile` leg of the MLP bar now passes (the row above), so
all four legs are inside their bars. As measured on Nov 29, what was
open against AI86's done-when: the `ccompile` leg of the MLP bar (same
accuracy, but 510 s — about 6x `emit`, because the MLP is call-bound and
the C path is slower at calls; the CNN is conv-compute-bound and only
2.5x slower through C). The loss curves are written by the run itself:
`train.fd` logs the metrics as JSONL lines and renders them as SVG
(`train_curves_svg`, `train_curves_file`), which is the "curves in docs"
clause of **AI55**.

## Reproducing

The IDX files are downloaded into `tests/ml/mnist/` (MNIST in IDX
format); the programs are `tests/ml/test_train.fd` (the loops, the JSONL
metrics, the bars' rendering — 560 cases, passing) and
`tests/ml/mnist/mnist_cnn.fd` (the CNN). Run a training with:

```bash
fid run  tests/ml/test_train.fd          # the library checks, interpreter
fid emit tests/ml/mnist/mnist_cnn.fd -o cnn && ./cnn   # the CNN bar
```

The CNN's spawned training once OOM'd mid-run at every thread count > 1;
the cause was BG497 (a spawned thread kept a committed 4 MB chunk because
only a trim released dead threads' chunks) and is fixed —
`pert_alloc_thread_end` now runs the release pass itself. The numbers
above are from after that fix.

Related: [Coming from Python](../guides/from-python.md#train-in-pytorch-serve-in-fides-ten-minutes)
for the PyTorch-export → serve path, and the aiml roadmap
(`docs/roadmap/aiml-roadmap.md`, AI55/AI86) for what is still open.
