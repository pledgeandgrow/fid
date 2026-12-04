#!/usr/bin/env bash
# XT82: app bundles (tools/app_bundle.fd). From dummy Mach-O executables
# (a header and an LC_BUILD_VERSION, written by python here) it builds:
#   - an iOS bundle and its .ipa: the flat layout, Info.plist read by
#     plistlib (MinimumOSVersion from the header, UIRequiredDeviceCapabilities,
#     CFBundleSupportedPlatforms, the icon base names, a display name that
#     needs XML escaping, a --plist key), the .ipa's entries under
#     Payload/<Name>.app/ with Unix modes (0755 executable and directories,
#     0644 the rest) read back by zipfile, every CRC good, the bytes the
#     same as the bundle's;
#   - a macOS bundle and its .zip: Contents/{Info.plist, PkgInfo, MacOS,
#     Resources}, LSMinimumSystemVersion, CFBundleIconFile;
#   - refusals: --target against the header, an x86-64 executable for an
#     iOS device, a bad bundle id, an existing bundle, a --plist key that
#     repeats a generated one.
# On macOS each Info.plist also passes `plutil -lint` (skipped elsewhere).
# Usage: bash tests/tooling/app-bundle-check.sh [fid]
set -u
cd "$(dirname "$0")/../.." || exit 1
FID="${1:-${FID:-release/fid.exe}}"
export FID_HOME="${FID_HOME:-$(cygpath -m "$(pwd)" 2>/dev/null || pwd)}"
PY="${PYTHON:-}"
if [ -z "$PY" ]; then
  if python3 -c "" >/dev/null 2>&1; then PY=python3; else PY=python; fi
fi
T=$(mktemp -d 2>/dev/null || echo "build/app-bundle-check.$$")
mkdir -p "$T"
TM=$(cygpath -m "$T" 2>/dev/null || echo "$T")
fail=0
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fail=1; }
quiet() { tr -d '\r' | grep -v '^\['; }
TOOL="$FID run tools/app_bundle.fd"

# dummy executables: 64-bit Mach-O header + LC_BUILD_VERSION (+ padding)
"$PY" - "$TM" <<'EOF'
import struct, sys, os
d = sys.argv[1]
def macho(cpu, platform, minos, path):
    lc = struct.pack('<IIIIII', 0x32, 24, platform, minos, 0x110000, 0)
    hdr = struct.pack('<IiiIIIII', 0xfeedfacf, cpu, 0, 2, 1, len(lc), 0, 0)
    with open(path, 'wb') as f:
        f.write(hdr + lc + bytes(range(256)) * 8)
macho(0x0100000c, 2, (16 << 16) | (4 << 8), os.path.join(d, 'hello-ios'))
macho(0x0100000c, 1, (12 << 16), os.path.join(d, 'hello-mac'))
macho(0x01000007, 2, (15 << 16), os.path.join(d, 'hello-x64ios'))
os.makedirs(os.path.join(d, 'res', 'data', 'sub'))
open(os.path.join(d, 'res', 'data', 'a.txt'), 'w').write('alpha\n')
open(os.path.join(d, 'res', 'data', 'sub', 'b.bin'), 'wb').write(bytes(range(256)) * 40)
open(os.path.join(d, 'res', 'readme.txt'), 'w').write('read me\n')
for n in ('Icon.png', 'Icon@2x.png', 'Icon@3x.png'):
    open(os.path.join(d, 'res', n), 'wb').write(b'\x89PNG\r\n\x1a\n' + n.encode())
open(os.path.join(d, 'res', 'AppIcon.icns'), 'wb').write(b'icns\x00\x00\x00\x08')
open(os.path.join(d, 'res', 'dev.mobileprovision'), 'wb').write(b'profile')
EOF
[ -f "$T/hello-ios" ] || { echo "app-bundle-check: python could not write the dummy executables"; exit 1; }

# --- iOS bundle + .ipa -----------------------------------------------------
mkdir -p "$T/ios"
$TOOL --exe "$TM/hello-ios" --name Hello --id org.example.hello --version 1.2.3 --build 45 \
  --display "Tom & Jerry's <App> \"q\"" --icon "$TM/res/Icon.png" --icon "$TM/res/Icon@2x.png" \
  --icon "$TM/res/Icon@3x.png" --resource "$TM/res/data" --resource "$TM/res/readme.txt" \
  --provision "$TM/res/dev.mobileprovision" --plist "NSCameraUsageDescription=Scans <codes> & more" \
  --out "$TM/ios" --ipa > "$T/ios.txt" 2>&1
st=$?
if [ $st = 0 ] && [ -d "$T/ios/Hello.app" ] && [ -f "$T/ios/Hello.ipa" ]; then
  ok "iOS: Hello.app and Hello.ipa written"
else
  bad "iOS: not written (exit $st)"; quiet < "$T/ios.txt" | head -8 | sed 's/^/    | /'
fi
grep -q "not signed" "$T/ios.txt" && ok "iOS: says what signing needs" || bad "iOS: no signing note"

