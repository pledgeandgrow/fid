# Oracle generator for tensorcore: NumPy's bits for the op set AI2-AI10
# covers. f64 elementwise results are exact bits; f32 results are the
# float32 array widened to float64 (exact); reduction/matmul cases also
# carry the tolerance the test compares at.
import json, struct, numpy as np

def h64(x):
    return format(struct.unpack('<Q', struct.pack('<d', float(x)))[0], '016x')

def v64(a):
    return [h64(x) for x in np.asarray(a, dtype=np.float64).ravel()]

def vf32(a):
    return [h64(np.float64(np.float32(x))) for x in np.asarray(a, dtype=np.float32).ravel()]

rng = np.random.default_rng(7)
cases = []

pairs = [
    ((2, 3), (2, 3)),
    ((2, 3), (3,)),
    ((2, 1), (1, 3)),
    ((2, 1, 4), (3, 4)),
    ((5,), (1,)),
    ((2, 3), ()),
    ((1,), (4,)),
]
for op in ('add', 'sub', 'mul', 'div'):
    for ash, bsh in pairs:
        a = rng.normal(size=ash) * 2
        b = rng.normal(size=bsh) * 2 + 0.5
        out = {'add':np.add,'sub':np.subtract,'mul':np.multiply,'div':np.divide}[op](a, b)
        cases.append({'op': op, 'a_shape': list(ash), 'b_shape': list(bsh),
                      'a': v64(a), 'b': v64(b), 'out': v64(out), 'exact': True})
    a = rng.normal(size=(2, 3)) * 2
    out = {'add':np.add,'sub':np.subtract,'mul':np.multiply,'div':np.divide}[op](a, 1.75)
    cases.append({'op': op + '_s', 'a_shape': [2, 3], 'a': v64(a),
                  'scalar': 1.75, 'out': v64(out), 'exact': True})

for op in ('add', 'sub', 'mul', 'div'):
    a = (rng.normal(size=(2, 3)) * 2).astype(np.float32)
    b = (rng.normal(size=(3,)) * 2 + 0.5).astype(np.float32)
    out = {'add':np.add,'sub':np.subtract,'mul':np.multiply,'div':np.divide}[op](a, b)
    cases.append({'op': op, 'a_shape': [2, 3], 'b_shape': [3],
                  'a': vf32(a), 'b': vf32(b), 'out': vf32(out),
                  'exact': True, 'dtype': 'f32'})

for op in ('sqrt', 'abs', 'neg', 'exp', 'tanh', 'sigmoid', 'relu', 'silu'):
    a = np.abs(rng.normal(size=(2, 3))) + 0.1 if op == 'sqrt' else rng.normal(size=(2, 3))
    if op == 'sqrt': out = np.sqrt(a)
    elif op == 'abs': out = np.abs(a)
    elif op == 'neg': out = -a
    elif op == 'exp': out = np.exp(a)
    elif op == 'tanh': out = np.tanh(a)
    elif op == 'sigmoid': out = 1 / (1 + np.exp(-a))
    elif op == 'relu': out = np.maximum(a, 0)
    else: out = a / (1 + np.exp(-a))
    case = {'op': op, 'a_shape': [2, 3], 'a': v64(a),
            'out': v64(out), 'exact': True}
    if op == 'silu':
        # fdlibm exp may differ from NumPy's libm by one ULP; keep NumPy's
        # independent result bits and bound the propagated SiLU difference.
        case['max_ulps'] = 2
    cases.append(case)

a = rng.normal(size=(2, 3, 4))
for ax in range(3):
    cases.append({'op': 'sum_axis', 'a_shape': [2, 3, 4], 'a': v64(a),
                  'axis': ax, 'keepdims': 0, 'out': v64(a.sum(axis=ax)), 'tol': 1e-12})
cases.append({'op': 'mean_axis', 'a_shape': [2, 3, 4], 'a': v64(a), 'axis': 1,
              'keepdims': 1, 'out': v64(a.mean(axis=1, keepdims=True)), 'tol': 1e-12})
cases.append({'op': 'var_axis', 'a_shape': [2, 3, 4], 'a': v64(a), 'axis': 0,
              'keepdims': 0, 'out': v64(a.var(axis=0)), 'tol': 1e-12})
cases.append({'op': 'max_axis', 'a_shape': [2, 3, 4], 'a': v64(a), 'axis': 2,
              'keepdims': 0, 'out': v64(a.max(axis=2)), 'tol': 0})
