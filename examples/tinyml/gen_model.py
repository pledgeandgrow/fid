"""Train the keyword-spotting model of examples/tinyml, quantize it to int8
and write the Fides programs that run it (aiml-roadmap AI97).

The model has the shape of a keyword-spotting network on MFCC features:

    input   49 x 10      49 frames of 10 MFCC coefficients (int8)
    conv    1-D over time, kernel 3, stride 2, 8 channels, ReLU -> 24 x 8
    dense   192 -> 16, ReLU
    dense   16 -> 4      the scores of "yes", "no", "up", "down"

The data is synthetic: each class is a smooth time-frequency template (a
bump moving across the coefficients), shifted in time by a few frames and
with Gaussian noise added. It is trained in numpy (full batch, Adam) from a
fixed seed, so the same files come out on every run with the same numpy.

Quantization follows TFLite's int8 scheme: activations asymmetric per
tensor (scale, zero point), weights symmetric per tensor (zero point 0),
biases int32 at scale s_in * s_w, accumulation in int32, requantization by
MultiplyByQuantizedMultiplier (gemmlowp SaturatingRoundingDoublingHighMul
then RoundingDivideByPOT, the arithmetic of stdlib/tflite.fd's tfl_srdhm,
tfl_rdbp and tfl_mbqm). This script carries an integer reference of the
same arithmetic; the Expected block of the generated programs is its
output, so `fid run` of the test must print exactly those numbers.

The weights and test inputs go into static arrays, 7 int8 values packed per
i64 word (56 bits: every word is a non-negative literal). Activations live
in fixed global arrays; the program allocates nothing.

Written files:
    examples/tinyml/kws_cnn.fd                 the program (emit --bare, Cortex-M)
    tests/bootstrap/test_ai97_tinyml_host.fd   the same program as a host test

Usage (from the repository root; needs numpy):
    python examples/tinyml/gen_model.py
"""

import math
import os
import sys

import numpy as np

T, C = 49, 10            # frames, coefficients
K, STRIDE, CH = 3, 2, 8  # conv kernel, stride, channels
TO = (T - K) // STRIDE + 1  # 24 output frames
H = 16                   # hidden units
NCLS = 4
NAMES = ["yes", "no", "up", "down"]
PACK = 7                 # int8 values per i64 word
N_EMBED = 6              # test inputs embedded in the program

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


# ─── Data ────────────────────────────────────────────────────────────────

def templates(rng):
    """One 49x10 template per class: a Gaussian bump whose coefficient
    centre moves linearly over time, plus a class-specific energy contour."""
    t = np.arange(T)[:, None]
    c = np.arange(C)[None, :]
    out = []
    for k in range(NCLS):
        c0, c1 = rng.uniform(0, C - 1, size=2)
        t0 = rng.uniform(12, 20)
        dur = rng.uniform(14, 24)
        centre = c0 + (c1 - c0) * np.clip((t - t0) / dur, 0, 1)
        on = np.exp(-((t - (t0 + dur / 2)) / (dur / 2)) ** 4)
        bump = np.exp(-((c - centre) ** 2) / 2.0) * on
        out.append(2.0 * bump - 0.5 * on)
    return np.array(out)


def sample(rng, tmpl, n):
    xs = np.zeros((n, T, C))
    ys = rng.integers(0, NCLS, size=n)
    for i in range(n):
        shift = rng.integers(-4, 5)
        xs[i] = np.roll(tmpl[ys[i]], shift, axis=0) * rng.uniform(0.7, 1.3)
        xs[i] += rng.normal(0, 0.45, size=(T, C))
    return xs, ys


def patches(x):
    """im2col of the conv: (N, TO, K*C), patch index k*C + c."""
    n = x.shape[0]
    p = np.zeros((n, TO, K * C))
    for t in range(TO):
        p[:, t, :] = x[:, STRIDE * t:STRIDE * t + K, :].reshape(n, K * C)
    return p


# ─── Float model and training ────────────────────────────────────────────

