#!/usr/bin/env bash
# Target roadmap XT43 / XT49 (the FreeBSD runtime, stdlib/linux_runtime/
# freebsd.fd), XT51 / XT63 (the suite in a FreeBSD VM under QEMU): programs
# built here with `fid emit --target <arch>-freebsd` (the machine layer, no
# C compiler; ROUTES=nat,c also `fid ccompile --target <arch>-freebsd`
# through zig cc) run on a FreeBSD kernel, and each one's standard output
# and exit code must be `fid run`'s on this host.
#
#   FID=release/fid.exe ARCH=x86_64 ISO=FreeBSD-15.1-RELEASE-amd64-bootonly.iso \
#       bash tests/nattools/xt_freebsd_vm_check.sh [tests/bootstrap/x.fd ...]
#
# The VM: the official bootonly ISO (download.freebsd.org: amd64 or
# arm64-aarch64), booted with EFI firmware so the loader and the kernel use
# the serial line; the live system's root login (no password on the install
# media); the programs on a read-only FAT drive (QEMU's vvfat) mounted at
# /tmp/f; each run in a directory of its own (holding an empty `tests`
# folder, as the repository's root does) with the arguments
# `one "two three" four`, FBVM_X=42 in its environment and stdin /dev/null.
# Nothing is typed through a keyboard: the driver (Python, below) reads and
# writes the serial console only, so the same script runs on a CI runner
# (KVM) and on Windows (WHPX).
#
# Besides the given tests (default: a sample of tests/bootstrap, below), three
# programs written here check what the suite does not: real argv and
# environment, files and directories in the current directory, the clocks,
# sleep, the pid and random numbers.
#
# Environment:
#   FID        the compiler (default release/fid.exe, else release/fid)
#   ARCH       x86_64 (default) or aarch64
#   ISO        the FreeBSD bootonly ISO for ARCH (required)
#   QEMU_DIR   where qemu-system-* are (default: on PATH)
#   FIRMWARE   the EFI code image (default: QEMU's edk2-*-code.fd, else the
#              distribution's OVMF / AAVMF)
#   ACCEL      kvm, whpx or tcg (default: kvm when /dev/kvm is usable, whpx
#              on Windows, else tcg; aarch64 is always tcg here)
#   ROUTES     nat (default) or nat,c: the C route needs zig on PATH
#   OUT        work folder (default: a new temporary one)
#   PORT       the serial console's TCP port (default 4555)
#   VM_TIMEOUT seconds for the whole VM session (default 2400)
# Exit status: 0 when every program matches.
set -u
cd "$(dirname "$0")/../.." || exit 2
FID="${FID:-}"
if [ -z "$FID" ]; then
    for f in release/fid.exe release/fid release/fid-dev.exe release/fid-dev; do
        if [ -x "$f" ]; then FID="$f"; break; fi
    done
fi
ARCH="${ARCH:-x86_64}"
ISO="${ISO:-}"
ROUTES="${ROUTES:-nat}"
PORT="${PORT:-4555}"
VM_TIMEOUT="${VM_TIMEOUT:-2400}"
OUT="${OUT:-$(mktemp -d "${TMPDIR:-/tmp}/xt-freebsd-vm.XXXXXX")}"
mkdir -p "$OUT"
OUT=$(cd "$OUT" && pwd)   # the runs below cd into their own folders
PY=python3
command -v "$PY" > /dev/null 2>&1 || PY=python
if [ -z "$FID" ] || [ -z "$ISO" ] || [ ! -f "$ISO" ]; then
    echo "usage: FID=<fid> ISO=<FreeBSD bootonly iso> [ARCH=x86_64|aarch64] bash $0 [tests...]"
    exit 2
fi
case "$ARCH" in
    x86_64 | aarch64) ;;
    *) echo "ARCH must be x86_64 or aarch64"; exit 2 ;;