cases.append({'op': 'argmax_axis', 'a_shape': [2, 3, 4], 'a': v64(a), 'axis': 2,
              'keepdims': 0, 'out': v64(a.argmax(axis=2).astype(np.float64)), 'tol': 0})
b2 = rng.normal(size=(2, 3))
cases.append({'op': 'cumsum', 'a_shape': [2, 3], 'a': v64(b2),
              'axis': 1, 'out': v64(b2.cumsum(axis=1)), 'tol': 1e-12})

for op, ash, bsh in [('matmul', (2, 3), (3, 4)),
                     ('matmul', (2, 3, 4), (2, 4, 5)),
                     ('matmul', (3,), (3,)),
                     ('matmul', (2, 3), (3,)),
                     ('matmul', (3,), (3, 2))]:
    a = rng.normal(size=ash); b = rng.normal(size=bsh)
    out = a @ b
    cases.append({'op': 'matmul', 'a_shape': list(ash), 'b_shape': list(bsh),
                  'a': v64(a), 'b': v64(b), 'out': v64(out),
                  'out_shape': list(out.shape), 'tol': 1e-12})
a32 = rng.normal(size=(4, 6)).astype(np.float32); b32 = rng.normal(size=(6, 5)).astype(np.float32)
cases.append({'op': 'matmul', 'a_shape': [4, 6], 'b_shape': [6, 5], 'a': vf32(a32),
              'b': vf32(b32), 'out': vf32(a32 @ b32), 'out_shape': [4, 5],
              'tol': 1e-5, 'dtype': 'f32'})

a = rng.normal(size=(2, 3)) * 3
sm = np.exp(a - a.max(axis=1, keepdims=True)); sm = sm / sm.sum(axis=1, keepdims=True)
cases.append({'op': 'softmax', 'a_shape': [2, 3], 'a': v64(a), 'axis': 1,
              'out': v64(sm), 'tol': 1e-12})
lse = a.max(axis=1, keepdims=True) + np.log(np.exp(a - a.max(axis=1, keepdims=True)).sum(axis=1, keepdims=True))
cases.append({'op': 'log_softmax', 'a_shape': [2, 3], 'a': v64(a), 'axis': 1,
              'out': v64(a - lse), 'tol': 1e-12})

va = np.arange(24.0).reshape(2, 3, 4)
views = [
    {'op': 'transpose', 'out': va.transpose(2, 1, 0), 'args': []},
    {'op': 'permute', 'out': va.transpose(1, 2, 0), 'args': [1, 2, 0]},
    {'op': 'slice', 'out': va[0:2, 1:3, 1:4], 'args': [[0, 1, 1], [2, 3, 4]]},
    {'op': 'reshape', 'out': va.reshape(4, 6), 'args': [4, 6]},
    {'op': 'reshape', 'out': va.reshape(24), 'args': [24]},
    {'op': 'unsqueeze', 'out': va[None, ...], 'args': [0]},
    {'op': 'unsqueeze', 'out': va[:, :, None, :], 'args': [2]},
    {'op': 'squeeze', 'out': va[:, 1:2, :].squeeze(), 'args': [], 'slice': [[0, 1, 0], [2, 2, 4]]},
    {'op': 'broadcast_to', 'out': np.broadcast_to(va[:, 0:1, :], (2, 3, 4)), 'args': [2, 3, 4], 'slice': [[0, 0, 0], [2, 1, 4]]},
    {'op': 'permute', 'out': va.transpose(2, 0, 1), 'args': [2, 0, 1]},
    {'op': 'slice', 'out': va[1:2, :, 0:2], 'args': [[1, 0, 0], [2, 3, 2]]},
    {'op': 'slice', 'out': va[:, 2:3, :], 'args': [[0, 2, 0], [2, 3, 4]]},
    {'op': 'reshape', 'out': va.reshape(2, 12), 'args': [2, 12]},
    {'op': 'broadcast_to', 'out': np.broadcast_to(va[0:1, 0:1, :], (2, 3, 4)), 'args': [2, 3, 4], 'slice': [[0, 0, 0], [1, 1, 4]]},
    {'op': 'squeeze', 'out': va[0:1, :, :].squeeze(), 'args': [], 'slice': [[0, 0, 0], [1, 3, 4]]},
]
for v in views:
    v['out_shape'] = list(v['out'].shape)
    v['out'] = v64(v['out'])