def forward(params, x):
    wc, bc, w2, b2, w3, b3 = params
    p = patches(x)
    z1 = p @ wc + bc                       # (N, TO, CH)
    a1 = np.maximum(z1, 0)
    f = a1.reshape(len(x), TO * CH)        # index t*CH + o
    z2 = f @ w2 + b2
    a2 = np.maximum(z2, 0)
    z3 = a2 @ w3 + b3
    return p, z1, a1, f, z2, a2, z3


def train(rng, x, y, steps=600, lr=0.01):
    params = [
        rng.normal(0, 1 / math.sqrt(K * C), size=(K * C, CH)), np.zeros(CH),
        rng.normal(0, 1 / math.sqrt(TO * CH), size=(TO * CH, H)), np.zeros(H),
        rng.normal(0, 1 / math.sqrt(H), size=(H, NCLS)), np.zeros(NCLS),
    ]
    m = [np.zeros_like(q) for q in params]
    v = [np.zeros_like(q) for q in params]
    n = len(x)
    onehot = np.eye(NCLS)[y]
    for step in range(1, steps + 1):
        p, z1, a1, f, z2, a2, z3 = forward(params, x)
        e = np.exp(z3 - z3.max(axis=1, keepdims=True))
        prob = e / e.sum(axis=1, keepdims=True)
        d3 = (prob - onehot) / n
        g_w3 = a2.T @ d3
        g_b3 = d3.sum(0)
        d2 = (d3 @ params[4].T) * (z2 > 0)
        g_w2 = f.T @ d2
        g_b2 = d2.sum(0)
        d1 = (d2 @ params[2].T).reshape(n, TO, CH) * (z1 > 0)
        g_wc = np.einsum('ntk,nto->ko', p, d1)
        g_bc = d1.sum((0, 1))
        grads = [g_wc, g_bc, g_w2, g_b2, g_w3, g_b3]
        for i, g in enumerate(grads):
            m[i] = 0.9 * m[i] + 0.1 * g
            v[i] = 0.999 * v[i] + 0.001 * g * g
            mh = m[i] / (1 - 0.9 ** step)
            vh = v[i] / (1 - 0.999 ** step)
            params[i] = params[i] - lr * mh / (np.sqrt(vh) + 1e-8)
    return params


# ─── Quantization (TFLite int8) ──────────────────────────────────────────

def act_qparams(lo, hi):
    lo, hi = min(lo, 0.0), max(hi, 0.0)
    scale = (hi - lo) / 255.0
    zp = int(round(-128 - lo / scale))
    return scale, max(-128, min(127, zp))


def quantize(x, scale, zp):
    return np.clip(np.round(x / scale) + zp, -128, 127).astype(np.int64)


def weight_q(w):
    scale = float(np.abs(w).max()) / 127.0
    return np.clip(np.round(w / scale), -127, 127).astype(np.int64), scale


def quantize_multiplier(mult):
    """TFLite QuantizeMultiplier: mult = qm * 2^(shift - 31), qm in Q0.31."""
    if mult == 0.0:
        return 0, 0
    q, shift = math.frexp(mult)
    qm = int(math.floor(q * (1 << 31) + 0.5))
    if qm == (1 << 31):
        qm //= 2
        shift += 1
    return qm, shift


# The integer reference: the same arithmetic as the Fides program

def wrap32(v):
    w = v & 0xFFFFFFFF
    return w - (1 << 32) if w >= (1 << 31) else w


def div_pot(v, k):
    return v >> k if v >= 0 else -((-v) >> k)


def srdhm(a, b):
    if a == b and a == -(1 << 31):
        return (1 << 31) - 1
    ab = a * b
    nudge = (1 << 30) if ab >= 0 else 1 - (1 << 30)
    return wrap32(div_pot(ab + nudge, 31))


def rdbp(v, e):
    mask = (1 << e) - 1
    rem = v & mask
    threshold = (mask >> 1) + (1 if v < 0 else 0)
    r = v >> e
    return r + 1 if rem > threshold else r


