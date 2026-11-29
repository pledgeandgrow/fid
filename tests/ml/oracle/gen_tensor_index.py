"""Oracles for stdlib/tensor_index.fd (aiml-roadmap AI6): tests/ml/oracle/tindex_*.json.

One file per function or mode (36). The wanted values are NumPy's (np.take,
np.take_along_axis, np.put_along_axis, np.add.at, boolean indexing,
np.where, np.argwhere, np.concatenate, np.stack, np.pad, np.flip, np.roll,
np.tile, np.repeat, np.transpose, np.broadcast_to, np.tril/triu,
np.diagonal, Python slices) on float64 arrays, and the generator asserts
that PyTorch agrees where it has the function (torch.gather, scatter,
scatter_add, index_select, index_put_, masked_select, masked_fill,
nonzero, cat, stack, split, chunk, narrow, flip, roll, expand, permute,
repeat_interleave, tril, triu). Every result is data movement or a sum in
a fixed order, so the tolerance is exact (a NaN matches any NaN).

Tensors are {"shape": [...], "data": [16 hex digits, ...]}; index tensors
{"shape": [...], "ints": [...]}; None in a slice is null.
"""
import json
import os
import struct

import numpy as np
import torch

HERE = os.path.dirname(os.path.abspath(__file__))
rng = np.random.default_rng(6)
NONE = None


def hx(x):
    return struct.pack(">d", float(x)).hex()


def T(a):
    a = np.asarray(a, dtype=np.float64)
    return {"shape": list(a.shape), "data": [hx(v) for v in a.reshape(-1)]}


def I(a):
    a = np.asarray(a, dtype=np.int64)
    return {"shape": list(a.shape), "ints": [int(v) for v in a.reshape(-1)]}


def rnd(*shape):
    # values with few digits keep the files small; signs, a zero, a -0.0
    a = np.round(rng.standard_normal(shape) * 4, 2)
    return a


def eq(a, b):
    a = np.asarray(a)
    b = np.asarray(b)
    assert a.shape == b.shape, (a.shape, b.shape)
    assert np.array_equal(a, b, equal_nan=True), (a, b)


FILES = {}


def add(name, function, ref, cases):
    FILES[name] = {"name": "tindex_" + name, "function": "tensor_index::" + function,
                   "reference": ref, "generator": "tests/ml/oracle/gen_tensor_index.py",
                   "tolerance": {"kind": "exact"}, "cases": cases}


def tt(a):
    return torch.tensor(np.asarray(a, dtype=np.float64))


def ti(a):
    return torch.tensor(np.asarray(a, dtype=np.int64))


# ── element access, slices, select, narrow ──

