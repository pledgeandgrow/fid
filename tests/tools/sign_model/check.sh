#!/usr/bin/env bash
# tools/sign_model.fd (aiml-roadmap AI65): the Done-when of the goal, on
# the command line. A model directory is signed; it loads; a weight file
# changed by one byte is refused; a wrong key is refused; an unsigned model
# is refused unless --allow-unsigned is given; a model that needs a newer
# engine is refused.
#
#   bash tests/tools/sign_model/check.sh
#
# FID: the compiler (default release/fid.exe). BACKEND: ccompile (default)
# or emit, how the tool is built. OUT: where the tool and the model go.
set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
cd "$ROOT" || exit 2
FID="${FID:-release/fid.exe}"
BACKEND="${BACKEND:-ccompile}"
OUT="${OUT:-${TMPDIR:-/tmp}/fid-sign-model-check}"
if [ -z "${CC:-}" ] && command -v zig >/dev/null 2>&1; then export CC="zig cc"; fi
case "$(uname -s 2>/dev/null)" in
    MINGW*|MSYS*|CYGWIN*) EXE=".exe"; export FID_HOME="$(cygpath -w "$ROOT")" ;;
    *) EXE=""; export FID_HOME="$ROOT" ;;
esac
mkdir -p "$OUT"
tool="$OUT/sign_model$EXE"
if ! "$FID" "$BACKEND" tools/sign_model.fd -o "$tool" > "$OUT/build.txt" 2>&1 || [ ! -f "$tool" ]; then
    echo "FAIL: tools/sign_model.fd does not build ($BACKEND)"; grep -v '^\[' "$OUT/build.txt" | tail -5; exit 1
fi
pass=0
fail=0
# want: 0 or 1 (the exit status), a text the output must hold, then the command
check() {
    local name="$1" want="$2" text="$3"; shift 3
    local got=0
    "$tool" "$@" > "$OUT/$name.txt" 2>&1 || got=$?
    if [ "$got" = "$want" ] && grep -qF -- "$text" "$OUT/$name.txt"; then
        pass=$((pass + 1)); echo "ok   $name (exit $got): $(head -1 "$OUT/$name.txt" | tr -d '\r')"
    else
        fail=$((fail + 1)); echo "FAIL $name: exit $got, wanted $want and '$text'"; sed 's/^/     /' "$OUT/$name.txt"
    fi
}
M="$OUT/model"
rm -rf "$M" "$OUT/key" "$OUT/key.pub" "$OUT/other" "$OUT/other.pub"
mkdir -p "$M/weights"
printf '{"hidden": 8, "layers": 2}\n' > "$M/config.json"
head -c 4096 /dev/urandom > "$M/weights/model.safetensors"
printf 'a\nb\n' > "$M/tokenizer.txt"
# keys: the RFC 8032 test 1 seed (its public key is known) and a random one
check keygen 0 "d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a" \
    keygen "$OUT/key" --seed 9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60
check keygen_random 0 "" keygen "$OUT/other"
cp "$OUT/key" "$OUT/key.before"
cp "$OUT/key.pub" "$OUT/key.pub.before"
check keygen_no_clobber 1 "refusing to overwrite" keygen "$OUT/key" --seed 9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60
if cmp -s "$OUT/key" "$OUT/key.before" && cmp -s "$OUT/key.pub" "$OUT/key.pub.before"; then
    pass=$((pass + 1)); echo "ok   keygen_preserves_existing_pair"
else
    fail=$((fail + 1)); echo "FAIL keygen_preserves_existing_pair"
fi
check sign 0 "signed" sign "$M" --key "$OUT/key" --name tiny --min-engine 0.8.7
check verify_signed 0 "signed by the pinned key" verify "$M" --pubkey "$OUT/key.pub"
check verify_signed_hex 0 "ok" verify "$M" --pubkey d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a
check verify_wrong_key 1 "another key" verify "$M" --pubkey "$OUT/other.pub"
check verify_old_engine 1 "needs engine 0.8.7" verify "$M" --pubkey "$OUT/key.pub" --engine 0.8.6
# one byte of the weights changed, then put back
cp "$M/weights/model.safetensors" "$OUT/w.orig"
python -c "import sys; p=sys.argv[1]; b=bytearray(open(p,'rb').read()); b[1000]^=1; open(p,'wb').write(b)" "$M/weights/model.safetensors"
check verify_byte_changed 1 "does not match its sha256" verify "$M" --pubkey "$OUT/key.pub"
check verify_byte_changed_allow 1 "does not match its sha256" verify "$M" --pubkey "$OUT/key.pub" --allow-unsigned
cp "$OUT/w.orig" "$M/weights/model.safetensors"
check verify_restored 0 "signed by the pinned key" verify "$M" --pubkey "$OUT/key.pub"
# unsigned
mv "$M/fides-model.sig" "$OUT/sig.orig"
check verify_unsigned 1 "unsigned model" verify "$M" --pubkey "$OUT/key.pub"
check verify_unsigned_allowed 0 "unsigned, allowed" verify "$M" --pubkey "$OUT/key.pub" --allow-unsigned
check manifest_only 0 "unsigned" manifest "$M" --name tiny
check verify_manifest_only 1 "unsigned model" verify "$M" --pubkey "$OUT/key.pub"
check verify_manifest_only_allowed 0 "unsigned, allowed" verify "$M" --allow-unsigned
rm -f "$M/fides-model.json"
check verify_no_manifest 1 "no manifest" verify "$M" --pubkey "$OUT/key.pub" --allow-unsigned
check sign_newer_engine 0 "min engine 9.0.0" sign "$M" --key "$OUT/key" --min-engine 9.0.0
check verify_newer_engine 1 "needs engine 9.0.0" verify "$M" --pubkey "$OUT/key.pub"
check usage 2 "usage" frobnicate
# the streaming SHA-256 across 64 KiB windows: sizes on and off the window
B="$OUT/big"
rm -rf "$B"; mkdir -p "$B"
for n in 0 55 64 65535 65536 65537 131072 200001; do head -c $n /dev/urandom > "$B/f$n.bin"; done
check manifest_big 0 "8 files" manifest "$B"
if python - "$B" > "$OUT/big_sha.txt" 2>&1 <<'EOF'
import hashlib, json, os, sys
d = sys.argv[1]
m = json.load(open(os.path.join(d, "fides-model.json")))
bad = 0
for f in m["files"]:
    b = open(os.path.join(d, f["path"]), "rb").read()
    if hashlib.sha256(b).hexdigest() != f["sha256"] or len(b) != f["size"]:
        print("differs", f["path"]); bad += 1
print("checked", len(m["files"]))
sys.exit(1 if bad else 0)
EOF
then pass=$((pass + 1)); echo "ok   big_sha256: $(tail -1 "$OUT/big_sha.txt")"
else fail=$((fail + 1)); echo "FAIL big_sha256"; cat "$OUT/big_sha.txt"; fi
echo "sign_model: $pass ok, $fail failed ($BACKEND)"
[ "$fail" = 0 ]