def mbqm(x, qm, shift):
    ls = shift if shift > 0 else 0
    rs = 0 if shift > 0 else -shift
    return rdbp(srdhm(wrap32(x * (1 << ls)), qm), rs)


def requant(acc, qm, shift, zp, lo):
    v = mbqm(acc, qm, shift) + zp
    return max(lo, min(127, v))


def int8_infer(q, xq):
    """xq: 490 int8 values (index t*C + c). Returns the 4 int8 scores."""
    a1 = [0] * (TO * CH)
    for t in range(TO):
        for o in range(CH):
            acc = q['b1'][o]
            for k in range(K):
                for c in range(C):
                    acc += (xq[(STRIDE * t + k) * C + c] - q['zp_in']) * q['w1'][o * K * C + k * C + c]
            a1[t * CH + o] = requant(acc, q['m1'][0], q['m1'][1], q['zp_a1'], max(-128, q['zp_a1']))
    a2 = [0] * H
    for o in range(H):
        acc = q['b2'][o]
        for i in range(TO * CH):
            acc += (a1[i] - q['zp_a1']) * q['w2'][o * TO * CH + i]
        a2[o] = requant(acc, q['m2'][0], q['m2'][1], q['zp_a2'], max(-128, q['zp_a2']))
    out = [0] * NCLS
    for o in range(NCLS):
        acc = q['b3'][o]
        for i in range(H):
            acc += (a2[i] - q['zp_a2']) * q['w3'][o * H + i]
        out[o] = requant(acc, q['m3'][0], q['m3'][1], q['zp_out'], -128)
    return out


def argmax(v):
    best = 0
    for i in range(1, len(v)):
        if v[i] > v[best]:
            best = i
    return best


# ─── Writing the Fides program ───────────────────────────────────────────

def pack(vals):
    words = []
    for i in range(0, len(vals), PACK):
        w = 0
        for k, b in enumerate(vals[i:i + PACK]):
            w |= (int(b) & 255) << (8 * k)
        words.append(w)
    return words


def arr(name, vals, comment, per_line=6):
    lines = ["// " + comment, "var %s: [i64; %d] = [" % (name, len(vals))]
    for i in range(0, len(vals), per_line):
        chunk = ", ".join(str(int(v)) for v in vals[i:i + per_line])
        last = i + per_line >= len(vals)
        lines.append("    " + chunk + ("" if last else ","))
    lines.append("];")
    return "\n".join(lines)