def gen_access():
    cases = []
    for k, (sh, idx) in enumerate([((2, 3), [1, -1]), ((3,), [-3]), ((2, 3, 4), [1, 0, -2]), ((4, 1), [3, 0])]):
        a = rnd(*sh)
        cases.append({"id": "get_set/%d" % k, "x": T(a), "idx": idx, "want": hx(a[tuple(idx)]), "value": hx(7.25)})
    add("get_set", "tensor_get_at, tensor_set_at", "numpy a[i, j, ...] (negative from the end)", cases)

    def sl(n, s):
        return [n if v is None else v for v in s]
    cases = []
    specs = [((4, 5), [(1, 3, 1), (NONE, NONE, 2)]),
             ((4, 5), [(NONE, NONE, -1), (-2, NONE, 1)]),
             ((6,), [(-1, 0, -2)]),
             ((6,), [(10, -10, -1)]),
             ((3, 4), [(5, 1, 1)]),
             ((2, 3, 4), [(NONE, NONE, 1), (2, 0, -1), (1, NONE, 2)]),
             ((5, 2), [(-100, 100, 3), (NONE, 1, 1)])]
    for k, (sh, s) in enumerate(specs):
        a = rnd(*sh)
        key = tuple(slice(*x) for x in s)
        cases.append({"id": "slice/%d" % k, "x": T(a), "starts": [x[0] for x in s], "stops": [x[1] for x in s],
                      "steps": [x[2] for x in s], "want": T(a[key])})
    add("slice", "tensor_slice", "numpy basic slicing a[s0:e0:k0, ...]", cases)

    cases = []
    for k, (sh, s, srcsh) in enumerate([((4, 5), [(1, 3, 1), (NONE, NONE, 2)], (2, 3)),
                                        ((4, 5), [(NONE, NONE, -2), (1, 2, 1)], (1,)),
                                        ((3, 4), [(0, 3, 1), (1, 4, 1)], (3,)),
                                        ((6,), [(5, NONE, -2)], (3,))]):
        a = rnd(*sh)
        src = rnd(*srcsh)
        b = a.copy()
        b[tuple(slice(*x) for x in s)] = src
        cases.append({"id": "slice_assign/%d" % k, "x": T(a), "starts": [x[0] for x in s], "stops": [x[1] for x in s],
                      "steps": [x[2] for x in s], "src": T(src), "want": T(b)})
    add("slice_assign", "tensor_slice_assign", "numpy a[slices] = src (src broadcast)", cases)

    cases = []
    for k, (sh, ax, i) in enumerate([((3, 4), 0, 2), ((3, 4), 1, -1), ((2, 3, 4), -1, 0), ((2, 3, 4), 1, 1)]):
        a = rnd(*sh)
        w = np.take(a, i, axis=ax)
        eq(w, tt(a).select(ax, i).numpy())
        cases.append({"id": "select/%d" % k, "x": T(a), "axis": ax, "index": i, "want": T(w)})
    add("select", "tensor_select", "numpy np.take(a, i, axis) with one index; torch.select agrees", cases)

    cases = []
    for k, (sh, ax, s, ln) in enumerate([((5, 3), 0, 1, 3), ((5, 3), 1, -2, 2), ((2, 6), -1, 0, 0), ((4,), 0, 0, 4)]):
        a = rnd(*sh)
        w = tt(a).narrow(ax, s, ln).numpy()
        cases.append({"id": "narrow/%d" % k, "x": T(a), "axis": ax, "start": s, "length": ln, "want": T(w)})
    add("narrow", "tensor_narrow", "torch.narrow", cases)


# ── index lists: index_select, take, gather, scatter, scatter_add ──

def gen_lists():
    cases = []
    for k, (sh, ax, idx) in enumerate([((4, 3), 0, [3, 0, 0, -1]), ((4, 3), 1, [2, -3]), ((2, 3, 2), 2, [1, 1, 0]),
                                       ((5,), 0, [])]):
        a = rnd(*sh)
        w = np.take(a, idx, axis=ax)
        eq(w, torch.index_select(tt(a), ax, ti([i % sh[ax] for i in idx])).numpy())
        cases.append({"id": "index_select/%d" % k, "x": T(a), "axis": ax, "idx": idx, "want": T(w)})
    add("index_select", "tensor_index_select", "numpy np.take(a, idx, axis); torch.index_select agrees", cases)

    cases = []
    for k, (sh, idx) in enumerate([((3, 4), [0, 11, -1, 5, 5]), ((6,), [2]), ((2, 2, 2), [7, 0, -8])]):
        a = rnd(*sh)
        cases.append({"id": "take/%d" % k, "x": T(a), "idx": idx, "want": T(np.take(a, idx))})
    add("take", "tensor_take", "numpy np.take(a, idx) (flattened)", cases)

    cases = []
    for k, (sh, ax, ish) in enumerate([((3, 4), 1, (3, 2)), ((3, 4), 0, (2, 4)), ((2, 3, 4), 2, (2, 3, 5)),
                                       ((2, 3, 4), 1, (1, 2, 2)), ((4,), 0, (6,))]):
        a = rnd(*sh)
        idx = rng.integers(0, sh[ax], size=ish)
        w = torch.gather(tt(a), ax, ti(idx)).numpy()
        if all(ish[d] == sh[d] for d in range(len(sh)) if d != ax):
            eq(w, np.take_along_axis(a, idx, axis=ax))
        neg = idx - sh[ax] * (rng.integers(0, 2, size=ish))  # some written negative
        cases.append({"id": "gather/%d" % k, "x": T(a), "axis": ax, "index": I(neg), "want": T(w)})
    add("gather", "tensor_gather", "torch.gather (np.take_along_axis where the shapes match; negative indices as numpy)", cases)

    def ref_scatter(a, ax, idx, src, accumulate):
        out = a.copy()
        for p in np.ndindex(*idx.shape):
            q = list(p)
            q[ax] = idx[p] % a.shape[ax]
            if accumulate:
                out[tuple(q)] += src[p]
            else:
                out[tuple(q)] = src[p]
        return out

    for name, acc in [("scatter", False), ("scatter_add", True)]:
        cases = []
        for k, (sh, ax, ish, srcsh, unique) in enumerate([((3, 4), 0, (2, 4), (2, 4), False),
                                                         ((3, 4), 1, (3, 2), (3, 3), True),
                                                         ((2, 3, 4), 2, (2, 2, 3), (2, 3, 4), False),
                                                         ((5,), 0, (8,), (8,), False),
                                                         ((4, 2), 0, (4, 2), (4, 2), True)]):
            a = rnd(*sh)
            src = rnd(*srcsh)
            if unique:
                idx = np.zeros(ish, dtype=np.int64)
                for p in np.ndindex(*[ish[d] for d in range(len(ish)) if d != ax]):
                    perm = rng.permutation(sh[ax])[:ish[ax]]
                    for t, v in enumerate(perm):
                        q = list(p)
                        q.insert(ax, t)
                        idx[tuple(q)] = v
            else:
                idx = rng.integers(0, sh[ax], size=ish)
            w = ref_scatter(a, ax, idx, src, acc)
            sub = src[tuple(slice(0, n) for n in ish)]
            if acc:
                eq(w, torch.scatter_add(tt(a), ax, ti(idx), tt(src)).numpy())
                full = list(np.indices(ish))
                full[ax] = idx
                b = a.copy()
                np.add.at(b, tuple(full), sub)
                eq(w, b)
            else:
                if unique:
                    eq(w, torch.scatter(tt(a), ax, ti(idx), tt(src)).numpy())
                if ish == srcsh and all(ish[d] == sh[d] for d in range(len(sh)) if d != ax):
                    b = a.copy()
                    np.put_along_axis(b, idx, src, axis=ax)
                    eq(w, b)
            cases.append({"id": "%s/%d" % (name, k), "x": T(a), "axis": ax, "index": I(idx), "src": T(src), "want": T(w)})
        add(name, "tensor_" + name,
            "numpy np.add.at along the axis; torch.scatter_add agrees" if acc else
            "numpy np.put_along_axis (a repeated target: the last write); torch.scatter agrees on unique targets", cases)


