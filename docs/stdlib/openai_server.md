[All modules](index.md)

# openai_server -- Fides Documentation

`use openai_server;`

An OpenAI-compatible HTTP server (aiml-roadmap
AI45) with production behaviour (AI47): metrics, traces, timeouts, a
limit on concurrent requests, back-pressure, a draining shutdown.

```
use openai_server;
var cfg: OaiConfig = oai_config_default();
cfg.api_key = "sk-local";                     // "": no key asked
val fd: i64 = tcp_listen_local(0);            // 127.0.0.1 only
oai_serve(fd, cfg);                           // until shutdown

```
Endpoints (the OpenAI REST API's shapes, v1):
```
GET  /v1/models, /v1/models/<id>
POST /v1/chat/completions   messages, max_tokens /
                            max_completion_tokens, stop, n, stream,
                            stream_options.include_usage
POST /v1/completions        prompt (a string or an array of strings),
                            max_tokens, stop, n, stream, echo
POST /v1/embeddings         input (a string, an array of strings, an
                            array of token ids or of arrays of them),
                            encoding_format "float" | "base64",
                            dimensions
GET  /metrics               Prometheus text (metrics.fd)
GET  /health                {"status":"ok"} (503 while draining)
POST /admin/shutdown        X-Fides-Admin: <OaiConfig.admin_token>:
                            stop accepting, finish the running
                            requests, return from oai_serve
```
Errors are OpenAI's: {"error": {"message", "type", "param", "code"}}
with its status codes: 400 invalid_request_error (bad JSON, a missing or
wrong parameter, `context_length_exceeded`), 401 `invalid_api_key`, 404
`model_not_found` and unknown paths, 405 for another method, 413 for too
large a body, 429 `too_many_concurrent_requests` (the named refusal of
the concurrency limit), 503 `server_shutting_down`, 504
`request_timeout`.

THE MODEL IS A STUB. No weights are loaded: "fides-stub-chat" writes a
deterministic text from a hash of its prompt (the same prompt gives the
same words), and "fides-stub-embed" makes a deterministic unit vector
from hashed tokens (texts that share words get close vectors). Tokens
are counted by the stub tokenizer (oai_token_count: runs of letters and
digits, and each other non-space byte). The server around it is the
real thing; a real engine (AI49) replaces oai_generate / oai_embed.
For a loaded engine, chat/completions pass `temperature`, `top_p`, and
`seed` into `llm_generate`; the deterministic stub keeps its fixed test
behavior. Invalid ranges are rejected before generation.

Streaming: `stream: true` answers with Server-Sent Events (sse.fd) in a
chunked HTTP/1.1 body: one `chat.completion.chunk` (or `text_completion`)
event per token, a last chunk with finish_reason, a usage chunk when
stream_options.include_usage, then `data: [DONE]`. A token is written
when the one before is on the wire: a client that reads slowly holds back
generation (p_co_send waits for the socket), never the server's memory.
A client that goes away mid-stream cancels its request: the next write
fails and generation stops.

Concurrency: each connection is a task (task.fd: M:N green threads over
a worker per CPU). Everything the tasks share is atomic words
(p_shared_alloc, p_atomic_*): counters, the in-flight count, the shutdown
flag; OaiConfig is written once, before the tasks start.

Production behaviour (AI47):
```
/metrics   fides_openai_requests_total{endpoint,code},
           fides_openai_request_duration_ms{endpoint} (histogram),
           fides_openai_in_flight, fides_openai_connections,
           fides_openai_tokens_generated_total,
           fides_openai_prompt_tokens_total,
           fides_openai_refused_total, fides_openai_timeouts_total,
           fides_openai_cancelled_total, fides_openai_streams_active
traces     FIDES_TRACE=1: one JSON line per request on stderr
           (trace.fd, span "openai.request", detail "POST
           /v1/chat/completions 200"), with "openai.generate" child
           spans
timeouts   a connection idle for OaiConfig.idle_ms is closed; a request
           whose generation passes request_timeout_ms ends with 504 (a
           stream with an error event)
limit      at most max_concurrent requests to the model at once; the
           next ones get 429 at once
shutdown   /admin/shutdown or SIGINT/SIGTERM: no new connection, new
           requests get 503, running ones finish, then oai_serve returns

```
Validation status (Dec 4): the emit backend's 30-second, 16-client soak is
flat after the runtime clock-allocation fix (134,491 requests, no failures,
p50 3.4 ms, p99 7.8 ms, RSS +1.29% on a loaded machine). The 24-hour soak
and the strict zero-blocks `--leaks` gate remain open; see aiml-roadmap AI47.

Not here: HTTP/2 (http2.fd serves handlers that return a whole response,
not streams); TLS (put it behind https.fd or a proxy); the real engine.

## Contents

- [OaiConfig](#OaiConfig) (struct)
- [oai_config_default](#oai_config_default) (function)
- [oai_endpoint_name](#oai_endpoint_name) (function)
- [oai_latency_bounds](#oai_latency_bounds) (function)
- [oai_requests_total](#oai_requests_total) (function)
- [oai_requests_with](#oai_requests_with) (function)
- [oai_metrics_text](#oai_metrics_text) (function)
- [oai_shutdown](#oai_shutdown) (function)
- [oai_token_count](#oai_token_count) (function)
- [oai_hash](#oai_hash) (function)
- [OaiGen](#OaiGen) (struct)
- [oai_generate](#oai_generate) (function)
- [oai_embed](#oai_embed) (function)
- [oai_error_json](#oai_error_json) (function)
- [oai_endpoint_of](#oai_endpoint_of) (function)
- [oai_conn_task](#oai_conn_task) (function)
- [oai_accept_task](#oai_accept_task) (function)
- [oai_serve](#oai_serve) (function)
- [oai_serve_tasks](#oai_serve_tasks) (function)

## OaiConfig

```fides
pub struct OaiConfig {
```

**Fields:**

| Name | Type |
|------|------|
| `chat_model` | `str` |
| `embed_model` | `str` |
| `context` | `i64` |
| `default_max_tokens` | `i64` |
| `max_concurrent` | `i64` |
| `request_timeout_ms` | `i64` |
| `idle_ms` | `i64` |
| `token_ms` | `i64` |
| `embed_dim` | `i64` |
| `api_key` | `str` |
| `admin_token` | `str` |

*Defined at line 94*

---

## oai_config_default

```fides
pub fn oai_config_default() -> OaiConfig {
```

**Returns:** `OaiConfig`

*Defined at line 112*

---

## oai_endpoint_name

The endpoints counted apart: 0 chat, 1 completions, 2 embeddings, 3
models, 4 the server's own (/metrics, /health, /admin), 5 any other.

```fides
pub fn oai_endpoint_name(e: i64) -> str {
```

**Parameters:**

- `e`: `i64`

**Returns:** `str`

*Defined at line 172*

---

## oai_latency_bounds

The histogram's upper bounds (ms).

```fides
pub fn oai_latency_bounds() -> Vec<i64> {
```

**Returns:** `Vec<i64>`

*Defined at line 220*

---

## oai_requests_total

Requests answered so far (all endpoints and codes).

```fides
pub fn oai_requests_total() -> i64 {
```

**Returns:** `i64`

*Defined at line 255*

---

## oai_requests_with

Requests answered with `code` at endpoint `e` (oai_endpoint_name).

```fides
pub fn oai_requests_with(e: i64, code: i64) -> i64 {
```

**Parameters:**

- `e`: `i64`
- `code`: `i64`

**Returns:** `i64`

*Defined at line 260*

---

## oai_metrics_text

The metrics in the Prometheus text format (what GET /metrics serves).

```fides
pub fn oai_metrics_text() -> str {
```

**Returns:** `str`

*Defined at line 265*

---

## oai_shutdown

Ask a running server to stop (as /admin/shutdown).

```fides
pub fn oai_shutdown() {
```

*Defined at line 321*

---

## oai_token_count

Tokens of `s` as the stub counts them: each run of ASCII letters and
digits (and bytes from 128 up) is one, each other byte that is not a
space one.

```fides
pub fn oai_token_count(s: str) -> i64 {
```

**Parameters:**

- `s`: `str`

**Returns:** `i64`

*Defined at line 334*

---

## oai_hash

```fides
pub fn oai_hash(s: str) -> i64 {
```

**Parameters:**

- `s`: `str`

**Returns:** `i64`

*Defined at line 389*

---

## OaiGen

The stub's completion of a prompt: the words it would write, at most
`max_tokens` of them (each word one token, with a space before all but
the first), and whether it stopped by itself (finish "stop") rather than
at the limit ("length"). The same prompt gives the same words.

```fides
pub struct OaiGen {
```

**Fields:**

| Name | Type |
|------|------|
| `words` | `Vec<str>` |
| `natural_stop` | `bool` |

*Defined at line 415*

---

## oai_generate

```fides
pub fn oai_generate(prompt: str, max_tokens: i64) -> OaiGen {
```

**Parameters:**

- `prompt`: `str`
- `max_tokens`: `i64`

**Returns:** `OaiGen`

*Defined at line 420*

---

## oai_generate_sampled

Generate from a loaded model using the request's sampling parameters.
`temperature` is in 0..=2, `top_p` is in (0, 1], and `seed` controls the
deterministic sampling stream. The stub backend intentionally remains
deterministic and ignores these values.

```fides
pub fn oai_generate_sampled(prompt: str, max_tokens: i64, temperature: f64, top_p: f64, seed: i64) -> OaiGen {
```

---

## oai_embed

The stub's embedding of a text: `dim` floats (f32 values), a unit
vector summed from one pseudo-random vector per token.

```fides
pub fn oai_embed(text: str, dim: i64) -> Vec<f64> {
```

**Parameters:**

- `text`: `str`
- `dim`: `i64`

**Returns:** `Vec<f64>`

*Defined at line 459*

---

## oai_error_json

An OpenAI error body.

```fides
pub fn oai_error_json(message: str, kind: str, param: str, code: str) -> str {
```

**Parameters:**

- `message`: `str`
- `kind`: `str`
- `param`: `str`
- `code`: `str`

**Returns:** `str`

*Defined at line 517*

---

## oai_endpoint_of

Which endpoint a path is (oai_endpoint_name).

```fides
pub fn oai_endpoint_of(path: str) -> i64 {
```

**Parameters:**

- `path`: `str`

**Returns:** `i64`

*Defined at line 1293*

---

## oai_conn_task

Serve one connection until it closes, the client goes idle, or the
server drains. (A task: task_go needs the name.)

```fides
pub fn oai_conn_task(c: i64) -> i64 {
```

**Parameters:**

- `c`: `i64`

**Returns:** `i64`

*Defined at line 1382*

---

## oai_accept_task

Take connections off `fd` until shutdown, each its own task; then wait
for the open connections to finish and close the socket.

```fides
pub fn oai_accept_task(fd: i64) -> i64 {
```

**Parameters:**

- `fd`: `i64`

**Returns:** `i64`

*Defined at line 1424*

---

## oai_serve

Serve on a listening socket (tcp_listen_local for 127.0.0.1 only) with
`cfg` until /admin/shutdown, oai_shutdown(), SIGINT or SIGTERM; the
running requests finish first. Returns the number of requests answered.

```fides
pub fn oai_serve(fd: i64, cfg: OaiConfig) -> i64 {
```

**Parameters:**

- `fd`: `i64`
- `cfg`: `OaiConfig`

**Returns:** `i64`

*Defined at line 1445*

---

## oai_serve_tasks

Start serving on tasks and return at once (for a program that runs its
own tasks too, a test client say): task_run() or an await serves.

```fides
pub fn oai_serve_tasks(fd: i64, cfg: OaiConfig) -> i64 {
```

**Parameters:**

- `fd`: `i64`
- `cfg`: `OaiConfig`

**Returns:** `i64`

*Defined at line 1455*

---

*Generated by [scribe](https://fid-lang.org) -- Fides documentation generator*
