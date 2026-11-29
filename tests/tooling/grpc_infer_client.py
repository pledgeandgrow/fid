#!/usr/bin/env python3
"""AI46: Python's grpc client against the Fides gRPC inference service
(tests/tooling/grpc_infer_serve.fd, stdlib/grpc_infer.fd).

    python grpc_infer_client.py <port> <generated-code dir>

The generated code comes from tests/tooling/grpc_infer/infer.proto
(python -m grpc_tools.protoc, run by grpc-infer-check.sh). Checks the unary
Predict (the output bits against NumPy float32 doing the module's sums in
its order), the server-streaming Generate (tokens arrive one by one, the
last one marked, the same words as a second call), and the status codes
(NOT_FOUND, INVALID_ARGUMENT, UNIMPLEMENTED). Prints ok/FAIL lines.
"""

import sys
import time

FAILS = []


def ok(m):
    print("ok   " + m, flush=True)


def bad(m):
    print("FAIL " + m, flush=True)
    FAILS.append(m)


def main(argv):
    port, gen = int(argv[1]), argv[2]
    sys.path.insert(0, gen)
    import grpc
    import numpy as np
    import infer_pb2 as pb
    import infer_pb2_grpc as pbg

    ch = grpc.insecure_channel("127.0.0.1:%d" % port)
    grpc.channel_ready_future(ch).result(timeout=10)
    stub = pbg.InferenceStub(ch)
    ok("grpc %s channel ready on 127.0.0.1:%d (h2c)" % (grpc.__version__, port))

    # unary
    rng = np.random.default_rng(46)
    for n in (1, 3, 257):
        x = rng.standard_normal((n, 4)).astype(np.float32)
        r = stub.Predict(pb.PredictRequest(model="fides-linear", input=pb.Tensor(shape=[n, 4], data=x.ravel().tolist())), timeout=10)
        W = np.array([[0.5, -1.25, 2.0, 0.125], [-0.75, 1.5, 0.25, -2.0]], dtype=np.float32)
        b = np.array([0.1, -0.3], dtype=np.float32)
        want = np.empty((n, 2), dtype=np.float32)
        for i in range(n):
            for j in range(2):
                s = b[j]
                for k in range(4):
                    s = np.float32(s + np.float32(W[j, k] * x[i, k]))
                want[i, j] = s
        got = np.array(r.output.data, dtype=np.float32).reshape(list(r.output.shape))
        if r.model == "fides-linear" and list(r.output.shape) == [n, 2] and np.array_equal(got.view(np.uint32), want.view(np.uint32)):
            ok("Predict [%d, 4] -> [%d, 2]: the bits of NumPy float32 (max |y| %.3f)" % (n, n, float(np.max(np.abs(got)))))
        else:
            bad("Predict n=%d: shape %s, max diff %s" % (n, list(r.output.shape), np.max(np.abs(got - want)) if got.shape == want.shape else "shape"))

    # server streaming
    t0 = time.time()
    arrivals, toks = [], []
    for t in stub.Generate(pb.GenerateRequest(prompt="stream these tokens", max_tokens=12), timeout=30):
        arrivals.append(time.time() - t0)
        toks.append(t)
    again = [t.text for t in stub.Generate(pb.GenerateRequest(prompt="stream these tokens", max_tokens=12), timeout=30)]
    idx_ok = [t.index for t in toks] == list(range(len(toks)))
    last_ok = toks and toks[-1].last and not any(t.last for t in toks[:-1])
    spread = arrivals[-1] - arrivals[0] if arrivals else 0
    if len(toks) > 1 and idx_ok and last_ok and again == [t.text for t in toks]:
        ok("Generate streamed %d tokens %r, indexes in order, the last marked, the same words again; first after %.0f ms, last after %.0f ms"
           % (len(toks), "".join(t.text for t in toks), arrivals[0] * 1000, arrivals[-1] * 1000))
    else:
        bad("Generate: %d tokens, idx %s last %s again %s" % (len(toks), idx_ok, last_ok, again == [t.text for t in toks]))
    if spread > 0.1:
        ok("the tokens arrived spread over %.0f ms (streamed, not buffered)" % (spread * 1000))
    else:
        bad("tokens arrived all at once (%.0f ms)" % (spread * 1000))

    # errors
    cases = [
        ("unknown model", lambda: stub.Predict(pb.PredictRequest(model="other", input=pb.Tensor(shape=[1, 4], data=[0, 0, 0, 0])), timeout=10), grpc.StatusCode.NOT_FOUND),
        ("bad shape", lambda: stub.Predict(pb.PredictRequest(model="fides-linear", input=pb.Tensor(shape=[1, 3], data=[0, 0, 0])), timeout=10), grpc.StatusCode.INVALID_ARGUMENT),
        ("too few values", lambda: stub.Predict(pb.PredictRequest(model="fides-linear", input=pb.Tensor(shape=[2, 4], data=[0, 0, 0, 0])), timeout=10), grpc.StatusCode.INVALID_ARGUMENT),
        ("max_tokens 1000", lambda: list(stub.Generate(pb.GenerateRequest(prompt="x", max_tokens=1000), timeout=10)), grpc.StatusCode.INVALID_ARGUMENT),
    ]
    for label, fn, want in cases:
        try:
            fn()
            bad("%s: no error" % label)
        except grpc.RpcError as e:
            if e.code() == want:
                ok("%s -> %s (%s)" % (label, e.code().name, e.details()))
            else:
                bad("%s -> %s, want %s" % (label, e.code(), want))
    unimpl = ch.unary_unary("/fides.infer.v1.Inference/Train", request_serializer=lambda x: x, response_deserializer=lambda x: x)
    try:
        unimpl(b"", timeout=10)
        bad("unknown method: no error")
    except grpc.RpcError as e:
        if e.code() == grpc.StatusCode.UNIMPLEMENTED:
            ok("unknown method -> UNIMPLEMENTED (%s)" % e.details())
        else:
            bad("unknown method -> %s" % e.code())
    # several calls on one channel at once
    import concurrent.futures as cf
    with cf.ThreadPoolExecutor(8) as ex:
        futs = [ex.submit(lambda i=i: stub.Predict(pb.PredictRequest(model="fides-linear", input=pb.Tensor(shape=[1, 4], data=[i, 1, 2, 3])), timeout=20)) for i in range(32)]
        res = [f.result() for f in futs]
    if all(list(r.output.shape) == [1, 2] for r in res):
        ok("32 Predict calls from 8 threads on one channel")
    else:
        bad("concurrent calls")
    ch.close()
    print("grpc client: %d failure(s)" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
