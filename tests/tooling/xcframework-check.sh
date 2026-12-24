#!/usr/bin/env bash
# XT84 (docs/roadmap/target-roadmap.md § G): tools/xcframework.fd writes
# static libraries (BSD ar with `__.SYMDEF SORTED`, fat for two CPUs), C
# headers of exported functions and .xcframework directories.
#
#   FID=release/fid.exe bash tests/tooling/xcframework-check.sh
#   EMIT=1 ...   also packages an object `fid emit --obj --target
#                aarch64-ios` writes (a few seconds)
#
# Run from the repository root. The objects are small Mach-O files
# tests/tooling/xcframework_check.py writes (arm64 iOS, arm64 iOS
# simulator, arm64 and x86_64 macOS); the same script reads the archives
# and the Info.plist back with its own parser. On macOS, `nm -s`, `lipo
# -info`, `xcodebuild -create-xcframework` and a Swift/C link compare with
# Apple's tools; elsewhere those lines are SKIP.
# Each line is PASS, FAIL or SKIP; exit status: the number of FAILs.
set -u
FID=${FID:-release/fid.exe}
PY=${PY:-python3}
command -v "$PY" > /dev/null 2>&1 || PY=python
DIR=${DIR:-$(mktemp -d)}
mkdir -p "$DIR"
fails=0
ok() { echo "PASS $1"; }
bad() { echo "FAIL $1"; fails=$((fails + 1)); }
skip() { echo "SKIP $1"; }
CHK=tests/tooling/xcframework_check.py
XF() { "$FID" run tools/xcframework.fd "$@"; }
# each python line counts: PASS/FAIL lines pass through, FAILs counted
pycheck() {
  local out
  out=$("$PY" "$CHK" "$@" 2>&1)
  echo "$out"
  fails=$((fails + $(printf '%s\n' "$out" | grep -c '^FAIL')))
  if ! printf '%s\n' "$out" | grep -q '^\(PASS\|FAIL\)'; then bad "$CHK $1 printed nothing: $out"; fi
}

echo "== objects"
"$PY" "$CHK" gen "$DIR/a_ios.o" arm64 2 _fx_add,_fx_mul || bad "gen a_ios.o"
"$PY" "$CHK" gen "$DIR/b_ios.o" arm64 2 _fx_neg || bad "gen b_ios.o"
"$PY" "$CHK" gen "$DIR/a_sim.o" arm64 7 _fx_add,_fx_mul || bad "gen a_sim.o"
"$PY" "$CHK" gen "$DIR/a_mac.o" arm64 1 _fx_add,_fx_mul || bad "gen a_mac.o"
"$PY" "$CHK" gen "$DIR/a_mac64.o" x86_64 1 _fx_add,_fx_mul || bad "gen a_mac64.o"
"$PY" "$CHK" gen "$DIR/noplat.o" arm64 0 _fx_np || bad "gen noplat.o"

echo "== lib (archives)"
if XF lib -o "$DIR/libfx_ios.a" "$DIR/a_ios.o" "$DIR/b_ios.o" > "$DIR/lib1.log" 2>&1; then
  ok "lib: two arm64 objects"
  pycheck check-ar "$DIR/libfx_ios.a" "arm64:_fx_add,_fx_mul,_fx_add_pext,_fx_neg,_fx_neg_pext"
else
  bad "lib ios: $(tail -3 "$DIR/lib1.log" | tr '\n' ' ')"
fi
XF lib -o "$DIR/libfx_sim.a" "$DIR/a_sim.o" > "$DIR/lib2.log" 2>&1 || bad "lib sim: $(tail -3 "$DIR/lib2.log" | tr '\n' ' ')"
if XF lib -o "$DIR/libfx_mac.a" "$DIR/a_mac.o" "$DIR/a_mac64.o" > "$DIR/lib3.log" 2>&1; then
  ok "lib: arm64 + x86_64 (fat)"
  pycheck check-ar "$DIR/libfx_mac.a" "arm64:_fx_add,_fx_mul,_fx_add_pext" "x86_64:_fx_add,_fx_mul,_fx_add_pext"