"$PY" - "$TM/ios" "$TM/hello-ios" <<'EOF' > "$T/ios-py.txt" 2>&1
import os, sys, plistlib, zipfile, stat
out, exe = sys.argv[1], sys.argv[2]
app = os.path.join(out, 'Hello.app')
fails = []
def check(cond, what):
    print(('ok   ' if cond else 'FAIL ') + what)
want = sorted(['Info.plist', 'Hello', 'embedded.mobileprovision', 'Icon.png', 'Icon@2x.png',
               'Icon@3x.png', 'data/', 'data/a.txt', 'data/sub/', 'data/sub/b.bin', 'readme.txt'])
got = []
for root, dirs, files in os.walk(app):
    rel = os.path.relpath(root, app).replace('\\', '/')
    for d in dirs:
        got.append((d if rel == '.' else rel + '/' + d) + '/')
    for f in files:
        got.append(f if rel == '.' else rel + '/' + f)
check(sorted(got) == want, 'iOS: flat layout %s' % sorted(got))
check(open(os.path.join(app, 'Hello'), 'rb').read() == open(exe, 'rb').read(), 'iOS: executable copied byte for byte')
raw = open(os.path.join(app, 'Info.plist'), 'rb').read()
check(raw.startswith(b'<?xml') and b'<!DOCTYPE plist' in raw, 'iOS: Info.plist is an XML plist')
check(b'&amp;' in raw and b'&lt;' in raw and b'&quot;' in raw and b'&apos;' in raw, 'iOS: Info.plist escapes & < " \'')
p = plistlib.loads(raw)
exp = {
    'CFBundleExecutable': 'Hello', 'CFBundleIdentifier': 'org.example.hello',
    'CFBundleName': 'Hello', 'CFBundleDisplayName': 'Tom & Jerry\'s <App> "q"',
    'CFBundleShortVersionString': '1.2.3', 'CFBundleVersion': '45',
    'CFBundlePackageType': 'APPL', 'CFBundleInfoDictionaryVersion': '6.0',
    'CFBundleSupportedPlatforms': ['iPhoneOS'], 'MinimumOSVersion': '16.4',
    'UIRequiredDeviceCapabilities': ['arm64'], 'UIDeviceFamily': [1, 2],
    'LSRequiresIPhoneOS': True, 'UILaunchScreen': {},
    'NSCameraUsageDescription': 'Scans <codes> & more',
    'CFBundleIcons': {'CFBundlePrimaryIcon': {'CFBundleIconFiles': ['Icon']}},
}
for k, v in exp.items():
    check(p.get(k) == v, 'iOS plist %s = %r (got %r)' % (k, v, p.get(k)))
check('LSMinimumSystemVersion' not in p, 'iOS plist: no macOS keys')
z = zipfile.ZipFile(os.path.join(out, 'Hello.ipa'))
check(z.testzip() is None, 'ipa: every CRC good')
names = z.namelist()
check(names[0] == 'Payload/' and names[1] == 'Payload/Hello.app/', 'ipa: Payload/ and Payload/Hello.app/ first')
check(sorted(n[len('Payload/Hello.app/'):] for n in names[2:]) == want, 'ipa: the bundle under Payload/Hello.app/')
bad_mode = []
for i in z.infolist():
    mode = i.external_attr >> 16
    if i.create_system != 3:
        bad_mode.append((i.filename, 'create_system %d' % i.create_system))
    if i.filename.endswith('/'):
        want_mode = stat.S_IFDIR | 0o755
    elif i.filename == 'Payload/Hello.app/Hello':
        want_mode = stat.S_IFREG | 0o755
    else:
        want_mode = stat.S_IFREG | 0o644
    if mode != want_mode:
        bad_mode.append((i.filename, oct(mode)))
check(not bad_mode, 'ipa: Unix modes 0755 exe/dirs, 0644 files %s' % bad_mode)
same = all(z.read(n) == open(os.path.join(app, n[len('Payload/Hello.app/'):]), 'rb').read()
           for n in names if not n.endswith('/') and n.startswith('Payload/Hello.app/'))
check(same, 'ipa: entries hold the bundle\'s bytes')
check(any(i.compress_type == zipfile.ZIP_DEFLATED for i in z.infolist()), 'ipa: deflated entries present')
EOF
quiet < "$T/ios-py.txt"
grep -q '^FAIL' "$T/ios-py.txt" && fail=1

# --- macOS bundle + .zip ---------------------------------------------------
mkdir -p "$T/mac"
$TOOL --exe "$TM/hello-mac" --name "My App" --exe-name myapp --id com.example.my-app --version 2.0 \
  --icon "$TM/res/AppIcon.icns" --resource "$TM/res/readme.txt" --out "$TM/mac" --zip > "$T/mac.txt" 2>&1
st=$?
if [ $st = 0 ] && [ -d "$T/mac/My App.app" ] && [ -f "$T/mac/My App.app.zip" ]; then
  ok "macOS: My App.app and My App.app.zip written"
else
  bad "macOS: not written (exit $st)"; quiet < "$T/mac.txt" | head -8 | sed 's/^/    | /'
