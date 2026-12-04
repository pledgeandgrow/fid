"""fbvm.py -- boot a FreeBSD bootonly ISO under QEMU, run a script from a
read-only FAT drive, print what it printed (target roadmap XT49 / XT51).

    python -I fbvm.py <qemu> <arch> <accel> <firmware> <iso> <port> <serial log>
                      <timeout s> <pflash|bios> [<memory MB>] [<fat folder>]

The FAT drive is QEMU's vvfat over <fat folder> (default `xfer`, relative to
the current directory: `fat:` cannot take a Windows path with its drive
colon) and must hold run.sh. The live system's root login (no password on
the install media) is reached through the serial console only: the loader
menu, the console type prompt, Escape out of the installer. The driver
mounts the drive at /tmp/f, runs `sh /tmp/f/run.sh`, writes its output to
stdout and powers the VM off. Exit status 0 once run.sh has run (its own
status is not this one), 2 when the VM never got that far.

tests/nattools/xt_freebsd_suite.sh uses it; xt_freebsd_vm_check.sh holds
the same driver inline.
"""
import re
import socket
import subprocess
import sys
import time

qemu, arch, accel, fw, iso, port, logp, tmo, fwmode = sys.argv[1:10]
mem = sys.argv[10] if len(sys.argv) > 10 else '1024'
fat = sys.argv[11] if len(sys.argv) > 11 else 'xfer'
port = int(port)
tmo = float(tmo)
cmd = [qemu, '-m', mem, '-smp', '2', '-display', 'none', '-no-reboot']
if fwmode == 'pflash':
    cmd += ['-drive', 'if=pflash,format=raw,readonly=on,file=' + fw]
else:
    cmd += ['-bios', fw]
cmd += [
    '-drive', 'file=fat:' + fat + ',format=raw,if=virtio,readonly=on',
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
    print('fbvm: no serial connection')
    q.kill()
    sys.exit(2)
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
            log.write(d)
            log.flush()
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
        s.send(bytes([ch]))
        time.sleep(0.01)


def die(msg):
    sys.stdout.write('fbvm: ' + msg + '\n')
    sys.stdout.flush()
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
time.sleep(3)
pump(1)
# Escape leaves the installer for the live system's login
send('\x1b')
m = wait(r'login: ', 300, m.end())
if not m:
    die('no login prompt')
time.sleep(1)
pump(1)
send('root\r')
m = wait(r'# ', 120, m.end())
if not m:
    die('no shell')
time.sleep(1)
pump(1)
send('stty -echo; PS1="# "\r')
time.sleep(1)
pump(1)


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
