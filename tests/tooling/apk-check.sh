#!/usr/bin/env bash
# XT72: APKs from tools/apk.fd with no Android build tool.
# Builds APKs from a fake arm64 .so (tests/tooling/apk_check.py fake-so:
# an ELF64 ET_DYN header, one PT_LOAD aligned to 16 KiB, filler bytes)
# and checks each with apk_check.py, always: the zip and its CRCs, the
# library stored at a 16 KiB multiple, the binary AndroidManifest.xml
# parsed and checked (NativeActivity, lib_name, SDK levels), the APK
# Signing Block's v2/v3 content digest recomputed and the signatures
# verified in plain Python. When the Android SDK's build tools are found
# ($APKSIGNER/$AAPT2, PATH, $ANDROID_HOME, $ANDROID_SDK_ROOT or
# %LOCALAPPDATA%/Android/Sdk), also `apksigner verify --verbose` and
# `aapt2 dump badging` and `zipalign -c -P 16 4`; skipped otherwise.
#   1. P-256 key (PKCS#8 PEM, made by apk_check.py genkey-ec), v2+v3, assets
#   2. RSA-2048 key (PKCS#8 DER from openssl; skipped without openssl), v2 only
#   3. --unsigned, an x86_64 library, --debuggable
#   4. refusals: no --package, a bad package name, a 4 KiB-aligned library
#      (packed, with a warning), a file that is not ELF without --abi
# The interpreter signs slowly (each run is a minute or more).
# Usage: bash tests/tooling/apk-check.sh [fid]
set -u
cd "$(dirname "$0")/../.." || exit 1
FID="${1:-${FID:-release/fid.exe}}"
export FID_HOME="${FID_HOME:-$(cygpath -m "$(pwd)" 2>/dev/null || pwd)}"
PY=python3
command -v python3 >/dev/null 2>&1 && python3 -c 1 >/dev/null 2>&1 || PY=python
T=$(mktemp -d 2>/dev/null || echo "build/apk-check.$$")
mkdir -p "$T"
TM=$(cygpath -m "$T" 2>/dev/null || echo "$T")
fail=0
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fail=1; }
skip() { echo "skip $1"; }
quiet() { tr -d '\r' | grep -v '^\['; }
CHK="$PY tests/tooling/apk_check.py"

# Android build tools, when this machine has them
find_tool() {
  local name="$1" v d
  for v in "${ANDROID_HOME:-}" "${ANDROID_SDK_ROOT:-}" "${LOCALAPPDATA:+$(cygpath -u "$LOCALAPPDATA" 2>/dev/null)/Android/Sdk}" "$HOME/Android/Sdk" "$HOME/Library/Android/sdk"; do
    [ -n "$v" ] && [ -d "$v/build-tools" ] || continue
    for d in $(ls -1 "$v/build-tools" 2>/dev/null | sort -V -r); do
      for f in "$v/build-tools/$d/$name" "$v/build-tools/$d/$name.bat" "$v/build-tools/$d/$name.exe"; do
        [ -f "$f" ] && { echo "$f"; return 0; }
      done
    done
  done
  command -v "$name" 2>/dev/null && return 0
  return 1
}
APKSIGNER="${APKSIGNER:-$(find_tool apksigner || true)}"
AAPT2="${AAPT2:-$(find_tool aapt2 || true)}"
ZIPALIGN="${ZIPALIGN:-$(find_tool zipalign || true)}"

android_tools() {  # apk label package abi
  local apk="$1" what="$2" pkg="$3" abi="$4"
  if [ -n "$APKSIGNER" ] && [ "$what" != unsigned ]; then
    if "$APKSIGNER" verify --verbose --min-sdk-version 24 "$apk" > "$T/as.txt" 2>&1 \
       && grep -q "Verified using v2 scheme (APK Signature Scheme v2): true" "$T/as.txt"; then
      ok "$what: apksigner verify ($(tr -d '\r' < "$T/as.txt" | grep -c ': true') schemes true)"
    else
      bad "$what: apksigner verify"; tr -d '\r' < "$T/as.txt" | head -12 | sed 's/^/    | /'
    fi
  else
    skip "$what: apksigner (not found, or the APK is unsigned)"
  fi
  if [ -n "$ZIPALIGN" ]; then
    if "$ZIPALIGN" -c -P 16 4 "$apk" > "$T/za.txt" 2>&1; then
      ok "$what: zipalign -c -P 16 4"
    else
      bad "$what: zipalign -c -P 16 4"; tr -d '\r' < "$T/za.txt" | head -8 | sed 's/^/    | /'
    fi
  else
    skip "$what: zipalign (not found)"
  fi
  if [ -n "$AAPT2" ]; then
    if "$AAPT2" dump badging "$apk" > "$T/ab.txt" 2>&1 \
       && grep -q "package: name='$pkg'" "$T/ab.txt" && grep -q "native-code: '$abi'" "$T/ab.txt"; then
      ok "$what: aapt2 dump badging (package $pkg, native-code $abi)"
    else
      bad "$what: aapt2 dump badging"; tr -d '\r' < "$T/ab.txt" | head -12 | sed 's/^/    | /'
    fi
  else
    skip "$what: aapt2 (not found)"
  fi
}

