#!/bin/bash
# AI46 (aiml-roadmap): Python's grpc client calls the unary Predict and the
# server-streaming Generate of the Fides gRPC inference service
# (stdlib/grpc_infer.fd, tests/tooling/grpc_infer_serve.fd) over h2c on
# 127.0.0.1.
#   FID=release/fid.exe [BACKEND=emit|ccompile] bash tests/tooling/grpc-infer-check.sh
# Run from the repository root. Needs Python 3 with grpcio, grpcio-tools and
# numpy (skipped, said so, without them).
FID=${FID:-release/fid.exe}
case "$FID" in /*|?:*) ;; *) FID="$(pwd)/$FID" ;; esac
export FID_HOME="${FID_HOME:-$(pwd)}"
BACKEND=${BACKEND:-emit}
OUT=${OUT:-${TMPDIR:-/tmp}/fid-grpc-infer-check}
mkdir -p "$OUT/gen"
PY=${PYTHON:-python}
EXE=""
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) EXE=.exe ;; esac
native() { if [ -n "$EXE" ]; then cygpath -m "$1"; else echo "$1"; fi; }
if [ -z "${CC:-}" ] && command -v zig >/dev/null 2>&1; then export CC="zig cc"; fi
if ! "$PY" -c "import grpc, grpc_tools, numpy" 2>/dev/null; then
    echo "ok   skipped: Python has no grpcio / grpcio-tools / numpy"
    exit 0
fi
"$PY" -m grpc_tools.protoc -I tests/tooling/grpc_infer --python_out="$(native "$OUT/gen")" --grpc_python_out="$(native "$OUT/gen")" tests/tooling/grpc_infer/infer.proto || { echo "FAIL protoc"; exit 1; }
SRV="$OUT/grpc_infer_serve_$BACKEND$EXE"
"$FID" $BACKEND tests/tooling/grpc_infer_serve.fd -o "$SRV" > "$OUT/build.log" 2>&1 || { echo "FAIL build: $(tail -3 "$OUT/build.log")"; exit 1; }
echo "ok   built the server with $BACKEND"
rm -f "$OUT/port"
"$SRV" --port-file "$(native "$OUT/port")" --token-ms 25 --max-seconds 300 > "$OUT/srv.out" 2> "$OUT/srv.err" &
SPID=$!
trap 'kill $SPID 2>/dev/null' EXIT
for _ in $(seq 1 100); do [ -s "$OUT/port" ] && break; sleep 0.1; done
PORT=$(tr -d '\r\n' < "$OUT/port")
[ -n "$PORT" ] || { echo "FAIL no port: $(cat "$OUT/srv.out")"; exit 1; }
fail=0
if [ -n "$EXE" ]; then
    LISTEN=$(netstat -ano -p TCP | tr -d '\r' | awk -v p=":$PORT" '$2 ~ p"$" && $4 == "LISTENING" {print $2}')
else
    LISTEN=$(ss -ltn 2>/dev/null | awk -v p=":$PORT" '$4 ~ p"$" {print $4}')
fi
if [ "$LISTEN" = "127.0.0.1:$PORT" ]; then echo "ok   listening on $LISTEN only"; else echo "FAIL listening on: $LISTEN"; fail=1; fi
"$PY" tests/tooling/grpc_infer_client.py "$PORT" "$(native "$OUT/gen")" | sed 's/^/  /'
[ "${PIPESTATUS[0]}" = 0 ] || fail=1
kill $SPID 2>/dev/null
wait $SPID 2>/dev/null
echo "ok   server stopped"
[ $fail = 0 ] && echo "grpc-infer-check: all passed" || echo "grpc-infer-check: FAILED"
exit $fail
