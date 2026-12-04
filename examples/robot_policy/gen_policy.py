"""Train the robot policy of examples/robot_policy and write policy.onnx.

The policy is a small MLP, 4 -> 16 -> 2:

    input   [ex, ey, vx, vy]   the waypoint minus the estimated position (m)
                               and the estimated velocity (m/s)
    hidden  Gemm(transB=1) + Relu, 16 units
    output  Gemm(transB=1)     the commanded acceleration [ax, ay] (m/s^2)

It is trained by behaviour cloning of a saturated PD controller
(a = clip(KP * e - KD * v, -AMAX, AMAX), per axis) on uniformly sampled
states, full batch, with Adam, from a fixed seed: the same file comes out
on every run with the same numpy.

Needs numpy and onnx (pip install numpy onnx). The weights are stored as
float32 initializers (W1, b1, W2, b2); stdlib/onnx_run.fd and the @realtime
inference in main.fd both read them from the file.

Usage (from the repository root):
    python examples/robot_policy/gen_policy.py [out.onnx]
"""

import os
import sys

import numpy as np
import onnx
from onnx import TensorProto, helper, numpy_helper

KP = 2.0
KD = 2.8
AMAX = 1.5
HIDDEN = 16
SEED = 98
STEPS = 4000
SAMPLES = 4096


def expert(x):
    """The saturated PD controller the MLP imitates."""
    e = x[:, 0:2]
    v = x[:, 2:4]
    return np.clip(KP * e - KD * v, -AMAX, AMAX)


def train():
    rng = np.random.default_rng(SEED)
    x = np.concatenate(
        [rng.uniform(-2.0, 2.0, (SAMPLES, 2)), rng.uniform(-1.2, 1.2, (SAMPLES, 2))],
        axis=1,
    )
    y = expert(x)
    w1 = rng.normal(0.0, np.sqrt(2.0 / 4), (HIDDEN, 4))
    b1 = np.zeros(HIDDEN)
    w2 = rng.normal(0.0, np.sqrt(1.0 / HIDDEN), (2, HIDDEN))
    b2 = np.zeros(2)
    params = [w1, b1, w2, b2]
    m = [np.zeros_like(p) for p in params]
    s = [np.zeros_like(p) for p in params]
    lr, beta1, beta2, eps = 0.01, 0.9, 0.999, 1e-8
    for t in range(1, STEPS + 1):
        z1 = x @ w1.T + b1
        h = np.maximum(z1, 0.0)
        out = h @ w2.T + b2
        d_out = 2.0 * (out - y) / SAMPLES
        g_w2 = d_out.T @ h
        g_b2 = d_out.sum(axis=0)
        d_h = (d_out @ w2) * (z1 > 0.0)
        g_w1 = d_h.T @ x
        g_b1 = d_h.sum(axis=0)
        grads = [g_w1, g_b1, g_w2, g_b2]
        for i, (p, g) in enumerate(zip(params, grads)):
            m[i] = beta1 * m[i] + (1.0 - beta1) * g
            s[i] = beta2 * s[i] + (1.0 - beta2) * g * g
            mh = m[i] / (1.0 - beta1 ** t)
            sh = s[i] / (1.0 - beta2 ** t)
            p -= lr * mh / (np.sqrt(sh) + eps)
    out = np.maximum(x @ w1.T + b1, 0.0) @ w2.T + b2
    mse = float(np.mean((out - y) ** 2))
    return params, mse


def to_onnx(params):
    w1, b1, w2, b2 = [p.astype(np.float32) for p in params]
    inits = [
        numpy_helper.from_array(w1, "W1"),
        numpy_helper.from_array(b1, "b1"),
        numpy_helper.from_array(w2, "W2"),
        numpy_helper.from_array(b2, "b2"),
    ]
    nodes = [
        helper.make_node("Gemm", ["obs", "W1", "b1"], ["z1"], name="fc1", transB=1),
        helper.make_node("Relu", ["z1"], ["h1"], name="relu1"),
        helper.make_node("Gemm", ["h1", "W2", "b2"], ["act"], name="fc2", transB=1),
    ]
    graph = helper.make_graph(
        nodes,
        "robot_policy",
        [helper.make_tensor_value_info("obs", TensorProto.FLOAT, [1, 4])],
        [helper.make_tensor_value_info("act", TensorProto.FLOAT, [1, 2])],
        initializer=inits,
    )
    model = helper.make_model(
        graph,
        producer_name="fides-examples-robot_policy",
        opset_imports=[helper.make_opsetid("", 13)],
    )
    model.ir_version = 8
    onnx.checker.check_model(model)
    return model


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "policy.onnx")
    params, mse = train()
    model = to_onnx(params)
    onnx.save(model, out)
    print(f"wrote {out}: 4-{HIDDEN}-2 MLP, imitation mse {mse:.3e}")


if __name__ == "__main__":
    main()