# ── index_put, nonzero ──

def gen_put():
    for name, acc in [("index_put", False), ("index_put_acc", True)]:
        cases = []
        for k, (sh, m, kk, vsh) in enumerate([((4, 3), 1, 5, (5, 3)), ((4, 3), 2, 6, (6,)), ((3, 2, 2), 1, 4, (2,)),
                                              ((3, 2, 2), 2, 5, (5, 2)), ((5,), 1, 7, (1,))]):
            a = rnd(*sh)
            idx = np.stack([rng.integers(-sh[d], sh[d], size=kk) for d in range(m)], axis=1)
            vals = rnd(*vsh)
            b = a.copy()
            key = tuple(idx[:, d] for d in range(m))
            vb = np.broadcast_to(vals, (kk,) + sh[m:])
            if acc:
                np.add.at(b, key, vb)
                # torch's accumulation order is its own: equal within rounding
                tb = tt(a).index_put_(tuple(ti(idx[:, d] % sh[d]) for d in range(m)), tt(vb), accumulate=True).numpy()
                assert np.allclose(tb, b, rtol=1e-12, atol=1e-12)
            else:
                # the last write of a repeated coordinate, as numpy assigns
                for r in range(kk):
                    b[tuple(idx[r, d] for d in range(m))] = vb[r]
                c = a.copy()
                c[key] = vb
                eq(b, c)
            cases.append({"id": "%s/%d" % (name, k), "x": T(a), "index": I(idx), "values": T(vals), "want": T(b)})
        add(name, "tensor_index_put" + (" (accumulate)" if acc else ""),
            "numpy np.add.at(a, idx, values) (a repeated index accumulates); torch.index_put_(accumulate=True) agrees within 1e-12" if acc
            else "numpy a[idx] = values (a repeated index: the last value)", cases)

    cases = []
    for k, sh in enumerate([(3, 4), (5,), (2, 2, 3)]):
        a = rnd(*sh)
        a[rng.random(sh) < 0.5] = 0.0
        if k == 0:
            a[0, 0] = -0.0
            a[1, 1] = np.nan
        w = np.argwhere(a)
        eq(w, torch.nonzero(tt(a)).numpy())
        cases.append({"id": "nonzero/%d" % k, "x": T(a), "want": I(w)})
    add("nonzero", "tensor_nonzero", "numpy np.argwhere (a NaN is nonzero, -0.0 is zero); torch.nonzero agrees", cases)