esac
TARGET="$ARCH-freebsd"
FID_ABS="$FID"
case "$FID" in /* | [A-Za-z]:*) ;; *) FID_ABS="$(pwd)/$FID" ;; esac
# fid reads the stdlib at run time: this tree's, whatever the folder it runs in
if [ -z "${FID_HOME:-}" ]; then
    FID_HOME="$(pwd)"
    command -v cygpath > /dev/null 2>&1 && FID_HOME=$(cygpath -w "$FID_HOME")
    export FID_HOME
fi

TESTS=("$@")
if [ ${#TESTS[@]} -eq 0 ]; then
    TESTS=(tests/bootstrap/hello.fd tests/bootstrap/arithmetic.fd tests/bootstrap/strings.fd
        tests/bootstrap/test_vec_builtins.fd tests/bootstrap/test_struct_eq.fd
        tests/bootstrap/test_vec_f64.fd tests/bootstrap/test_bg129_match_patterns.fd
        tests/bootstrap/test_file.fd tests/bootstrap/test_file_read_at.fd
        tests/bootstrap/test_file_write_bin.fd tests/bootstrap/test_fs.fd
        tests/bootstrap/test_fs_handles.fd tests/bootstrap/test_path.fd
        tests/bootstrap/test_read_dir_none.fd tests/bootstrap/test_time.fd
        tests/bootstrap/test_time_edge.fd tests/bootstrap/test_env_var_unset.fd
        tests/bootstrap/test_args.fd)
fi

# --- the programs of this check ------------------------------------------
GEN="$OUT/gen"
mkdir -p "$GEN"
cat > "$GEN/xt_args_env.fd" <<'EOF'
// real argv and environment (run as: one "two three" four, FBVM_X=42)
fn main() -> i64 {
    println("argc " + int_to_str(p_argc()));
    var i: i64 = 1;
    var going: bool = true;
    while going {
        match arg_at(i) {
            Option::Some(a) => {
                println("arg " + int_to_str(i) + " [" + a + "]");
                i = i + 1;
            }
            Option::None => {
                going = false;
            }
        }
    }
    match env_var("FBVM_X") {
        Option::Some(v) => {
            println("FBVM_X=" + v);
        }
        Option::None => {
            println("FBVM_X unset");
        }
    }
    match env_var("FBVM_NOT_SET_ANYWHERE") {
        Option::Some(v2) => {
            println("unexpected " + v2);
        }
        Option::None => {
            println("unset ok");
        }
    }
    return 3;
}
EOF
cat > "$GEN/xt_files.fd" <<'EOF'
// files and directories, relative to the current directory
fn bs(b: bool) -> str {
    if b {
        return "t";
    }
    return "f";
}

fn main() -> i64 {
    p_mkdir("fbd");
    println("isdir " + bs(p_is_dir("fbd") != 0));
    println("w " + int_to_str(p_file_write("fbd/a.txt", "hello")));
    println("ap " + int_to_str(p_file_append("fbd/a.txt", " world")));
    println("size " + int_to_str(p_file_size("fbd/a.txt")));
    match read_file("fbd/a.txt") {
        Option::Some(t) => {
            println("read [" + t + "]");
        }
        Option::None => {
            println("read failed");
        }
    }
    println("exists " + bs(p_file_exists("fbd/a.txt") != 0) + " " + bs(p_file_exists("fbd/nope.txt") != 0));
    p_file_write("fbd/b.txt", "bee");
    p_file_write("fbd/c.txt", "sea");
    println("list [" + p_dir_list("fbd") + "]");
    println("rename " + int_to_str(p_rename("fbd/c.txt", "fbd/d.txt")));
    println("list2 [" + p_dir_list("fbd") + "]");
    println("mtime " + bs(p_file_mtime_ms("fbd/a.txt") > 1600000000000));
    match read_file("fbd/missing.txt") {
        Option::Some(t2) => {
            println("unexpected " + t2);
        }
        Option::None => {
            println("missing ok");
        }
    }
    p_file_delete("fbd/a.txt");
    p_file_delete("fbd/b.txt");
    p_file_delete("fbd/d.txt");
    println("rmdir " + int_to_str(p_rmdir("fbd")));
    println("gone " + bs(p_is_dir("fbd") == 0));
    return 0;
}
EOF
cat > "$GEN/xt_time.fd" <<'EOF'
// the clocks, a sleep, the pid, random numbers
fn bs(b: bool) -> str {
    if b {
        return "t";
    }
    return "f";
}

fn main() -> i64 {
    var t0: i64 = p_clock_now_ms();
    println("wall>2024 " + bs(t0 > 1704067200000));
    var m0: i64 = p_clock_mono_ms();
    p_co_sleep(120);
    var m1: i64 = p_clock_mono_ms();
    println("slept>=100 " + bs(m1 - m0 >= 100) + " <2000 " + bs(m1 - m0 < 2000));
    println("pid>0 " + bs(p_getpid() > 0));
    var r1: i64 = p_os_random_u64();
    var r2: i64 = p_os_random_u64();
    println("random differs " + bs(r1 != r2));
    return 0;
}
EOF
TESTS+=("$GEN/xt_args_env.fd" "$GEN/xt_files.fd" "$GEN/xt_time.fd")

# --- build, and what each must print ----------------------------------------
XF="$OUT/xfer"
EXP="$OUT/expected"
rm -rf "$XF"
mkdir -p "$XF" "$EXP"
: > "$XF/list.txt"
built=0
nbuild_fail=0
for t in "${TESTS[@]}"; do
    name=$(basename "$t" .fd)
    # expected: `fid run` in an empty folder, with the same arguments,
    # environment and stdin as in the VM
    rm -rf "$OUT/host_$name"
    mkdir -p "$OUT/host_$name/tests"
    tabs=$(cd "$OUT/host_$name" && pwd)
    tsrc="$(pwd)/$t"
    case "$t" in /*) tsrc="$t" ;; esac
    rc=0
    (cd "$tabs" && FBVM_X=42 "$FID_ABS" run "$tsrc" one "two three" four < /dev/null > "$EXP/$name.out" 2> "$EXP/$name.err") || rc=$?
    echo "$rc" > "$EXP/$name.rc"
    for route in ${ROUTES//,/ }; do
        img="${name}__$route"
        if [ "$route" = nat ]; then
            "$FID" emit "$tsrc" --target "$TARGET" -o "$XF/$img" > "$OUT/build_$img.log" 2>&1
        else
            "$FID" ccompile "$tsrc" --target "$TARGET" -o "$XF/$img" > "$OUT/build_$img.log" 2>&1
        fi
        if [ -f "$XF/$img" ]; then
            echo "$img" >> "$XF/list.txt"
            built=$((built + 1))
        else
            echo "FAIL build $img: $(grep -v '^\[' "$OUT/build_$img.log" | tail -n 3 | tr '\n' ' ')"
            nbuild_fail=$((nbuild_fail + 1))
        fi
    done
done
rm -rf "$XF"/.fidcache "$XF"/*.fides-* 2> /dev/null
cat > "$XF/run.sh" <<'EOF'
#!/bin/sh
# Each program run from the FAT drive, in a folder of its own on a tmpfs
# (the live system's /tmp is small): its output, exit code and sha256.
D=/tmp/f
W=/tmp/w
mkdir -p $W
mount -t tmpfs -o size=256m tmpfs $W 2> /dev/null
TO=""
command -v timeout > /dev/null 2>&1 && TO="timeout 120"
for t in $(cat $D/list.txt); do
    rm -rf $W/run $W/out $W/err
    mkdir -p $W/run/tests
    (cd $W/run && FBVM_X=42 $TO $D/$t one "two three" four < /dev/null > $W/out 2> $W/err)
    rc=$?
    echo "RES $t $rc $(sha256 -q $W/out) $(wc -c < $W/out | tr -d ' ')"
    awk -v t="$t" 'NR <= 60 { print "OUT " t " " $0 }' $W/out
    awk -v t="$t" 'NR <= 12 { print "ERR " t " " $0 }' $W/err
done
echo RUN_DONE
EOF
echo "built $built image(s) for $TARGET ($nbuild_fail failed); booting FreeBSD under QEMU"

# --- the VM -------------------------------------------------------------
QEMU_DIR="${QEMU_DIR:-}"
ACCEL="${ACCEL:-}"
if [ -z "$ACCEL" ]; then
    if [ "$ARCH" = aarch64 ]; then
        ACCEL=tcg
    elif [ -w /dev/kvm ]; then
        ACCEL=kvm
    elif [ "${OS:-}" = Windows_NT ]; then
        ACCEL=whpx
    else
        ACCEL=tcg
    fi
fi
FIRMWARE="${FIRMWARE:-}"
if [ -z "$FIRMWARE" ]; then
    if [ "$ARCH" = x86_64 ]; then
        cands=("$QEMU_DIR/share/edk2-x86_64-code.fd" /usr/share/qemu/edk2-x86_64-code.fd /usr/share/ovmf/OVMF.fd /usr/share/OVMF/OVMF_CODE_4M.fd /usr/share/OVMF/OVMF_CODE.fd)
    else
        cands=("$QEMU_DIR/share/edk2-aarch64-code.fd" /usr/share/qemu/edk2-aarch64-code.fd /usr/share/AAVMF/AAVMF_CODE.fd /usr/share/qemu-efi-aarch64/QEMU_EFI.fd)
    fi
    for c in "${cands[@]}"; do
        if [ -f "$c" ]; then FIRMWARE="$c"; break; fi
    done
fi
# a code-only image goes to the first flash (edk2-*-code.fd, *_CODE*.fd);
# a whole firmware (OVMF.fd, QEMU_EFI.fd) is given as -bios
FW_MODE=bios
case "$(basename "${FIRMWARE:-x}")" in edk2-*-code.fd | *_CODE*) FW_MODE=pflash ;; esac
if [ -z "$FIRMWARE" ]; then
    echo "no EFI firmware for $ARCH (set FIRMWARE; Ubuntu: apt install ovmf qemu-efi-aarch64)"
    exit 2
fi
QEMU=qemu-system-x86_64
[ "$ARCH" = aarch64 ] && QEMU=qemu-system-aarch64
[ -n "$QEMU_DIR" ] && QEMU="$QEMU_DIR/$QEMU"
# the FAT drive's folder: relative (QEMU's `fat:` cannot take a Windows path
# with its drive colon)
XREL=$(cd "$OUT" && pwd)
cat > "$OUT/fbvm.py" <<'PYEOF'
import os, re, socket, subprocess, sys, time
qemu, arch, accel, fw, iso, port, logp, tmo, fwmode = sys.argv[1:10]
port = int(port); tmo = float(tmo)
cmd = [qemu, '-m', '1024', '-smp', '2', '-display', 'none', '-no-reboot']
if fwmode == 'pflash':
    cmd += ['-drive', 'if=pflash,format=raw,readonly=on,file=' + fw]
else:
    cmd += ['-bios', fw]
cmd += [
       '-drive', 'file=fat:xfer,format=raw,if=virtio,readonly=on',
       '-nic', 'user,model=virtio-net-pci',
       '-serial', 'tcp:127.0.0.1:%d,server=on,wait=on' % port, '-monitor', 'none']
if arch == 'x86_64':
    cmd += ['-accel', accel, '-cdrom', iso]
else:
    cmd += ['-M', 'virt', '-cpu', 'cortex-a72', '-accel', 'tcg',
            '-drive', 'file=' + iso + ',format=raw,if=none,id=cd,readonly=on',
            '-device', 'virtio-scsi-pci', '-device', 'scsi-cd,drive=cd']
log = open(logp, 'wb')
q = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=open(logp + '.qemu', 'wb'))
s = None
for _ in range(150):
    try:
        s = socket.create_connection(('127.0.0.1', port), timeout=5)
        break
    except OSError:
        time.sleep(0.2)
if s is None:
    print('fbvm: no serial connection'); q.kill(); sys.exit(2)
s.settimeout(0.2)
buf = b''
t_end = time.time() + tmo

def pump(t):
    global buf
    end = time.time() + t
    while time.time() < end:
        try:
            d = s.recv(65536)
            if not d:
                return
            buf += d
            log.write(d); log.flush()
        except socket.timeout:
            pass
        except OSError:
            # the VM powered off
            return

def wait(pat, t, since=0):
    end = min(time.time() + t, t_end)
    rx = re.compile(pat.encode())
    while time.time() < end:
        m = rx.search(buf, since)
        if m:
            return m
        if q.poll() is not None:
            return None
        pump(0.5)
    return None

def send(txt):
    for ch in txt.encode():
        s.send(bytes([ch])); time.sleep(0.01)

def die(msg):
    sys.stdout.write('fbvm: ' + msg + '\n'); sys.stdout.flush()
    sys.stdout.buffer.write(b'fbvm: the serial console last said:\n' + buf[-1200:] + b'\n')
    sys.stdout.flush()
    q.kill()
    sys.exit(2)

# the loader's menu is on the serial line (EFI console): boot at once
m = wait(r'Autoboot in \d+ seconds', 300)
if not m:
    die('no loader menu')
send('\r')
m = wait(r'Console type \[[a-z0-9]+\]:', 900, m.end())
if not m:
    die('no console type prompt')
send('vt100\r')
m = wait(r'Welcome', 180, m.end())
if not m:
    die('no installer')
time.sleep(3); pump(1)
# Escape leaves the installer for the live system's login (root, no password
# on the install media)
send('\x1b')
m = wait(r'login: ', 300, m.end())
if not m:
    die('no login prompt')
time.sleep(1); pump(1)
send('root\r')
m = wait(r'# ', 120, m.end())
if not m:
    die('no shell')
time.sleep(1); pump(1)
send('stty -echo; PS1="# "\r')
time.sleep(1); pump(1)

def run(c, t):
    mark = '__FBVM_%d__' % int(time.time() * 1000)
    start = len(buf)
    send(c + '; echo ' + mark + '=$?\r')
    m2 = wait(mark + r'=(\d+)', t, start)
    if not m2:
        die('no end of: ' + c)
    return int(m2.group(1)), buf[start:m2.start()]

rc, out = run('mkdir -p /tmp/f && mount -t msdosfs -o ro,-m=755 /dev/vtbd0s1 /tmp/f && test -f /tmp/f/run.sh', 120)
if rc != 0:
    die('the FAT drive did not mount')
rc, out = run('sh /tmp/f/run.sh', max(60, t_end - time.time()))
sys.stdout.buffer.write(out.replace(b'\r', b''))
sys.stdout.flush()
send('cd /; umount /tmp/f; poweroff\r')
for _ in range(180):
    if q.poll() is not None:
        break
    pump(1)
if q.poll() is None:
    q.kill()
sys.exit(0)
PYEOF
ISO_ABS="$ISO"
case "$ISO" in /*) ;; [A-Za-z]:*) ;; *) ISO_ABS="$(pwd)/$ISO" ;; esac
if command -v cygpath > /dev/null 2>&1; then
    ISO_ABS=$(cygpath -m "$ISO_ABS")
    FIRMWARE=$(cygpath -m "$FIRMWARE")
fi
(cd "$XREL" && "$PY" -I fbvm.py "$QEMU" "$ARCH" "$ACCEL" "$FIRMWARE" "$ISO_ABS" "$PORT" vm-serial.log "$VM_TIMEOUT" "$FW_MODE") > "$OUT/vm.out" 2>&1
vmrc=$?
if ! grep -q '^RUN_DONE' "$OUT/vm.out"; then
    echo "FAIL the VM run did not finish (driver status $vmrc): $OUT/vm.out, $OUT/vm-serial.log"
    tail -n 25 "$OUT/vm.out"
    exit 1
fi

# --- compare -------------------------------------------------------------
"$PY" -I - "$OUT" "$nbuild_fail" <<'PYEOF'
import hashlib, os, re, sys
out, nbf = sys.argv[1], int(sys.argv[2])
res, got = {}, {}
for line in open(os.path.join(out, 'vm.out'), encoding='utf-8', errors='replace'):
    line = line.rstrip('\n')
    m = re.match(r'RES (\S+) (\d+) ([0-9a-f]{64})? *(\d*)$', line)
    if m:
        res[m.group(1)] = (int(m.group(2)), m.group(3) or '-', int(m.group(4) or 0))
    m = re.match(r'(OUT|ERR) (\S+) (.*)$', line)
    if m:
        got.setdefault((m.group(2), m.group(1)), []).append(m.group(3))
fails = nbf
names = [l.strip() for l in open(os.path.join(out, 'xfer', 'list.txt')) if l.strip()]
for img in names:
    name = img.rsplit('__', 1)[0]
    exp = open(os.path.join(out, 'expected', name + '.out'), 'rb').read()
    erc = int(open(os.path.join(out, 'expected', name + '.rc')).read().strip() or 0)
    if img not in res:
        print('FAIL %s: no result' % img); fails += 1; continue
    rc, sha, n = res[img]
    if rc == erc and sha == hashlib.sha256(exp).hexdigest():
        print('ok   %s (rc %d, %d bytes)' % (img, rc, n))
        continue
    fails += 1
    print('FAIL %s: rc %d (want %d), %d bytes (want %d)' % (img, rc, erc, n, len(exp)))
    for l in got.get((img, 'OUT'), [])[:15]:
        print('     got: ' + l)
    for l in exp.decode('utf-8', 'replace').splitlines()[:15]:
        print('    want: ' + l)
    for l in got.get((img, 'ERR'), [])[:6]:
        print('  stderr: ' + l)
print('xt_freebsd_vm_check: %d of %d failed (%s)' % (fails, len(names) + nbf, out))
sys.exit(1 if fails else 0)
PYEOF