PROGRAM = r'''
// The packed int8 value k (0..6) of a word.
fn kws_i8(w: i64, k: i64) -> i64 {
    val b: i64 = (w >> (8 * k)) & 255;
    if b >= 128 {
        return b - 256;
    }
    return b;
}

fn kws_w1(i: i64) -> i64 {
    return kws_i8(KWS_W1[i / 7], i % 7);
}

fn kws_w2(i: i64) -> i64 {
    return kws_i8(KWS_W2[i / 7], i % 7);
}

fn kws_w3(i: i64) -> i64 {
    return kws_i8(KWS_W3[i / 7], i % 7);
}

fn kws_x(i: i64) -> i64 {
    return kws_i8(KWS_X[i / 7], i % 7);
}

// ─── Fixed-point arithmetic (as stdlib/tflite.fd, copied: no imports) ───

// The int32 that the low 32 bits of v make.
@wrapping
fn kws_wrap32(v: i64) -> i64 {
    val w: i64 = v & 4294967295;
    if w >= 2147483648 {
        return w - 4294967296;
    }
    return w;
}

// C++ integer division by 2^k (truncation toward zero).
fn kws_div_pot(v: i64, k: i64) -> i64 {
    if v >= 0 {
        return v >> k;
    }
    return 0 - ((0 - v) >> k);
}

// gemmlowp SaturatingRoundingDoublingHighMul on int32 values.
fn kws_srdhm(a: i64, b: i64) -> i64 {
    if a == b && a == -2147483648 {
        return 2147483647;
    }
    val ab: i64 = a * b;
    var nudge: i64 = 1073741824;
    if ab < 0 {
        nudge = 1 - 1073741824;
    }
    return kws_wrap32(kws_div_pot(ab + nudge, 31));
}

// gemmlowp RoundingDivideByPOT on an int32 value (0 <= e <= 31).
fn kws_rdbp(v: i64, e: i64) -> i64 {
    val mask: i64 = (1 << e) - 1;
    val rem: i64 = v & mask;
    var threshold: i64 = mask >> 1;
    if v < 0 {
        threshold = threshold + 1;
    }
    var r: i64 = v >> e;
    if rem > threshold {
        r = r + 1;
    }
    return r;
}

// TFLite MultiplyByQuantizedMultiplier (double rounding).
fn kws_mbqm(x: i64, qm: i64, shift: i64) -> i64 {
    var ls: i64 = 0;
    var rs: i64 = 0;
    if shift > 0 {
        ls = shift;
    } else {
        rs = 0 - shift;
    }
    return kws_rdbp(kws_srdhm(kws_wrap32(x * (1 << ls)), qm), rs);
}

// An int32 accumulator to the output's int8: scale, add the zero point,
// clamp to [lo, 127] (lo = the zero point for a fused ReLU).
fn kws_requant(acc: i64, qm: i64, shift: i64, zp: i64, lo: i64) -> i64 {
    var v: i64 = kws_mbqm(acc, qm, shift) + zp;
    if v < lo {
        v = lo;
    }
    if v > 127 {
        v = 127;
    }
    return v;
}

// ─── Layers (static buffers only) ───────────────────────────────────────

// Test input s into KWS_IN.
fn kws_load(s: i64) {
    var i: i64 = 0;
    while i < @N_IN@ {
        KWS_IN[i] = kws_x(s * @N_IN@ + i);
        i = i + 1;
    }
}

// Conv1D over time: kernel @K@, stride @STRIDE@, @CH@ channels, ReLU.
// KWS_A1[t * @CH@ + o]; weight (o, k, c) at o * @KC@ + k * @C@ + c.
fn kws_conv() {
    var t: i64 = 0;
    while t < @TO@ {
        var o: i64 = 0;
        while o < @CH@ {
            var acc: i64 = KWS_B1[o];
            var k: i64 = 0;
            while k < @K@ {
                val row: i64 = (@STRIDE@ * t + k) * @C@;
                var c: i64 = 0;
                while c < @C@ {
                    acc = acc + (KWS_IN[row + c] - (@ZP_IN@)) * kws_w1(o * @KC@ + k * @C@ + c);
                    c = c + 1;
                }
                k = k + 1;
            }
            KWS_A1[t * @CH@ + o] = kws_requant(acc, @M1@, @S1@, @ZP_A1@, @LO_A1@);
            o = o + 1;
        }
        t = t + 1;
    }
}

// Dense @F@ -> @H@, ReLU; weight (o, i) at o * @F@ + i.
fn kws_fc1() {
    var o: i64 = 0;
    while o < @H@ {
        var acc: i64 = KWS_B2[o];
        var i: i64 = 0;
        while i < @F@ {
            acc = acc + (KWS_A1[i] - (@ZP_A1@)) * kws_w2(o * @F@ + i);
            i = i + 1;
        }
        KWS_A2[o] = kws_requant(acc, @M2@, @S2@, @ZP_A2@, @LO_A2@);
        o = o + 1;
    }
}

// Dense @H@ -> @NCLS@, the int8 scores; weight (o, i) at o * @H@ + i.
fn kws_fc2() {
    var o: i64 = 0;
    while o < @NCLS@ {
        var acc: i64 = KWS_B3[o];
        var i: i64 = 0;
        while i < @H@ {
            acc = acc + (KWS_A2[i] - (@ZP_A2@)) * kws_w3(o * @H@ + i);
            i = i + 1;
        }
        KWS_OUT[o] = kws_requant(acc, @M3@, @S3@, @ZP_OUT@, -128);
        o = o + 1;
    }
}

fn kws_argmax() -> i64 {
    var best: i64 = 0;
    var i: i64 = 1;
    while i < @NCLS@ {
        if KWS_OUT[i] > KWS_OUT[best] {
            best = i;
        }
        i = i + 1;
    }
    return best;
}

fn kws_print_name(k: i64) {
    if k == 0 {
        print("yes");
    }
    if k == 1 {
        print("no");
    }
    if k == 2 {
        print("up");
    }
    if k == 3 {
        print("down");
    }
}

// Classify test input s and print its class and the int8 scores.
fn kws_classify(s: i64) -> i64 {
    kws_load(s);
    kws_conv();
    kws_fc1();
    kws_fc2();
    val k: i64 = kws_argmax();
    print("sample ");
    print(s);
    print(" label ");
    print(KWS_LABEL[s]);
    print(" class ");
    print(k);
    print(" ");
    kws_print_name(k);
    print(" scores");
    var j: i64 = 0;
    while j < @NCLS@ {
        print(" ");
        print(KWS_OUT[j]);
        j = j + 1;
    }
    print("\n");
    return k;
}

fn main() -> i64 {
    print("kws int8: @T@x@C@ -> conv @TO@x@CH@ -> @H@ -> @NCLS@\n");
    var hits: i64 = 0;
    var s: i64 = 0;
    while s < @NS@ {
        if kws_classify(s) == KWS_LABEL[s] {
            hits = hits + 1;
        }
        s = s + 1;
    }
    print("correct ");
    print(hits);
    print(" of ");
    print(@NS@);
    print("\n");
    return 0;
}
'''