# ── masks, where ──

def gen_masks():
    def mask(sh):
        return (rng.random(sh) < 0.5).astype(np.float64)
    cases = []
    for k, sh in enumerate([(3, 4), (6,), (2, 3, 2)]):
        a = rnd(*sh)
        m = mask(sh)
        w = a[m != 0]
        eq(w, torch.masked_select(tt(a), torch.tensor(m != 0)).numpy())
        cases.append({"id": "masked_select/%d" % k, "x": T(a), "mask": T(m), "want": T(w)})
    add("masked_select", "tensor_masked_select", "numpy a[mask]; torch.masked_select agrees", cases)

    cases = []
    for k, (sh, v) in enumerate([((3, 4), -1.5), ((5,), 0.0), ((2, 2, 2), float("inf"))]):
        a = rnd(*sh)
        m = mask(sh)
        b = a.copy()
        b[m != 0] = v
        eq(b, tt(a).masked_fill(torch.tensor(m != 0), v).numpy())
        cases.append({"id": "masked_fill/%d" % k, "x": T(a), "mask": T(m), "value": hx(v), "want": T(b)})
    add("masked_fill", "tensor_masked_fill", "numpy a[mask] = v; torch.masked_fill agrees", cases)

    cases = []
    for k, (sh, one) in enumerate([((3, 4), False), ((5,), True), ((2, 3), False)]):
        a = rnd(*sh)
        m = mask(sh)
        cnt = int((m != 0).sum())
        vals = rnd(1) if one else rnd(cnt)
        b = a.copy()
        b[m != 0] = vals
        cases.append({"id": "masked_assign/%d" % k, "x": T(a), "mask": T(m), "values": T(vals), "want": T(b)})
    add("masked_assign", "tensor_masked_assign", "numpy a[mask] = values", cases)

    cases = []
    for k, (cs, xs, ys) in enumerate([((3, 4), (3, 4), (3, 4)), ((3, 1), (1, 4), (4,)), ((2, 1, 3), (3,), (2, 2, 1))]):
        c = mask(cs)
        x = rnd(*xs)
        y = rnd(*ys)
        w = np.where(c != 0, x, y)
        cases.append({"id": "where/%d" % k, "cond": T(c), "a": T(x), "b": T(y), "want": T(w)})
    add("where", "tensor_where", "numpy np.where(cond, a, b) (broadcast)", cases)

    # the wrong shapes: the message (the function panics with it)
    cases = []
    for k, (ts, ms) in enumerate([((2, 3), (3, 2)), ((4,), (4, 1)), ((2, 2), (2, 2)), ((3,), (2,))]):
        a = np.zeros(ts)
        try:
            a[np.zeros(ms, dtype=bool)]
            ok = True
        except IndexError:
            ok = False
        assert ok == (ts == ms), (ts, ms)
        msg = "" if ts == ms else "mask of shape %s for a tensor of shape %s" % (list(ms), list(ts))
        cases.append({"id": "mask_error/%d" % k, "shape": list(ts), "mask_shape": list(ms), "want": msg})
    add("mask_error", "tensor_mask_error", "numpy: a boolean index of another shape raises IndexError", cases)


# ── joining and splitting ──