sa = va[:, 1:3, :]                      # (2,2,4) view, strided
sb = rng.normal(size=(4, 5))
cases.append({'op': 'matmul', 'a_shape': [2, 3, 4], 'b_shape': [4, 5],
              'a': v64(va), 'b': v64(sb),
              'a_view': {'slice': [[0, 1, 0], [2, 3, 4]]},
              'out': v64(sa @ sb), 'out_shape': list((sa @ sb).shape), 'tol': 1e-12})

for op in ('add', 'sub', 'mul'):
    ai = rng.integers(-100, 100, size=(2, 3))
    bi = rng.integers(-100, 100, size=(3,))
    out = {'add':np.add,'sub':np.subtract,'mul':np.multiply}[op](ai.astype(np.int64), bi.astype(np.int64))
    cases.append({'op': op, 'a_shape': [2, 3], 'b_shape': [3],
                  'a': v64(ai), 'b': v64(bi), 'out': v64(out),
                  'exact': True, 'dtype': 'i64'})

cases.append({'op': 'cast_sat', 'a_shape': [4], 'a': v64([300.0, -300.0, 1.7, -1.7]),
              'dtype': 'i8', 'out': v64([127, -128, 1, -1]), 'exact': True})

x = rng.normal(size=(1, 2, 5, 5)); w = rng.normal(size=(3, 2, 3, 3)); bb = rng.normal(size=3)
ho, wo = 5 - 3 + 1, 5 - 3 + 1
out = np.zeros((1, 3, ho, wo))
for c in range(3):
    for py in range(ho):
        for px in range(wo):
            out[0, c, py, px] = (x[0, :, py:py+3, px:px+3] * w[c]).sum() + bb[c]
cases.append({'op': 'conv2d', 'a_shape': [1, 2, 5, 5], 'b_shape': [3, 2, 3, 3],
              'a': v64(x), 'b': v64(w), 'bias': v64(bb),
              'out': v64(out), 'out_shape': [1, 3, ho, wo], 'tol': 1e-12})

x = rng.normal(size=(1, 2, 4, 4))
mp = x.reshape(1, 2, 2, 2, 2, 2).max(axis=(3, 5))
ap = x.reshape(1, 2, 2, 2, 2, 2).mean(axis=(3, 5))
cases.append({'op': 'maxpool2d', 'a_shape': [1, 2, 4, 4], 'a': v64(x), 'k': 2,
              'out': v64(mp), 'out_shape': [1, 2, 2, 2], 'tol': 0})
cases.append({'op': 'avgpool2d', 'a_shape': [1, 2, 4, 4], 'a': v64(x), 'k': 2,
              'out': v64(ap), 'out_shape': [1, 2, 2, 2], 'tol': 1e-12})

a = rng.normal(size=(2, 4))
mu = a.mean(axis=-1, keepdims=True); var = a.var(axis=-1, keepdims=True)
wg = rng.normal(size=4); bg = rng.normal(size=4)
cases.append({'op': 'layernorm', 'a_shape': [2, 4], 'a': v64(a),
              'weight': v64(wg), 'bias': v64(bg), 'eps': 1e-5, 'nd': 1,
              'out': v64((a - mu) / np.sqrt(var + 1e-5) * wg + bg), 'tol': 1e-12})

tab = rng.normal(size=(7, 3)); ids = np.array([[0, 3], [6, 1]])
cases.append({'op': 'embedding', 'a_shape': [7, 3], 'a': v64(tab),
              'ids': [0, 3, 6, 1], 'ids_shape': [2, 2],
              'out': v64(tab[ids]), 'out_shape': [2, 2, 3], 'tol': 0})
oh = np.zeros((2, 2, 5)); oh[0, 0, 0] = 1; oh[0, 1, 3] = 1; oh[1, 0, 4] = 1; oh[1, 1, 2] = 1
cases.append({'op': 'one_hot', 'ids': [0, 3, 4, 2], 'ids_shape': [2, 2], 'depth': 5,
              'out': v64(oh), 'out_shape': [2, 2, 5], 'tol': 0})

ca = rng.normal(size=(2, 3)); cb = rng.normal(size=(2, 3)); cc = (rng.normal(size=(2, 3)) > 0)
cases.append({'op': 'where', 'a_shape': [2, 3], 'b_shape': [2, 3],
              'a': v64(ca), 'b': v64(cb), 'cond': v64(cc.astype(np.float64)),
              'out': v64(np.where(cc, ca, cb)), 'tol': 0})