def main():
    rng = np.random.default_rng(97)
    tmpl = templates(rng)
    xtr, ytr = sample(rng, tmpl, 800)
    xte, yte = sample(rng, tmpl, 400)
    params = train(rng, xtr, ytr)
    wc, bc, w2, b2, w3, b3 = params

    # Calibration ranges on the training set
    _, _, a1, _, _, a2, z3 = forward(params, xtr)
    s_in, zp_in = act_qparams(float(xtr.min()), float(xtr.max()))
    s_a1, zp_a1 = act_qparams(0.0, float(a1.max()))
    s_a2, zp_a2 = act_qparams(0.0, float(a2.max()))
    s_out, zp_out = act_qparams(float(z3.min()), float(z3.max()))

    w1q, s_w1 = weight_q(wc.T)          # (CH, K*C): index o*30 + k*10 + c
    w2q, s_w2 = weight_q(w2.T)          # (H, TO*CH)
    w3q, s_w3 = weight_q(w3.T)          # (NCLS, H)
    q = {
        'zp_in': zp_in, 'zp_a1': zp_a1, 'zp_a2': zp_a2, 'zp_out': zp_out,
        'w1': [int(v) for v in w1q.reshape(-1)],
        'w2': [int(v) for v in w2q.reshape(-1)],
        'w3': [int(v) for v in w3q.reshape(-1)],
        'b1': [int(v) for v in np.round(bc / (s_in * s_w1))],
        'b2': [int(v) for v in np.round(b2 / (s_a1 * s_w2))],
        'b3': [int(v) for v in np.round(b3 / (s_a2 * s_w3))],
        'm1': quantize_multiplier(s_in * s_w1 / s_a1),
        'm2': quantize_multiplier(s_a1 * s_w2 / s_a2),
        'm3': quantize_multiplier(s_a2 * s_w3 / s_out),
    }

    # Accuracy of the float model and of the int8 reference on held-out data
    zf = forward(params, xte)[6]
    float_pred = zf.argmax(1)
    xq_all = quantize(xte, s_in, zp_in).reshape(len(xte), T * C)
    int_out = [int8_infer(q, list(r)) for r in xq_all]
    int_pred = np.array([argmax(o) for o in int_out])
    deq = (np.array(int_out) - zp_out) * s_out
    err = np.abs(deq - zf).max()
    acc_f = float((float_pred == yte).mean())
    acc_q = float((int_pred == yte).mean())
    agree = float((float_pred == int_pred).mean())

    # The embedded test inputs: the first held-out sample of each class,
    # then the next held-out samples not yet taken, N_EMBED in all
    pick = [int(np.nonzero(yte == k)[0][0]) for k in range(NCLS)]
    for i in range(len(yte)):
        if len(pick) == N_EMBED:
            break
        if i not in pick:
            pick.append(i)
    emb_x = xq_all[pick]
    emb_y = [int(yte[i]) for i in pick]
    expected = ["kws int8: %dx%d -> conv %dx%d -> %d -> %d" % (T, C, TO, CH, H, NCLS)]
    float_lines = []
    hits = 0
    for s in range(N_EMBED):
        out = int_out[pick[s]]
        k = argmax(out)
        hits += int(k == emb_y[s])
        expected.append("sample %d label %d class %d %s scores %s" % (
            s, emb_y[s], k, NAMES[k], " ".join(str(v) for v in out)))
        float_lines.append("//   sample %d: float %s, int8 dequantized %s" % (
            s, " ".join("%.3f" % v for v in zf[pick[s]]),
            " ".join("%.3f" % v for v in deq[pick[s]])))
    expected.append("correct %d of %d" % (hits, N_EMBED))

    w1p, w2p, w3p, xp = pack(q['w1']), pack(q['w2']), pack(q['w3']), pack(emb_x.reshape(-1))
    flash_words = len(w1p) + len(w2p) + len(w3p) + CH + H + NCLS
    flash_inputs = len(xp) + N_EMBED
    ram_words = T * C + TO * CH + H + NCLS
    n_weights = len(q['w1']) + len(q['w2']) + len(q['w3'])
    n_bias = CH + H + NCLS

    subs = {
        'T': T, 'C': C, 'K': K, 'STRIDE': STRIDE, 'CH': CH, 'TO': TO, 'H': H,
        'NCLS': NCLS, 'KC': K * C, 'F': TO * CH, 'N_IN': T * C, 'NS': N_EMBED,
        'ZP_IN': zp_in, 'ZP_A1': zp_a1, 'ZP_A2': zp_a2, 'ZP_OUT': zp_out,
        'LO_A1': max(-128, zp_a1), 'LO_A2': max(-128, zp_a2),
        'M1': q['m1'][0], 'S1': q['m1'][1], 'M2': q['m2'][0], 'S2': q['m2'][1],
        'M3': q['m3'][0], 'S3': q['m3'][1],
    }
    body = PROGRAM
    for key, val in subs.items():
        body = body.replace('@%s@' % key, str(val))

    arrays = "\n\n".join([
        arr("KWS_W1", w1p, "Conv weights, %d int8 (o, k, c), packed %d per word" % (len(q['w1']), PACK)),
        arr("KWS_B1", q['b1'], "Conv biases, int32 at scale s_in * s_w1"),
        arr("KWS_W2", w2p, "Dense 1 weights, %d int8 (o, i), packed" % len(q['w2'])),
        arr("KWS_B2", q['b2'], "Dense 1 biases, int32"),
        arr("KWS_W3", w3p, "Dense 2 weights, %d int8 (o, i), packed" % len(q['w3'])),
        arr("KWS_B3", q['b3'], "Dense 2 biases, int32"),
        arr("KWS_X", xp, "%d test inputs of %dx%d int8 (t * %d + c), packed" % (N_EMBED, T, C, C)),
        arr("KWS_LABEL", emb_y, "Their true classes"),
        arr("KWS_IN", [0] * (T * C), "Activation buffers (RAM): the input", per_line=20),
        arr("KWS_A1", [0] * (TO * CH), "The conv output, t * %d + o" % CH, per_line=20),
        arr("KWS_A2", [0] * H, "The hidden layer", per_line=20),
        arr("KWS_OUT", [0] * NCLS, "The int8 scores", per_line=20),
    ])

    stats = [
        "// Quantization (TFLite int8): input scale %.6f zp %d; conv out scale %.6f zp %d;" % (s_in, zp_in, s_a1, zp_a1),
        "// hidden scale %.6f zp %d; scores scale %.6f zp %d. Multipliers (qm, shift):" % (s_a2, zp_a2, s_out, zp_out),
        "// conv %s, dense1 %s, dense2 %s." % (q['m1'], q['m2'], q['m3']),
        "//",
        "// On %d held-out synthetic samples: float accuracy %.3f, int8 accuracy %.3f," % (len(xte), acc_f, acc_q),
        "// float and int8 classes agree on %.3f; the largest score error of the" % agree,
        "// int8 model (dequantized) against the float one is %.3f (one score step %.3f)." % (err, s_out),
        "// The embedded samples, float scores and dequantized int8 scores:",
    ] + float_lines + [
        "//",
        "// Memory, as this program stores it (every array element is an i64 word):",
        "//   flash: %d int8 weights in %d words + %d int32 biases = %d bytes;" % (
            n_weights, len(w1p) + len(w2p) + len(w3p), n_bias, 8 * flash_words),
        "//          test inputs %d bytes (the samples a device would get from its" % (8 * flash_inputs),
        "//          microphone front end instead)",
        "//   RAM:   activation buffers %d words = %d bytes (input %d, conv %d," % (
            ram_words, 8 * ram_words, T * C, TO * CH),
        "//          hidden %d, scores %d values); the stack holds a few scalars." % (H, NCLS),
        "//   With int8 arrays (1 byte per value, int32 biases) the same model is",
        "//   %d bytes of weights and biases and %d bytes of activations." % (
            n_weights + 4 * n_bias, ram_words),
        "//   Budget (aiml-roadmap AI97): 256 KB of RAM, a Cortex-M4 class part.",
    ]

    exp_block = ["// Expected output:"] + ["// " + line for line in expected]

    head_prog = [
        "// aiml-roadmap AI97: keyword spotting with int8 weights and no operating",
        "// system. Generated by examples/tinyml/gen_model.py: do not edit by hand.",
        "//",
        "// A 1-D CNN on %dx%d MFCC-shaped input: conv (kernel %d, stride %d, %d" % (T, C, K, STRIDE, CH),
        "// channels, ReLU) -> dense %d ReLU -> dense %d (yes, no, up, down)." % (H, NCLS),
        "// int8 weights, int32 accumulation, TFLite requantization; static arrays",
        "// only: no Vec, no string building, no allocation, no imports (an",
        "// `emit --bare` image has no core library). Printing is print() of",
        "// literals and integers, which COM1 (x86 --bare) and the UART",
        "// (--target thumbv7m-none) carry.",
        "//",
        "//   fid emit examples/tinyml/kws_cnn.fd --bare -o kws.bin",
        "//   fid emit examples/tinyml/kws_cnn.fd --target thumbv7m-none -o kws.elf",
        "//   fid run  examples/tinyml/kws_cnn.fd",
        "//",
        "// The host test tests/bootstrap/test_ai97_tinyml_host.fd is this program",
        "// with the same Expected block (the integer reference of gen_model.py).",
        "//",
    ]
    head_test = [
        "// aiml-roadmap AI97: the int8 keyword-spotting model of",
        "// examples/tinyml/kws_cnn.fd on the host. Generated by",
        "// examples/tinyml/gen_model.py with the example (the same model code and",
        "// arrays): the Expected block is the script's integer reference, so",
        "// every score must match it exactly.",
        "//",
    ]
    tail = "\n".join(stats + exp_block) + "\n\n" + arrays + "\n" + body

    with open(os.path.join(ROOT, "examples", "tinyml", "kws_cnn.fd"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(head_prog) + "\n" + tail)
    with open(os.path.join(ROOT, "tests", "bootstrap", "test_ai97_tinyml_host.fd"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(head_test) + "\n" + tail)

    print("float acc %.3f, int8 acc %.3f, agree %.3f, max err %.3f (step %.3f)" % (acc_f, acc_q, agree, err, s_out))
    print("flash %d bytes (+%d inputs), RAM %d bytes" % (8 * flash_words, 8 * flash_inputs, 8 * ram_words))
    for line in expected:
        print(line)


if __name__ == "__main__":
    sys.exit(main())