def gen_join():
    cases = []
    for k, (shapes, ax) in enumerate([([(2, 3), (1, 3), (3, 3)], 0), ([(2, 1), (2, 3)], 1), ([(2, 2, 2), (2, 1, 2)], -2), ([(3,), (2,)], 0)]):
        arrs = [rnd(*s) for s in shapes]
        w = np.concatenate(arrs, axis=ax)
        eq(w, torch.cat([tt(a) for a in arrs], dim=ax).numpy())
        cases.append({"id": "concat/%d" % k, "xs": [T(a) for a in arrs], "axis": ax, "want": T(w)})
    add("concat", "tensor_concat", "numpy np.concatenate; torch.cat agrees", cases)

    cases = []
    for k, (sh, n, ax) in enumerate([((2, 3), 3, 0), ((2, 3), 2, 2), ((3,), 2, -1), ((2, 2), 2, 1)]):
        arrs = [rnd(*sh) for _ in range(n)]
        w = np.stack(arrs, axis=ax)
        eq(w, torch.stack([tt(a) for a in arrs], dim=ax).numpy())
        cases.append({"id": "stack/%d" % k, "xs": [T(a) for a in arrs], "axis": ax, "want": T(w)})
    add("stack", "tensor_stack", "numpy np.stack; torch.stack agrees", cases)

    cases = []
    for k, (sh, sizes, ax) in enumerate([((5, 2), [2, 0, 3], 0), ((2, 6), [1, 2, 3], 1), ((4,), [4], 0)]):
        a = rnd(*sh)
        ws = [p.numpy() for p in torch.split(tt(a), sizes, dim=ax)]
        cases.append({"id": "split/%d" % k, "x": T(a), "sizes": sizes, "axis": ax, "want": [T(w) for w in ws]})
    for k, (sh, size, ax) in enumerate([((7, 2), 3, 0), ((2, 4), 2, -1)]):
        a = rnd(*sh)
        ws = [p.numpy() for p in torch.split(tt(a), size, dim=ax)]
        cases.append({"id": "split_size/%d" % k, "x": T(a), "size": size, "axis": ax, "want": [T(w) for w in ws]})
    add("split", "tensor_split, tensor_split_size", "torch.split (a list of sizes, or one size)", cases)

    cases = []
    for k, (sh, ch, ax) in enumerate([((7, 2), 3, 0), ((2, 5), 5, 1), ((6,), 4, 0), ((3, 2), 5, 0)]):
        a = rnd(*sh)
        ws = [p.numpy() for p in torch.chunk(tt(a), ch, dim=ax)]
        cases.append({"id": "chunk/%d" % k, "x": T(a), "chunks": ch, "axis": ax, "want": [T(w) for w in ws]})
    add("chunk", "tensor_chunk", "torch.chunk", cases)


# ── padding ──

def gen_pad():
    for name, mode in [("pad_constant", "constant"), ("pad_reflect", "reflect"), ("pad_edge", "edge"), ("pad_wrap", "wrap")]:
        cases = []
        specs = [((3, 4), [(1, 2), (0, 3)]), ((4,), [(5, 6)]), ((2, 3, 2), [(1, 0), (2, 2), (0, 1)]), ((1, 3), [(2, 1), (1, 1)])]
        if mode in ("reflect",):
            specs.append(((3,), [(7, 9)]))
        for k, (sh, w) in enumerate(specs):
            a = rnd(*sh)
            if mode == "constant":
                r = np.pad(a, w, mode="constant", constant_values=2.5)
            else:
                r = np.pad(a, w, mode=mode)
            cases.append({"id": "%s/%d" % (name, k), "x": T(a), "before": [p[0] for p in w], "after": [p[1] for p in w],
                          "value": hx(2.5), "want": T(r)})
        add(name, "tensor_pad (PAD_%s)" % mode.upper(), "numpy np.pad mode=%s" % mode, cases)


# ── rearranging ──

