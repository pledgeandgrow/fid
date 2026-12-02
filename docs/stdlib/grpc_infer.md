[All modules](index.md)

# grpc_infer -- Fides Documentation

`use grpc_infer;`

A gRPC inference service over HTTP/2 cleartext
(h2c, prior knowledge), on stdlib/grpc.fd (framing, status, trailers, the
service registry) and stdlib/http2.fd (frames, HPACK, flow control)
(aiml-roadmap AI46).

```
use grpc_infer;
val fd: i64 = tcp_listen_local(0);        // 127.0.0.1 only
gi_serve(fd, gi_config_default());        // until SIGINT / SIGTERM

```
The service, as protobuf (tests/tooling/grpc_infer/infer.proto has the
same text for the client's generated code):

```
syntax = "proto3";
package fides.infer.v1;
message Tensor { repeated int64 shape = 1; repeated float data = 2; }
message PredictRequest { string model = 1; Tensor input = 2; }
message PredictResponse { string model = 1; Tensor output = 2; }
message GenerateRequest { string prompt = 1; int32 max_tokens = 2; }
message Token { string text = 1; int32 index = 2; bool last = 3; }
service Inference {
  rpc Predict(PredictRequest) returns (PredictResponse);          // unary
  rpc Generate(GenerateRequest) returns (stream Token);           // server streaming
}

```
The tensors travel as protobuf messages: shape as packed int64 varints,
data as packed little-endian float32 (unpacked fields are read too).

THE MODELS ARE STUBS (no weights are loaded). Predict runs "fides-linear":
y = W x + b on each row of an [n, 4] f32 input, W and b fixed (gi_weights,
gi_bias), giving [n, 2]; each output element is b[j] then + W[j][k] *
x[k] for k = 0..3 in order, one f32 rounding per operation, so a client
can compute the same bits. Generate streams the words of the
deterministic stub of openai_server.fd (oai_generate: the same prompt
gives the same words as the REST API), one Token message per word, the
last one with last = true.

Status codes: NOT_FOUND for another model, INVALID_ARGUMENT for a tensor
that is not [n, 4] with n * 4 values (or n > 4096), or max_tokens above
512 (0, proto3's unset, means 16); UNIMPLEMENTED for another method (grpc.fd); RESOURCE_EXHAUSTED
for a message over 4 MiB.

The connection: each is a task (task.fd); its streams are answered one
after the other, in the order their requests end (a Generate stream holds
back the next request on the same connection until it is written; other
connections go on). DATA is sent within the peer's flow-control windows,
reading WINDOW_UPDATE frames while waiting. TLS is not offered (h2c);
put the service behind a proxy for it.

## Contents

- [GI_SERVICE](#GI_SERVICE) (const)
- [GI_MODEL](#GI_MODEL) (const)
- [GiConfig](#GiConfig) (struct)
- [gi_config_default](#gi_config_default) (function)
- [gi_stop](#gi_stop) (function)
- [gi_calls](#gi_calls) (function)
- [gi_weights](#gi_weights) (function)
- [gi_bias](#gi_bias) (function)
- [gi_linear](#gi_linear) (function)
- [GiTensor](#GiTensor) (struct)
- [gi_tensor_decode](#gi_tensor_decode) (function)
- [gi_tensor_encode](#gi_tensor_encode) (function)
- [gi_predict](#gi_predict) (function)
- [gi_conn_task](#gi_conn_task) (function)
- [gi_accept_task](#gi_accept_task) (function)
- [gi_serve](#gi_serve) (function)

## GI_SERVICE

```fides
pub const GI_SERVICE: str = "fides.infer.v1.Inference";
```

*Defined at line 60*

---

## GI_MODEL

```fides
pub const GI_MODEL: str = "fides-linear";
```

*Defined at line 61*

---

## GiConfig

```fides
pub struct GiConfig {
```

**Fields:**

| Name | Type |
|------|------|
| `token_ms` | `i64` |
| `max_seconds` | `i64` |

*Defined at line 63*

---

## gi_config_default

```fides
pub fn gi_config_default() -> GiConfig {
```

**Returns:** `GiConfig`

*Defined at line 70*

---

## gi_stop

Ask the server to stop: the accept loop ends within 200 ms, connections
finish their streams.

```fides
pub fn gi_stop() {
```

*Defined at line 93*

---

## gi_calls

Calls answered so far.

```fides
pub fn gi_calls() -> i64 {
```

**Returns:** `i64`

*Defined at line 98*

---

## gi_weights

W (2 x 4, row-major) of "fides-linear".

```fides
pub fn gi_weights() -> Vec<f32> {
```

**Returns:** `Vec<f32>`

*Defined at line 105*

---

## gi_bias

b (2) of "fides-linear".

```fides
pub fn gi_bias() -> Vec<f32> {
```

**Returns:** `Vec<f32>`

*Defined at line 119*

---

## gi_linear

y = W x + b for each of the n rows of x (n x 4 values), n x 2 values.

```fides
pub fn gi_linear(x: Vec<f32>, n: i64) -> Vec<f32> {
```

**Parameters:**

- `x`: `Vec<f32>`
- `n`: `i64`

**Returns:** `Vec<f32>`

*Defined at line 127*

---

## GiTensor

```fides
pub struct GiTensor {
```

**Fields:**

| Name | Type |
|------|------|
| `ok` | `bool` |
| `shape` | `Vec<i64>` |
| `data` | `Vec<f32>` |

*Defined at line 151*

---

## gi_tensor_decode

A Tensor message.

```fides
pub fn gi_tensor_decode(bytes: Vec<i64>) -> GiTensor {
```

**Parameters:**

- `bytes`: `Vec<i64>`

**Returns:** `GiTensor`

*Defined at line 162*

---

## gi_tensor_encode

A Tensor message of `shape` and `data` (packed fields).

```fides
pub fn gi_tensor_encode(shape: Vec<i64>, data: Vec<f32>) -> PbWriter {
```

**Parameters:**

- `shape`: `Vec<i64>`
- `data`: `Vec<f32>`

**Returns:** `PbWriter`

*Defined at line 198*

---

## gi_predict

The Predict handler (grpc.fd's registry calls it).

```fides
pub fn gi_predict(call: &GrpcCall, reply: &mut GrpcReply) -> bool {
```

**Parameters:**

- `call`: `&GrpcCall`
- `reply`: `&mut GrpcReply`

**Returns:** `bool`

*Defined at line 216*

---

## gi_conn_task

Serve one accepted connection: the client preface, SETTINGS, then the
streams until the peer closes or the server stops. (A task.)

```fides
pub fn gi_conn_task(fd: i64) -> i64 {
```

**Parameters:**

- `fd`: `i64`

**Returns:** `i64`

*Defined at line 431*

---

## gi_accept_task

Take connections until gi_stop(), SIGINT or SIGTERM (or max_seconds).

```fides
pub fn gi_accept_task(fd: i64) -> i64 {
```

**Parameters:**

- `fd`: `i64`

**Returns:** `i64`

*Defined at line 510*

---

## gi_serve

Serve the Inference service on a listening socket (tcp_listen_local)
until gi_stop(), SIGINT, SIGTERM or cfg.max_seconds. Returns the calls
answered.

```fides
pub fn gi_serve(fd: i64, cfg: GiConfig) -> i64 {
```

**Parameters:**

- `fd`: `i64`
- `cfg`: `GiConfig`

**Returns:** `i64`

*Defined at line 536*

---

*Generated by [scribe](https://fid-lang.org) -- Fides documentation generator*
