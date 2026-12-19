#!/usr/bin/env python3
"""XT70: stdlib/jni.fd's JNIEnv function table against a real <jni.h>.

A JNIEnv* points at a table of function pointers (struct
JNINativeInterface_); a native method calls slot N of it, so the slot
numbers in stdlib/jni.fd (the JNI_FN_* constants and the names jni_fn_name
gives) must be the header's. This reads the struct from a jni.h, numbers
its members in order (reserved0..reserved3 are slots 0..3), and
compares with the table `fid run tests/bootstrap/test_jni_table_spec.fd
--dump` prints ("<slot> <name>" per line) and with every
`pub const JNI_FN_<NAME>: i64 = <slot>;` of stdlib/jni.fd; the JavaVM table
(struct JNIInvokeInterface_) against the JNI_VM_* constants the same way.

    python3 scripts/jni-table-check.py [--fid release/fid.exe] [--jni-h <path>]

jni.h: --jni-h, else $JAVA_HOME/include/jni.h, else the JDK of a `java` on
PATH. Without one the check is skipped (exit 0, "SKIP"). A header older
than the table (JDK 17 has 234 slots: no IsVirtualThread) checks the slots
it has. Exit 1 on any difference."""
import os
import re
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def find_jni_h(arg):
    if arg:
        return arg
    cands = []
    home = os.environ.get('JAVA_HOME')
    if home:
        cands.append(os.path.join(home, 'include', 'jni.h'))
    java = shutil.which('java')
    if java:
        cands.append(os.path.join(os.path.dirname(os.path.dirname(os.path.realpath(java))), 'include', 'jni.h'))
    for c in cands:
        if os.path.isfile(c):
            return c
    return None


def struct_members(text, name):
    """The member names of `struct <name> { ... }`, in order."""
    m = re.search(r'struct\s+' + name + r'\s*\{', text)
    if not m:
        return None
    depth, i = 1, m.end()
    while depth and i < len(text):
        if text[i] == '{':
            depth += 1
        elif text[i] == '}':
            depth -= 1
        i += 1
    body = re.sub(r'/\*.*?\*/', ' ', text[m.end():i - 1], flags=re.S)
    body = re.sub(r'//[^\n]*', ' ', body)
    body = re.sub(r'^\s*#[^\n]*', ' ', body, flags=re.M)
    names = []
    for decl in body.split(';'):
        decl = decl.strip()
        if not decl:
            continue
        fp = re.search(r'\(\s*(?:JNICALL\s*)?\*\s*(\w+)\s*\)', decl)
        if fp:
            names.append(fp.group(1))
        else:
            names.append(re.findall(r'\w+', decl)[-1])
    return names


def camel(const):
    """GET_STRING_UTF_CHARS -> the member name's letters, lower-cased."""
    return const.replace('_', '').lower()


def main():
    fid, jni_h = os.path.join(ROOT, 'release', 'fid.exe'), None
    args = sys.argv[1:]
    i = 0
    while i < len(args):
        if args[i] == '--fid':
            fid = args[i + 1]; i += 2
        elif args[i] == '--jni-h':
            jni_h = args[i + 1]; i += 2
        else:
            print(__doc__)
            return 2
    path = find_jni_h(jni_h)
    if not path:
        print('SKIP: no jni.h (set JAVA_HOME or pass --jni-h)')
        return 0
    text = open(path, encoding='latin-1').read()
    env = struct_members(text, 'JNINativeInterface_')
    vm = struct_members(text, 'JNIInvokeInterface_')
    if not env or not vm:
        print('FAIL: %s has no JNINativeInterface_ / JNIInvokeInterface_' % path)
        return 1
    fail = 0
    src = open(os.path.join(ROOT, 'stdlib', 'jni.fd'), encoding='utf-8').read()
    nconst = 0
    for (prefix, members) in (('JNI_FN_', env), ('JNI_VM_', vm)):
        lower = [m.lower() for m in members]
        for m in re.finditer(r'pub const ' + prefix + r'(\w+): i64 = (\d+);', src):
            want, slot = camel(m.group(1)), int(m.group(2))
            # JNI_VM_ATTACH_AS_DAEMON is AttachCurrentThreadAsDaemon
            if want == 'attachasdaemon':
                want = 'attachcurrentthreadasdaemon'
            if want == 'destroy':
                want = 'destroyjavavm'
            nconst += 1
            if want not in lower:
                if slot >= len(members):
                    continue
                print('FAIL: %s%s = %d: the header has no such member' % (prefix, m.group(1), slot))
                fail = 1
            elif lower.index(want) != slot:
                print('FAIL: %s%s = %d, the header has it at slot %d' % (prefix, m.group(1), slot, lower.index(want)))
                fail = 1
    test = os.path.join(ROOT, 'tests', 'bootstrap', 'test_jni_table_spec.fd')
    nslot = 0
    if os.path.isfile(fid):
        fid = os.path.abspath(fid)
    if os.path.isfile(fid) or shutil.which(fid):
        out = subprocess.run([fid, 'run', test, '--dump'], cwd=ROOT, capture_output=True, text=True, timeout=600).stdout
        table = {}
        for line in out.splitlines():
            mm = re.match(r'^(\d+) (\S*)$', line)
            if mm:
                table[int(mm.group(1))] = mm.group(2)
        if len(table) < len(env):
            print('FAIL: fid printed %d slots, the header has %d' % (len(table), len(env)))
            fail = 1
        for slot, member in enumerate(env):
            got = table.get(slot, '?')
            nslot += 1
            if got != member:
                print('FAIL: slot %d is %s in the header, %r in stdlib/jni.fd' % (slot, member, got))
                fail = 1
    else:
        print('note: no fid at %s: only the constants were checked' % fid)
    print('%s: %d JNIEnv slots, %d JavaVM slots; %d constants and %d table names of stdlib/jni.fd compared' % (path, len(env), len(vm), nconst, nslot))
    print('FAILED' if fail else 'PASS')
    return fail


if __name__ == '__main__':
    sys.exit(main())
