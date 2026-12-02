[All modules](index.md)

# anomaly -- Fides Documentation

`use anomaly;`

Anomaly detection on plant-floor sensor streams
(aiml-roadmap AI99): an isolation forest over the measured values that
the IEC 60870-5-104, Modbus, DNP3 and MQTT modules carry.

```
use anomaly;
val f: IsoForest = iforest_fit(x, n, dim, 100, 256, 8, 2024);
val thr: f64 = iforest_threshold(&f, normal, n_normal, 0.005);
val r: f64 = iforest_ratio(&f, x, 0);        // one sample, `dim` values
if anomaly_alarm(r, thr) { ... }              // the alarm path

```
The model. An isolation forest (Liu, Ting and Zhou 2008): `n_trees`
trees, each grown on `psi` samples drawn without replacement, splitting
on a feature picked at random at a point drawn uniformly between the
feature's min and max, down to depth `max_depth`. A sample's path length
in a tree is its leaf's depth plus c(size), the mean path length of an
unsuccessful search in a binary search tree of the leaf's size; the
ratio E[h(x)] / c(psi) is small for samples isolated in few splits. The
usual score is 2^-ratio; this module keeps the ratio (no exp or log):
`anomaly_alarm(ratio, threshold)` is ratio < threshold. Here c(n) =
2 H(n-1) - 2 (n-1) / n with H the harmonic number summed exactly in
order (the usual ln(n-1) + 0.5772... is an approximation of H). Every
step is +, -, *, / and comparisons on f64, and the random numbers come
from the module's own xorshift64* generator: the same data, seed and
parameters give the same bits on every backend and in the Python
reference (tests/ml/oracle/gen_anomaly.py follows this code step by
step).

Bounded time. Scoring a sample visits at most n_trees * (max_depth + 1)
nodes, allocates nothing and calls nothing through a value: iforest_ratio
and anomaly_alarm carry @grid-safe (no allocation, no recursion, no
unbounded loop, no indirect call, no blocking operation; safety-rules.md
and the IEC 61850 protection-path profile) and the decision itself is
@safety-critical.

The plant stream. plant_* functions turn the frames of one sample (an
IEC 104 I-frame with a M_ME_NC_1 short float, a Modbus/TCP read-holding
response, a DNP3 link frame with a class-0 response holding a g30v1
analog, an MQTT PUBLISH whose payload is a decimal integer) into a
PlantSample, and a sample into the feature vector the forest is grown
on (its five values).

## Contents

