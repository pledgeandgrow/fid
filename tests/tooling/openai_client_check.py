#!/usr/bin/env python3
"""AI45 / AI47: checks of stdlib/openai_server.fd against a running server
(tests/tooling/openai_serve.fd), driven by tests/tooling/openai-server-check.sh.

    python openai_client_check.py api   <port> <api-key>
    python openai_client_check.py limit <port> <api-key>   (server: --max-concurrent 4 --token-ms 40 --timeout-ms 600)
    python openai_client_check.py soak  <port> <api-key> <seconds> <pid> [clients]
    python openai_client_check.py drain <port> <api-key> <admin-token>

Prints `ok ...` / `FAIL ...` lines and exits 1 on a failure. `api` uses the
`openai` Python package when it is installed (and says so when not), plus
plain HTTP for the 50-request status/shape table. The server's model is a
deterministic stub: the checks are about the API, not about the text.
"""

import base64
import http.client
import json
import struct
import subprocess
import sys
import threading
import time

FAILS = []


def ok(msg):
    print("ok   " + msg, flush=True)


def bad(msg):
    print("FAIL " + msg, flush=True)
    FAILS.append(msg)


def req(port, method, path, body=None, key=None, headers=None, raw=None, timeout=30):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    h = {"Content-Type": "application/json"}
    if key is not None:
        h["Authorization"] = "Bearer " + key
    if headers:
        h.update(headers)
    data = raw if raw is not None else (json.dumps(body) if body is not None else None)
    c.request(method, path, body=data, headers=h)
    r = c.getresponse()
    text = r.read().decode("utf-8", "replace")
    c.close()
    return r.status, text, r


def error_shape(text):
    try:
        j = json.loads(text)
    except Exception:
        return False, None
    e = j.get("error") if isinstance(j, dict) else None
    if not isinstance(e, dict):
        return False, None
    good = isinstance(e.get("message"), str) and isinstance(e.get("type"), str) and "param" in e and "code" in e
    return good, e


# ─── api: the openai client, curl-like calls, the 50-request table ─────────

def check_openai_client(port, key):
    try:
        import openai
    except ImportError:
        ok("openai package not installed: client checks skipped")
        return
    cl = openai.OpenAI(base_url="http://127.0.0.1:%d/v1" % port, api_key=key, max_retries=0)
    models = [m.id for m in cl.models.list()]
    if "fides-stub-chat" in models and "fides-stub-embed" in models:
        ok("openai %s: models.list -> %s" % (openai.__version__, models))
    else:
        bad("models.list: %s" % models)
    msgs = [{"role": "system", "content": "You are terse."}, {"role": "user", "content": "Say something about pumps."}]
    r = cl.chat.completions.create(model="fides-stub-chat", messages=msgs, max_tokens=40)
    text = r.choices[0].message.content
    if r.object == "chat.completion" and text and r.usage.total_tokens == r.usage.prompt_tokens + r.usage.completion_tokens and r.choices[0].finish_reason in ("stop", "length"):
        ok("chat.completions.create: %r (%s, usage %s)" % (text, r.choices[0].finish_reason, r.usage.total_tokens))
    else:
        bad("chat: %r" % r)
    # streamed: the same words, one chunk per token, usage at the end
    parts, finish, usage, nchunks = [], None, None, 0
    stream = cl.chat.completions.create(model="fides-stub-chat", messages=msgs, max_tokens=40, stream=True, stream_options={"include_usage": True})
    for ch in stream:
        nchunks += 1
        if ch.usage is not None:
            usage = ch.usage
        for c in ch.choices:
            if c.delta and c.delta.content:
                parts.append(c.delta.content)
            if c.finish_reason:
                finish = c.finish_reason
    if "".join(parts) == text and finish == r.choices[0].finish_reason and usage is not None and usage.completion_tokens == r.usage.completion_tokens:
        ok("streamed chat: %d chunks, the same text, finish %s, usage %d" % (nchunks, finish, usage.total_tokens))
    else:
        bad("streamed chat: %r finish %s usage %s (want %r)" % ("".join(parts), finish, usage, text))
    # embeddings: the client asks for base64 by default and decodes it
    e = cl.embeddings.create(model="fides-stub-embed", input=["the pump runs", "the pump runs", "a different text"])
    v = [d.embedding for d in e.data]
    norm = sum(x * x for x in v[0]) ** 0.5
    if len(v) == 3 and len(v[0]) == 64 and v[0] == v[1] and v[0] != v[2] and abs(norm - 1.0) < 1e-5 and e.usage.prompt_tokens > 0:
        ok("embeddings.create (base64): 3 x %d, unit norm %.7f, same text same vector" % (len(v[0]), norm))
    else:
        bad("embeddings: %d %s %.6f" % (len(v), len(v[0]) if v else 0, norm))
    ef = cl.embeddings.create(model="fides-stub-embed", input="the pump runs", encoding_format="float", dimensions=16)
    if len(ef.data[0].embedding) == 16:
        ok("embeddings.create (float, dimensions=16)")
    else:
        bad("embeddings float: %d" % len(ef.data[0].embedding))
    c = cl.completions.create(model="fides-stub-chat", prompt=["one", "two"], max_tokens=5, n=2)
    if c.object == "text_completion" and len(c.choices) == 4 and all(ch.text for ch in c.choices):
        ok("completions.create: 2 prompts x n=2 -> 4 choices")
    else:
        bad("completions: %r" % c)
    sc = list(cl.completions.create(model="fides-stub-chat", prompt="one", max_tokens=5, stream=True))
    if sc and "".join(x.choices[0].text for x in sc if x.choices) == c.choices[0].text:
        ok("streamed completions: %d chunks, the text of the first choice" % len(sc))
    else:
        bad("streamed completions")
    # named errors through the client
    for exc, kw, label in [
        (openai.NotFoundError, dict(model="no-such-model", messages=msgs), "unknown model -> NotFoundError (404)"),
        (openai.BadRequestError, dict(model="fides-stub-chat", messages=[{"role": "user", "content": "word " * 600}]), "too long a context -> BadRequestError (400)"),
    ]:
        try:
            cl.chat.completions.create(**kw)
            bad(label + ": no error")
        except exc as err:
            ok("%s, code %s" % (label, getattr(err, "code", None)))
        except Exception as err:
            bad("%s: %r" % (label, err))
    try:
        openai.OpenAI(base_url="http://127.0.0.1:%d/v1" % port, api_key="sk-wrong-key-123456", max_retries=0).models.list()
        bad("bad key: no error")
    except openai.AuthenticationError as err:
        ok("bad API key -> AuthenticationError (401), code %s" % getattr(err, "code", None))


