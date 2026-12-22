from pathlib import Path

CANON=Path('fides-os')
UX=Path('ux')
MERGE=Path('artifacts/ux-merge-current')

new_files='''kernel/abilities.fd
kernel/fwcfg.fd
kernel/icons.fd
kernel/pointer.fd
kernel/trash.fd
scripts/mkicons.py
user/sneak.asm'''.splitlines()

direct='''kernel/block.fd
kernel/calchex.fd
kernel/capability.fd
kernel/clipboard.fd
kernel/edit.fd
kernel/exfat.fd
kernel/ext4.fd
kernel/extras.fd
kernel/filemgr.fd
kernel/fun2.fd
kernel/games2.fd
kernel/home.fd
kernel/keyboard.fd
kernel/media2.fd
kernel/perm.fd
kernel/reader.fd
kernel/rofs.fd
kernel/smp.fd
kernel/taskmgr.fd
kernel/vm.fd
scripts/qemu-boot-test.sh
scripts/qemu-gfx-probe.sh
scripts/qemu-try.sh'''.splitlines()

clean='''kernel/console.fd
kernel/filecmds.fd
kernel/firstrun.fd
kernel/framebuffer.fd
kernel/mouse.fd
kernel/power.fd
kernel/user.fd
kernel/vfs.fd
scripts/qemu-typer.sh'''.splitlines()

def norm(data:bytes)->bytes:
    return data.replace(b'\r\n',b'\n').replace(b'\r',b'\n')

def newline_style(path:Path)->bytes:
    try:data=path.read_bytes()
    except FileNotFoundError:return b'\n'
    crlf=data.count(b'\r\n');lf=data.count(b'\n')-crlf
    return b'\r\n' if crlf>lf else b'\n'

def write_preserve(path:Path, lfdata:bytes):
    style=newline_style(path)
    data=lfdata.replace(b'\n',style) if style==b'\r\n' else lfdata
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_bytes(data)

written=[]
for rel in new_files:
    dst=CANON/rel
    dst.parent.mkdir(parents=True,exist_ok=True)
    dst.write_bytes((UX/rel).read_bytes())
    written.append((rel,'new'))

for rel in direct:
    write_preserve(CANON/rel,norm((UX/rel).read_bytes()))
    written.append((rel,'ux-direct'))

for rel in clean:
    mf=MERGE/(rel.replace('/','__')+'.merged')
    data=mf.read_bytes()
    if b'<<<<<<<' in data or b'>>>>>>>' in data:
        raise SystemExit(f'conflict marker in supposedly clean merge {rel}')
    write_preserve(CANON/rel,data)
    written.append((rel,'clean-merge'))

print('wrote',len(written),'files')
for rel,kind in written:print(kind,rel)
