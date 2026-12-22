from pathlib import Path

MERGE=Path('artifacts/ux-merge-current')
OUT=Path('artifacts/ux-resolved')
OUT.mkdir(exist_ok=True)

def parse_conflicts(text):
    lines=text.splitlines()
    out=[];i=0
    while i<len(lines):
        if lines[i].startswith('<<<<<<<'):
            cur=[];base=[];oth=[];sec='cur';start=i;i+=1
            while i<len(lines):
                l=lines[i]
                if l.startswith('|||||||'):sec='base';i+=1;continue
                if l.startswith('======='):sec='oth';i+=1;continue
                if l.startswith('>>>>>>>'):break
                (cur if sec=='cur' else base if sec=='base' else oth).append(l)
                i+=1
            end=i+1
            out.append((start,end,cur,base,oth))
        i+=1
    return lines,out

def resolve(rel,rules,post=None):
    p=MERGE/(rel.replace('/','__')+'.merged')
    text=p.read_bytes().decode('utf-8')
    lines,cs=parse_conflicts(text)
    if len(cs)!=len(rules):
        raise SystemExit(f'{rel}: {len(cs)} conflicts but {len(rules)} rules')
    # replace from bottom upward; each rule is current/ux/base or a string with LF newlines
    for idx in range(len(cs)-1,-1,-1):
        start,end,cur,base,oth=cs[idx]
        rule=rules[idx]
        if rule=='current': rep=cur
        elif rule=='ux': rep=oth
        elif rule=='base': rep=base
        elif isinstance(rule,str): rep=rule.rstrip('\n').split('\n') if rule else []
        else: raise SystemExit(f'bad rule {rule!r}')
        lines[start:end]=rep
    result='\n'.join(lines)+'\n'
    if post: result=post(result)
    if '<<<<<<<' in result or '>>>>>>>' in result or '|||||||' in result:
        raise SystemExit(f'{rel}: conflict marker remains')
    (OUT/rel.replace('/','__')).write_bytes(result.encode('utf-8'))
    print('resolved',rel)

# boot: canonical theme-aware colour plus ux's whole-row erase.
resolve('kernel/boot.fd',["""        // The console's own ground and ink. (Until December 22, 2026 the
        // lines were yellow on a black strip; the console has been light
        // since that morning, and the strip stayed black at the bottom of
        // the screen until the first scroll)
        // (The whole row: the line above may have been a longer one)
        fb_fillrect(0, y, w, 16, fb_bg_now);"""])

# browser: canonical drag/wheel support plus ux's precise composited pointer.
resolve('kernel/browser.fd',["""// The next key (the extended ones as 0x1xx), -2 for a click of the left
// mouse button, where it was (br_mx, br_my), or -3 for a turn of the
// wheel (br_wheel: away from the user when positive). The Control keys
// come as they are: asked of the clipboard first by whoever gets a key
//
// The pointer is on the screen from its first move until a key, so that a
// page that is read has nothing on it""","""            br_tx_lx = mouse_get_x();
            br_tx_ly = mouse_get_y();
            br_mx = px;
            br_my = py;
            ptr_hide();"""])

# i2c-hid: canonical multi-touch parser wins here; ux's bounded relative motion
# is applied inside legacy_parse below.
def post_i2c(s):
    old="""    var cx: i64 = p_mem_read32(LM_MOUSE_CURSOR_X) + dx;
    var cy: i64 = p_mem_read32(LM_MOUSE_CURSOR_Y) + dy;
    if cx < 0 { cx = 0; }
    if cy < 0 { cy = 0; }
    p_mem_write32(LM_MOUSE_CURSOR_X, cx);
    p_mem_write32(LM_MOUSE_CURSOR_Y, cy);
    p_mem_write8(LM_MOUSE_STATE + 2, btns);"""
    new="""    // (Until December 21, 2026 nothing held it at the right and the bottom:
    // a pointer pushed there went on out of sight)
    mouse_move_by(dx, dy);
    p_mem_write8(LM_MOUSE_STATE + 2, btns);"""
    if old not in s: raise SystemExit('i2chid legacy_parse pattern not found')
    return s.replace(old,new,1)
resolve('kernel/i2chid.fd',['current'],post_i2c)

# settings: canonical theme/time-zone work plus ux start/wall/tile settings.
resolve('kernel/settings.fd',[r"""//   theme [light|dark|hc|amber|green|blue]
//                                     the colours of the interface (theme.fd: one
//                                     table for the console, the desktop and the
//                                     browser; light by default since December 22,
//                                     2026; amber, green and blue are the console's own)
//   settings [scale 1|2 | contrast on|off | cues on|off | start desktop|text
//             | wall 0..3 | tile on|off | save | load]""",r"""    con_puts("  Search engine : "); con_putn(wg_engine_get(), wg_engine_len()); con_putc(10);
    con_puts("  Time zone     : ");
    var zb: i64 = LM_GAME_SCRATCH + 28900;
    con_putn(zb, tm_zone_text(zb, tm_zone_get()));
    con_putc(10);
    con_puts("  Starts in     : ");
    if ui_start == 1 { con_puts("the desktop\n"); } else { con_puts("the text console\n"); }
    con_puts("  Windows       : ");
    if ui_tile == 1 { con_puts("side by side\n"); } else { con_puts("free\n"); }
    con_puts("  (In the desktop: the Settings window, Alt+S)\n");"""])

# shell: canonical clear fix already covers the graphics console; the banner
# stays concise (canonical) while retaining ux's desktop/exit hint.
resolve('kernel/shell.fd',['current',r"""    // Banner: "Fides OS v0.1", and one line that says where the help is.
    // (Until December 22, 2026 the whole list of the commands, 161 rows,
    // was printed at every start: more than a screen of text, and the
    // first thing seen)
    con_puts("Fides OS v0.1\n");
    if desktop_can() == 1 && fwcfg_start() != 0 {
        con_puts("Type `help` for the commands, `manual` for the guide, `home` for the menu; `exit` in the desktop returns here.\n\n");
    } else {
        con_puts("Type `help` for the commands, `manual` for the guide, `home` for the menu.\n\n");
    }"""])

# qemu regression: union of canonical browser/privacy/desktop cases and ux
# trash/ability/desktop cases; likewise for their disk images.
resolve('scripts/qemu-regress.sh',["""CASES=(core fuzz files smap netclients netservers rtl8139 ipv6 keys socks bigheap bigheapram bigheap5g usb hub ext4 sata slowdisk power reset sleep uefi devload install installed tools ntfs exfat rescue startup bigelf vault jpeg wav users tls apps cutwrite cutboot fatfull browser gzip room bkeys brpriv bnew bkeep font desk torrent drop platform igb usbnet wifi virtio hid uas uashs sdhci ehci smbus userial uaudio trash trash4 abilities abildesk desktop soak)""","""  for img in ntfs exfat rescue startup vault jpeg wav users usrdst tlsdisk featdisk cutdisk fulldisk brdisk brpdisk bnewdisk bkeepdisk fontdisk btdisk dropdisk blank drv8 abil; do"""])