def table(port, key):
    long = "word " * 600
    chat = lambda **kw: dict({"model": "fides-stub-chat", "messages": [{"role": "user", "content": "hi"}]}, **kw)
    emb = lambda **kw: dict({"model": "fides-stub-embed", "input": "hi"}, **kw)
    rows = [
        # (label, method, path, body, raw, key, want status, want error code (None: success; "" any/none))
        ("models", "GET", "/v1/models", None, None, key, 200, None),
        ("model by id", "GET", "/v1/models/fides-stub-chat", None, None, key, 200, None),
        ("unknown model by id", "GET", "/v1/models/gpt-9", None, None, key, 404, "model_not_found"),
        ("chat", "POST", "/v1/chat/completions", chat(), None, key, 200, None),
        ("chat n=3", "POST", "/v1/chat/completions", chat(n=3), None, key, 200, None),
        ("chat max_completion_tokens", "POST", "/v1/chat/completions", chat(max_completion_tokens=3), None, key, 200, None),
        ("chat stop", "POST", "/v1/chat/completions", chat(stop=["e"]), None, key, 200, None),
        ("chat content parts", "POST", "/v1/chat/completions", {"model": "fides-stub-chat", "messages": [{"role": "user", "content": [{"type": "text", "text": "hi"}]}]}, None, key, 200, None),
        ("chat assistant null content", "POST", "/v1/chat/completions", {"model": "fides-stub-chat", "messages": [{"role": "user", "content": "a"}, {"role": "assistant", "content": None}, {"role": "user", "content": "b"}]}, None, key, 200, None),
        ("chat unknown model", "POST", "/v1/chat/completions", chat(model="gpt-unknown"), None, key, 404, "model_not_found"),
        ("chat embedding model", "POST", "/v1/chat/completions", chat(model="fides-stub-embed"), None, key, 400, "model_not_supported"),
        ("chat no model", "POST", "/v1/chat/completions", {"messages": [{"role": "user", "content": "hi"}]}, None, key, 400, ""),
        ("chat model not a string", "POST", "/v1/chat/completions", chat(model=7), None, key, 400, ""),
        ("chat no messages", "POST", "/v1/chat/completions", {"model": "fides-stub-chat"}, None, key, 400, ""),
        ("chat messages empty", "POST", "/v1/chat/completions", chat(messages=[]), None, key, 400, ""),
        ("chat messages not array", "POST", "/v1/chat/completions", chat(messages="hi"), None, key, 400, ""),
        ("chat bad role", "POST", "/v1/chat/completions", chat(messages=[{"role": "wizard", "content": "x"}]), None, key, 400, ""),
        ("chat no role", "POST", "/v1/chat/completions", chat(messages=[{"content": "x"}]), None, key, 400, ""),
        ("chat content number", "POST", "/v1/chat/completions", chat(messages=[{"role": "user", "content": 5}]), None, key, 400, ""),
        ("chat context too long", "POST", "/v1/chat/completions", chat(messages=[{"role": "user", "content": long}]), None, key, 400, "context_length_exceeded"),
        ("chat max_tokens past context", "POST", "/v1/chat/completions", chat(max_tokens=600), None, key, 400, "context_length_exceeded"),
        ("chat max_tokens 0", "POST", "/v1/chat/completions", chat(max_tokens=0), None, key, 400, ""),
        ("chat max_tokens -1", "POST", "/v1/chat/completions", chat(max_tokens=-1), None, key, 400, ""),
        ("chat max_tokens 2.5", "POST", "/v1/chat/completions", chat(max_tokens=2.5), None, key, 400, ""),
        ("chat temperature negative", "POST", "/v1/chat/completions", chat(temperature=-0.1), None, key, 400, ""),
        ("chat top_p above 1", "POST", "/v1/chat/completions", chat(top_p=1.1), None, key, 400, ""),
        ("chat n 0", "POST", "/v1/chat/completions", chat(n=0), None, key, 400, ""),
        ("chat n 99", "POST", "/v1/chat/completions", chat(n=99), None, key, 400, ""),
        ("chat stop 5 strings", "POST", "/v1/chat/completions", chat(stop=["a", "b", "c", "d", "e"]), None, key, 400, ""),
        ("chat stream not bool", "POST", "/v1/chat/completions", chat(stream="yes"), None, key, 400, ""),
        ("chat bad JSON", "POST", "/v1/chat/completions", None, "{bad json", key, 400, ""),
        ("chat body an array", "POST", "/v1/chat/completions", None, "[1,2]", key, 400, ""),
        ("chat empty body", "POST", "/v1/chat/completions", None, "", key, 400, ""),
        ("chat GET", "GET", "/v1/chat/completions", None, None, key, 405, "method_not_allowed"),
        ("chat no key", "POST", "/v1/chat/completions", chat(), None, None, 401, ""),
        ("chat wrong key", "POST", "/v1/chat/completions", chat(), None, "sk-wrong-0123456789", 401, "invalid_api_key"),
        ("completions", "POST", "/v1/completions", {"model": "fides-stub-chat", "prompt": "once"}, None, key, 200, None),
        ("completions echo", "POST", "/v1/completions", {"model": "fides-stub-chat", "prompt": "once", "echo": True}, None, key, 200, None),
        ("completions no prompt", "POST", "/v1/completions", {"model": "fides-stub-chat"}, None, key, 400, ""),
        ("completions prompt number", "POST", "/v1/completions", {"model": "fides-stub-chat", "prompt": 12}, None, key, 400, ""),
        ("completions too long", "POST", "/v1/completions", {"model": "fides-stub-chat", "prompt": long}, None, key, 400, "context_length_exceeded"),
        ("completions unknown model", "POST", "/v1/completions", {"model": "davinci-9", "prompt": "x"}, None, key, 404, "model_not_found"),
        ("embeddings", "POST", "/v1/embeddings", emb(), None, key, 200, None),
        ("embeddings list", "POST", "/v1/embeddings", emb(input=["a", "b"]), None, key, 200, None),
        ("embeddings token ids", "POST", "/v1/embeddings", emb(input=[1, 2, 3]), None, key, 200, None),
        ("embeddings token id lists", "POST", "/v1/embeddings", emb(input=[[1, 2], [3]]), None, key, 200, None),
        ("embeddings empty string", "POST", "/v1/embeddings", emb(input=""), None, key, 400, ""),
        ("embeddings empty list", "POST", "/v1/embeddings", emb(input=[]), None, key, 400, ""),
        ("embeddings no input", "POST", "/v1/embeddings", {"model": "fides-stub-embed"}, None, key, 400, ""),
        ("embeddings bad format", "POST", "/v1/embeddings", emb(encoding_format="hex"), None, key, 400, ""),
        ("embeddings chat model", "POST", "/v1/embeddings", emb(model="fides-stub-chat"), None, key, 400, "model_not_supported"),
        ("embeddings too long", "POST", "/v1/embeddings", emb(input=long), None, key, 400, "context_length_exceeded"),
        ("embeddings dimensions 0", "POST", "/v1/embeddings", emb(dimensions=0), None, key, 400, ""),
        ("unknown path", "POST", "/v1/nothing", {}, None, key, 404, ""),
        ("unknown path GET", "GET", "/", None, None, key, 404, ""),
        ("health", "GET", "/health", None, None, None, 200, None),
        ("metrics", "GET", "/metrics", None, None, None, 200, None),
        ("shutdown without token", "POST", "/admin/shutdown", None, "", None, 401, "invalid_admin_token"),
    ]
    good = 0
    for (label, method, path, body, raw, k, want, want_code) in rows:
        try:
            st, text, _ = req(port, method, path, body, k, raw=raw)
        except Exception as err:
            bad("table %s: %r" % (label, err))
            continue
        if st != want:
            bad("table %s: status %d, want %d: %s" % (label, st, want, text[:200]))
            continue
        if want_code is None:
            if path.startswith("/v1/") and st == 200:
                try:
                    json.loads(text)
                except Exception:
                    bad("table %s: 200 without JSON" % label)
                    continue
            good += 1
            continue
        shape, e = error_shape(text)
        if not shape:
            bad("table %s: not OpenAI's error shape: %s" % (label, text[:200]))
            continue
        if want_code and e.get("code") != want_code:
            bad("table %s: code %r, want %r" % (label, e.get("code"), want_code))
            continue
        good += 1
    if good == len(rows):
        ok("%d requests (%d with an error) give the wanted status and OpenAI's error shape"
           % (len(rows), sum(1 for r in rows if r[7] is not None)))
    # too large a body: the HTTP layer's limit, in the error shape
    try:
        st, text, _ = req(port, "POST", "/v1/chat/completions", raw="x" * (17 * 1024 * 1024), key=key)
        shape, e = error_shape(text)
        if st == 413 and shape:
            ok("too large a body -> 413 in the error shape")
        else:
            bad("big body: %d %s" % (st, text[:100]))
    except Exception as err:
        ok("too large a body: connection closed by the server (%s)" % type(err).__name__)


