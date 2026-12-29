# 0023: Typed native service boundaries

- **Status:** proposed; `service` declarations are implemented for schema
  version 1 (`compiler/service.fd`, `fid service`: unary operations over
  `i64`, `bool` and `str` with a `str` application error;
  `tests/tooling/ev28_service_pipeline.fd`); nothing beyond that subset
- **Decision:** (pending)

## Problem

HTTP/JSON clients and servers commonly repeat one operation in three places:
a route/dispatcher, a client stub and a handwritten payload type. A field or
error change can compile on one side and fail only as a decode error on the
other. Existing JSON, HTTP/2 and gRPC libraries provide transport pieces but
not one Fides declaration that checks both native endpoints.

The boundary must also describe what the server operation may do. A type-only
schema would discard Fides' effect and capability information.

## Change

Add a top-level service declaration:

```fides
service Shop version(1) {
    get_order(id: u64) -> Result<Order, ShopError>
        !{IO, FS} cap {FS};
    put_order(order: Order) -> Result<Receipt, ShopError>
        !{IO, FS} cap {FS, Net};
}
```

`service` is contextual at a top-level declaration. Operations have no body in
the declaration. Server implementations are ordinary Fides functions checked
against the operation's parameters, result, declared effects and required
capabilities. An implementation may have fewer effects, never more.

From this declaration the compiler produces:

- a versioned schema containing types, operation names, effects, capabilities
  and a canonical schema hash;
- native server dispatch that decodes a request, calls the checked function
  and encodes its ordinary result or typed error;
- a native client stub with the same typed signature, plus explicit transport
  error handling and timeout/cancellation options;
- generated-code diagnostics that point back to the service declaration.

Deployment remains ordinary `fid emit`: client and server are separate native
executables. No bytecode, closure, continuation or computation moves between
machines.

### Wire types

The first version supports unary HTTP/JSON calls and only closed, serializable
types: integers with explicit width, `bool`, `f64`, `str`, `Vec`, arrays,
`Option`, structs and enums with a stable tagged representation, and a typed
operation error. `HashMap` is restricted to string keys. References, raw
pointers, function values, `dyn`, resources/handles, `f32`, platform-sized
integers and arbitrary tuples are rejected with a named reason.

Every operation has an explicit typed error. Transport failure, timeout,
cancellation, version mismatch and malformed response are a separate generated
`ServiceTransportError`; they cannot be confused with the application's
`ShopError`.

Secret, tainted or reference-bearing values do not silently cross a service
boundary. A secret type requires an explicit, auditable declassification at
the implementation boundary; generated serialization is not itself a
`declassify`.

### Effects and capabilities

The schema records the implementation contract (`!{...}` and `cap {...}`) for
each operation. Generated client calls carry their actual client-side effects
(including `Net` and allocation); they do not pretend to have the server's
filesystem effects. Server startup checks that the installed implementation's
module grants the operation's declared capabilities.

The effect/capability contract is descriptive and checked at build/startup; it
is not a remote authorization system. Authentication, authorization and TLS
policy remain explicit server configuration and are included in the generated
server's startup requirements.

### Versioning

`version(1)` is the deployment compatibility version. A canonical schema hash
covers operation and payload shapes, effects and capabilities. Generated code
carries both. A client checks the server identity/version/schema hash before
its first operation (or on a versioned handshake), so mixed deployment fails
before decoding an incompatible payload.

Within one major version, adding an optional field or a new operation can be
compatible; removing/renaming an operation, changing a payload or widening an
implementation's effects requires a new version. The exact compatibility
rules are implemented by a schema differ, not by textual source comparison.

Streaming, callbacks, schema migration and multi-version dispatch are later
milestones. The first version rejects them rather than generating a partial
stub.

## What it breaks

The declaration is additive; existing source keeps its meaning. Generated
filenames and Fides identifiers are namespaced by the service to avoid ordinary
symbol collisions. A service declaration is public API: its schema and semantic
hash are checked into the package or produced reproducibly at build time.

No managed cloud or durable closure store is implied. `ark` may publish schema
artifacts, but deployment remains conventional.

## Alternatives

- **Handwritten HTTP/JSON.** Already available; keeps endpoint drift and
  repeated boilerplate.
- **gRPC/protobuf only.** Useful interoperability, but a separate IDL does not
  carry Fides effects/capabilities and duplicates native type definitions.
  A protobuf exporter can be a later backend of the same schema.
- **OpenAPI generation.** Broad ecosystem, but primarily HTTP documentation
  and weaker typed native client/server integration.
- **Distributed algebraic effects/mobile computations.** Rejected: deployment
  and code remain local native artifacts; only typed values cross.

## Implementation

1. **AST and schema.** Add `ServiceDef`/operation declarations, serialization,
   semantic hashing, formatter and LSP support. Validate wire types and produce
   deterministic JSON schema plus a canonical hash.
2. **Implementation checking.** Match server functions to declarations and
   verify result/error types, effects and capabilities before code generation.
3. **Unary client/server.** Generate ordinary Fides source or AST for HTTP/JSON
   dispatch and stubs. Keep generated code inspectable and compile it through
   the normal frontend; do not add a backend-specific RPC calling convention.
4. **Errors and security.** Separate typed application errors from transport
   errors. Check secrecy/taint and capability requirements. Add authentication
   and TLS hooks without embedding ambient global policy.
5. **Version gate.** Generate and compare schema hashes; add a schema differ
   and mixed-version integration tests. Reject streaming and callbacks until
   their cancellation/backpressure design is accepted.
6. **Adoption.** `FID_SERVICE_GEN=0` rejects declarations during review. Do not
   use service declarations in compiler sources until stage 0 supports them.

**Tests.** Schema golden files; every accepted/rejected wire type; server and
client generated-code compilation; round trips for owned strings/Vecs/structs/
enums; typed vs transport errors; malformed and wrong-version responses;
effects/capability mismatch; secret rejection; timeout/cancellation; and
separate native client/server executables. Later milestones add streaming,
backpressure, errors across streams and rolling deployment tests.
