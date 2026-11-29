"""Oracle of stdlib/nn_module.fd (aiml-roadmap AI78): two small networks
trained in torch (float64), the same architectures as the `model`
declarations of tests/ml/test_nn_module.fd. Writes
tests/ml/oracle/nn_module.json.

Each model case holds torch's state_dict names (and named_parameters), the
initial state dict, a toy 3-class dataset, the optimizer, the loss of each
step (cross-entropy, mean), the state dict after training, and the output
in eval mode after training. The Fides test loads the initial state,
trains with nn_module/nn_layers/optim/losses and compares. The `errors`
cases are torch's load_state_dict messages (without " for <class>") for
a missing key, an unexpected key and a size mismatch.
Deterministic (fixed seeds). Tolerance: abs 1e-5 (the goal).
"""
import json
import os
import struct

import torch
import torch.nn as nn
import torch.nn.functional as F

HERE = os.path.dirname(os.path.abspath(__file__))
torch.set_default_dtype(torch.float64)


def hx(x):
    return struct.pack(">d", float(x)).hex()


def T(t):
    t = t.detach()
    return {"shape": list(t.shape), "data": [hx(v) for v in t.reshape(-1).tolist()]}


def state(module):
    params = dict(module.named_parameters())
    out = []
    for name, t in module.state_dict().items():
        e = T(t)
        e["name"] = name
        e["kind"] = 0 if name in params else (1 if t.is_floating_point() else 2)
        out.append(e)
    return out


class Gain(nn.Module):
    def __init__(self, num, den):
        super().__init__()
        self.f = num / den

    def forward(self, x):
        return x * self.f


class Mlp(nn.Module):
    def __init__(self):
        super().__init__()
        self.fc1 = nn.Linear(4, 8)
        self.act = nn.ReLU()
        self.gain = Gain(1, 2)
        self.fc2 = nn.Linear(8, 3)

    def forward(self, x):
        return self.fc2(self.gain(self.act(self.fc1(x))))


class SeqNet(nn.Module):
    def __init__(self):
        super().__init__()
        self.layers = nn.Sequential(nn.Linear(4, 6), nn.BatchNorm1d(6), nn.ReLU(), nn.Linear(6, 3))

    def forward(self, x):
        return self.layers(x)


def train_case(cid, model, opt_name, lr, steps, gen):
    x = torch.randn(16, 4, generator=gen)
    wmap = torch.randn(4, 3, generator=gen)
    y = (x @ wmap).argmax(dim=1)
    init = state(model)
    names = list(model.state_dict().keys())
    pnames = [n for n, _ in model.named_parameters()]
    if opt_name == "adam":
        opt = torch.optim.Adam(model.parameters(), lr=lr)
    else:
        opt = torch.optim.SGD(model.parameters(), lr=lr, momentum=0.9)
    model.train()
    losses = []
    for _ in range(steps):
        opt.zero_grad()
        loss = F.cross_entropy(model(x), y)
        losses.append(hx(loss.item()))
        loss.backward()
        opt.step()
    model.eval()
    with torch.no_grad():
        ev = model(x)
    return {"id": "train/" + cid, "model": cid, "names": names, "param_names": pnames, "init": init,
            "x": T(x), "y": [int(v) for v in y.tolist()], "opt": opt_name, "lr": hx(lr), "steps": steps,
            "losses": losses, "final": state(model), "eval_out": T(ev)}


def err_msg(model, sd):
    try:
        model.load_state_dict(sd, strict=True)
    except RuntimeError as e:
        return str(e).replace(" for " + type(model).__name__ + ":", ":", 1)
    return ""


def error_cases():
    m = Mlp()
    out = []
    sd = dict(m.state_dict())
    del sd["fc2.bias"]
    out.append(("missing", sd))
    sd = dict(m.state_dict())
    sd["fc3.weight"] = torch.zeros(2, 2)
    out.append(("unexpected", sd))
    sd = dict(m.state_dict())
    sd["fc1.weight"] = torch.zeros(8, 5)
    out.append(("size", sd))
    sd = dict(m.state_dict())
    del sd["fc1.bias"]
    sd["extra"] = torch.zeros(1)
    sd["fc2.weight"] = torch.zeros(3, 7)
    out.append(("all_three", sd))
    cases = []
    for cid, sd in out:
        st = []
        for name, t in sd.items():
            e = T(t)
            e["name"] = name
            e["kind"] = 0
            st.append(e)
        cases.append({"id": "load/" + cid, "model": "mlp_errors", "state": st, "message": err_msg(m, sd)})
    return cases


def main():
    gen = torch.Generator().manual_seed(7801)
    torch.manual_seed(7801)
    cases = [train_case("mlp", Mlp(), "adam", 0.02, 12, gen), train_case("seqnet", SeqNet(), "sgd", 0.1, 12, gen)]
    cases += error_cases()
    doc = {
        "name": "nn_module",
        "function": "nn_module::nn_state_dict, nn_load_state_dict, nn_parameters, nn_grads, nn_set_parameters",
        "reference": "torch %s, float64" % torch.__version__,
        "generator": "tests/ml/oracle/gen_nn_module.py",
        "tolerance": {"kind": "close", "rel": hx(0.0), "abs": hx(1e-5), "note": "abs 1e-5 (the goal)"},
        "cases": cases,
    }
    path = os.path.join(HERE, "nn_module.json")
    with open(path, "w", newline="\n") as f:
        json.dump(doc, f, separators=(",", ":"))
        f.write("\n")
    print("%s: %d cases, %d bytes" % (path, len(cases), os.path.getsize(path)))
    for c in cases:
        if "message" in c:
            print(repr(c["message"]))


if __name__ == "__main__":
    main()