def stream_raw(port, key, body, read_events=None, timeout=30):
    """A streamed request over a raw socket: (status, events list)."""
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    c.request("POST", "/v1/chat/completions", body=json.dumps(body), headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
    r = c.getresponse()
    if r.status != 200:
        text = r.read().decode()
        c.close()
        return r.status, [text]
    events = []
    buf = b""
    while True:
        chunk = r.read1(65536) if hasattr(r, "read1") else r.read(1)
        if not chunk:
            break
        buf += chunk
        while b"\n\n" in buf:
            ev, buf = buf.split(b"\n\n", 1)
            events.append(ev.decode())
            if read_events is not None and len(events) >= read_events:
                c.close()
                return 200, events
    c.close()
    return 200, events


def metric(port, name):
    st, text, _ = req(port, "GET", "/metrics")
    total = 0
    for line in text.splitlines():
        if line.startswith(name + " ") or line.startswith(name + "{"):
            total += int(line.rsplit(" ", 1)[1])
    return total


# ─── limit: the concurrency limit, timeouts, cancellation, back-pressure ──

def check_limit(port, key):
    body = {"model": "fides-stub-chat", "messages": [{"role": "user", "content": "go"}], "stream": True, "max_tokens": 12}
    results = [None] * 12

    def worker(i):
        try:
            results[i] = stream_raw(port, key, body)
        except Exception as err:
            results[i] = (-1, [repr(err)])
    ts = [threading.Thread(target=worker, args=(i,)) for i in range(12)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    statuses = [r[0] for r in results]
    refused = [r for r in results if r[0] == 429]
    served = [r for r in results if r[0] == 200]
    named = all(error_shape(r[1][0])[1] and error_shape(r[1][0])[1].get("code") == "too_many_concurrent_requests" for r in refused)
    done = all(r[1] and r[1][-1].strip() == "data: [DONE]" for r in served)
    if refused and served and named and done and len(served) <= 4 + 2:
        ok("12 streams at once with max_concurrent 4: %d served to [DONE], %d refused with 429 too_many_concurrent_requests" % (len(served), len(refused)))
    else:
        bad("concurrency limit: statuses %s" % statuses)
    r = metric(port, "fides_openai_refused_total")
    if r >= len(refused) and len(refused) > 0:
        ok("/metrics fides_openai_refused_total %d" % r)
    else:
        bad("refused_total %d, refused %d" % (r, len(refused)))
    # timeout: 40 ms a token, 600 ms allowed, 40 tokens asked
    st, text, _ = req(port, "POST", "/v1/chat/completions", {"model": "fides-stub-chat", "messages": [{"role": "user", "content": "a long one please"}], "max_tokens": 40, "n": 4}, key)
    shape, e = error_shape(text)
    if st == 504 and shape and e.get("code") == "request_timeout":
        ok("a generation past the request timeout -> 504 request_timeout")
    else:
        bad("timeout: %d %s" % (st, text[:200]))
    st, ev = stream_raw(port, key, {"model": "fides-stub-chat", "messages": [{"role": "user", "content": "a long one please"}], "max_tokens": 40, "n": 4, "stream": True})
    if st == 200 and any("request_timeout" in x for x in ev) and ev[-1].strip() == "data: [DONE]":
        ok("a stream past the request timeout ends with an error event and [DONE] (%d events)" % len(ev))
    else:
        bad("stream timeout: %s %s" % (st, ev[-2:]))
    # cancellation: read 3 events, hang up
    before = metric(port, "fides_openai_cancelled_total")
    stream_raw(port, key, {"model": "fides-stub-chat", "messages": [{"role": "user", "content": "go"}], "max_tokens": 12, "stream": True}, read_events=3)
    time.sleep(1.5)
    after = metric(port, "fides_openai_cancelled_total")
    if after == before + 1 and metric(port, "fides_openai_streams_active") == 0:
        ok("a client that hangs up mid-stream cancels it (cancelled_total %d -> %d, no stream left)" % (before, after))
    else:
        bad("cancel: %d -> %d" % (before, after))
    # back-pressure: a client that does not read; others are served
    import socket
    s = socket.create_connection(("127.0.0.1", port))
    s.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4096)
    big = json.dumps({"model": "fides-stub-chat", "messages": [{"role": "user", "content": "go"}], "max_tokens": 12, "n": 8, "stream": True})
    s.sendall(("POST /v1/chat/completions HTTP/1.1\r\nHost: x\r\nAuthorization: Bearer %s\r\nContent-Type: application/json\r\nContent-Length: %d\r\n\r\n%s" % (key, len(big), big)).encode())
    time.sleep(1.0)
    t0 = time.time()
    st, text, _ = req(port, "POST", "/v1/embeddings", {"model": "fides-stub-embed", "input": "still here"}, key)
    dt = time.time() - t0
    data = b""
    s.settimeout(20)
    while b"data: [DONE]" not in data:
        chunk = s.recv(65536)
        if not chunk:
            break
        data += chunk
    s.close()
    if st == 200 and dt < 2.0 and b"data: [DONE]" in data:
        ok("a stream whose client does not read waits for it (others served meanwhile in %.0f ms), then finishes" % (dt * 1000))
    else:
        bad("back-pressure: %d %.2f %s" % (st, dt, data[-60:]))


# ─── soak: 16 clients, memory and latency ──────────────────────────────────

def rss_kb(pid):
    try:
        out = subprocess.run(["powershell", "-NoProfile", "-Command", "(Get-Process -Id %d).WorkingSet64" % pid], capture_output=True, text=True, timeout=30).stdout.strip()
        if out:
            return int(out) // 1024
    except Exception:
        pass
    try:
        with open("/proc/%d/status" % pid) as f:
            for line in f:
                if line.startswith("VmRSS:"):
                    return int(line.split()[1])
    except Exception:
        pass
    return -1


def check_soak(port, key, seconds, pid, clients=16):
    stop = time.time() + seconds
    lat = []
    errors = []
    lock = threading.Lock()
    bodies = [
        ("/v1/chat/completions", {"model": "fides-stub-chat", "messages": [{"role": "user", "content": "soak %d"}], "max_tokens": 16}),
        ("/v1/chat/completions", {"model": "fides-stub-chat", "messages": [{"role": "user", "content": "soak %d"}], "max_tokens": 16, "stream": True}),
        ("/v1/embeddings", {"model": "fides-stub-embed", "input": ["soak %d", "more text %d"]}),
        ("/v1/completions", {"model": "fides-stub-chat", "prompt": "soak %d", "max_tokens": 8}),
    ]

    def worker(w):
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=60)
        i = 0
        while time.time() < stop:
            path, body = bodies[(w + i) % len(bodies)]
            b = json.loads(json.dumps(body).replace("%d", str(i)))
            t0 = time.time()
            try:
                c.request("POST", path, body=json.dumps(b), headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
                r = c.getresponse()
                data = r.read()
                if r.status != 200 or (b.get("stream") and not data.rstrip().endswith(b"data: [DONE]")):
                    with lock:
                        errors.append("%d %s" % (r.status, data[:100]))
            except Exception as err:
                with lock:
                    errors.append(repr(err))
                c.close()
                c = http.client.HTTPConnection("127.0.0.1", port, timeout=60)
            with lock:
                lat.append((time.time() - t0) * 1000.0)
            i += 1
        c.close()
    ts = [threading.Thread(target=worker, args=(w,)) for w in range(clients)]
    for t in ts:
        t.start()
    marks = []
    t_start = time.time()
    next_mark = t_start + min(60.0, seconds / 10.0)
    while any(t.is_alive() for t in ts):
        time.sleep(0.5)
        if time.time() >= next_mark:
            marks.append((time.time() - t_start, rss_kb(pid), len(lat)))
            next_mark += max(10.0, seconds / 20.0)
    for t in ts:
        t.join()
    lat.sort()
    p50 = lat[len(lat) // 2] if lat else -1
    p99 = lat[(len(lat) * 99) // 100] if lat else -1
    first = marks[0][1] if marks else -1
    last = rss_kb(pid)
    growth = (last - first) * 100.0 / first if first > 0 else 0.0
    print("     memory (s, KB, requests): %s; at the end %d KB" % (", ".join("(%.0f, %d, %d)" % m for m in marks), last))
    print("     %d requests in %d s from %d clients: p50 %.1f ms, p99 %.1f ms, %d failed" % (len(lat), seconds, clients, p50, p99, len(errors)))
    if errors:
        bad("soak: %d requests failed: %s" % (len(errors), errors[:3]))
    else:
        ok("soak: no request failed (%d requests)" % len(lat))
    if first > 0 and growth <= 5.0:
        ok("soak: memory at the end within 5%% of the first mark (%+.1f%%: %d -> %d KB)" % (growth, first, last))
    else:
        bad("soak: memory grew %+.1f%% (%d -> %d KB)" % (growth, first, last))
    print("SOAK requests=%d p50_ms=%.1f p99_ms=%.1f rss_first_kb=%d rss_last_kb=%d growth_pct=%.2f" % (len(lat), p50, p99, first, last, growth))


# ─── drain: shutdown finishes the running requests ────────────────────────

def check_drain(port, key, admin):
    res = {}

    def long_stream():
        res["s"] = stream_raw(port, key, {"model": "fides-stub-chat", "messages": [{"role": "user", "content": "drain me"}], "max_tokens": 20, "stream": True})
    t = threading.Thread(target=long_stream)
    t.start()
    time.sleep(0.4)
    st, text, _ = req(port, "POST", "/admin/shutdown", raw="", headers={"X-Fides-Admin": admin})
    if st == 200:
        ok("POST /admin/shutdown -> 200")
    else:
        bad("shutdown: %d %s" % (st, text))
    t.join()
    s = res.get("s")
    if s and s[0] == 200 and s[1][-1].strip() == "data: [DONE]":
        ok("the stream running at shutdown finished (%d events, [DONE])" % len(s[1]))
    else:
        bad("drain: %s" % (s,))
    time.sleep(1.0)
    try:
        req(port, "GET", "/v1/models", key=key, timeout=3)
        bad("a request after the drain was answered")
    except Exception as err:
        ok("no new connection after the drain (%s)" % type(err).__name__)


def main(argv):
    mode, port, key = argv[1], int(argv[2]), argv[3]
    if mode == "api":
        check_openai_client(port, key)
        table(port, key)
    elif mode == "limit":
        check_limit(port, key)
    elif mode == "soak":
        clients = int(argv[6]) if len(argv) > 6 else 16
        check_soak(port, key, int(argv[4]), int(argv[5]), clients)
    elif mode == "drain":
        check_drain(port, key, argv[4])
    print("%s: %d failure(s)" % (mode, len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