def gen_shape():
    cases = []
    for k, (sh, axes) in enumerate([((3, 4), [0]), ((3, 4), [0, 1]), ((2, 3, 2), [-1, 1]), ((5,), [])]):
        a = rnd(*sh)
        w = np.flip(a, axis=tuple(axes)) if axes else a.copy()
        eq(w, torch.flip(tt(a), axes).numpy())
        cases.append({"id": "flip/%d" % k, "x": T(a), "axes": axes, "want": T(w)})
    add("flip", "tensor_flip", "numpy np.flip; torch.flip agrees", cases)

    cases = []
    for k, (sh, to, np_to) in enumerate([((3, 1), [3, 4], (3, 4)), ((4,), [2, 4], (2, 4)), ((1, 2, 1), [3, -1, 2], (3, 2, 2)),
                                         ((2, 1), [2, 2, 3], (2, 2, 3))]):
        a = rnd(*sh)
        w = np.broadcast_to(a, np_to)
        eq(w, tt(a).expand(*to).numpy())
        cases.append({"id": "expand/%d" % k, "x": T(a), "shape": to, "want": T(w)})
    add("expand", "tensor_expand", "numpy np.broadcast_to; torch.expand agrees (-1 keeps a size)", cases)

    cases = []
    for k, (sh, s, ax) in enumerate([((3, 4), 1, 1), ((3, 4), -5, 0), ((6,), 13, 0), ((2, 3), 2, None)]):
        a = rnd(*sh)
        w = np.roll(a, s, axis=ax)
        cases.append({"id": "roll/%d" % k, "x": T(a), "shift": s, "axis": ax, "want": T(w)})
    add("roll", "tensor_roll", "numpy np.roll (axis None: flattened)", cases)

    cases = []
    for k, (sh, reps) in enumerate([((2, 3), [2, 1]), ((3,), [2, 2]), ((2, 2), [3]), ((1, 2, 1), [1, 2, 2])]):
        a = rnd(*sh)
        cases.append({"id": "tile/%d" % k, "x": T(a), "reps": reps, "want": T(np.tile(a, reps))})
    add("tile", "tensor_tile", "numpy np.tile", cases)

    cases = []
    for k, (sh, reps, ax) in enumerate([((2, 3), [2], 0), ((2, 3), [1, 0, 3], 1), ((4,), [2, 1, 0, 1], 0)]):
        a = rnd(*sh)
        w = np.repeat(a, reps, axis=ax)
        eq(w, torch.repeat_interleave(tt(a), ti(reps) if len(reps) > 1 else reps[0], dim=ax).numpy())
        cases.append({"id": "repeat/%d" % k, "x": T(a), "repeats": reps, "axis": ax, "want": T(w)})
    add("repeat", "tensor_repeat", "numpy np.repeat; torch.repeat_interleave agrees", cases)

    cases = []
    for k, (sh, axes) in enumerate([((2, 3), [1, 0]), ((2, 3, 4), [2, 0, 1]), ((2, 3, 4), [-1, -2, -3])]):
        a = rnd(*sh)
        w = np.transpose(a, axes)
        eq(w, tt(a).permute(*axes).numpy())
        cases.append({"id": "permute/%d" % k, "x": T(a), "axes": axes, "want": T(w)})
    add("permute", "tensor_permute", "numpy np.transpose(a, axes); torch.permute agrees", cases)

    cases = []
    for k, (sh, ax) in enumerate([((1, 3, 1), None), ((1, 3, 1), 0), ((2, 1), -1)]):
        a = rnd(*sh)
        cases.append({"id": "squeeze/%d" % k, "op": "squeeze", "x": T(a), "axis": ax, "want": T(np.squeeze(a, axis=ax))})
    for k, (sh, ax) in enumerate([((2, 3), 0), ((2, 3), 2), ((2, 3), -1), ((3,), -2)]):
        a = rnd(*sh)
        w = np.expand_dims(a, ax)
        eq(w, tt(a).unsqueeze(ax).numpy())
        cases.append({"id": "unsqueeze/%d" % k, "op": "unsqueeze", "x": T(a), "axis": ax, "want": T(w)})
    add("squeeze", "tensor_squeeze, tensor_unsqueeze", "numpy np.squeeze, np.expand_dims; torch.unsqueeze agrees", cases)


# ── triangles, diagonals ──

def gen_tri():
    for name, f, tf in [("tril", np.tril, torch.tril), ("triu", np.triu, torch.triu)]:
        cases = []
        for j, (sh, k) in enumerate([((3, 4), 0), ((3, 4), 1), ((4, 3), -2), ((2, 3, 3), 0), ((3, 3), 5)]):
            a = rnd(*sh)
            w = f(a, k)
            eq(w, tf(tt(a), k).numpy())
            cases.append({"id": "%s/%d" % (name, j), "x": T(a), "k": k, "want": T(w)})
        add(name, "tensor_" + name, "numpy np.%s; torch.%s agrees" % (name, name), cases)

    cases = []
    for j, (sh, off) in enumerate([((3, 4), 0), ((3, 4), 2), ((4, 3), -1), ((3, 3, 2), 1), ((2, 2), 3)]):
        a = rnd(*sh)
        cases.append({"id": "diagonal/%d" % j, "x": T(a), "offset": off, "want": T(np.diagonal(a, off).copy())})
    add("diagonal", "tensor_diagonal", "numpy np.diagonal(a, offset) (axes 0 and 1, the diagonal last)", cases)


if __name__ == "__main__":
    gen_access()
    gen_lists()
    gen_put()
    gen_masks()
    gen_join()
    gen_pad()
    gen_shape()
    gen_tri()
    total = 0
    for name, obj in FILES.items():
        path = os.path.join(HERE, "tindex_" + name + ".json")
        with open(path, "w", newline="\n") as f:
            json.dump(obj, f, separators=(",", ":"))
            f.write("\n")
        total += os.path.getsize(path)
    print("wrote %d files, %d bytes" % (len(FILES), total))
