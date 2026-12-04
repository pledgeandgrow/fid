#!/bin/bash
# tests/tooling/fc119-upsert-ir-check.sh -- compiler roadmap FC119:
# `m.insert(k, m.get_or(k, d) + x)` is one probe of the map. The lowering
# (lower.fd Lowerer_fc119_upsert) calls core's HashMap_upsert_slot[_i](m, k)
# once; when it gives the address of k's value word, the block that runs
# next reads the word, adds and stores it back with no other map call. The
# statement as written (get_or, then insert) is left only on the cold
# paths: the key absent (`m.insert(k, d + x)`) or a map that cannot be
# written in place. FID_UPSERT_OFF=1 lowers the statement as written.
#
#   int_on    count_int (integer keys): one upsert_slot_i call, and the
#             block it branches to on a hit calls nothing
#   str_on    count_str (string keys): the same with upsert_slot
#   call_key  count_call (the key is a call): not merged, no upsert call
#   int_off   FID_UPSERT_OFF=1: no upsert call, get_or_i then insert_i
#   output    `fid run` prints the same with the switch on and off
#   bench     (BENCH=1 only) knucleotide built with `emit`, timed with the
#             switch on and off, the same output
#
# The IR is read from `fid explain <file> --stages <fn>` ("IR after
# lowering"), which names each call's callee (`fid dump-ir` prints only
# the instruction kinds).
#
#   FID=<fid> bash tests/tooling/fc119-upsert-ir-check.sh
#
# Prints ok/FAIL lines; exit 1 on a failure.
set -u
cd "$(dirname "$0")/../.." || exit 1
ROOT=$(pwd)
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) X=.exe ;; *) X="" ;; esac
FID="${FID:-release/fid$X}"
case "$FID" in /*|[A-Za-z]:*) ;; *) FID="$ROOT/$FID" ;; esac
export FID_HOME="${FID_HOME:-$(cygpath -m "$ROOT" 2>/dev/null || echo "$ROOT")}"
OUT=build/fc119/check
mkdir -p "$OUT"
OUT=$(cd "$OUT" && pwd)
unset FID_UPSERT_OFF

bad=0
ok() { echo "ok   $*"; }
fail() { echo "FAIL $*"; bad=$((bad + 1)); }

SRC="$OUT/upsert.fd"
cat > "$SRC" <<'EOF'
var g_n: i64 = 0;

fn key_of(i: i64) -> i64 {
    g_n = g_n + 1;
    return i % 5;
}

fn count_int(v: Vec<i64>) -> HashMap<i64, i64> {
    var m: HashMap<i64, i64> = HashMap::new();
    var i: i64 = 0;
    while i < v.len() {
        val k: i64 = v.get(i);
        m.insert(k, m.get_or(k, 0) + 1);
        i = i + 1;
    }
    return m;
}

fn count_str(v: Vec<str>) -> HashMap<str, i64> {
    var m: HashMap<str, i64> = HashMap::new();
    var i: i64 = 0;
    while i < v.len() {
        val w: str = v.get(i);
        m.insert(w, m.get_or(w, 0) + 1);
        i = i + 1;
    }
    return m;
}

fn count_call(n: i64) -> HashMap<i64, i64> {
    var m: HashMap<i64, i64> = HashMap::new();
    var i: i64 = 0;
    while i < n {
        m.insert(key_of(i), m.get_or(key_of(i), 0) + 1);
        i = i + 1;
    }
    return m;
}

fn main() -> i64 {
    var v: Vec<i64> = Vec::new();
    var s: Vec<str> = Vec::new();
    var i: i64 = 0;
    while i < 5000 {
        v.push((i * 7) % 13);
        if i % 3 == 0 {
            s.push("x");
        } else {
            s.push("y");
        }
        i = i + 1;
    }
    val mi: HashMap<i64, i64> = count_int(v);
    val ms: HashMap<str, i64> = count_str(s);
    val mc: HashMap<i64, i64> = count_call(100);
    println(int_to_str(mi.get_or(0, 0)) + " " + int_to_str(mi.get_or(12, 0)) + " " + int_to_str(mi.len()));
    println(int_to_str(ms.get_or("x", 0)) + " " + int_to_str(ms.get_or("y", 0)));
    println(int_to_str(mc.get_or(4, 0)) + " " + int_to_str(g_n));
    return 0;
}
EOF

# lowered <fn> <file> [env...]: the function's IR after lowering
lowered() {
  local fn="$1" out="$2"; shift 2
  env "$@" "$FID" explain "$SRC" --stages "$fn" 2> /dev/null \
    | awk -v h="=== $fn: IR after lowering ===" '
        $0 == h { on = 1; next }
        on && /^=== / { exit }
        on { print }' > "$out"
}

calls() { grep -c "call $1(" "$2"; }

# the block a hit branches to: the first target of the branch after the
# upsert call; prints its call lines
hit_block_calls() {
  awk -v want="$1" '
    index($0, "call " want "(") { seen = 1; next }
    seen && !target && /branch / {
      n = split($0, w, /[ ,]+/)
      for (i = 1; i <= n; i++) if (w[i] ~ /^bb[0-9]+$/) { target = w[i]; break }
      next
    }
    target && $1 == target ":" { inb = 1; next }
    inb && /^  bb[0-9]+:/ { exit }
    inb && /call / { print }' "$2"
}

# int_on
lowered count_int "$OUT/int_on.ir"
if [ ! -s "$OUT/int_on.ir" ]; then
  fail "int_on: no IR for count_int (fid explain --stages)"
else
  n=$(calls HashMap_upsert_slot_i "$OUT/int_on.ir")
  hb=$(hit_block_calls HashMap_upsert_slot_i "$OUT/int_on.ir")
  if [ "$n" = 1 ] && [ -z "$hb" ]; then
    ok "int_on: one HashMap_upsert_slot_i call, no call on the hit path"
  else
    fail "int_on: $n upsert_slot_i calls; hit path calls: ${hb:-none}"
  fi
fi

# str_on
lowered count_str "$OUT/str_on.ir"
n=$(calls HashMap_upsert_slot "$OUT/str_on.ir")
hb=$(hit_block_calls HashMap_upsert_slot "$OUT/str_on.ir")
if [ "$n" = 1 ] && [ -z "$hb" ]; then
  ok "str_on: one HashMap_upsert_slot call, no call on the hit path"
else
  fail "str_on: $n upsert_slot calls; hit path calls: ${hb:-none}"
fi

# call_key
lowered count_call "$OUT/call_key.ir"
n=$(grep -c "call HashMap_upsert_slot" "$OUT/call_key.ir")
g=$(calls HashMap_get_or_i "$OUT/call_key.ir")
if [ "$n" = 0 ] && [ "$g" = 1 ]; then
  ok "call_key: a key with a call is not merged"
else
  fail "call_key: $n upsert calls, $g get_or_i calls (want 0 and 1)"
fi

# int_off
lowered count_int "$OUT/int_off.ir" FID_UPSERT_OFF=1
n=$(grep -c "call HashMap_upsert_slot" "$OUT/int_off.ir")
g=$(calls HashMap_get_or_i "$OUT/int_off.ir")
s=$(calls HashMap_insert_i "$OUT/int_off.ir")
if [ "$n" = 0 ] && [ "$g" = 1 ] && [ "$s" = 1 ]; then
  ok "int_off: FID_UPSERT_OFF=1 gives get_or_i then insert_i (two probes)"
else
  fail "int_off: $n upsert, $g get_or_i, $s insert_i calls (want 0, 1, 1)"
fi

# output
on=$("$FID" run "$SRC" 2>&1 | tr -d '\r')
off=$(FID_UPSERT_OFF=1 "$FID" run "$SRC" 2>&1 | tr -d '\r')
want=$'385 384 13\n1667 3333\n20 200'
if [ "$on" = "$want" ] && [ "$off" = "$want" ]; then
  ok "output: the same with the switch on and off"
else
  fail "output: on [$on] off [$off] want [$want]"
fi

# bench (opt-in: a quiet machine)
if [ "${BENCH:-0}" = 1 ]; then
  KN=bench/game/fides/knucleotide.fd
  if "$FID" emit "$KN" -o "$OUT/kn_on$X" > /dev/null 2>&1 \
     && FID_UPSERT_OFF=1 "$FID" emit "$KN" -o "$OUT/kn_off$X" > /dev/null 2>&1; then
    t0=$(date +%s%N); a=$("$OUT/kn_on$X" | tr -d '\r'); t1=$(date +%s%N)
    b=$("$OUT/kn_off$X" | tr -d '\r'); t2=$(date +%s%N)
    ms_on=$(( (t1 - t0) / 1000000 )); ms_off=$(( (t2 - t1) / 1000000 ))
    if [ "$a" = "$b" ]; then
      ok "bench: knucleotide native ${ms_on} ms with FC119, ${ms_off} ms without, same output"
    else
      fail "bench: knucleotide output differs with FID_UPSERT_OFF=1"
    fi
  else
    fail "bench: emit of $KN failed"
  fi
fi

if [ "$bad" -gt 0 ]; then
  echo "fc119-upsert-ir-check: $bad failure(s)"
  exit 1
fi
echo "fc119-upsert-ir-check: all ok"
