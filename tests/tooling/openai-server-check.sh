#!/bin/bash
# AI45 / AI47 (aiml-roadmap): the OpenAI-compatible server of
# stdlib/openai_server.fd (tests/tooling/openai_serve.fd), on 127.0.0.1 only.
#   FID=release/fid.exe [BACKEND=emit|ccompile] [SOAK_S=600] \
#     bash tests/tooling/openai-server-check.sh
# Run from the repository root. Needs Python 3; the `openai` package makes
# the client checks run (without it they are skipped, said so). Checks:
#   1. the server listens on 127.0.0.1 only (netstat/ss);
#   2. the openai client: models, a chat, a streamed chat (the same text),
#      embeddings (base64 and float), completions, streamed completions,
#      NotFoundError / BadRequestError / AuthenticationError;
#   3. curl: a chat, a streamed chat ([DONE]) and an embedding;
#   4. 56 requests (an unknown model, too long a context, bad bodies among
#      them) give OpenAI's status codes and error shape; a body over the
#      limit gives 413;
#   5. FIDES_TRACE=1: one "openai.request" span line per request on stderr;
#      /metrics in the Prometheus text format;
#   6. a second server (max_concurrent 4, 40 ms a token, a 600 ms request
#      timeout): the named 429 refusal, 504 request_timeout (plain and in a
#      stream), a hang-up cancels its stream, a client that does not read
#      holds back only its own stream;
#   7. a third: /admin/shutdown lets the running stream finish, then the
#      process exits 0;
#   8. SOAK_S > 0: 16 clients for SOAK_S seconds against a fourth server:
#      no failed request, memory at the end within 5% of the first mark,
#      p50/p99 latency (the SOAK line).
FID=${FID:-release/fid.exe}
case "$FID" in /*|?:*) ;; *) FID="$(pwd)/$FID" ;; esac
export FID_HOME="${FID_HOME:-$(pwd)}"
BACKEND=${BACKEND:-emit}
OUT=${OUT:-${TMPDIR:-/tmp}/fid-openai-check}
mkdir -p "$OUT"
PY=${PYTHON:-python}
KEY=sk-fides-test-0123456789
ADMIN=admin-$RANDOM$RANDOM
fail=0
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fail=1; }
EXE=""
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) EXE=.exe ;; esac
native() { if [ -n "$EXE" ]; then cygpath -m "$1"; else echo "$1"; fi; }
if [ -z "${CC:-}" ] && command -v zig >/dev/null 2>&1; then export CC="zig cc"; fi

SRV="$OUT/openai_serve_$BACKEND$EXE"
if [ "$BACKEND" = emit ]; then
    "$FID" emit tests/tooling/openai_serve.fd -o "$SRV" > "$OUT/build.log" 2>&1 || { echo "FAIL build: $(tail -3 "$OUT/build.log")"; exit 1; }
else
    "$FID" ccompile tests/tooling/openai_serve.fd -o "$SRV" > "$OUT/build.log" 2>&1 || { echo "FAIL build: $(tail -3 "$OUT/build.log")"; exit 1; }
fi
ok "built the server with $BACKEND"

PIDS=()
cleanup() { for p in "${PIDS[@]}"; do kill "$p" 2>/dev/null; done; }
trap cleanup EXIT

# start <name> <args...>: starts a server, sets PORT and SPID
start() {
    local name="$1"; shift
    rm -f "$OUT/$name.port"
    "$SRV" --port-file "$(native "$OUT/$name.port")" --api-key "$KEY" --admin-token "$ADMIN" "$@" > "$OUT/$name.out" 2> "$OUT/$name.err" &
    SPID=$!
    PIDS+=("$SPID")
    for _ in $(seq 1 100); do [ -s "$OUT/$name.port" ] && break; sleep 0.1; done
    PORT=$(tr -d '\r\n' < "$OUT/$name.port" 2>/dev/null)
    if [ -z "$PORT" ]; then bad "$name: no port ($(cat "$OUT/$name.out" "$OUT/$name.err" | tail -3))"; return 1; fi
    # the OS pid (Windows: of the .exe; bash's $! is MSYS's)
    WPID=$SPID
    if [ -n "$EXE" ] && [ -r /proc/$SPID/winpid ]; then WPID=$(cat /proc/$SPID/winpid); fi
    return 0
}

stop() {  # stop <name>: /admin/shutdown, wait for the exit
    curl -s -X POST "http://127.0.0.1:$PORT/admin/shutdown" -H "X-Fides-Admin: $ADMIN" > /dev/null
    for _ in $(seq 1 100); do kill -0 "$SPID" 2>/dev/null || break; sleep 0.1; done
    if kill -0 "$SPID" 2>/dev/null; then bad "$1: still running after shutdown"; kill "$SPID"; return; fi
    wait "$SPID"; local rc=$?
    if [ $rc = 0 ] && grep -q "stopped after" "$OUT/$1.out"; then ok "$1: shut down, exit 0 ($(grep 'stopped after' "$OUT/$1.out" | tr -d '\r'))"; else bad "$1: exit $rc"; fi
}

# ── server A: the API
FIDES_TRACE=1 start a || exit 1
ok "server A on 127.0.0.1:$PORT"
if [ -n "$EXE" ]; then
    LISTEN=$(netstat -ano -p TCP | tr -d '\r' | awk -v p=":$PORT" '$2 ~ p"$" && $4 == "LISTENING" {print $2}')
else
    LISTEN=$(ss -ltn 2>/dev/null | awk -v p=":$PORT" '$4 ~ p"$" {print $4}')
fi
if [ "$LISTEN" = "127.0.0.1:$PORT" ]; then ok "1. listening on $LISTEN only"; else bad "1. listening on: $LISTEN"; fi
"$PY" tests/tooling/openai_client_check.py api "$PORT" "$KEY" | sed 's/^/  /'
[ "${PIPESTATUS[0]}" = 0 ] || fail=1
# curl
C1=$(curl -s "http://127.0.0.1:$PORT/v1/chat/completions" -H "Authorization: Bearer $KEY" -H "Content-Type: application/json" -d '{"model":"fides-stub-chat","messages":[{"role":"user","content":"curl says hi"}]}')
if echo "$C1" | grep -q '"object":"chat.completion"'; then ok "3. curl chat: $(echo "$C1" | head -c 160)..."; else bad "3. curl chat: $C1"; fi
C2=$(curl -sN "http://127.0.0.1:$PORT/v1/chat/completions" -H "Authorization: Bearer $KEY" -d '{"model":"fides-stub-chat","messages":[{"role":"user","content":"curl says hi"}],"stream":true}')
NEV=$(echo "$C2" | grep -c '^data: ')
if echo "$C2" | tail -3 | grep -q '^data: \[DONE\]' && [ "$NEV" -gt 3 ]; then ok "3. curl streamed chat: $NEV events, data: [DONE]"; else bad "3. curl stream: $(echo "$C2" | tail -3)"; fi
C3=$(curl -s "http://127.0.0.1:$PORT/v1/embeddings" -H "Authorization: Bearer $KEY" -d '{"model":"fides-stub-embed","input":"curl embeds this","dimensions":8}')
if echo "$C3" | grep -q '"object":"embedding"'; then ok "3. curl embedding: $(echo "$C3" | head -c 140)..."; else bad "3. curl embedding: $C3"; fi
M=$(curl -s "http://127.0.0.1:$PORT/metrics")
if echo "$M" | grep -q '^# TYPE fides_openai_requests_total counter' && echo "$M" | grep -q 'fides_openai_request_duration_ms_bucket{endpoint="chat_completions",le="+Inf"}'; then ok "5. /metrics: $(echo "$M" | grep -c '^fides_') series lines"; else bad "5. /metrics: $(echo "$M" | head -5)"; fi
stop a
NSP=$(grep -c '"span":"openai.request"' "$OUT/a.err")
NREQ=$(grep 'stopped after' "$OUT/a.out" | tr -dc '0-9')
if [ "$NSP" -gt 50 ] && [ "$NSP" -ge $((NREQ - 1)) ]; then ok "5. FIDES_TRACE=1: $NSP openai.request spans for $NREQ requests, e.g. $(grep -m1 '"span":"openai.request"' "$OUT/a.err")"; else bad "5. traces: $NSP spans for $NREQ requests"; fi

# ── server B: limit, timeout, cancellation, back-pressure
start b --max-concurrent 4 --token-ms 40 --timeout-ms 600 || exit 1
"$PY" tests/tooling/openai_client_check.py limit "$PORT" "$KEY" | sed 's/^/  /'
[ "${PIPESTATUS[0]}" = 0 ] || fail=1
stop b

# ── server C: a draining shutdown
start c --token-ms 50 || exit 1
"$PY" tests/tooling/openai_client_check.py drain "$PORT" "$KEY" "$ADMIN" | sed 's/^/  /'
[ "${PIPESTATUS[0]}" = 0 ] || fail=1
for _ in $(seq 1 50); do kill -0 "$SPID" 2>/dev/null || break; sleep 0.1; done
if kill -0 "$SPID" 2>/dev/null; then bad "7. server C still running"; else wait "$SPID"; rc=$?; [ $rc = 0 ] && ok "7. server C exited 0 after the drain" || bad "7. server C exit $rc"; fi

# ── server D: soak
if [ "${SOAK_S:-0}" -gt 0 ]; then
    start d --idle-ms 60000 || exit 1
    "$PY" tests/tooling/openai_client_check.py soak "$PORT" "$KEY" "$SOAK_S" "$WPID" "${SOAK_CLIENTS:-16}" | sed 's/^/  /'
    [ "${PIPESTATUS[0]}" = 0 ] || fail=1
    stop d
fi
[ $fail = 0 ] && echo "openai-server-check: all passed" || echo "openai-server-check: FAILED"
exit $fail