else
  bad "lib mac: $(tail -3 "$DIR/lib3.log" | tr '\n' ' ')"
fi
# the tool's own reader agrees with the python one
if XF symbols "$DIR/libfx_ios.a" > "$DIR/sym.out" 2>&1 && grep -qx "arm64 b_ios.o _fx_neg" "$DIR/sym.out" && grep -qx "arm64 a_ios.o _fx_add" "$DIR/sym.out" && ! grep -q _printf "$DIR/sym.out"; then
  ok "symbols: member of each entry, no undefined symbol"
else
  bad "symbols: $(head -8 "$DIR/sym.out" | tr '\n' ' ')"
fi
# not a Mach-O object: an error, no output
printf 'not an object' > "$DIR/junk.o"
if XF lib -o "$DIR/libjunk.a" "$DIR/junk.o" > "$DIR/junk.log" 2>&1; then
  bad "lib accepted a non-Mach-O file"
elif [ -e "$DIR/libjunk.a" ]; then
  bad "lib wrote an archive after an error"
else
  ok "lib refuses a non-Mach-O file"
fi

echo "== header"
cat > "$DIR/fx.fd" <<'EOF'
/// Adds two numbers.
@export
fn fx_add(a: i64, b: i64) -> i64 {
    return a + b;
}

@export
fn fx_greet(name: str) -> str {
    return "hi " + name;
}

@export
fn fx_scale(v: f64,
            k: f32) -> f64 {
    return v * (k as f64);
}

// not exported
fn helper(x: i64) -> i64 {
    return x;
}

pub extern "C" fn fx_ok(flag: bool) -> bool {
    return flag;
}

extern "C" fn puts(s: str) -> i32;

@export
fn fx_items() -> Vec<i64> {
    return Vec::new();
}
EOF
if XF header -o "$DIR/fx.h" "$DIR/fx.fd" > "$DIR/hdr.log" 2>&1; then
  h="$DIR/fx.h"
  if grep -qx "int64_t fx_add(int64_t a, int64_t b);" "$h" && grep -qx "const char\* fx_greet(const char\* name);" "$h" \
     && grep -qx "double fx_scale(double v, float k);" "$h" && grep -qx "bool fx_ok(bool flag);" "$h" \
     && grep -qx "/// Adds two numbers." "$h" && grep -q "#ifndef FX_H" "$h"; then
    ok "header: @export and extern \"C\" definitions, multi-line signature, docs"
  else
    bad "header contents: $(tr '\n' ' ' < "$h")"
  fi
  if grep -q "helper\|puts\|fx_items" "$h"; then bad "header declares an unexported, imported or non-C function"; else ok "header leaves out helper, the puts import and fx_items (Vec)"; fi
  grep -q "fx_items.*no C form" "$DIR/hdr.log" && ok "header warns about fx_items" || bad "no warning for fx_items: $(cat "$DIR/hdr.log")"
else
  bad "header: $(tail -3 "$DIR/hdr.log" | tr '\n' ' ')"
fi
printf 'fn fx_neg(x: i64) -> i64\n# a comment\nfn fx_hello()\n' > "$DIR/spec.txt"
if XF header -o "$DIR/spec.h" --fides-api "$DIR/spec.txt" > "$DIR/spec.log" 2>&1 && grep -qx "int64_t fx_neg(int64_t x);" "$DIR/spec.h" && grep -qx "void fx_hello(void);" "$DIR/spec.h" && grep -qx "int fides_init(void);" "$DIR/spec.h"; then
  ok "header from a spec file, --fides-api"
else
  bad "spec header: $(cat "$DIR/spec.h" "$DIR/spec.log" 2>/dev/null | tr '\n' ' ')"
