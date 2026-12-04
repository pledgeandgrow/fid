# Socket soak (release-roadmap I6)

`scripts/verify/soak_http.py` builds `tests/verify/soak_http_service.fd`
(an HTTP service on a real socket, served with `http_serve_scoped`), starts
it, and loads it from other processes until `--duration` ends:

- its own client threads (`--loadgen builtin`, default): keep-alive
  connections of up to `--per-conn` requests, and a `--new-conn-share` of
  one-request connections, over `GET /`, `GET /item?id=N` and `POST /echo`;
  every status and body is checked;
- or `wrk` / `hey` (`--loadgen wrk|hey`), rerun in `--chunk`-second runs,
  with one body-checking client beside it.

It passes when the service still answers at the end, no request failed, and
the resident memory over the second half grows less than
`--max-growth-mb-per-hour` (default 1). Samples go to
`<out>/soak-http-<backend>.csv`, failures to `<out>/failures.txt`.

    python scripts/verify/soak_http.py --fid release/fid.exe --duration 86400   # I6: 24 hours
    python scripts/verify/soak_http.py --fid release/fid-dev --duration 1800 --loadgen wrk   # nightly

`verify-nightly.yml` (job `soak`) runs the 30-minute wrk run on Linux.
`scripts/verify/soak.py` stays the in-process soak (no socket, VF16).

Connection failures that come from the client running out of local ports
(Windows `WSAEADDRINUSE` 10048, Linux `EADDRNOTAVAIL`) are the load
generator's limit, not the service's: they are counted as "waits for a
client port" and retried, not as failures.

## Results

- **Nov 16, the leak.** Through `fid ccompile`, 4 to 8 client threads on the
  same Windows machine: every request answered right, but memory grew with
  the number of requests on kept-alive connections (about 95 bytes per
  `GET /`, 160 per `GET /item`, 265 per `POST /echo`; 40 s of keep-alive load
  took the service from 12.1 to 49.0 MB). One-request connections stayed
  flat.
- **Nov 17, the fix** (below): 90 s and 120 s runs flat at 6.3–6.4 MB
  (396,127 and 496,027 requests, 0 failed); `soak.py --duration 90` flat at
  4.9–6.0 MB.
- **Nov 17, 30 minutes** (release I6; the Nov 16 fid with the Nov 17
  stdlib, 8 client threads, `--duration 1800`): 10,110,046 requests on
  221,738 connections, 0 failed, about 5,600 a second; 6.0 MB at the first
  and last sample, peak 6.1, second-half slope -0.04 MB/hour. `PASS`.
- The 24-hour run (release I6) and the week-long run (VF16) have no
  recorded result:

      python scripts/verify/soak_http.py --fid release/fid.exe --duration 86400
      python scripts/verify/soak_http.py --fid release/fid.exe --duration 604800

  Check that the `ok` column of the csv grows to the end: a client thread
  that dies of the machine's memory limit (`MemoryError`) stops its load
  without counting a failure.

## The keep-alive leak (fixed Nov 17)

`tests/verify/http_keepalive_leak.fd` runs the real connection task
(`stdlib/http.fd` `http_conn_task` with `http_serve_scoped`'s dispatch) in
one process, fed from memory through the TLS hooks (`http_set_tls`), so
`fid run --leaks` reports what a request leaves behind. Before the fix, 900
requests left 1,212 blocks (three per response in `build_response_headers`,
one per POST body in `hc_text`).

Both causes were a value handed over without being taken as a temporary,
so the place that kept it took a second owner (proposal 0004) that was
never dropped:

1. **A call through a function value** (`return h(req)`, lowered as
   `CallPtr`) was not noted as a temporary, so the handler's response was
   duplicated: in `http_scoped_dispatch`, `http_health_handler`,
   `http_conn_task`, `router_dispatch`, `router_dispatch_request` and
   http2's `h2_run_handlers`.
2. **`return copy as str`** in `hc_text`: a cast is no temporary either.

The fix, in the stdlib: a handler's result goes through
`p_str_adopt(h(req) as i64)` (the raw word has the handler's one owner,
which `p_str_adopt` hands over), and `hc_text` returns `p_str_adopt(copy)`.
After it, 90 and 900 requests leave the same blocks, all allocated once in
`main` (globals and function values); `--checked-alloc` is clean.

Left: the compiler could note a `CallPtr` result of a string, Vec, map or
Box type as a temporary, as it does direct calls (the wrappers would stay
correct); function values without captures could be static instead of an
8-byte block each; `soak_http.py` should count and restart a client thread
that dies of an unexpected error, and fail when the request count stops
growing.
