[All modules](index.md)

# sampling -- Fides Documentation

`use sampling;` — token sampling and structured output (aiml-roadmap
AI39).

## Processors (Hugging Face's, in f64)

| Function | HF |
|---|---|
| `sampling_temperature` | `TemperatureLogitsWarper` |
| `sampling_top_k(logits, k, min_keep)` | `TopKLogitsWarper` (ties with the k-th kept) |
| `sampling_top_p(logits, p, min_keep)` | `TopPLogitsWarper` |
| `sampling_min_p(logits, p, min_keep)` | `MinPLogitsWarper` |
| `sampling_repetition_penalty` | `RepetitionPenaltyLogitsProcessor` |
| `sampling_frequency_presence` | OpenAI's frequency / presence penalties (as vLLM applies them) |
| `sampling_logit_bias` | `SequenceBiasLogitsProcessor` for one-token sequences |

A removed token's logit is `-inf`. `sampling_process(cfg, logits,
history)` applies a `SamplingConfig` in HF's order (penalties, bias,
temperature, top-k, top-p, min-p). `Sampler` (`sampler_new`,
`sampler_next`) draws with nn_init.fd's counter-based stream: the same
tokens on every backend, and from a saved state; temperature 0 is greedy.

## Also

Stop strings (`sampling_find_stop`, `sampling_cut_at_stop`) and stop tokens
(`sampling_is_stop_token`); beam search (`beam_new`, `beam_step`,
`beam_best`: HF's BeamSearchScorer with `early_stopping=True`); and a
JSON-schema guide: `schema_compile(schema_json)`, `schema_start`,
`schema_allowed(g, state, vocab)` (the mask of the tokens that can follow),
`schema_feed_text`, `schema_can_end`, `schema_mask_logits`. Supported
schemas: objects (properties in order, all present, compact JSON), strings
(`maxLength`), integers (`maxDigits`), booleans, null, arrays (`items`,
`maxItems`), `enum` and `const`. Every state can still finish and every
value is bounded, so a guided generation always ends.

## Verified

`tests/ml/test_sampling_procs.fd` (every processor and the chain against a
transcription of HF's processors in torch float64 — transformers is not
installed on this machine; stop strings against `str.find`),
`test_sampling_chi2_t1.fd`, `_t07.fd`, `_filtered.fd` (100,000 draws per distribution pass a chi-square
test against the mpmath softmax at p = 0.001), `test_sampling_beam.fd`
(against a Python implementation of the same beam search),
`test_sampling_schema.fd` (5 guided generations under check.sh, as `fid run` takes some 30 s for one;
`tests/ml/sampling_schema_1000.sh` runs 1,000, all of which json.fd parses
and the schema's rules accept).

## Contents

- [sampling_neg_inf](#sampling_neg_inf) (function)
- [sampling_temperature](#sampling_temperature) (function)
- [sampling_top_k](#sampling_top_k) (function)
- [sampling_softmax](#sampling_softmax) (function)
- [sampling_top_p](#sampling_top_p) (function)
- [sampling_min_p](#sampling_min_p) (function)
- [sampling_repetition_penalty](#sampling_repetition_penalty) (function)
- [sampling_frequency_presence](#sampling_frequency_presence) (function)
- [sampling_logit_bias](#sampling_logit_bias) (function)
- [sampling_draw](#sampling_draw) (function)
- [sampling_cdf](#sampling_cdf) (function)
- [sampling_draw_cdf](#sampling_draw_cdf) (function)
- [SamplingConfig](#SamplingConfig) (struct)
- [sampling_config_default](#sampling_config_default) (function)
- [sampling_process](#sampling_process) (function)
- [sampling_argmax](#sampling_argmax) (function)
- [Sampler](#Sampler) (struct)
- [sampler_new](#sampler_new) (function)
- [sampler_next](#sampler_next) (function)
- [sampling_find_stop](#sampling_find_stop) (function)
- [sampling_cut_at_stop](#sampling_cut_at_stop) (function)
- [sampling_is_stop_token](#sampling_is_stop_token) (function)
- [BeamSearch](#BeamSearch) (struct)
- [beam_new](#beam_new) (function)
- [beam_live_count](#beam_live_count) (function)
- [beam_live_tokens](#beam_live_tokens) (function)
- [beam_step](#beam_step) (function)
- [beam_best](#beam_best) (function)
- [beam_best_score](#beam_best_score) (function)
- [sampling_log_softmax](#sampling_log_softmax) (function)
- [SchemaGrammar](#SchemaGrammar) (struct)
- [schema_compile](#schema_compile) (function)
- [SchemaState](#SchemaState) (struct)
- [schema_start](#schema_start) (function)
- [schema_feed](#schema_feed) (function)
- [schema_feed_text](#schema_feed_text) (function)
- [schema_can_end](#schema_can_end) (function)
- [schema_allowed](#schema_allowed) (function)
- [schema_mask_logits](#schema_mask_logits) (function)

## sampling_neg_inf

-inf: the logit of a token a processor removed.

```fides
pub fn sampling_neg_inf() -> f64 {
```

**Returns:** `f64`

*Defined at line 41*

---

## sampling_temperature

logits / t (t > 0).

```fides
pub fn sampling_temperature(logits: &Vec<f64>, t: f64) -> Vec<f64> {
```

**Parameters:**

- `logits`: `&Vec<f64>`
- `t`: `f64`

**Returns:** `Vec<f64>`

*Defined at line 81*

---

## sampling_top_k

The k largest logits kept (every logit equal to the k-th largest too),
the rest -inf; k raised to min_keep, k >= the vocabulary keeps all.

```fides
pub fn sampling_top_k(logits: &Vec<f64>, k: i64, min_keep: i64) -> Vec<f64> {
```

**Parameters:**

- `logits`: `&Vec<f64>`
- `k`: `i64`
- `min_keep`: `i64`

**Returns:** `Vec<f64>`

*Defined at line 96*

---

## sampling_softmax

Softmax with -inf as probability 0 (all -inf: all 0).


*Example -- run as a test by `scripts/doctest.py`:*

```fides
var x: Vec<f64> = Vec::new();
x.push(0.0); x.push(0.0);
assert(sampling_softmax(&x).get(0) == 0.5);
```

```fides
pub fn sampling_softmax(logits: &Vec<f64>) -> Vec<f64> {
```

**Parameters:**

- `logits`: `&Vec<f64>`

**Returns:** `Vec<f64>`

*Defined at line 123*

---

## sampling_top_p

Nucleus: in ascending order of logit, the tokens whose cumulative
probability is at most 1 - p are removed (HF's TopPLogitsWarper), the
min_keep largest always kept.

```fides
pub fn sampling_top_p(logits: &Vec<f64>, p: f64, min_keep: i64) -> Vec<f64> {
```

**Parameters:**

- `logits`: `&Vec<f64>`
- `p`: `f64`
- `min_keep`: `i64`

**Returns:** `Vec<f64>`

*Defined at line 163*

---

## sampling_min_p

min-p: tokens whose probability is below p times the largest
probability removed (HF's MinPLogitsWarper), the min_keep largest kept.

```fides
pub fn sampling_min_p(logits: &Vec<f64>, p: f64, min_keep: i64) -> Vec<f64> {
```

**Parameters:**

- `logits`: `&Vec<f64>`
- `p`: `f64`
- `min_keep`: `i64`

**Returns:** `Vec<f64>`

*Defined at line 183*

---

## sampling_repetition_penalty

HF's RepetitionPenaltyLogitsProcessor: the logit of every token in
`history` (once, however often it occurs) divided by `penalty` when it
is positive or zero, multiplied when it is negative.

```fides
pub fn sampling_repetition_penalty(logits: &Vec<f64>, history: &Vec<i64>, penalty: f64) -> Vec<f64> {
```

**Parameters:**

- `logits`: `&Vec<f64>`
- `history`: `&Vec<i64>`
- `penalty`: `f64`

**Returns:** `Vec<f64>`

*Defined at line 210*

---

## sampling_frequency_presence

The frequency and presence penalties (OpenAI's definition, as vLLM
applies them): logit - count * frequency - (count > 0 ? presence : 0),
count the token's occurrences in `history`.

```fides
pub fn sampling_frequency_presence(logits: &Vec<f64>, history: &Vec<i64>, frequency: f64, presence: f64) -> Vec<f64> {
```

**Parameters:**

- `logits`: `&Vec<f64>`
- `history`: `&Vec<i64>`
- `frequency`: `f64`
- `presence`: `f64`

**Returns:** `Vec<f64>`

*Defined at line 233*

---

## sampling_logit_bias

logit[ids[i]] + bias[i] (a token listed twice gets both).

```fides
pub fn sampling_logit_bias(logits: &Vec<f64>, ids: &Vec<i64>, bias: &Vec<f64>) -> Vec<f64> {
```

**Parameters:**

- `logits`: `&Vec<f64>`
- `ids`: `&Vec<i64>`
- `bias`: `&Vec<f64>`

**Returns:** `Vec<f64>`

*Defined at line 256*

---

## sampling_draw

The token u (in [0, 1)) falls on in the cumulative distribution of
`probs` (tokens of probability 0 never chosen); -1 when all are 0.

```fides
pub fn sampling_draw(probs: &Vec<f64>, u: f64) -> i64 {
```

**Parameters:**

- `probs`: `&Vec<f64>`
- `u`: `f64`

**Returns:** `i64`

*Defined at line 273*

---

## sampling_cdf

The cumulative distribution of probs, for drawing many samples from
one distribution with sampling_draw_cdf.

```fides
pub fn sampling_cdf(probs: &Vec<f64>) -> Vec<f64> {
```

**Parameters:**

- `probs`: `&Vec<f64>`

**Returns:** `Vec<f64>`

*Defined at line 304*

---

## sampling_draw_cdf

The first token whose cumulative probability exceeds u * total (a
binary search; tokens of probability 0 never chosen).

```fides
pub fn sampling_draw_cdf(cdf: &Vec<f64>, u: f64) -> i64 {
```

**Parameters:**

- `cdf`: `&Vec<f64>`
- `u`: `f64`

**Returns:** `i64`

*Defined at line 318*

---

## SamplingConfig

The settings of one sampler. temperature 0 is greedy decoding; top_k
0, top_p 1, min_p 0, penalties 1 / 0 turn each off.

```fides
pub struct SamplingConfig {
```

**Fields:**

| Name | Type |
|------|------|
| `temperature` | `f64` |
| `top_k` | `i64` |
| `top_p` | `f64` |
| `min_p` | `f64` |
| `repetition_penalty` | `f64` |
| `frequency_penalty` | `f64` |
| `presence_penalty` | `f64` |
| `min_tokens_to_keep` | `i64` |
| `bias_ids` | `Vec<i64>` |
| `bias` | `Vec<f64>` |

*Defined at line 339*

---

## sampling_config_default

Temperature 1, every filter and penalty off.

```fides
pub fn sampling_config_default() -> SamplingConfig {
```

**Returns:** `SamplingConfig`

*Defined at line 353*

---

## sampling_process

The processors in HF's order (repetition penalty, frequency and
presence, logit bias, then temperature, top-k, top-p, min-p); those
turned off are skipped. At temperature 0 only the penalties and the
bias apply.

```fides
pub fn sampling_process(cfg: &SamplingConfig, logits: &Vec<f64>, history: &Vec<i64>) -> Vec<f64> {
```

**Parameters:**

- `cfg`: `&SamplingConfig`
- `logits`: `&Vec<f64>`
- `history`: `&Vec<i64>`

**Returns:** `Vec<f64>`

*Defined at line 363*

---

## sampling_argmax

The index of the largest logit (the first of ties); -1 when empty.

```fides
pub fn sampling_argmax(x: &Vec<f64>) -> i64 {
```

**Parameters:**

- `x`: `&Vec<f64>`

**Returns:** `i64`

*Defined at line 393*

---

## Sampler

A config and its random stream: the state to save to resume a
generation exactly (the stream's key and counter).

```fides
pub struct Sampler {
```

**Fields:**

| Name | Type |
|------|------|
| `cfg` | `SamplingConfig` |
| `stream` | `SeededStream` |

*Defined at line 407*

---

## sampler_new

```fides
pub fn sampler_new(cfg: SamplingConfig, seed: i64) -> Sampler {
```

**Parameters:**

- `cfg`: `SamplingConfig`
- `seed`: `i64`

**Returns:** `Sampler`

*Defined at line 412*

---

## sampler_next

The next token: the processed logits, then greedy (temperature 0) or a
draw from their softmax with the next uniform of the stream.

```fides
pub fn sampler_next(s: &mut Sampler, logits: &Vec<f64>, history: &Vec<i64>) -> i64 {
```

**Parameters:**

- `s`: `&mut Sampler`
- `logits`: `&Vec<f64>`
- `history`: `&Vec<i64>`

**Returns:** `i64`

*Defined at line 420*

---

## sampling_find_stop

The earliest stop string in the text: [position, index of the stop
string], or [-1, -1]. Of two starting at the same place, the first
listed.

```fides
pub fn sampling_find_stop(text: str, stops: &Vec<str>) -> Vec<i64> {
```

**Parameters:**

- `text`: `str`
- `stops`: `&Vec<str>`

**Returns:** `Vec<i64>`

*Defined at line 455*

---

## sampling_cut_at_stop

The text cut before its earliest stop string (all of it when none).

```fides
pub fn sampling_cut_at_stop(text: str, stops: &Vec<str>) -> str {
```

**Parameters:**

- `text`: `str`
- `stops`: `&Vec<str>`

**Returns:** `str`

*Defined at line 474*

---

## sampling_is_stop_token

True when tok is one of the stop tokens.

```fides
pub fn sampling_is_stop_token(tok: i64, stop_ids: &Vec<i64>) -> bool {
```

**Parameters:**

- `tok`: `i64`
- `stop_ids`: `&Vec<i64>`

**Returns:** `bool`

*Defined at line 483*

---

## BeamSearch

A beam search (HF's BeamSearchScorer with early_stopping=True): live
beams, each a token sequence and its sum of log-probabilities, and the
finished hypotheses, each scored sum / generated_length^length_penalty.

```fides
pub struct BeamSearch {
```

**Fields:**

| Name | Type |
|------|------|
| `num_beams` | `i64` |
| `eos` | `i64` |
| `max_new` | `i64` |
| `length_penalty` | `f64` |
| `prompt_len` | `i64` |
| `steps` | `i64` |
| `live` | `Vec<i64>` |
| `live_scores` | `Vec<f64>` |
| `fin_tokens` | `Vec<i64>` |
| `fin_at` | `Vec<i64>` |
| `fin_len` | `Vec<i64>` |
| `fin_scores` | `Vec<f64>` |
| `done` | `bool` |

*Defined at line 499*

---

## beam_new

A search from the prompt: one live beam of score 0.

```fides
pub fn beam_new(num_beams: i64, eos: i64, max_new: i64, length_penalty: f64, prompt: &Vec<i64>) -> BeamSearch {
```

**Parameters:**

- `num_beams`: `i64`
- `eos`: `i64`
- `max_new`: `i64`
- `length_penalty`: `f64`
- `prompt`: `&Vec<i64>`

**Returns:** `BeamSearch`

*Defined at line 518*

---

## beam_live_count

The number of live beams (the rows beam_step wants).

```fides
pub fn beam_live_count(b: &BeamSearch) -> i64 {
```

**Parameters:**

- `b`: `&BeamSearch`

**Returns:** `i64`

*Defined at line 525*

---

## beam_live_tokens

The tokens of live beam i (prompt included).

```fides
pub fn beam_live_tokens(b: &BeamSearch, i: i64) -> Vec<i64> {
```

**Parameters:**

- `b`: `&BeamSearch`
- `i`: `i64`

**Returns:** `Vec<i64>`

*Defined at line 530*

---

## beam_step

One step: logprobs holds, for each live beam in order, the
log-probabilities of the vocabulary (vocab per beam). The candidates
(beam score + log-probability) are taken best first (ties: lower beam,
then lower token): an end-of-sequence among the first num_beams ends
that beam as a hypothesis (scored over the generated tokens, the end
included), others become the next live beams until there are
num_beams. The search is done when num_beams hypotheses are finished
or after max_new steps (the live beams then finish too).

```fides
pub fn beam_step(b: &mut BeamSearch, logprobs: &Vec<f64>, vocab: i64) {
```

**Parameters:**

- `b`: `&mut BeamSearch`
- `logprobs`: `&Vec<f64>`
- `vocab`: `i64`

*Defined at line 582*

---

## beam_best

The best finished hypothesis: its tokens (prompt included, the end of
sequence not), or nothing before the search is done.

```fides
pub fn beam_best(b: &BeamSearch) -> Vec<i64> {
```

**Parameters:**

- `b`: `&BeamSearch`

**Returns:** `Vec<i64>`

*Defined at line 650*

---

## beam_best_score

Its score (sum of log-probabilities / generated length^length_penalty).

```fides
pub fn beam_best_score(b: &BeamSearch) -> f64 {
```

**Parameters:**

- `b`: `&BeamSearch`

**Returns:** `f64`

*Defined at line 665*

---

## sampling_log_softmax

log_softmax of the logits (f64; -inf stays -inf).

```fides
pub fn sampling_log_softmax(logits: &Vec<f64>) -> Vec<f64> {
```

**Parameters:**

- `logits`: `&Vec<f64>`

**Returns:** `Vec<f64>`

*Defined at line 686*

---

## SchemaGrammar

A compiled schema: nodes with a kind, a parameter, and a range in
`kids` (SEQ: children; ARRAY: the item) or in `texts` (LIT: one;
ENUM: the values).

```fides
pub struct SchemaGrammar {
```

**Fields:**

| Name | Type |
|------|------|
| `ok` | `bool` |
| `err` | `str` |
| `kind` | `Vec<i64>` |
| `param` | `Vec<i64>` |
| `at` | `Vec<i64>` |
| `len` | `Vec<i64>` |
| `kids` | `Vec<i64>` |
| `texts` | `Vec<str>` |
| `root` | `i64` |

*Defined at line 734*

---

## schema_compile

The grammar of a schema given as JSON text; `ok` false (and `err`)
for a schema outside the supported subset.

```fides
pub fn schema_compile(schema_json: str) -> SchemaGrammar {
```

**Parameters:**

- `schema_json`: `str`

**Returns:** `SchemaGrammar`

*Defined at line 849*

---

## SchemaState

The state of a guided generation: a stack of (node, phase, count).

```fides
pub struct SchemaState {
```

**Fields:**

| Name | Type |
|------|------|
| `stack` | `Vec<i64>` |

*Defined at line 864*

---

## schema_start

```fides
pub fn schema_start(g: &SchemaGrammar) -> SchemaState {
```

**Parameters:**

- `g`: `&SchemaGrammar`

**Returns:** `SchemaState`

*Defined at line 868*

---

## schema_feed

Feed one byte: true (and the state advanced) when the document can
continue with it; false leaves the state undefined (feed a copy).

```fides
pub fn schema_feed(g: &SchemaGrammar, s: &mut SchemaState, c: i64) -> bool {
```

**Parameters:**

- `g`: `&SchemaGrammar`
- `s`: `&mut SchemaState`
- `c`: `i64`

**Returns:** `bool`

*Defined at line 941*

---

## schema_feed_text

Feed every byte of a token's text; false when one cannot follow.

```fides
pub fn schema_feed_text(g: &SchemaGrammar, s: &mut SchemaState, text: str) -> bool {
```

**Parameters:**

- `g`: `&SchemaGrammar`
- `s`: `&mut SchemaState`
- `text`: `str`

**Returns:** `bool`

*Defined at line 1076*

---

## schema_can_end

True when the document is complete (it may end here).

```fides
pub fn schema_can_end(g: &SchemaGrammar, s: &SchemaState) -> bool {
```

**Parameters:**

- `g`: `&SchemaGrammar`
- `s`: `&SchemaState`

**Returns:** `bool`

*Defined at line 1088*

---

## schema_allowed

The mask of the vocabulary at this state: allowed[i] when token i's
text can follow (an empty text is the end of the document: allowed
when it can end there).

```fides
pub fn schema_allowed(g: &SchemaGrammar, s: &SchemaState, vocab: &Vec<str>) -> Vec<bool> {
```

**Parameters:**

- `g`: `&SchemaGrammar`
- `s`: `&SchemaState`
- `vocab`: `&Vec<str>`

**Returns:** `Vec<bool>`

*Defined at line 1102*

---

## schema_mask_logits

The logits with the tokens the schema does not allow at -inf.

```fides
pub fn schema_mask_logits(logits: &Vec<f64>, allowed: &Vec<bool>) -> Vec<f64> {
```

**Parameters:**

- `logits`: `&Vec<f64>`
- `allowed`: `&Vec<bool>`

**Returns:** `Vec<f64>`

*Defined at line 1122*

---

*Generated by [scribe](https://fid-lang.org) -- Fides documentation generator*