fi
"$PY" - "$TM/mac" <<'EOF' > "$T/mac-py.txt" 2>&1
import os, sys, plistlib, zipfile, stat
out = sys.argv[1]
app = os.path.join(out, 'My App.app')
def check(cond, what):
    print(('ok   ' if cond else 'FAIL ') + what)
for rel in ('Contents/Info.plist', 'Contents/PkgInfo', 'Contents/MacOS/myapp',
            'Contents/Resources/AppIcon.icns', 'Contents/Resources/readme.txt'):
    check(os.path.isfile(os.path.join(app, rel)), 'macOS: %s' % rel)
check(open(os.path.join(app, 'Contents/PkgInfo'), 'rb').read() == b'APPL????', 'macOS: PkgInfo is APPL????')
p = plistlib.load(open(os.path.join(app, 'Contents/Info.plist'), 'rb'))
exp = {'CFBundleExecutable': 'myapp', 'CFBundleName': 'My App', 'CFBundleIdentifier': 'com.example.my-app',
       'CFBundleShortVersionString': '2.0', 'CFBundleVersion': '2.0', 'CFBundleIconFile': 'AppIcon',
       'LSMinimumSystemVersion': '12.0', 'CFBundleSupportedPlatforms': ['MacOSX'],
       'NSHighResolutionCapable': True, 'CFBundlePackageType': 'APPL'}
for k, v in exp.items():
    check(p.get(k) == v, 'macOS plist %s = %r (got %r)' % (k, v, p.get(k)))
check('UIRequiredDeviceCapabilities' not in p and 'MinimumOSVersion' not in p, 'macOS plist: no iOS keys')
z = zipfile.ZipFile(os.path.join(out, 'My App.app.zip'))
check(z.testzip() is None, 'zip: every CRC good')
modes = {i.filename: i.external_attr >> 16 for i in z.infolist()}
check(modes.get('My App.app/Contents/MacOS/myapp') == stat.S_IFREG | 0o755, 'zip: executable 0755')
check(modes.get('My App.app/') == stat.S_IFDIR | 0o755, 'zip: bundle directory 0755')
check(modes.get('My App.app/Contents/Info.plist') == stat.S_IFREG | 0o644, 'zip: Info.plist 0644')
if os.name == 'posix':
    m = os.stat(os.path.join(app, 'Contents/MacOS/myapp')).st_mode & 0o777
    check(m == 0o755, 'macOS: executable is 0755 on disk (%o)' % m)
EOF
quiet < "$T/mac-py.txt"
grep -q '^FAIL' "$T/mac-py.txt" && fail=1

if [ "$(uname -s)" = Darwin ] && command -v plutil >/dev/null 2>&1; then
  for f in "$T/ios/Hello.app/Info.plist" "$T/mac/My App.app/Contents/Info.plist"; do
    plutil -lint "$f" >/dev/null 2>&1 && ok "plutil -lint $(basename "$(dirname "$f")")/Info.plist" || bad "plutil -lint $f"
  done
else
  echo "skip plutil -lint (not macOS)"
fi

# --- refusals: exit 1, a message, nothing written --------------------------
refuse() {
  name="$1"; want="$2"; dir="$3"; shift 3
  $TOOL "$@" > "$T/refuse.txt" 2>&1; st=$?
  out=$(quiet < "$T/refuse.txt")
  if [ "$st" != 0 ] && printf '%s\n' "$out" | grep -q "$want" && [ ! -e "$dir" ]; then
    ok "refused: $name"
  else
    bad "not refused: $name (exit $st)"; printf '%s\n' "$out" | head -4 | sed 's/^/    | /'
  fi
}
mkdir -p "$T/r"
refuse "--target against the header" "built for ios" "$T/r/A.app" \
  --exe "$TM/hello-ios" --name A --id a.b --version 1 --target aarch64-macos --out "$TM/r"
refuse "x86-64 executable for an iOS device" "must be arm64" "$T/r/B.app" \
  --exe "$TM/hello-x64ios" --name B --id a.b --version 1 --out "$TM/r"
refuse "bad bundle id" "reverse DNS" "$T/r/C.app" \
  --exe "$TM/hello-ios" --name C --id "a..b" --version 1 --out "$TM/r"
refuse "--plist repeating a generated key" "repeats a key" "$T/r/D.app" \
  --exe "$TM/hello-ios" --name D --id a.b --version 1 --plist CFBundleIdentifier=x --out "$TM/r"
refuse "an .icns icon on iOS" "PNG" "$T/r/E.app" \
  --exe "$TM/hello-ios" --name E --id a.b --version 1 --icon "$TM/res/AppIcon.icns" --out "$TM/r"
$TOOL --exe "$TM/hello-ios" --name Hello --id a.b --version 1 --out "$TM/ios" > "$T/refuse.txt" 2>&1; st=$?
out=$(quiet < "$T/refuse.txt")
if [ "$st" != 0 ] && printf '%s\n' "$out" | grep -q "exists"; then ok "refused: an existing bundle"; else bad "not refused: an existing bundle"; fi

if [ $fail = 0 ]; then echo "app-bundle-check: ok"; else echo "app-bundle-check: FAILED (files in $T)"; exit 1; fi