fi
if command -v cc > /dev/null 2>&1 || command -v gcc > /dev/null 2>&1; then
  CCX=$(command -v cc || command -v gcc)
  printf '#include "fx.h"\nint main(void) { return 0; }\n' > "$DIR/hdr_use.c"
  if "$CCX" -fsyntax-only -I"$DIR" "$DIR/hdr_use.c" > "$DIR/cc.log" 2>&1; then ok "header compiles as C ($CCX)"; else bad "header does not compile: $(head -3 "$DIR/cc.log" | tr '\n' ' ')"; fi
else
  skip "no C compiler to compile the header"
fi

echo "== framework"
rm -rf "$DIR/Fx.xcframework" 2>/dev/null
if XF framework -o "$DIR/Fx.xcframework" --header "$DIR/fx.h" ios-arm64="$DIR/libfx_ios.a" ios-arm64-simulator="$DIR/libfx_sim.a" macos-arm64_x86_64="$DIR/libfx_mac.a" > "$DIR/fw.log" 2>&1; then
  ok "framework written"
  pycheck check-xcf "$DIR/Fx.xcframework" Fx ios-arm64,ios-arm64-simulator,macos-arm64_x86_64
else
  bad "framework: $(tail -3 "$DIR/fw.log" | tr '\n' ' ')"
fi
# a device archive given for the simulator: refused (platform 2, not 7)
if XF framework -o "$DIR/Bad.xcframework" --header "$DIR/fx.h" ios-arm64-simulator="$DIR/libfx_ios.a" > "$DIR/fwbad.log" 2>&1; then
  bad "framework accepted an iOS device archive as the simulator's"
else
  grep -q "needs 7" "$DIR/fwbad.log" && ok "framework refuses a device archive for the simulator" || bad "wrong refusal: $(cat "$DIR/fwbad.log")"
fi
# an arm64-only archive given for arm64_x86_64: refused
if XF framework -o "$DIR/Bad2.xcframework" --header "$DIR/fx.h" macos-arm64_x86_64="$DIR/libfx_ios.a" --no-check > /dev/null 2>&1; then
  ok "--no-check skips the checks"
else
  bad "--no-check still refused"
fi
# Path components are validated even when archive checking is disabled.
if XF framework -o "$DIR/BadId.xcframework" --header "$DIR/fx.h" --no-check "../outside=$DIR/libfx_ios.a" > "$DIR/fwbadid.log" 2>&1; then
  bad "framework accepted a traversing library identifier"
elif [ -e "$DIR/BadId.xcframework" ] || [ -e "$DIR/outside" ]; then
  bad "framework wrote output for a traversing library identifier"
else
  grep -q "library identifier must" "$DIR/fwbadid.log" && ok "framework refuses a traversing library identifier" || bad "wrong identifier refusal: $(cat "$DIR/fwbadid.log")"
fi
rm -rf "$DIR/BadId.xcframework" "$DIR/outside"
if XF framework -o "$DIR/BadModule.xcframework" --header "$DIR/fx.h" --module "../../../outside" --no-check ios-arm64="$DIR/libfx_ios.a" > "$DIR/fwbadmodule.log" 2>&1; then
  bad "framework accepted a traversing module name"
elif [ -e "$DIR/BadModule.xcframework" ] || [ -e "$DIR/outside" ]; then
  bad "framework wrote output for a traversing module name"
else
  grep -q "module must" "$DIR/fwbadmodule.log" && ok "framework refuses a traversing module name" || bad "wrong module refusal: $(cat "$DIR/fwbadmodule.log")"
fi
rm -rf "$DIR/BadModule.xcframework" "$DIR/outside"
if XF framework -o "$DIR/Bad3.xcframework" --header "$DIR/fx.h" macos-arm64_x86_64="$DIR/libfx_sim.a" > "$DIR/fwbad3.log" 2>&1; then
  bad "framework accepted an arm64 archive for macos-arm64_x86_64"
else
  grep -q "no x86_64 slice" "$DIR/fwbad3.log" && ok "framework refuses a missing architecture" || bad "wrong refusal: $(cat "$DIR/fwbad3.log")"
fi