cases.append({'op': 'clip', 'a_shape': [2, 3], 'a': v64(ca), 'lo': -0.5, 'hi': 0.5,
              'out': v64(np.clip(ca, -0.5, 0.5)), 'tol': 0})
cases.append({'op': 'pow_s', 'a_shape': [2, 3], 'a': v64(np.abs(ca) + 0.1), 'scalar': 2.0,
              'out': v64(np.power(np.abs(ca) + 0.1, 2.0)), 'exact': True})

# rmsnorm / batchnorm / conv1d / depthwise
a = rng.normal(size=(2, 4))
wg = rng.normal(size=4)
rms = a / np.sqrt((a * a).mean(axis=-1, keepdims=True) + 1e-5) * wg
cases.append({'op': 'rmsnorm', 'a_shape': [2, 4], 'a': v64(a),
              'weight': v64(wg), 'eps': 1e-5,
              'out': v64(rms), 'tol': 1e-12})
x = rng.normal(size=(1, 2, 3, 2))
mu = x.mean(axis=(0, 2, 3), keepdims=True); var = x.var(axis=(0, 2, 3), keepdims=True)
gm = rng.normal(size=2); bt = rng.normal(size=2)
out = (x - mu) / np.sqrt(var + 1e-5) * gm.reshape(1, 2, 1, 1) + bt.reshape(1, 2, 1, 1)
cases.append({'op': 'batchnorm', 'a_shape': [1, 2, 3, 2], 'a': v64(x),
              'weight': v64(gm), 'bias': v64(bt), 'eps': 1e-5,
              'out': v64(out), 'out_shape': [1, 2, 3, 2], 'tol': 1e-12})
x = rng.normal(size=(1, 2, 7)); w = rng.normal(size=(3, 2, 3)); bb = rng.normal(size=3)
lo = 7 - 3 + 1
out = np.zeros((1, 3, lo))
for c in range(3):
    for p in range(lo):
        out[0, c, p] = (x[0, :, p:p+3] * w[c]).sum() + bb[c]
cases.append({'op': 'conv1d', 'a_shape': [1, 2, 7], 'b_shape': [3, 2, 3],
              'a': v64(x), 'b': v64(w), 'bias': v64(bb),
              'out': v64(out), 'out_shape': [1, 3, lo], 'tol': 1e-12})
x = rng.normal(size=(1, 2, 4, 4)); w = rng.normal(size=(2, 2, 2)); bb = rng.normal(size=2)
ho, wo = 3, 3
out = np.zeros((1, 2, ho, wo))
for c in range(2):
    for py in range(ho):
        for px in range(wo):
            out[0, c, py, px] = (x[0, c, py:py+2, px:px+2] * w[c]).sum() + bb[c]
cases.append({'op': 'conv2d_dw', 'a_shape': [1, 2, 4, 4], 'b_shape': [2, 2, 2],
              'a': v64(x), 'b': v64(w), 'bias': v64(bb),
              'out': v64(out), 'out_shape': [1, 2, ho, wo], 'tol': 1e-12})

xq = rng.normal(size=(8,))
cases.append({'op': 'q8_roundtrip', 'a_shape': [8], 'a': v64(xq), 'symmetric': 1,
              'out': v64(xq), 'step': float(np.abs(xq).max() / 127)})
cases.append({'op': 'q8_roundtrip', 'a_shape': [8], 'a': v64(xq), 'symmetric': 0,
              'out': v64(xq), 'step': float((xq.max() - xq.min()) / 255)})
cases.append({'op': 'q4_roundtrip', 'a_shape': [8], 'a': v64(xq),
              'out': v64(xq), 'step': float(np.abs(xq).max() / 7)})

fail_pairs = [((2, 3), (4,)), ((2, 3), (2, 4)), ((2, 2, 3), (2, 4))]

with open('tests/ml/oracle/tensorcore.json', 'w') as f:
    json.dump({'cases': cases, 'views': {'a_shape': [2, 3, 4], 'a': v64(va), 'views': views},
               'fail_pairs': [[list(x), list(y)] for x, y in fail_pairs]}, f)
print('wrote', len(cases), 'cases,', len(views), 'views')