run_apk() {  # label expected-status args...
  local what="$1" want="$2"; shift 2
  "$FID" run tools/apk.fd "$@" > "$T/run.txt" 2>&1
  local st=$?
  if [ "$st" != "$want" ]; then
    bad "$what: exit $st, wanted $want"; quiet < "$T/run.txt" | head -8 | sed 's/^/    | /'
    return 1
  fi
  return 0
}

$CHK fake-so "$TM/libhello.so" || { echo "FAIL fake-so"; exit 1; }
$CHK genkey-ec "$TM/ec" || { echo "FAIL genkey-ec"; exit 1; }
mkdir -p "$T/assets/sub"
printf 'hello\n' > "$T/assets/a.txt"
printf 'world\n' > "$T/assets/sub/b.txt"

# 1. P-256, PEM key, v2 + v3, assets
if run_apk "ec" 0 --lib "$TM/libhello.so" --package org.fides.hello --name "Hello Fid" \
     --key "$TM/ec.pem" --assets "$TM/assets" --version-code 7 --version-name 1.2.3 -o "$TM/ec.apk"; then
  ok "ec: built ($(quiet < "$T/run.txt" | head -1))"
  if $CHK check "$TM/ec.apk" --package org.fides.hello --lib-name hello --label "Hello Fid" \
       --version-code 7 --version-name 1.2.3 --asset a.txt --asset sub/b.txt > "$T/c.txt" 2>&1; then
    ok "ec: apk_check.py ($(grep -c '^ok' "$T/c.txt") checks)"
  else
    bad "ec: apk_check.py"; sed 's/^/    | /' "$T/c.txt"
  fi
  android_tools "$T/ec.apk" ec org.fides.hello arm64-v8a
fi

# 2. RSA-2048, DER PKCS#8, v2 only
if command -v openssl >/dev/null 2>&1 && openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:2048 -outform DER -out "$TM/rsa.der" > /dev/null 2>&1; then
  if run_apk "rsa" 0 --lib "$TM/libhello.so" --package org.fides.rsa --lib-name game \
       --key "$TM/rsa.der" --no-v3 --min-sdk 26 --target-sdk 34 -o "$TM/rsa.apk"; then
    ok "rsa: built ($(quiet < "$T/run.txt" | head -1))"
    if $CHK check "$TM/rsa.apk" --package org.fides.rsa --lib-name game --label game \
         --min-sdk 26 --target-sdk 34 --no-v3 > "$T/c.txt" 2>&1; then
      ok "rsa: apk_check.py ($(grep -c '^ok' "$T/c.txt") checks)"
    else
      bad "rsa: apk_check.py"; sed 's/^/    | /' "$T/c.txt"
    fi
    android_tools "$T/rsa.apk" rsa org.fides.rsa arm64-v8a
  fi
else
  skip "rsa: openssl not found"
fi

# 3. unsigned, x86_64, debuggable
$CHK fake-so "$TM/libx.so" --machine 62
if run_apk "unsigned" 0 --lib "$TM/libx.so" --package org.fides.x --unsigned --debuggable -o "$TM/x.apk"; then
  if $CHK check "$TM/x.apk" --package org.fides.x --lib-name x --label x --abi x86_64 --unsigned > "$T/c.txt" 2>&1; then
    ok "unsigned: apk_check.py ($(grep -c '^ok' "$T/c.txt") checks)"
  else
    bad "unsigned: apk_check.py"; sed 's/^/    | /' "$T/c.txt"
  fi
  android_tools "$T/x.apk" unsigned org.fides.x x86_64
fi

# 4. refusals and warnings
run_apk "no package" 2 --lib "$TM/libhello.so" --unsigned -o "$TM/n.apk" && ok "no --package: exit 2"
run_apk "bad package" 2 --lib "$TM/libhello.so" --package hello --unsigned -o "$TM/n.apk" && ok "package 'hello': exit 2"
printf 'not an elf' > "$T/libjunk.so"
run_apk "not ELF" 1 --lib "$TM/libjunk.so" --package org.fides.j --unsigned -o "$TM/n.apk" \
  && grep -q "not an ELF file" "$T/run.txt" && ok "a file that is not ELF, no --abi: exit 1"
$CHK fake-so "$TM/lib4k.so" --align 4096
if run_apk "4k" 0 --lib "$TM/lib4k.so" --package org.fides.k --unsigned -o "$TM/k.apk"; then
  grep -q "16 KiB pages" "$T/run.txt" && ok "a 4 KiB-aligned library: packed with a warning" \
    || bad "a 4 KiB-aligned library: no warning"
fi

[ "$fail" = 0 ] && echo "apk-check: all passed" || echo "apk-check: FAILED"
exit $fail