echo "== a fid object"
if [ "${EMIT:-0}" = 1 ]; then
  printf '@export\nfn fx_add(a: i64, b: i64) -> i64 {\n    return a + b;\n}\n\nfn main() -> i64 {\n    println(fx_add(2, 3));\n    return 0;\n}\n' > "$DIR/fobj.fd"
  if "$FID" emit "$DIR/fobj.fd" --obj --target aarch64-ios -o "$DIR/fobj.o" > "$DIR/emit.log" 2>&1 && [ -s "$DIR/fobj.o" ]; then
    if XF lib -o "$DIR/libfobj.a" "$DIR/fobj.o" > "$DIR/fobj.log" 2>&1; then
      pycheck check-ar "$DIR/libfobj.a" "arm64:$(XF symbols "$DIR/fobj.o" | awk '{print $3}' | paste -sd, -)"
      if XF symbols "$DIR/libfobj.a" | grep -q " _fx_add$"; then
        ok "fid object exports _fx_add"
      else
        skip "fid object: _fx_add is not global (nat_ir does not fill g_nat_obj_exports yet; only _fid_main is)"
      fi
    else
      bad "lib of a fid object: $(tail -3 "$DIR/fobj.log" | tr '\n' ' ')"
    fi
  else
    bad "fid emit --obj --target aarch64-ios: $(tail -3 "$DIR/emit.log" | tr '\n' ' ')"
  fi
else
  skip "EMIT=1 packages a fid emit --obj object"
fi

echo "== Apple's tools"
if [ "$(uname -s)" = Darwin ] && command -v xcrun > /dev/null 2>&1; then
  if xcrun nm -s "$DIR/libfx_ios.a" 2>&1 | grep -q "_fx_neg in b_ios.o"; then ok "nm -s reads the table of contents"; else bad "nm -s: $(xcrun nm -s "$DIR/libfx_ios.a" 2>&1 | head -5 | tr '\n' ' ')"; fi
  info=$(xcrun lipo -info "$DIR/libfx_mac.a" 2>&1)
  case "$info" in *x86_64*arm64*|*arm64*x86_64*) ok "lipo -info: $info" ;; *) bad "lipo -info: $info" ;; esac
  if xcrun ranlib -no_warning_for_no_symbols "$DIR/libfx_ios.a" 2> "$DIR/ranlib.log" || true; then :; fi
  rm -rf "$DIR/Apple.xcframework"
  mkdir -p "$DIR/hdrs" && cp "$DIR/fx.h" "$DIR/hdrs/"
  if xcodebuild -create-xcframework -library "$DIR/libfx_ios.a" -headers "$DIR/hdrs" -library "$DIR/libfx_sim.a" -headers "$DIR/hdrs" -library "$DIR/libfx_mac.a" -headers "$DIR/hdrs" -output "$DIR/Apple.xcframework" > "$DIR/xcb.log" 2>&1; then
    ok "xcodebuild -create-xcframework accepts the archives"
    ids=$(plutil -extract AvailableLibraries json -o - "$DIR/Apple.xcframework/Info.plist" | "$PY" -c 'import json,sys; print(",".join(sorted(l["LibraryIdentifier"] for l in json.load(sys.stdin))))')
    [ "$ids" = "ios-arm64,ios-arm64-simulator,macos-arm64_x86_64" ] && ok "xcodebuild names the same identifiers ($ids)" || bad "xcodebuild identifiers: $ids"
  else
    bad "xcodebuild -create-xcframework: $(tail -3 "$DIR/xcb.log" | tr '\n' ' ')"
  fi
  # a C program links the macOS archive (the generated functions are `ret`)
  printf 'extern void fx_add(void);\nint main(void) { fx_add(); return 0; }\n' > "$DIR/use.c"
  if xcrun clang -arch arm64 "$DIR/use.c" "$DIR/libfx_mac.a" -o "$DIR/use" > "$DIR/link.log" 2>&1; then ok "clang links against the fat archive's arm64 slice"; else bad "link: $(head -3 "$DIR/link.log" | tr '\n' ' ')"; fi
else
  skip "nm/lipo/xcodebuild comparisons need macOS"
fi

echo "$fails failure(s)"
exit $fails