- [AnRng](#AnRng) (struct)
- [an_rng](#an_rng) (function)
- [an_next](#an_next) (function)
- [an_below](#an_below) (function)
- [an_unit](#an_unit) (function)
- [IsoForest](#IsoForest) (struct)
- [iforest_c](#iforest_c) (function)
- [iforest_fit](#iforest_fit) (function)
- [iforest_ratio](#iforest_ratio) (function)
- [anomaly_alarm](#anomaly_alarm) (function)
- [iforest_ratios](#iforest_ratios) (function)
- [iforest_threshold](#iforest_threshold) (function)
- [PlantSample](#PlantSample) (struct)
- [PLANT_DIM](#PLANT_DIM) (const)
- [PLANT_IOA_VOLTAGE](#PLANT_IOA_VOLTAGE) (const)
- [PLANT_COMMON_ADDR](#PLANT_COMMON_ADDR) (const)
- [PLANT_MODBUS_UNIT](#PLANT_MODBUS_UNIT) (const)
- [PLANT_DNP3_OUTSTATION](#PLANT_DNP3_OUTSTATION) (const)
- [PLANT_DNP3_MASTER](#PLANT_DNP3_MASTER) (const)
- [PLANT_MQTT_TOPIC](#PLANT_MQTT_TOPIC) (const)
- [plant_iec104_frame](#plant_iec104_frame) (function)
- [plant_modbus_request](#plant_modbus_request) (function)
- [plant_modbus_response](#plant_modbus_response) (function)
- [plant_dnp3_frame](#plant_dnp3_frame) (function)
- [plant_mqtt_frame](#plant_mqtt_frame) (function)
- [plant_decode](#plant_decode) (function)
- [plant_values](#plant_values) (function)
- [plant_features](#plant_features) (function)
- [anomaly_f1](#anomaly_f1) (function)

## AnRng

The generator: a 64-bit state (never 0).

```fides
pub struct AnRng {
```

**Fields:**

| Name | Type |
|------|------|
| `state` | `i64` |

*Defined at line 53*

---

## an_rng

```fides
pub fn an_rng(seed: i64) -> AnRng {
```

**Parameters:**

- `seed`: `i64`

**Returns:** `AnRng`

*Defined at line 57*

---

## an_next

```fides
pub fn an_next(r: &mut AnRng) -> i64 {
```

**Parameters:**

- `r`: `&mut AnRng`

**Returns:** `i64`

*Defined at line 71*

---

## an_below

A number in 0..m (m > 0): the top 53 bits modulo m.

```fides
pub fn an_below(r: &mut AnRng, m: i64) -> i64 {
```

**Parameters:**

- `r`: `&mut AnRng`
- `m`: `i64`

**Returns:** `i64`

*Defined at line 81*

---

## an_unit

A number in [0, 1): the top 53 bits times 2^-53.

```fides
pub fn an_unit(r: &mut AnRng) -> f64 {
```

**Parameters:**

- `r`: `&mut AnRng`

**Returns:** `f64`

*Defined at line 86*

---

## IsoForest

A grown forest. Nodes of every tree in flat arrays: `feat` the split
feature (-1: a leaf), `split` the point (go left when x < split),
`left`/`right` child nodes, `size` a leaf's sample count; `root` each
tree's first node; `c` the table c(0..psi).

```fides
pub struct IsoForest {
```

**Fields:**

| Name | Type |
|------|------|
| `n_trees` | `i64` |
| `psi` | `i64` |
| `max_depth` | `i64` |
| `dim` | `i64` |
| `feat` | `Vec<i64>` |
| `split` | `Vec<f64>` |
| `left` | `Vec<i64>` |
| `right` | `Vec<i64>` |
| `size` | `Vec<i64>` |
| `root` | `Vec<i64>` |
| `c` | `Vec<f64>` |

*Defined at line 96*

---

## iforest_c

c(n) = 2 H(n-1) - 2 (n-1) / n (0 for n < 2), the mean path length of
an unsuccessful search among n keys; H summed from 1 up.

```fides
pub fn iforest_c(n: i64) -> f64 {
```

**Parameters:**

- `n`: `i64`

**Returns:** `f64`

*Defined at line 112*

---

## iforest_fit

Grow a forest on the n samples of x (row-major, `dim` values each):
n_trees trees of psi samples each (psi <= n), depth at most max_depth,
from `seed`.

```fides
pub fn iforest_fit(x: Vec<f64>, n: i64, dim: i64, n_trees: i64, psi: i64, max_depth: i64, seed: i64) -> IsoForest {
```

**Parameters:**

- `x`: `Vec<f64>`
- `n`: `i64`
- `dim`: `i64`
- `n_trees`: `i64`
- `psi`: `i64`
- `max_depth`: `i64`
- `seed`: `i64`

**Returns:** `IsoForest`

*Defined at line 187*

---

## iforest_ratio

```fides
pub fn iforest_ratio(f: &IsoForest, x: &Vec<f64>, off: i64) -> f64 {
```

**Parameters:**

- `f`: `&IsoForest`
- `x`: `&Vec<f64>`
- `off`: `i64`

**Returns:** `f64`

*Defined at line 232*

---

## anomaly_alarm

```fides
pub fn anomaly_alarm(ratio: f64, threshold: f64) -> bool {
```

**Parameters:**

- `ratio`: `f64`
- `threshold`: `f64`

**Returns:** `bool`

*Defined at line 265*

---

## iforest_ratios

The ratios of n samples (row-major).

```fides
pub fn iforest_ratios(f: &IsoForest, x: Vec<f64>, n: i64) -> Vec<f64> {
```

**Parameters:**

- `f`: `&IsoForest`
- `x`: `Vec<f64>`
- `n`: `i64`

**Returns:** `Vec<f64>`

*Defined at line 270*

---

## iforest_threshold

The threshold that marks the fraction `q` of the n training samples
with the smallest ratios: their ratios sorted ascending, the one at
index floor(q * n) (a sample alarms when its ratio is below it).

```fides
pub fn iforest_threshold(f: &IsoForest, x: Vec<f64>, n: i64, q: f64) -> f64 {
```

**Parameters:**

- `f`: `&IsoForest`
- `x`: `Vec<f64>`
- `n`: `i64`
- `q`: `f64`

**Returns:** `f64`

*Defined at line 283*

---

## PlantSample

One sample of the line: the feeder voltage (kV, from IEC 104), the
motor temperature (degrees C) and the pump pressure (bar, from two
Modbus holding registers in tenths and hundredths), the flow (L/min,
a DNP3 analog input) and the vibration (g, an MQTT payload in
thousandths). `ok` false when a frame did not decode (`error` says
which).

```fides
pub struct PlantSample {
```

**Fields:**

| Name | Type |
|------|------|
| `ok` | `bool` |
| `error` | `str` |
| `volts_bits` | `i64` |
| `kv` | `f64` |
| `temp_reg` | `i64` |
| `press_reg` | `i64` |
| `flow` | `i64` |
| `vib_milli` | `i64` |

*Defined at line 312*

---

## PLANT_DIM

The number of features of plant_features.

```fides
pub const PLANT_DIM: i64 = 5;
```

*Defined at line 324*

---

## PLANT_IOA_VOLTAGE

```fides
pub const PLANT_IOA_VOLTAGE: i64 = 4001;
```

*Defined at line 325*

---

## PLANT_COMMON_ADDR

```fides
pub const PLANT_COMMON_ADDR: i64 = 7;
```

*Defined at line 326*

---

## PLANT_MODBUS_UNIT

```fides
pub const PLANT_MODBUS_UNIT: i64 = 17;
```

*Defined at line 327*

---

## PLANT_DNP3_OUTSTATION

```fides
pub const PLANT_DNP3_OUTSTATION: i64 = 10;
```

*Defined at line 328*

---

## PLANT_DNP3_MASTER

```fides
pub const PLANT_DNP3_MASTER: i64 = 1;
```

*Defined at line 329*

---

## PLANT_MQTT_TOPIC

```fides
pub const PLANT_MQTT_TOPIC: str = "plant/line1/pump/vibration";
```

*Defined at line 330*

---

## plant_iec104_frame

The IEC 104 I-frame (N(S) ns) with the voltage as a M_ME_NC_1 short float
(spontaneous, cause 3).

```fides
pub fn plant_iec104_frame(ns: i64, kv: f64) -> Vec<i64> {
```

**Parameters:**

- `ns`: `i64`
- `kv`: `f64`

**Returns:** `Vec<i64>`

*Defined at line 335*

---

## plant_modbus_request

The Modbus/TCP request that reads holding registers 0 and 1.

```fides
pub fn plant_modbus_request(tid: i64) -> Vec<i64> {
```

**Parameters:**

- `tid`: `i64`

**Returns:** `Vec<i64>`

*Defined at line 341*

---

## plant_modbus_response

The server's answer to plant_modbus_request with temp_reg and press_reg
in registers 0 and 1 (modbus_server_tcp on a register map).

```fides
pub fn plant_modbus_response(tid: i64, temp_reg: i64, press_reg: i64) -> Vec<i64> {
```

**Parameters:**

- `tid`: `i64`
- `temp_reg`: `i64`
- `press_reg`: `i64`

**Returns:** `Vec<i64>`

*Defined at line 347*

---

## plant_dnp3_frame

The DNP3 link frame of an outstation's class-0 response (sequence seq)
holding the flow as analog input 0 (g30v1).

```fides
pub fn plant_dnp3_frame(seq: i64, flow: i64) -> Vec<i64> {
```

**Parameters:**

- `seq`: `i64`
- `flow`: `i64`

**Returns:** `Vec<i64>`

*Defined at line 356*

---

## plant_mqtt_frame

The MQTT 3.1.1 PUBLISH (QoS 0) of the vibration in thousandths of g as
decimal digits.

```fides
pub fn plant_mqtt_frame(vib_milli: i64) -> Vec<i64> {
```

**Parameters:**

- `vib_milli`: `i64`

**Returns:** `Vec<i64>`

*Defined at line 366*

---

## plant_decode

Decode the five frames of one sample.

```fides
pub fn plant_decode(iec: &Vec<i64>, mb_req: &Vec<i64>, mb_resp: &Vec<i64>, dnp: &Vec<i64>, mq: &Vec<i64>) -> PlantSample {
```

**Parameters:**

- `iec`: `&Vec<i64>`
- `mb_req`: `&Vec<i64>`
- `mb_resp`: `&Vec<i64>`
- `dnp`: `&Vec<i64>`
- `mq`: `&Vec<i64>`

**Returns:** `PlantSample`

*Defined at line 460*

---

## plant_values

The five engineering values of a sample: kV, degrees C, bar, L/min, g.

```fides
pub fn plant_values(s: &PlantSample) -> Vec<f64> {
```

**Parameters:**

- `s`: `&PlantSample`

**Returns:** `Vec<f64>`

*Defined at line 479*

---

## plant_features

Append the PLANT_DIM features of a sample to out: its five values
(kV, degrees C, bar, L/min, g). (Their changes since the sample before
were tried as five more features: they lowered the F1 on the recorded
stream, tests/ml/oracle/gen_anomaly.py.)

```fides
pub fn plant_features(out: &mut Vec<f64>, cur: &PlantSample) {
```

**Parameters:**

- `out`: `&mut Vec<f64>`
- `cur`: `&PlantSample`

*Defined at line 493*

---

## anomaly_f1

F1 of the flags against the labels (1 = anomaly): 2 TP / (2 TP + FP +
FN), 0 when there is nothing to find and nothing flagged.

```fides
pub fn anomaly_f1(flags: Vec<i64>, labels: Vec<i64>) -> f64 {
```

**Parameters:**

- `flags`: `Vec<i64>`
- `labels`: `Vec<i64>`

**Returns:** `f64`

*Defined at line 504*

---

*Generated by [scribe](https://fid-lang.org) -- Fides documentation generator*
