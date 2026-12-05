// C code generation from Fides IR
//
// Strategy: translate IR functions to C functions, with a runtime library
// implementing p_vec_*, p_map_*, p_string_* in C. This produces portable
// native binaries via gcc/clang.

use crate::ir::*;
use crate::ast::{self, BinOp, UnaryOp};
use std::collections::HashMap;

/// Macro for formatted writeln to self.out
macro_rules! wln {
    ($s:expr, $fmt:expr) => {{
        $s.out.push_str(&$fmt.replace("{{", "{").replace("}}", "}"));
        $s.out.push('\n');
    }};
    ($s:expr, $fmt:expr, $($arg:expr),*) => {{
        $s.out.push_str(&format!($fmt, $($arg),*));
        $s.out.push('\n');
    }};
}

const FID_PROC_RUNTIME_C: &str = r#####"/* AD4: child processes without the shell (stdlib/process.fd process_spawn,
   process_wait, process_kill), declared there `extern "C"` with word
   arguments. argv and env are lists in one string, the items separated by
   byte 31; an env item KEY=VALUE sets KEY for the child on top of this
   process's environment, a bare KEY removes it. dir "" keeps ours. out is
   a list too: the file for the child's stdout, then the one for its stderr
   (created or emptied); "" (or no second item) for the stdout file, or
   ours, as the case may be. A handle is a slot of __p_child + 1. Waiting polls
   (POSIX) or waits on the process (Windows) with a time limit, so a program
   can keep many children running. Spawn, wait and free from one thread. */
#if !defined(_WIN32) && !defined(__wasi__)
#include <signal.h>
#include <errno.h>
#include <time.h>
extern char** environ;
#endif
#define P_CHILD_MAX 1024
typedef struct {
    int used; int done; int64_t code; int64_t pid;
    int64_t pin, pout, perr;
#ifdef _WIN32
    HANDLE ph;
#endif
} PChild;
static PChild __p_child[P_CHILD_MAX];
static PChild* __p_child_at(int64_t h) {
    if (h < 1 || h > P_CHILD_MAX || !__p_child[h - 1].used) return NULL;
    return &__p_child[h - 1];
}
#if !defined(__wasi__)
/* the items of list s (byte 31 between them) as a NULL-terminated array,
   array and text in one malloc block; *count gets the number of items */
static char** __p_child_split(const char* s, int* count) {
    size_t n = s ? strlen(s) : 0;
    int k = n > 0 ? 1 : 0;
    for (size_t i = 0; i < n; i++) if (s[i] == 31) k++;
    char** v = (char**)malloc(sizeof(char*) * (size_t)(k + 1) + n + 1);
    if (!v) return NULL;
    char* buf = (char*)(v + k + 1);
    if (n > 0) memcpy(buf, s, n);
    buf[n] = 0;
    int j = 0;
    if (n > 0) {
        v[j++] = buf;
        for (size_t i = 0; i < n; i++) if (buf[i] == 31) { buf[i] = 0; v[j++] = buf + i + 1; }
    }
    v[j] = NULL;
    if (count) *count = j;
    return v;
}
/* does environment entry e ("KEY=..") have the key of item o ("KEY=.." or
   "KEY")? Windows keys ignore case */
static int __p_child_same_key(const char* e, const char* o) {
    size_t i = 0;
    while (o[i] && o[i] != '=') {
        char a = e[i], b = o[i];
#ifdef _WIN32
        if (a >= 'a' && a <= 'z') a = (char)(a - 32);
        if (b >= 'a' && b <= 'z') b = (char)(b - 32);
#endif
        if (a == 0 || a != b) return 0;
        i++;
    }
    return e[i] == '=';
}
static int __p_child_slot(void) {
    for (int i = 0; i < P_CHILD_MAX; i++) if (!__p_child[i].used) return i;
    return -1;
}
#endif
#if defined(_WIN32)
/* one argument quoted for the C runtime's command-line parser
   (CommandLineToArgvW's rules), appended at *at */
static char* __p_child_quote(char* at, const char* a) {
    int plain = *a != 0;
    for (const char* q = a; *q; q++) if (*q == ' ' || *q == '\t' || *q == '\n' || *q == '\v' || *q == '"') plain = 0;
    if (plain) { size_t n = strlen(a); memcpy(at, a, n); return at + n; }
    *at++ = '"';
    for (const char* q = a; ; q++) {
        size_t bs = 0;
        while (*q == '\\') { bs++; q++; }
        if (*q == 0) { for (size_t i = 0; i < bs * 2; i++) *at++ = '\\'; break; }
        if (*q == '"') { for (size_t i = 0; i < bs * 2 + 1; i++) *at++ = '\\'; *at++ = '"'; }
        else { for (size_t i = 0; i < bs; i++) *at++ = '\\'; *at++ = *q; }
    }
    *at++ = '"';
    return at;
}
#endif
static int64_t __p_child_spawn(int64_t argv_list, int64_t env_list, int64_t dir_w, int64_t out_w, int64_t io) {
    const char* argl = (const char*)(intptr_t)argv_list;
    const char* envl = (const char*)(intptr_t)env_list;
    const char* dir = (const char*)(intptr_t)dir_w;
    const char* out = (const char*)(intptr_t)out_w;
    if (!argl || !*argl) return 0;
#if defined(__wasi__)
    (void)envl; (void)dir; (void)out; (void)io;
    p_panic("not available in WebAssembly: processes (process_spawn)");
    return 0;
#else
    int slot = __p_child_slot();
    if (slot < 0) return 0;
    int na = 0, ne = 0;
    char** av = __p_child_split(argl, &na);
    char** ov = __p_child_split(envl, &ne);
    int no = 0;
    char** fv = __p_child_split(out, &no);
    const char* of = (fv && no > 0 && *fv[0]) ? fv[0] : NULL;
    const char* ef = (fv && no > 1 && *fv[1]) ? fv[1] : NULL;
    if (io & 2) of = NULL;
    if (io & 12) ef = NULL;
    if (!av || !ov || !fv || na == 0) { free(av); free(ov); free(fv); return 0; }
    fflush(stdout); fflush(stderr);
#if defined(_WIN32)
    size_t len = 1;
    for (int i = 0; i < na; i++) len += strlen(av[i]) * 2 + 3;
    char* line = (char*)malloc(len);
    char* envb = NULL;
    if (!line) { free(av); free(ov); free(fv); return 0; }
    char* at = line;
    for (int i = 0; i < na; i++) { if (i > 0) *at++ = ' '; at = __p_child_quote(at, av[i]); }
    *at = 0;
    if (ne > 0) {
        /* our environment block less the keys the list names, then the list */
        char* cur = GetEnvironmentStringsA();
        size_t need = 2;
        if (cur) for (char* e = cur; *e; e += strlen(e) + 1) need += strlen(e) + 1;
        for (int i = 0; i < ne; i++) need += strlen(ov[i]) + 1;
        envb = (char*)malloc(need);
        if (envb) {
            char* w = envb;
            if (cur) for (char* e = cur; *e; e += strlen(e) + 1) {
                int drop = 0;
                for (int i = 0; i < ne && !drop; i++) if (*e != '=' && __p_child_same_key(e, ov[i])) drop = 1;
                if (!drop) { size_t n = strlen(e) + 1; memcpy(w, e, n); w += n; }
            }
            for (int i = 0; i < ne; i++) if (strchr(ov[i], '=')) { size_t n = strlen(ov[i]) + 1; memcpy(w, ov[i], n); w += n; }
            *w++ = 0;
            if (w == envb + 1) *w++ = 0;
        }
        if (cur) FreeEnvironmentStringsA(cur);
    }
    STARTUPINFOA si;
    PROCESS_INFORMATION pi;
    memset(&si, 0, sizeof si);
    memset(&pi, 0, sizeof pi);
    si.cb = sizeof si;
    HANDLE fh = INVALID_HANDLE_VALUE, eh = INVALID_HANDLE_VALUE;
    if (of || ef) {
        SECURITY_ATTRIBUTES sa;
        sa.nLength = sizeof sa; sa.lpSecurityDescriptor = NULL; sa.bInheritHandle = TRUE;
        if (of) fh = CreateFileA(of, GENERIC_WRITE, FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE, &sa, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);
        if (ef) eh = CreateFileA(ef, GENERIC_WRITE, FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE, &sa, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);
        if ((of && fh == INVALID_HANDLE_VALUE) || (ef && eh == INVALID_HANDLE_VALUE)) {
            if (fh != INVALID_HANDLE_VALUE) CloseHandle(fh);
            if (eh != INVALID_HANDLE_VALUE) CloseHandle(eh);
            free(line); free(envb); free(av); free(ov); free(fv);
            return 0;
        }
    }
    HANDLE pend[3] = { INVALID_HANDLE_VALUE, INVALID_HANDLE_VALUE, INVALID_HANDLE_VALUE };
    HANDLE cend[3] = { INVALID_HANDLE_VALUE, INVALID_HANDLE_VALUE, INVALID_HANDLE_VALUE };
    int pipes_ok = 1;
    for (int k = 0; k < 3 && pipes_ok; k++) {
        if (!(io & (1 << k))) continue;
        SECURITY_ATTRIBUTES psa;
        psa.nLength = sizeof psa; psa.lpSecurityDescriptor = NULL; psa.bInheritHandle = TRUE;
        HANDLE pr = INVALID_HANDLE_VALUE, pw = INVALID_HANDLE_VALUE;
        if (!CreatePipe(&pr, &pw, &psa, 0)) { pipes_ok = 0; break; }
        if (k == 0) { cend[0] = pr; pend[0] = pw; } else { cend[k] = pw; pend[k] = pr; }
        SetHandleInformation(pend[k], HANDLE_FLAG_INHERIT, 0);
    }
    if (!pipes_ok) {
        for (int k = 0; k < 3; k++) {
            if (pend[k] != INVALID_HANDLE_VALUE) CloseHandle(pend[k]);
            if (cend[k] != INVALID_HANDLE_VALUE) CloseHandle(cend[k]);
        }
        if (fh != INVALID_HANDLE_VALUE) CloseHandle(fh);
        if (eh != INVALID_HANDLE_VALUE) CloseHandle(eh);
        free(line); free(envb); free(av); free(ov); free(fv);
        return 0;
    }
    int handles = (of || ef || (io & 15)) ? 1 : 0;
    if (handles) {
        si.dwFlags = STARTF_USESTDHANDLES;
        si.hStdInput = (io & 1) ? cend[0] : GetStdHandle(STD_INPUT_HANDLE);
        si.hStdOutput = (io & 2) ? cend[1] : (of ? fh : GetStdHandle(STD_OUTPUT_HANDLE));
        if (io & 4) si.hStdError = cend[2];
        else if (io & 8) si.hStdError = si.hStdOutput;
        else si.hStdError = ef ? eh : (of ? fh : GetStdHandle(STD_ERROR_HANDLE));
    }
    BOOL ok = CreateProcessA(NULL, line, NULL, NULL, handles ? TRUE : FALSE, 0, envb, (dir && *dir) ? dir : NULL, &si, &pi);
    if (fh != INVALID_HANDLE_VALUE) CloseHandle(fh);
    if (eh != INVALID_HANDLE_VALUE) CloseHandle(eh);
    for (int k = 0; k < 3; k++) {
        if (cend[k] != INVALID_HANDLE_VALUE) CloseHandle(cend[k]);
        if (!ok && pend[k] != INVALID_HANDLE_VALUE) CloseHandle(pend[k]);
    }
    free(line); free(envb); free(av); free(ov); free(fv);
    if (!ok) return 0;
    CloseHandle(pi.hThread);
    __p_child[slot].ph = pi.hProcess;
    __p_child[slot].pid = (int64_t)pi.dwProcessId;
    __p_child[slot].pin = (int64_t)(intptr_t)pend[0];
    __p_child[slot].pout = (int64_t)(intptr_t)pend[1];
    __p_child[slot].perr = (int64_t)(intptr_t)pend[2];
#else
    char** ev = NULL;
    if (ne > 0) {
        int m = 0;
        while (environ && environ[m]) m++;
        ev = (char**)malloc(sizeof(char*) * (size_t)(m + ne + 1));
        if (!ev) { free(av); free(ov); free(fv); return 0; }
        int k = 0;
        for (int i = 0; i < m; i++) {
            int drop = 0;
            for (int j = 0; j < ne && !drop; j++) if (__p_child_same_key(environ[i], ov[j])) drop = 1;
            if (!drop) ev[k++] = environ[i];
        }
        for (int j = 0; j < ne; j++) if (strchr(ov[j], '=')) ev[k++] = ov[j];
        ev[k] = NULL;
    }
    int fd = -1, efd = -1;
    if (of) fd = open(of, O_WRONLY | O_CREAT | O_TRUNC, 0644);
    if (ef) efd = open(ef, O_WRONLY | O_CREAT | O_TRUNC, 0644);
    if ((of && fd < 0) || (ef && efd < 0)) {
        if (fd >= 0) close(fd);
        if (efd >= 0) close(efd);
        free(ev); free(av); free(ov); free(fv);
        return 0;
    }
    int pp[3][2] = { { -1, -1 }, { -1, -1 }, { -1, -1 } };
    int pipes_ok = 1;
    for (int k = 0; k < 3 && pipes_ok; k++) {
        if (!(io & (1 << k))) continue;
        if (pipe(pp[k]) != 0) { pp[k][0] = -1; pp[k][1] = -1; pipes_ok = 0; break; }
        fcntl(k == 0 ? pp[k][1] : pp[k][0], F_SETFD, FD_CLOEXEC);
    }
    if (!pipes_ok) {
        for (int k = 0; k < 3; k++) { if (pp[k][0] >= 0) close(pp[k][0]); if (pp[k][1] >= 0) close(pp[k][1]); }
        if (fd >= 0) close(fd);
        if (efd >= 0) close(efd);
        free(ev); free(av); free(ov); free(fv);
        return 0;
    }
    pid_t pid = fork();
    if (pid == 0) {
        if (dir && *dir && chdir(dir) != 0) _exit(127);
        if (pp[0][0] >= 0) dup2(pp[0][0], 0);
        if (pp[1][1] >= 0) dup2(pp[1][1], 1); else if (fd >= 0) dup2(fd, 1);
        if (pp[2][1] >= 0) dup2(pp[2][1], 2);
        else if (io & 8) dup2(1, 2);
        else if (efd >= 0) dup2(efd, 2); else if (fd >= 0) dup2(fd, 2);
        for (int k = 0; k < 3; k++) { if (pp[k][0] > 2) close(pp[k][0]); if (pp[k][1] > 2) close(pp[k][1]); }
        if (fd >= 0) close(fd);
        if (efd >= 0) close(efd);
        if (ev) environ = ev;
        execvp(av[0], av);
        _exit(127);
    }
    if (fd >= 0) close(fd);
    if (efd >= 0) close(efd);
    free(ev); free(av); free(ov); free(fv);
    /* the child's ends (all of them when it did not start) */
    if (pp[0][0] >= 0) close(pp[0][0]);
    if (pp[1][1] >= 0) close(pp[1][1]);
    if (pp[2][1] >= 0) close(pp[2][1]);
    if (pid < 0) {
        if (pp[0][1] >= 0) close(pp[0][1]);
        if (pp[1][0] >= 0) close(pp[1][0]);
        if (pp[2][0] >= 0) close(pp[2][0]);
        return 0;
    }
    __p_child[slot].pid = (int64_t)pid;
    __p_child[slot].pin = (int64_t)pp[0][1];
    __p_child[slot].pout = (int64_t)pp[1][0];
    __p_child[slot].perr = (int64_t)pp[2][0];
#endif
    __p_child[slot].used = 1;
    __p_child[slot].done = 0;
    __p_child[slot].code = -1;
    return (int64_t)slot + 1;
#endif
}
int64_t fid_proc_spawn(int64_t argv_list, int64_t env_list, int64_t dir_w, int64_t out_w) {
    return __p_child_spawn(argv_list, env_list, dir_w, out_w, 0);
}
int64_t fid_proc_spawn_io(int64_t argv_list, int64_t env_list, int64_t dir_w, int64_t out_w, int64_t io) {
    return __p_child_spawn(argv_list, env_list, dir_w, out_w, io & 15);
}
static void __p_child_close_end(int64_t* e) {
    if (*e == -1) return;
#if defined(_WIN32)
    CloseHandle((HANDLE)(intptr_t)*e);
#elif !defined(__wasi__)
    close((int)*e);
#endif
    *e = -1;
}
/* all n bytes at data to the child's stdin pipe: n, or -1 when it has no
   such pipe or the child closed it (no SIGPIPE: ignored for the write) */
int64_t fid_proc_write(int64_t h, int64_t data, int64_t n) {
    PChild* c = __p_child_at(h);
    if (!c || c->pin == -1 || n < 0 || (n > 0 && !data)) return -1;
    const char* p = (const char*)(intptr_t)data;
    int64_t done = 0;
#if defined(__wasi__)
    (void)p;
    return -1;
#elif defined(_WIN32)
    while (done < n) {
        DWORD w = 0;
        DWORD k = (DWORD)((n - done) > 0x40000000 ? 0x40000000 : (n - done));
        if (!WriteFile((HANDLE)(intptr_t)c->pin, p + done, k, &w, NULL) || w == 0) return -1;
        done += (int64_t)w;
    }
    return done;
#else
    struct sigaction ign, old;
    memset(&ign, 0, sizeof ign);
    ign.sa_handler = SIG_IGN;
    sigaction(SIGPIPE, &ign, &old);
    while (done < n) {
        ssize_t w = write((int)c->pin, p + done, (size_t)(n - done));
        if (w < 0 && errno == EINTR) continue;
        if (w <= 0) { done = -1; break; }
        done += (int64_t)w;
    }
    sigaction(SIGPIPE, &old, NULL);
    return done;
#endif
}
/* up to max bytes the child wrote to its stdout (which 1) or stderr (2)
   pipe, into buf; waits for at least one. 0 once it is closed and empty
   (the child ended), -1 when there is no such pipe */
int64_t fid_proc_read(int64_t h, int64_t which, int64_t buf, int64_t max) {
    PChild* c = __p_child_at(h);
    if (!c || max <= 0 || !buf) return -1;
    int64_t e = which == 2 ? c->perr : c->pout;
    if (e == -1) return -1;
#if defined(__wasi__)
    return -1;
#elif defined(_WIN32)
    for (;;) {
        DWORD got = 0;
        if (!ReadFile((HANDLE)(intptr_t)e, (void*)(intptr_t)buf, (DWORD)(max > 0x40000000 ? 0x40000000 : max), &got, NULL)) {
            DWORD er = GetLastError();
            return (er == ERROR_BROKEN_PIPE || er == ERROR_HANDLE_EOF) ? 0 : -1;
        }
        if (got > 0) return (int64_t)got;
    }
#else
    for (;;) {
        ssize_t r = read((int)e, (void*)(intptr_t)buf, (size_t)max);
        if (r < 0 && errno == EINTR) continue;
        return r < 0 ? -1 : (int64_t)r;
    }
#endif
}
/* close this end of the child's stdin pipe: it reads the end of its input */
int64_t fid_proc_close_in(int64_t h) {
    PChild* c = __p_child_at(h);
    if (!c) return -1;
    __p_child_close_end(&c->pin);
    return 0;
}
/* 1 once the child has ended (its code kept), 0 when it is still running
   after timeout_ms (< 0: no limit), -1 for a bad handle */
int64_t fid_proc_wait(int64_t h, int64_t timeout_ms) {
    PChild* c = __p_child_at(h);
    if (!c) return -1;
    if (c->done) return 1;
#if defined(__wasi__)
    (void)timeout_ms;
    return -1;
#elif defined(_WIN32)
    DWORD r = WaitForSingleObject(c->ph, timeout_ms < 0 ? INFINITE : (timeout_ms > 0x7ffffffe ? 0x7ffffffe : (DWORD)timeout_ms));
    if (r == WAIT_TIMEOUT) return 0;
    if (r != WAIT_OBJECT_0) return -1;
    DWORD code = 0;
    if (!GetExitCodeProcess(c->ph, &code)) return -1;
    c->code = (int64_t)(int32_t)code;
    c->done = 1;
    return 1;
#else
    struct timespec t0, now;
    clock_gettime(CLOCK_MONOTONIC, &t0);
    long nap = 1;
    for (;;) {
        int st = 0;
        pid_t r = waitpid((pid_t)c->pid, &st, timeout_ms < 0 ? 0 : WNOHANG);
        if (r == (pid_t)c->pid) {
            if (WIFEXITED(st)) c->code = (int64_t)WEXITSTATUS(st);
            else if (WIFSIGNALED(st)) c->code = 128 + (int64_t)WTERMSIG(st);
            else c->code = -1;
            c->done = 1;
            return 1;
        }
        if (r < 0) { if (errno == EINTR) continue; return -1; }
        clock_gettime(CLOCK_MONOTONIC, &now);
        int64_t ms = (int64_t)(now.tv_sec - t0.tv_sec) * 1000 + (int64_t)(now.tv_nsec - t0.tv_nsec) / 1000000;
        if (ms >= timeout_ms) return 0;
        if (nap > timeout_ms - ms) nap = (long)(timeout_ms - ms);
        struct timespec ts;
        ts.tv_sec = 0; ts.tv_nsec = nap * 1000000L;
        nanosleep(&ts, NULL);
        if (nap < 10) nap++;
    }
#endif
}
/* its exit code once fid_proc_wait said it ended (killed: 128 + the
   signal on POSIX, 137 on Windows), else -1 */
int64_t fid_proc_code(int64_t h) {
    PChild* c = __p_child_at(h);
    if (!c || !c->done) return -1;
    return c->code;
}
/* stop it (SIGKILL; TerminateProcess with code 137): 1 when asked, 0 when
   it had already ended or could not be stopped */
int64_t fid_proc_kill(int64_t h) {
    PChild* c = __p_child_at(h);
    if (!c || c->done) return 0;
#if defined(__wasi__)
    return 0;
#elif defined(_WIN32)
    return TerminateProcess(c->ph, 137) ? 1 : 0;
#else
    return kill((pid_t)c->pid, SIGKILL) == 0 ? 1 : 0;
#endif
}
int64_t fid_proc_pid(int64_t h) {
    PChild* c = __p_child_at(h);
    return c ? c->pid : -1;
}
/* forget the handle (a child still running keeps running) */
int64_t fid_proc_free(int64_t h) {
    PChild* c = __p_child_at(h);
    if (!c) return -1;
#ifdef _WIN32
    CloseHandle(c->ph);
#endif
    __p_child_close_end(&c->pin);
    __p_child_close_end(&c->pout);
    __p_child_close_end(&c->perr);
    c->used = 0;
    return 0;
}
"#####;

/// C bodies for core.fd's Vec_new/len/is_empty/get/set/push/pop, with core's
/// exact semantics: the header is {data, len, cap} (three i64), growth
/// doubles from 8 through p_malloc, a bad index panics with core's message.
/// Used only when the function has core's signature (an env parameter, i64
/// arguments, the same return type, and for get/set core's panic string),
/// so a user's own function of that name keeps its body.
fn fast_core_vec_body(name: &str, func: &IrFunction, c_ret: &str) -> Option<Vec<String>> {
    if func.params.iter().skip(1).any(|(_, t)| *t != IrType::I64) {
        return None;
    }
    let p: Vec<String> = func.params.iter().map(|(id, _)| format!("v{}", id.0)).collect();
    let checks_bounds = func.instructions.values().any(|i| {
        matches!(i, Inst::ConstStr { value } if value == "Vec index out of bounds")
    });
    let hdr = |v: &str| format!("    int64_t* __h = (int64_t*)(intptr_t){};", v);
    let oob = |i: &str| vec![
        format!("    if ({} >= __h[1]) p_panic(\"Vec index out of bounds\");", i),
        format!("    if ({} < 0) p_panic(\"Vec index out of bounds\");", i),
    ];
    let lines: Vec<String> = match (name, p.len(), c_ret) {
        ("Vec_new", 1, "int64_t") => vec![
            "    int64_t* __h = (int64_t*)p_malloc(40);".into(),
            "    __h[0] = 0; __h[1] = 0; __h[2] = 0; __h[3] = 0; __h[4] = 0;".into(),
            "    return (int64_t)(intptr_t)__h;".into(),
        ],
        ("Vec_len", 2, "int64_t") => vec![hdr(&p[1]), "    return __h[1];".into()],
        ("Vec_is_empty", 2, "bool") => vec![hdr(&p[1]), "    return __h[1] == 0;".into()],
        ("Vec_get", 3, "int64_t") if checks_bounds => {
            let mut l = vec![hdr(&p[1])];
            l.extend(oob(&p[2]));
            l.push(format!("    if (P_UNLIKELY(__h[3])) return __p_vec_ld(__h, {});", p[2]));
            l.push(format!("    return ((int64_t*)(intptr_t)__h[0])[{}];", p[2]));
            l
        }
        ("Vec_set", 4, "void") if checks_bounds => {
            let mut l = vec![hdr(&p[1])];
            l.extend(oob(&p[2]));
            // A shared buffer is made this Vec's own first (core's vec_own);
            // elements at their own size go through core's sized paths, a
            // struct element through vec_sz_set which drops the old one.
            l.push(format!("    if (P_UNLIKELY(__h[2] < 0)) vec_own(0, {});", p[1]));
            l.push(format!("    if (P_UNLIKELY(__h[3]) && P_VEC_CODE(__h) >= 16) {{ vec_sz_set(0, {}, {}, {}); return; }}", p[1], p[2], p[3]));
            l.push(format!("    if (P_UNLIKELY(__h[3])) {{ __p_vec_st(__h, {}, {}); return; }}", p[2], p[3]));
            l.push(format!("    int64_t* __slot = &((int64_t*)(intptr_t)__h[0])[{}];", p[2]));
            l.push("    int64_t __old = *__slot;".into());
            l.push(format!("    *__slot = {};", p[3]));
            l.push(format!("    if (P_UNLIKELY(__h[4] != 0) && __old != {}) vec_elem_drop(0, vec_tid(0, {}), __old);", p[3], p[1]));
            l
        }
        ("Vec_push", 3, "void") => vec![
            hdr(&p[1]),
            format!("    if (P_UNLIKELY(__h[2] < 0)) vec_own(0, {});", p[1]),
            "    int64_t __len = __h[1];".into(),
            "    if (P_UNLIKELY(__len >= __h[2])) __p_vec_grow(__h);".into(),
            format!("    if (P_UNLIKELY(__h[3])) {{ __p_vec_st(__h, __len, {}); __h[1] = __len + 1; return; }}", p[2]),
            format!("    ((int64_t*)(intptr_t)__h[0])[__len] = {};", p[2]),
            "    __h[1] = __len + 1;".into(),
        ],
        ("Vec_pop", 2, "int64_t") => vec![
            hdr(&p[1]),
            "    if (__h[1] == 0) return 0;".into(),
            format!("    if (P_UNLIKELY(__h[3]) && P_VEC_CODE(__h) >= 16) return vec_sz_pop(0, {});", p[1]),
            "    __h[1] = __h[1] - 1;".into(),
            "    if (P_UNLIKELY(__h[3])) return __p_vec_ld(__h, __h[1]);".into(),
            "    int64_t __e = ((int64_t*)(intptr_t)__h[0])[__h[1]];".into(),
            // Taken from a shared buffer: the element stays the other owners'
            // too, so the caller gets an owner of its own (proposal 0004)
            format!("    if (P_UNLIKELY(__h[2] < 0 && __h[4] != 0)) __e = vec_elem_dup(0, vec_tid(0, {}), __e);", p[1]),
            "    return __e;".into(),
        ],
        _ => return None,
    };
    Some(lines)
}

/// Check if a function name is an internal helper that should not be
/// registered for thread spawning. This includes:
/// - Functions starting with `p_` (runtime builtins)
/// - Small helper/utility functions that are never spawned as threads
/// Note: `__`-prefixed functions are NOT excluded here — some (like
/// `__par_sum_worker`) are spawned via p_thread_spawn.
fn is_internal_function(name: &str) -> bool {
    name.starts_with("p_")
        || name.starts_with("box_")
        || name.starts_with("type_")
        || name.starts_with("stmt_")
        || name.starts_with("expr_")
        || name.starts_with("opt_")
        || name.starts_with("str_")
        || name.starts_with("int_")
        || name.starts_with("char_")
        || name.starts_with("map_")
        || name.starts_with("vec_")
        || name.starts_with("c_")
}

/// The arena's opt-in collector (P_GC=1), written as it is into the C
/// runtime between the free lists and p_malloc; its first comment says what
/// it is for (2g.79: the frozen lowerer drops only part of what the current
/// sources allocate).
const ARENA_COLLECTOR: &str = r#"
/* === The arena's collector (P_GC=1) =======================================
   The frozen lowerer drops only part of what sources written for proposal
   0004 allocate (2g.79): a compiler it built makes about 11 million
   allocations a second and frees a fifth of them, and runs out of memory
   compiling the tree. With P_GC=1 the arena takes back every block that
   nothing reachable points at, as p_free would have: onto the free list of
   its size class. Reachable is read conservatively: every word of the
   process's committed memory is a candidate pointer, except inside blocks
   not found reachable themselves, and a word anywhere inside a block keeps
   the block. The other threads stand still from the end of the registries'
   copy to the end of the sweep. A block whose header is not written yet is
   being carved and is left alone. Windows x64 only: elsewhere P_GC is not
   read. */
#if defined(_WIN32) && (defined(_M_X64) || defined(__x86_64__)) && !defined(__TINYC__)
#define __P_GC 1
#else
#define __P_GC 0
#endif
static void __p_gc_chunk_add(__p_arena_chunk* c);
#if __P_GC
#include <windows.h>
#include <tlhelp32.h>
#include <intrin.h>
/* The mark is bit 6 of the class byte: the classes stop at 40. */
#define P_GC_MARK 0x40ULL
#define __P_GC_THREADS 1024
/* A chunk's bit maps: one bit per 8-byte word that starts a block, and one bit per 64 of those. */
#define __P_GC_GROUPS ((size_t)__P_ARENA_CHUNK_SIZE / 8 / 64)
#define __P_GC_SUMS (__P_GC_GROUPS / 64)
typedef struct { __p_arena_chunk* c; uint64_t* starts; uint64_t* sum; } __p_gc_piece;
/* GetThreadContext and RtlCaptureContext save the vector registers with
   aligned stores: the context must be 16-byte aligned. */
typedef struct { HANDLE h; CONTEXT ctx; } __attribute__((aligned(16))) __p_gc_thr;
static __p_gc_piece* __p_gc_reg; static size_t __p_gc_nreg, __p_gc_regcap;
static uint64_t** __p_gc_lreg; static size_t __p_gc_nlarge, __p_gc_largecap;
static void** __p_gc_old; static size_t __p_gc_nold, __p_gc_oldcap;
static uint64_t** __p_gc_oldlarge; static size_t __p_gc_noldlarge, __p_gc_oldlargecap;
static CRITICAL_SECTION __p_gc_lock;
static volatile LONG __p_gc_in;
static uint64_t __p_gc_since, __p_gc_live, __p_gc_threshold = (uint64_t)256 << 20;
static uint64_t __p_gc_runs, __p_gc_log, __p_gc_slack = 100;
static __p_gc_thr __p_gc_th[__P_GC_THREADS];
/* the collection in progress */
static __p_gc_piece* __p_gc_p; static size_t __p_gc_np;
static uint64_t** __p_gc_l; static unsigned char* __p_gc_lm; static size_t __p_gc_nl;
static uint64_t* __p_gc_work; static size_t __p_gc_nw, __p_gc_wcap; static int __p_gc_overflow;
static uintptr_t __p_gc_lo, __p_gc_hi;

static int __p_gc_grow(void** arr, size_t* cap, size_t elem) {
    size_t nc = *cap ? *cap * 2 : 256;
    void* a = (malloc)(nc * elem);
    if (!a) return 0;
    if (*arr) { memcpy(a, *arr, *cap * elem); (free)(*arr); }
    *arr = a; *cap = nc; return 1;
}
static void __p_gc_init(void) {
    char v[8] = "", s[8] = "", mb[16] = "";
    if (InterlockedCompareExchange((volatile LONG*)&__p_gc_on, 1, 0) != 0) return;
    if (GetEnvironmentVariableA("P_GC_LOG", v, 8)) __p_gc_log = (uint64_t)atoi(v);
    if (GetEnvironmentVariableA("P_GC_SLACK", s, 8) && s[0] >= '1' && s[0] <= '9') __p_gc_slack = (uint64_t)atoi(s);
    /* Tests and small reproducers cannot afford the 256 MB default. The
       bootstrap itself leaves P_GC_MB unset. */
    if (GetEnvironmentVariableA("P_GC_MB", mb, sizeof mb)) {
        int m_ = atoi(mb);
        if (m_ > 0) __p_gc_threshold = (uint64_t)m_ << 20;
    }
    GetEnvironmentVariableA("P_GC", v, 8);
    if (v[0] != '1') return;
    InitializeCriticalSection(&__p_gc_lock);
    __p_gc_on = 2;
}
/* Every chunk is in one registry. */
static void __p_gc_chunk_add(__p_arena_chunk* c) {
    EnterCriticalSection(&__p_gc_lock);
    if (__p_gc_nreg < __p_gc_regcap || __p_gc_grow((void**)&__p_gc_reg, &__p_gc_regcap, sizeof(__p_gc_piece))) {
        __p_gc_reg[__p_gc_nreg].c = c;
        __p_gc_nreg++;
    }
    LeaveCriticalSection(&__p_gc_lock);
}
static void __p_gc_keep(void** arr, size_t* n, size_t* cap, void* p) {
    EnterCriticalSection(&__p_gc_lock);
    if (*n < *cap || __p_gc_grow(arr, cap, sizeof(void*))) ((void**)*arr)[(*n)++] = p;
    LeaveCriticalSection(&__p_gc_lock);
}
/* A chunk p_arena_restore gives up: out of the registry at once, so that no copy of the registry taken after this holds it, and its end cleared before that, so that a copy taken just before sees it and leaves it alone. The memory goes back to the C library at the next collection, when no copy is out. */
static void __p_gc_chunk_retire(__p_arena_chunk* c) {
    size_t i;
    c->end = NULL;
    EnterCriticalSection(&__p_gc_lock);
    for (i = __p_gc_nreg; i > 0; i--) {
        if (__p_gc_reg[i - 1].c == c) { __p_gc_reg[i - 1] = __p_gc_reg[--__p_gc_nreg]; break; }
    }
    LeaveCriticalSection(&__p_gc_lock);
    __p_gc_keep((void**)&__p_gc_old, &__p_gc_nold, &__p_gc_oldcap, c->base);
    __p_gc_keep((void**)&__p_gc_old, &__p_gc_nold, &__p_gc_oldcap, c);
}
/* A block over 1 MB is page-granular here, so that it is given back without
   the C library's heap lock: the sweep runs while the other threads stand
   still, one of them possibly inside malloc. */
static uint64_t* __p_gc_large_alloc(size_t bytes) {
    SIZE_T need = (SIZE_T)((bytes + 0xFFFF) & ~(size_t)0xFFFF);
    return (uint64_t*)VirtualAlloc(NULL, need, MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE);
}
static void __p_gc_large_add(uint64_t* h) {
    EnterCriticalSection(&__p_gc_lock);
    if (__p_gc_nlarge < __p_gc_largecap || __p_gc_grow((void**)&__p_gc_lreg, &__p_gc_largecap, sizeof(uint64_t*))) __p_gc_lreg[__p_gc_nlarge++] = h;
    LeaveCriticalSection(&__p_gc_lock);
}
/* p_free has written P_BLOCK_FREED into the header already: a copy taken before this reads it and leaves the block alone. */
static void __p_gc_large_retire(uint64_t* h) {
    size_t i;
    EnterCriticalSection(&__p_gc_lock);
    for (i = __p_gc_nlarge; i > 0; i--) {
        if (__p_gc_lreg[i - 1] == h) { __p_gc_lreg[i - 1] = __p_gc_lreg[--__p_gc_nlarge]; break; }
    }
    LeaveCriticalSection(&__p_gc_lock);
    __p_gc_keep((void**)&__p_gc_oldlarge, &__p_gc_noldlarge, &__p_gc_oldlargecap, h);
}
/* p_arena_restore drops its thread's free lists: with the collector that
   happens after the chunks are given up, and the blocks the lists held look
   allocated from then on, so that the next sweep takes them back wherever
   they are. */
static void __p_gc_lists_drop(void) {
    int k;
    for (k = 0; k < 41; k++) {
        uint64_t* b = __p_free_lists[k];
        while (b) { uint64_t* n = (uint64_t*)b[0]; b[-1] = P_BLOCK_MAGIC | (uint64_t)k; b = n; }
    }
    memset(__p_free_lists, 0, sizeof(__p_free_lists));
}
/* What left the arena since the last collection goes back to the system now: no copy is out. */
static void __p_gc_release_old(void) {
    size_t i, n, m;
    EnterCriticalSection(&__p_gc_lock);
    n = __p_gc_nold; __p_gc_nold = 0; m = __p_gc_noldlarge; __p_gc_noldlarge = 0;
    LeaveCriticalSection(&__p_gc_lock);
    for (i = 0; i < n; i++) (free)(__p_gc_old[i]);
    for (i = 0; i < m; i++) VirtualFree(__p_gc_oldlarge[i], 0, MEM_RELEASE);
}
static size_t __p_gc_size(int k) { size_t sz = (size_t)1 << ((k + 1) >> 1); if (k & 1) sz -= sz >> 2; return sz; }
static int __p_gc_cmp_piece(const void* a, const void* b) {
    char* x = ((const __p_gc_piece*)a)->c->base, * y = ((const __p_gc_piece*)b)->c->base;
    return x < y ? -1 : x > y;
}
static int __p_gc_cmp_large(const void* a, const void* b) {
    uint64_t* x = *(uint64_t* const*)a, * y = *(uint64_t* const*)b;
    return x < y ? -1 : x > y;
}
static void __p_gc_push(uint64_t w) {
    uint64_t* a;
    if (__p_gc_nw < __p_gc_wcap) { __p_gc_work[__p_gc_nw++] = w; return; }
    if (__p_gc_wcap >= ((size_t)1 << 28)) { __p_gc_overflow = 1; return; } /* 2 GB: the marked blocks are read again */
    a = (uint64_t*)VirtualAlloc(NULL, (__p_gc_wcap ? __p_gc_wcap * 2 : ((size_t)1 << 16)) * 8, MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE);
    if (!a) { __p_gc_overflow = 1; return; }
    memcpy(a, __p_gc_work, __p_gc_nw * 8);
    if (__p_gc_work) VirtualFree(__p_gc_work, 0, MEM_RELEASE);
    __p_gc_work = a;
    __p_gc_wcap = __p_gc_wcap ? __p_gc_wcap * 2 : ((size_t)1 << 16);
    __p_gc_work[__p_gc_nw++] = w;
}
/* The block of chunk `p` that holds its word `w`: the highest start bit at
   or below it. The summary says which group of 64 words has one at all. */
static size_t __p_gc_block_start(const __p_gc_piece* p, size_t w) {
    size_t g = w >> 6, sg = g >> 6, from;
    int wb = (int)(w & 63); /* the pointer's bit in its word */
    for (from = sg; ; from--) {
        int sb = (from == sg) ? (int)(g & 63) : 63; /* its group's bit in the summary word */
        uint64_t sm = p->sum[from] & ((sb == 63) ? ~(uint64_t)0 : (((uint64_t)1 << (sb + 1)) - 1));
        while (sm) {
            /* Try each summary bit downward. A group can have a start only
               after the pointer's word; that start does not contain the
               pointer, so look at the next older group rather than reading
               clzll(0) or giving up. */
            size_t bit = (size_t)(63 - __builtin_clzll(sm));
            size_t gw = (from << 6) + bit;
            uint64_t m = p->starts[gw] & ((gw < g || wb == 63) ? ~(uint64_t)0 : (((uint64_t)1 << (wb + 1)) - 1));
            if (m) return (gw << 6) + (size_t)(63 - __builtin_clzll(m));
            sm &= ~((uint64_t)1 << bit);
        }
        if (from == 0) return (size_t)-1;
    }
}
/* A word read somewhere in memory: when it lies in a block, that block is
   reachable. A small block is pushed as its first word, a large one with
   the low bit set (both are 8-byte aligned). */
static void __p_gc_mark(uint64_t v) {
    size_t a, b;
    if (v < __p_gc_lo || v >= __p_gc_hi) return;
    if (__p_gc_nl) {
        uint64_t* h;
        a = 0; b = __p_gc_nl;
        while (a < b) { size_t m = (a + b) >> 1; if ((uint64_t)__p_gc_l[m] <= v) a = m + 1; else b = m; }
        if (a) {
            h = __p_gc_l[a - 1];
            if (v < (uint64_t)h + h[1] + 16) {
                if (!__p_gc_lm[a - 1]) {
                    __p_gc_lm[a - 1] = 1; __p_gc_push((uint64_t)h | 1);
                }
                return;
            }
        }
    }
    if (!__p_gc_np) return;
    a = 0; b = __p_gc_np;
    while (a < b) { size_t m = (a + b) >> 1; if ((uint64_t)__p_gc_p[m].c->base <= v) a = m + 1; else b = m; }
    if (!a) return;
    {
        __p_gc_piece* p = &__p_gc_p[a - 1];
        uintptr_t off = (uintptr_t)(v - (uint64_t)p->c->base);
        uint64_t* blk; uint64_t h; size_t bw;
        if (off >= (uintptr_t)(p->c->ptr - p->c->base)) return;
        bw = __p_gc_block_start(p, off >> 3);
        if (bw == (size_t)-1) return;
        blk = (uint64_t*)(p->c->base + (bw << 3));
        h = blk[0];
        if ((h & ~(uint64_t)0xFF) != P_BLOCK_MAGIC) return; /* free, or being carved */
        if (h & P_GC_MARK) return;
        blk[0] = h | P_GC_MARK;
        __p_gc_push((uint64_t)blk);
    }
}
static void __p_gc_scan(void* from, void* to) {
    uint64_t* p = (uint64_t*)(((uintptr_t)from + 7) & ~(uintptr_t)7);
    uint64_t* e = (uint64_t*)((uintptr_t)to & ~(uintptr_t)7);
    /* A shared Vec keeps its owner-count box only as ~box in the negative
       capacity word. Scan that encoded pointer too; over-retaining an
       accidental negative integer is conservative, sweeping it is a
       double free. */
    for (; p < e; p++) { uint64_t v = *p; __p_gc_mark(v); if ((int64_t)v < 0) __p_gc_mark(~v); }
}
/* Ranges that hold addresses of blocks and say nothing about reachability:
   the collector's own registries and their copy. */
static void* __p_gc_xlo[8], * __p_gc_xhi[8];
static int __p_gc_nx;
static void __p_gc_exclude(void* lo, void* hi) {
    if (lo && (char*)hi > (char*)lo && __p_gc_nx < 8) { __p_gc_xlo[__p_gc_nx] = lo; __p_gc_xhi[__p_gc_nx] = hi; __p_gc_nx++; }
}
static void __p_gc_roots(void* from, void* to) {
    int i;
    for (i = 0; i < __p_gc_nx; i++) {
        char* lo = (char*)__p_gc_xlo[i], * hi = (char*)__p_gc_xhi[i];
        if (lo >= to || hi <= from) continue;
        if (lo > from) __p_gc_scan(from, lo);
        from = hi;
        if ((char*)from >= (char*)to) return;
    }
    __p_gc_scan(from, to);
}
static void __p_gc_drain(void) {
    while (__p_gc_nw) {
        uint64_t w = __p_gc_work[--__p_gc_nw];
        if (w & 1) { uint64_t* h = (uint64_t*)(w - 1); __p_gc_scan(h + 2, (char*)h + h[1] + 8); }
        else { uint64_t* b = (uint64_t*)w; __p_gc_scan(b + 1, (char*)b + __p_gc_size((int)(b[0] & 0x3F))); }
    }
}
/* From a chunk's base to its carve point: each block's header, class and
   size (the chunk, as `c_`). The walk stops at a header that is not
   written yet: that block is being carved. */
#define __P_GC_WALK(c_, body) { \
    char* cur_ = (c_)->base, * end_ = (c_)->ptr; \
    while (cur_ + 8 <= end_) { \
        uint64_t h_ = *(uint64_t*)cur_; \
        int k_ = (int)(h_ & 0x3F); size_t sz_ = __p_gc_size(k_); \
        if ((h_ & ~(uint64_t)0xFF) != P_BLOCK_MAGIC && (h_ & ~(uint64_t)0xFF) != P_BLOCK_FREED) break; \
        if (sz_ < 8 || cur_ + sz_ > end_) break; \
        body \
        cur_ += sz_; \
    } \
}
/* The work list ran out of room: the blocks found so far are read again. */
static void __p_gc_rescan(void) {
    size_t i;
    for (i = 0; i < __p_gc_np; i++) {
        __p_gc_piece* p = &__p_gc_p[i];
        __P_GC_WALK(p->c, {
            if ((h_ & ~(uint64_t)0xFF) == P_BLOCK_MAGIC && (h_ & P_GC_MARK)) __p_gc_scan(cur_ + 8, cur_ + sz_);
        });
    }
    for (i = 0; i < __p_gc_nl; i++) {
        if (__p_gc_lm[i]) __p_gc_scan(__p_gc_l[i] + 2, (char*)__p_gc_l[i] + __p_gc_l[i][1] + 8);
    }
}
/* The first piece (they are in address order) that ends after `r`. */
static size_t __p_gc_first_after(const __p_gc_piece* p, size_t n, char* r) {
    size_t a = 0, b = n;
    while (a < b) { size_t m = (a + b) >> 1; if (p[m].c->end <= r) a = m + 1; else b = m; }
    return a;
}
static size_t __p_gc_first_large_after(uint64_t** l, size_t n, char* r) {
    size_t a = 0, b = n;
    while (a < b) { size_t m = (a + b) >> 1; if ((char*)l[m] + l[m][1] + 16 <= r) a = m + 1; else b = m; }
    return a;
}
static void __p_gc_collect(void) {
    size_t np, nl, i, j, nthr = 0;
    uint64_t freed_bytes = 0, live = 0, nblocks = 0, nmarked = 0, nfree = 0, ntaken = 0, smark = 0, sfree = 0;
    uint64_t lmark = 0, lfreed = 0, llive = 0;
    CONTEXT selfctx __attribute__((aligned(16)));
    char* bits = NULL; char* self_sp; ULONGLONG t0;
    __p_gc_piece* P = NULL; uint64_t** L = NULL; unsigned char* LM = NULL;
    if (InterlockedCompareExchange(&__p_gc_in, 1, 0) != 0) { __p_gc_since = 0; return; }
    t0 = GetTickCount64();
    __p_gc_release_old();
    __p_gc_nx = 0;
    __p_gc_exclude(__p_gc_reg, (char*)__p_gc_reg + __p_gc_regcap * sizeof(__p_gc_piece));
    __p_gc_exclude(__p_gc_lreg, (char*)__p_gc_lreg + __p_gc_largecap * sizeof(uint64_t*));
    __p_gc_exclude(__p_gc_oldlarge, (char*)__p_gc_oldlarge + __p_gc_oldlargecap * sizeof(uint64_t*));
    __p_gc_exclude(__p_gc_old, (char*)__p_gc_old + __p_gc_oldcap * sizeof(void*));
    /* The registries, copied whole: what joins or leaves them from here on is seen by the next collection. */
    EnterCriticalSection(&__p_gc_lock);
    np = __p_gc_nreg; nl = __p_gc_nlarge;
    P = (__p_gc_piece*)(malloc)((np + 1) * sizeof(__p_gc_piece));
    L = (uint64_t**)(malloc)((nl + 1) * sizeof(uint64_t*));
    LM = (unsigned char*)(malloc)(nl + 8);
    if (P && L && LM) {
        memcpy(P, __p_gc_reg, np * sizeof(__p_gc_piece));
        memcpy(L, __p_gc_lreg, nl * sizeof(uint64_t*));
    } else { np = 0; nl = 0; }
    LeaveCriticalSection(&__p_gc_lock);
    __p_gc_exclude(P, (char*)P + (np + 1) * sizeof(__p_gc_piece));
    __p_gc_exclude(L, (char*)L + (nl + 1) * sizeof(uint64_t*));
    /* The other threads stand still. One of them may hold a lock of the C
       library or of the loader: nothing below takes one before they run on. */
    {
        HANDLE snap = CreateToolhelp32Snapshot(TH32CS_SNAPTHREAD, 0);
        THREADENTRY32 te; DWORD self = GetCurrentThreadId(), pid = GetCurrentProcessId();
        if (snap != INVALID_HANDLE_VALUE) {
            te.dwSize = sizeof te;
            if (Thread32First(snap, &te)) do {
                HANDLE h; __p_gc_thr* t;
                if (te.th32OwnerProcessID != pid || te.th32ThreadID == self || nthr == __P_GC_THREADS) continue;
                h = OpenThread(THREAD_SUSPEND_RESUME | THREAD_GET_CONTEXT | THREAD_QUERY_INFORMATION, FALSE, te.th32ThreadID);
                if (!h) continue;
                if (SuspendThread(h) == (DWORD)-1) { CloseHandle(h); continue; }
                t = &__p_gc_th[nthr];
                memset(&t->ctx, 0, sizeof t->ctx);
                t->ctx.ContextFlags = CONTEXT_CONTROL | CONTEXT_INTEGER | CONTEXT_FLOATING_POINT;
                t->h = h;
                if (GetThreadContext(h, &t->ctx)) nthr++;
                else { ResumeThread(h); CloseHandle(h); }
            } while (Thread32Next(snap, &te));
            CloseHandle(snap);
        }
    }
    /* What was given up, or written free, since the copy is left alone. */
    __p_gc_lo = UINTPTR_MAX; __p_gc_hi = 0; __p_gc_np = 0; __p_gc_nl = 0;
    for (i = 0; i < np; i++) {
        if (!P[i].c->end) continue;
        P[__p_gc_np++] = P[i];
        if ((uintptr_t)P[i].c->base < __p_gc_lo) __p_gc_lo = (uintptr_t)P[i].c->base;
        if ((uintptr_t)P[i].c->end > __p_gc_hi) __p_gc_hi = (uintptr_t)P[i].c->end;
    }
    for (i = 0; i < nl; i++) {
        uint64_t* h = L[i];
        if ((h[0] & ~(uint64_t)0xFF) != P_BLOCK_MAGIC) continue;
        L[__p_gc_nl] = h; LM[__p_gc_nl] = 0; __p_gc_nl++;
        if ((uintptr_t)h < __p_gc_lo) __p_gc_lo = (uintptr_t)h;
        if ((uintptr_t)h + h[1] + 16 > __p_gc_hi) __p_gc_hi = (uintptr_t)h + h[1] + 16;
    }
    qsort(P, __p_gc_np, sizeof(__p_gc_piece), __p_gc_cmp_piece);
    qsort(L, __p_gc_nl, sizeof(uint64_t*), __p_gc_cmp_large);
    __p_gc_p = P; __p_gc_l = L; __p_gc_lm = LM;
    /* One bit map per chunk says where its blocks start: a word anywhere in a block keeps it. */
    if (__p_gc_np) {
        size_t bitsz_ = __p_gc_np * (__P_GC_GROUPS + __P_GC_SUMS) * 8;
        bits = (char*)VirtualAlloc(NULL, bitsz_, MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE);
        if (!bits) __p_gc_np = 0;
        else __p_gc_exclude(bits, bits + bitsz_);
    }
    for (i = 0; i < __p_gc_np; i++) {
        __p_gc_piece* p = &__p_gc_p[i];
        p->starts = (uint64_t*)(bits + i * (__P_GC_GROUPS + __P_GC_SUMS) * 8);
        p->sum = p->starts + __P_GC_GROUPS;
        __P_GC_WALK(p->c, {
            size_t w_ = (size_t)(cur_ - p->c->base) >> 3;
            p->starts[w_ >> 6] |= (uint64_t)1 << (w_ & 63);
            p->sum[w_ >> 12] |= (uint64_t)1 << ((w_ >> 6) & 63);
        });
    }
    __p_gc_work = NULL; __p_gc_nw = 0; __p_gc_wcap = 0; __p_gc_overflow = 0;
    /* Roots: every committed word outside the arena, the large blocks and
       the collector's registries; a thread's stack from its stack pointer
       up (below it is what deeper calls have left); the registers of the
       threads standing still, and of this one: a pointer the code keeps
       only in a callee-saved register is on no stack. The scan of this
       thread's stack starts in this function's frame, below the registers
       it saved for its caller: a word left in its own frame keeps a block
       a while longer, and nothing else. */
    memset(&selfctx, 0, sizeof selfctx);
    selfctx.ContextFlags = CONTEXT_CONTROL | CONTEXT_INTEGER | CONTEXT_FLOATING_POINT;
    RtlCaptureContext(&selfctx);
    self_sp = (char*)&selfctx;
    {
        MEMORY_BASIC_INFORMATION mbi; char* a = NULL;
        while (VirtualQuery(a, &mbi, sizeof mbi) == sizeof mbi) {
            char* r = (char*)mbi.BaseAddress, * rend = r + mbi.RegionSize;
            if (rend <= a) break;
            if (mbi.State == MEM_COMMIT && mbi.Protect != PAGE_NOACCESS && !(mbi.Protect & PAGE_GUARD) && rend > r) {
                if (self_sp >= r && self_sp < rend) r = self_sp;
                for (j = 0; j < nthr; j++) {
                    char* sp = (char*)__p_gc_th[j].ctx.Rsp;
                    if (sp > r && sp < rend) r = sp;
                }
                while (r < rend) {
                    char* next = rend; size_t pi, li;
                    pi = __p_gc_first_after(__p_gc_p, __p_gc_np, r);
                    if (pi < __p_gc_np) {
                        if (__p_gc_p[pi].c->base > r) { if (__p_gc_p[pi].c->base < next) next = __p_gc_p[pi].c->base; }
                        else { r = __p_gc_p[pi].c->end; continue; }
                    }
                    li = __p_gc_first_large_after(__p_gc_l, __p_gc_nl, r);
                    if (li < __p_gc_nl) {
                        char* b = (char*)__p_gc_l[li];
                        if (b > r) { if (b < next) next = b; }
                        else { r = b + __p_gc_l[li][1] + 16; continue; }
                    }
                    __p_gc_roots(r, next);
                    r = next;
                }
            }
            a = rend;
            if ((uintptr_t)a < (uintptr_t)mbi.BaseAddress) break;
        }
    }
    for (j = 0; j < nthr; j++) {
        __p_gc_scan(&__p_gc_th[j].ctx.Rax, (&__p_gc_th[j].ctx.R15) + 1);
        __p_gc_scan(&__p_gc_th[j].ctx.Xmm0, (&__p_gc_th[j].ctx.Xmm15) + 1);
    }
    __p_gc_scan(&selfctx.Rax, (&selfctx.R15) + 1);
    __p_gc_scan(&selfctx.Xmm0, (&selfctx.Xmm15) + 1);
    __p_gc_drain();
    while (__p_gc_overflow) { __p_gc_overflow = 0; __p_gc_rescan(); __p_gc_drain(); }
    /* The sweep: what nothing points at goes to the free lists, as p_free puts it there. */
    for (i = 0; i < __p_gc_np; i++) {
        __p_gc_piece* p = &__p_gc_p[i];
        __P_GC_WALK(p->c, {
            nblocks++;
            if ((h_ & ~(uint64_t)0xFF) != P_BLOCK_MAGIC) { nfree++; /* already free */ }
            else if (h_ & P_GC_MARK) { nmarked++; smark += (uint64_t)sz_; *(uint64_t*)cur_ = h_ & ~P_GC_MARK; live += (uint64_t)sz_; }
            else {
                /* as p_free: the header says free, and the block's data (what
                   p_malloc takes off the list) is linked for its class */
                uint64_t* b_ = (uint64_t*)(cur_ + 8);
                sfree += (uint64_t)sz_; ntaken++;
                b_[-1] = P_BLOCK_FREED | (uint64_t)k_;
                b_[0] = (uint64_t)__p_free_lists[k_];
                __p_free_lists[k_] = b_;
                freed_bytes += (uint64_t)sz_;
            }
        });
    }
    for (i = 0; i < __p_gc_nl; i++) {
        if (__p_gc_lm[i]) { live += __p_gc_l[i][1]; lmark += __p_gc_l[i][1]; llive++; }
        else lfreed += __p_gc_l[i][1];
    }
    /* The threads run on. */
    while (nthr) { nthr--; ResumeThread(__p_gc_th[nthr].h); CloseHandle(__p_gc_th[nthr].h); }
    if (__p_gc_nl) {
        EnterCriticalSection(&__p_gc_lock);
        for (i = 0; i < __p_gc_nl; i++) {
            if (__p_gc_lm[i]) continue;
            for (j = __p_gc_nlarge; j > 0; j--) {
                if (__p_gc_lreg[j - 1] == __p_gc_l[i]) { __p_gc_lreg[j - 1] = __p_gc_lreg[--__p_gc_nlarge]; break; }
            }
            VirtualFree(__p_gc_l[i], 0, MEM_RELEASE);
        }
        LeaveCriticalSection(&__p_gc_lock);
    }
    (free)(P); (free)(L); (free)(LM);
    if (bits) VirtualFree(bits, 0, MEM_RELEASE);
    if (__p_gc_work) VirtualFree(__p_gc_work, 0, MEM_RELEASE);
    __p_gc_work = NULL; __p_gc_wcap = 0;
    __p_gc_p = NULL; __p_gc_l = NULL; __p_gc_lm = NULL;
    __p_gc_live = live; __p_gc_runs++;
    __p_gc_threshold = live + live * __p_gc_slack / 100;
    if (__p_gc_threshold < ((uint64_t)256 << 20)) __p_gc_threshold = (uint64_t)256 << 20;
    __p_gc_since = 0;
    InterlockedExchange(&__p_gc_in, 0);
    if (__p_gc_log) fprintf(stderr, "[gc] %llu: %llu MB live, %llu MB taken back, %llu ms; chunks %llu; blocks %llu: %llu live (%llu MB), %llu taken (%llu MB), %llu free; large %llu live (%llu MB), %llu taken (%llu MB); span %llu GB\n",
        (unsigned long long)__p_gc_runs, (unsigned long long)(live >> 20), (unsigned long long)(freed_bytes >> 20),
        (unsigned long long)(GetTickCount64() - t0), (unsigned long long)__p_gc_np,
        (unsigned long long)nblocks, (unsigned long long)nmarked, (unsigned long long)(smark >> 20),
        (unsigned long long)ntaken, (unsigned long long)(sfree >> 20), (unsigned long long)nfree,
        (unsigned long long)llive, (unsigned long long)(lmark >> 20), (unsigned long long)__p_gc_nl, (unsigned long long)(lfreed >> 20),
        (unsigned long long)((__p_gc_hi - __p_gc_lo) >> 30));
}
#else
static void __p_gc_init(void) {}
static void __p_gc_chunk_add(__p_arena_chunk* c) { (void)c; }
static void __p_gc_chunk_retire(__p_arena_chunk* c) { (void)c; }
static uint64_t* __p_gc_large_alloc(size_t bytes) { (void)bytes; return NULL; }
static void __p_gc_large_add(uint64_t* h) { (void)h; }
static void __p_gc_large_retire(uint64_t* h) { (void)h; }
static void __p_gc_lists_drop(void) {}
static void __p_gc_collect(void) {}
#endif
"#;

pub struct CCodeGen {
    /// Instructions of the current function whose checks a counted loop makes
    /// needless (pe::unchecked_ops)
    unchecked: std::collections::HashSet<u32>,
    /// Externs that take or return a struct by value: called through a wrapper
    c_wrapped: std::collections::BTreeSet<String>,
    out: String,
    /// Map from ValueId to C variable name
    value_names: HashMap<u32, String>,
    /// String constants collected from the module
    string_consts: HashMap<String, String>,
    /// Counter for unique labels
    label_counter: u32,
    /// Counter for temp variables
    temp_counter: u32,
    /// Whether the current function's C return type is void (true) or
    /// non-void (false).  Set at the start of `gen_function`.
    cur_fn_c_ret_is_void: bool,
    /// The current function's C return type string (e.g. "int64_t", "void",
    /// "bool").  Used to cast return values when the IR value type doesn't
    /// match the C return type (e.g. returning a pointer from an int64_t
    /// function).
    cur_fn_c_ret_type: String,
    /// Function parameter types, keyed by IR function name.
    /// Used at call sites to cast arguments to the correct C type
    /// (e.g. integer 0 → `(void*)0` for pointer parameters).
    fn_param_types: HashMap<String, Vec<IrType>>,
    /// Struct layouts from the module — needed because `IrType::Struct(name).size()`
    /// returns 0 (placeholder), and `GetFieldPtr` needs real field offsets
    /// (fields are not always 8 bytes).
    struct_layouts: HashMap<String, StructLayout>,
    /// Set of user-defined function names (from the module).  Used to
    /// distinguish user functions from runtime functions in CallPtr dispatch.
    user_functions: std::collections::HashSet<String>,
    /// User function parameter types (from the module).  Used for argument
    /// casting when calling user functions with array/struct params.
    user_fn_param_types: HashMap<String, Vec<IrType>>,
    /// Function return types, keyed by IR function name.  Used for CallPtr
    /// dispatch to filter candidates by return type.
    fn_ret_types: HashMap<String, IrType>,
    /// Set of user-defined extern function names (FFI). These should NOT be
    /// sanitized (they keep their original C names).
    extern_func_names: std::collections::HashSet<String>,
    /// Byte ranges in `out` for each emitted function body
    /// (name, start, end) — for per-module TU splitting (Phase B).
    fn_marks: Vec<(String, usize, usize)>,
    /// Byte ranges in `out` for each emitted user-function prototype
    /// (sanitized C name, start, end) — per-unit prototype scoping (Phase C:
    /// a signature edit rebuilds only units whose bodies reference the fn).
    proto_marks: Vec<(String, usize, usize)>,
    /// Byte offset in `out` where the tail (main wrapper + runtime impl)
    /// begins.
    tail_mark: usize,
    /// --debug: the .fd file `#line` directives attribute generated code to
    /// (forward slashes — accepted by every C compiler, escapes nothing).
    /// None = no directives.
    line_file: Option<String>,
    /// Last source line a `#line` directive pointed at (dedupe).
    c_line_last: usize,
}

impl CCodeGen {
    fn new() -> Self {
        CCodeGen {
            unchecked: Default::default(),
            c_wrapped: Default::default(),
            out: String::new(),
            value_names: HashMap::new(),
            string_consts: HashMap::new(),
            label_counter: 0,
            temp_counter: 0,
            cur_fn_c_ret_is_void: true,
            cur_fn_c_ret_type: "void".to_string(),
            fn_param_types: HashMap::new(),
            struct_layouts: HashMap::new(),
            user_functions: std::collections::HashSet::new(),
            user_fn_param_types: HashMap::new(),
            fn_ret_types: HashMap::new(),
            extern_func_names: std::collections::HashSet::new(),
            fn_marks: Vec::new(),
            proto_marks: Vec::new(),
            tail_mark: 0,
            line_file: None,
            c_line_last: 0,
        }
    }

    fn c_type(ty: &IrType) -> String {
        match ty {
            IrType::I8 => "int8_t".to_string(),
            IrType::I16 => "int16_t".to_string(),
            IrType::I32 => "int32_t".to_string(),
            IrType::I64 => "int64_t".to_string(),
            IrType::U8 => "uint8_t".to_string(),
            IrType::U16 => "uint16_t".to_string(),
            IrType::U32 => "uint32_t".to_string(),
            IrType::U64 => "uint64_t".to_string(),
            IrType::F32 => "float".to_string(),
            IrType::F64 => "double".to_string(),
            IrType::Bool => "bool".to_string(),
            IrType::Ptr(_) => "void*".to_string(),
            IrType::Struct(name) => format!("struct {}_s*", name),
            IrType::Array(elem, size) => format!("{}[{}]", Self::c_type(elem), size),
            IrType::Void => "void".to_string(),
            IrType::Never => "void".to_string(),
            IrType::Opaque(name) => match name.as_str() {
                "String" => "const char*".to_string(),
                "Vec" | "HashMap" => "void*".to_string(),
                _ => "void*".to_string(),
            },
            IrType::Generic(name, _) => match name.as_str() {
                "String" => "const char*".to_string(),
                "Vec" | "HashMap" => "void*".to_string(),
                _ => "void*".to_string(),
            },
        }
    }

    /// `(T)(intptr_t)` for the C type `T` a value is declared with: converts
    /// an integer or a pointer to it, so an int/pointer mismatch between the
    /// IR and the declaration compiles under -Werror=int-conversion (GCC 14,
    /// Clang 16+). None for float and array types.
    fn int_ptr_cast(ty: Option<&IrType>) -> Option<String> {
        match ty {
            Some(IrType::F32) | Some(IrType::F64) | Some(IrType::Array(_, _)) => None,
            Some(IrType::Void) | Some(IrType::Never) | None => Some("(int64_t)(intptr_t)".to_string()),
            Some(t) => Some(format!("({})(intptr_t)", Self::c_type(t))),
        }
    }

    /// C type for a global variable. Struct types are emitted as values
    /// (not pointers) so that `memset` / `memcpy` can initialize them.
    fn c_type_global(ty: &IrType) -> String {
        match ty {
            IrType::Struct(name) => format!("struct {}_s", name),
            IrType::Array(elem, size) => format!("{}[{}]", Self::c_type_global(elem), size),
            _ => Self::c_type(ty),
        }
    }

    /// Format a C parameter declaration with the variable name in the right position.
    /// For array types, C requires `type name[size]` not `type[size] name`.
    /// A C type that holds a 64-bit integer or a pointer.
    fn is_word_c(c: &str) -> bool {
        c == "int64_t" || c == "uint64_t" || c.ends_with('*')
    }

    fn c_param_decl(ty: &IrType, name: &str) -> String {
        match ty {
            IrType::Array(elem, size) => format!("{} {}[{}]", Self::c_type(elem), name, size),
            _ => format!("{} {}", Self::c_type(ty), name),
        }
    }

    /// Returns true if the type uses the out-parameter calling convention
    /// (struct/array returns are lowered to a hidden first parameter pointer
    /// and a void return). The C declaration must use `void` as the return
    /// type for these, matching the IR's `Return { value: None }` terminators.
    fn is_aggregate_ret(ty: &IrType) -> bool {
        matches!(ty, IrType::Struct(_) | IrType::Array(_, _))
    }

    /// C return type for a function — aggregate types are `void` because the
    /// result is returned via a hidden out-parameter (first function argument).
    fn c_ret_type(ty: &IrType) -> String {
        if Self::is_aggregate_ret(ty) {
            "void".to_string()
        } else {
            Self::c_type(ty)
        }
    }

    /// Cast a call argument from its IR type to the called function's
    /// parameter type.  The main case is integer → pointer (the hidden
    /// context pointer is `ConstInt 0` typed as I64 but the parameter is
    /// `*u8`/`void*`).
    fn cast_arg(val: &str, from: &IrType, to: &IrType) -> String {
        let from_is_ptr = matches!(from, IrType::Ptr(_) | IrType::Opaque(_) | IrType::Generic(_, _));
        let from_is_float = matches!(from, IrType::F32 | IrType::F64);
        let to_is_ptr = matches!(to, IrType::Ptr(_) | IrType::Opaque(_) | IrType::Generic(_, _));
        let to_is_array = matches!(to, IrType::Array(_, _));
        let to_is_struct = Self::is_aggregate_ret(to);

        let to_is_int = matches!(to, IrType::I64 | IrType::I32 | IrType::I16 | IrType::I8 | IrType::Bool);

        // `Ptr(G)` arg → `G` param (Generic/Opaque): the arg is a `&mut T`-style
        // slot but the callee expects the handle value. Emit the pointee so
        // the callee sees the header, not the slot. Only fires when the
        // pointee IS the param's type — generic type vars (e.g. `K` in
        // HashMap<K,V>) legitimately hold raw pointers like str.
        let to_is_handle = matches!(to, IrType::Generic(_, _) | IrType::Opaque(_));
        if let (IrType::Ptr(inner), true) = (from, to_is_handle) {
            if **inner == *to {
                return format!("*(void**){}", val);
            }
        }

        // Array params decay to pointers in C — cast to element pointer type
        if to_is_array {
            if let IrType::Array(elem, _) = to {
                return format!("({}*){}", Self::c_type(elem), val);
            }
        }

        match (from_is_ptr, to_is_ptr, to_is_struct) {
            // float → pointer: use type punning via union (double and void* are both 8 bytes)
            (false, true, _) if from_is_float => {
                format!("((union {{ double d; void* p; }}){{ .d = {} }}).p", val)
            }
            // float → int: use type punning via union to preserve bit pattern
            (false, false, _) if from_is_float && to_is_int => {
                format!("((union {{ double d; int64_t i; }}){{ .d = {} }}).i", val)
            }
            // int → pointer: cast to void*
            (false, true, _) => format!("(void*){}", val),
            // pointer → int: cast to int64_t
            (true, false, _) => format!("(int64_t){}", val),
            // pointer → pointer: cast through void* to avoid aliasing warnings
            (true, true, false) => format!("(void*){}", val),
            // pointer → struct pointer (out-param): cast to void*
            (false, false, true) => format!("(void*){}", val),
            _ => val.to_string(),
        }
    }

    /// Sanitize a Fides function name for use as a C identifier.
    /// Renames functions that collide with C keywords or C runtime names.
    fn sanitize_c_name(&self, name: &str) -> String {
        if self.c_wrapped.contains(name) {
            return format!("__c_wrap_{}", name);
        }
        // Don't sanitize user-defined extern function names (FFI)
        if self.extern_func_names.contains(name) {
            return name.to_string();
        }
        let sanitized = match name {
            "main" => "main_entry",
            "abs" => "p_abs",
            "max" => "p_max",
            "min" => "p_min",
            "div" => "p_div",
            "exit" => "p_exit",
            "remove" => "p_remove_user",
            "printf" => "p_printf",
            "malloc" => "p_malloc_user",
            "free" => "p_free_user",
            "realloc" => "p_realloc",
            "calloc" => "p_calloc",
            "abort" => "p_abort",
            "atoi" => "p_atoi",
            "atof" => "p_atof",
            "strlen" => "p_strlen_user",
            "strcmp" => "p_strcmp_user",
            "strcpy" => "p_strcpy_user",
            "memcpy" => "p_memcpy_user",
            "memset" => "p_memset_user",
            "pow" => "p_pow",
            "sqrt" => "p_sqrt",
            "sin" => "p_sin",
            "cos" => "p_cos",
            "tan" => "p_tan",
            "log" => "p_log",
            "exp" => "p_exp_user",
            "floor" => "p_floor",
            "ceil" => "p_ceil",
            "round" => "p_round",
            // C keywords that can't be function names
            "double" => "p_double",
            "float" => "p_float",
            "int" => "p_int",
            "char" => "p_char",
            "long" => "p_long",
            "short" => "p_short",
            "unsigned" => "p_unsigned",
            "signed" => "p_signed",
            "void" => "p_void",
            "bool" => "p_bool",
            "auto" => "p_auto",
            "register" => "p_register",
            "static" => "p_static",
            "extern" => "p_extern",
            "const" => "p_const",
            "volatile" => "p_volatile",
            "struct" => "p_struct",
            "union" => "p_union",
            "enum" => "p_enum",
            "typedef" => "p_typedef",
            "sizeof" => "p_sizeof",
            "return" => "p_return",
            "break" => "p_break",
            "continue" => "p_continue",
            "for" => "p_for",
            "while" => "p_while",
            "do" => "p_do",
            "if" => "p_if",
            "else" => "p_else",
            "switch" => "p_switch",
            "case" => "p_case",
            "default" => "p_default",
            "goto" => "p_goto",
            "inline" => "p_inline",
            "restrict" => "p_restrict",
            other => return other.to_string(),
        };
        sanitized.to_string()
    }

    /// Escape a string for use as a C string literal.
    /// Handles all special characters: backslash, double quote, newline,
    /// tab, carriage return, null, and other control characters.
    fn escape_c_string(s: &str) -> String {
        let mut out = String::with_capacity(s.len() + 4);
        for c in s.chars() {
            match c {
                '\\' => out.push_str("\\\\"),
                '"' => out.push_str("\\\""),
                '\n' => out.push_str("\\n"),
                '\t' => out.push_str("\\t"),
                '\r' => out.push_str("\\r"),
                '\0' => out.push_str("\\0"),
                c if (c as u32) < 0x20 => {
                    out.push_str(&format!("\\x{:02x}", c as u32));
                }
                c => out.push(c),
            }
        }
        out
    }

    fn val_name(&self, id: ValueId) -> String {
        self.value_names
            .get(&id.0)
            .cloned()
            .unwrap_or_else(|| format!("v{}", id.0))
    }

    fn fresh_label(&mut self) -> String {
        let l = format!("L{}", self.label_counter);
        self.label_counter += 1;
        l
    }

    fn fresh_temp(&mut self) -> String {
        let t = format!("t{}", self.temp_counter);
        self.temp_counter += 1;
        t
    }

    pub fn generate(&mut self, module: &IrModule) -> String {
        // Collect function parameter types for call-site argument casting
        self.fn_param_types.clear();
        for (name, func) in &module.functions {
            self.fn_param_types.insert(
                name.clone(),
                func.params.iter().map(|(_, ty)| ty.clone()).collect(),
            );
        }
        // Collect struct layouts from module
        self.struct_layouts.clear();
        for (name, layout) in &module.struct_layouts {
            self.struct_layouts.insert(name.clone(), layout.clone());
        }
        // Collect user-defined function names (for CallPtr dispatch)
        self.user_functions.clear();
        self.user_fn_param_types.clear();
        self.fn_ret_types.clear();
        self.extern_func_names.clear();
        for (name, func) in &module.functions {
            self.user_functions.insert(name.clone());
            self.user_fn_param_types.insert(
                name.clone(),
                func.params.iter().map(|(_, ty)| ty.clone()).collect(),
            );
            self.fn_ret_types.insert(name.clone(), func.ret_ty.clone());
        }
        // Collect extern function names (these should NOT be sanitized)
        for ext in &module.extern_decls {
            self.extern_func_names.insert(ext.pledge_name.clone());
        }
        // 2g.121: an extern's declared parameter types rule the casts at its
        // call sites: a `&mut` argument is a void* in the generated C where
        // the prototype takes int64_t (stdlib/net.fd's pledge_net_recvfrom),
        // and without them the lookup is empty, no cast is inserted, and
        // clang rejects the call (-Wint-conversion). An extern with an
        // aggregate parameter or result keeps no entry: it is called through
        // the __c_wrap_ wrapper, whose parameters already are the C types.
        for (name, (params, ret)) in &module.extern_functions {
            let aggregate = matches!(ret, IrType::Struct(_) | IrType::Array(_, _))
                || params
                    .iter()
                    .any(|t| matches!(t, IrType::Struct(_) | IrType::Array(_, _)));
            if !module.functions.contains_key(name) && !aggregate {
                self.fn_param_types.insert(name.clone(), params.clone());
            }
        }
        // Runtime functions (not in module.functions) — needed so that
        // call-site argument casting knows their parameter types.
        self.insert_runtime_sigs();

        // Emit runtime header
        self.emit_runtime_header();

        // Emit user-defined extern includes and declarations
        self.emit_extern_decls(module);

        // Emit runtime types and declarations
        self.emit_runtime_types();

        // Emit string constants
        self.emit_string_consts(module);

        // Emit struct definitions (must come before globals so struct types
        // are known when global variables are initialized)
        self.emit_struct_defs(module);

        // Emit module-level mutable globals
        self.emit_globals(module);

        // Emit function prototypes
        self.emit_prototypes(module);

        // Emit each function
        for (name, func) in &module.functions {
            let start = self.out.len();
            self.gen_function(name, func);
            self.fn_marks.push((name.clone(), start, self.out.len()));
        }

        self.tail_mark = self.out.len();
        // Emit main wrapper
        self.emit_main_wrapper(module);

        // Emit runtime implementation
        self.emit_runtime_impl();

        // Panic traces name each frame through this table
        wln!(self, "const __p_fn_entry __p_fns[] = {{");
        for (name, _) in &module.functions {
            let c_name = self.sanitize_c_name(name);
            wln!(self, "    {{(const void*){}, \"{}\"}},", c_name, name);
        }
        if module.functions.is_empty() {
            wln!(self, "    {{0, 0}},");
        }
        wln!(self, "}};");
        wln!(self, "const int __p_fn_count = {};", module.functions.len());

        self.out.clone()
    }

    /// Insert parameter type signatures for runtime functions so that
    /// call-site argument casting can handle int→pointer conversions
    /// (e.g. `p_vec_push(vec, 42)` — the `42` is I64 but the parameter is
    /// `void*`).
    fn insert_runtime_sigs(&mut self) {
        use IrType::*;
        let p = || Ptr(Box::new(U8));
        let sigs: &[(&str, &[IrType])] = &[
            ("p_vec_new", &[]),
            ("p_vec_push", &[p(), p()]),
            ("p_vec_get", &[p(), I64]),
            ("p_vec_len", &[p()]),
            ("p_vec_pop", &[p()]),
            ("p_vec_is_empty", &[p()]),
            ("p_vec_clear", &[p()]),
            ("p_vec_clone", &[p()]),
            ("p_vec_contains", &[p(), p()]),
            ("p_vec_extend", &[p(), p()]),
            ("p_vec_first", &[p()]),
            ("p_vec_last", &[p()]),
            ("p_vec_insert", &[p(), I64, p()]),
            ("p_vec_remove", &[p(), I64]),
            ("p_vec_reverse", &[p()]),
            ("p_vec_sort", &[p()]),
            ("p_vec_truncate", &[p(), I64]),
            ("p_map_new", &[]),
            ("p_map_insert", &[p(), p(), I64]),
            ("p_map_get", &[p(), p()]),
            ("p_map_get_or", &[p(), p(), I64]),
            ("p_map_contains", &[p(), p()]),
            ("p_map_remove", &[p(), p()]),
            ("p_map_len", &[p()]),
            ("p_map_is_empty", &[p()]),
            ("p_map_clear", &[p()]),
            ("p_map_clone", &[p()]),
            ("p_map_keys", &[p()]),
            ("p_map_values", &[p()]),
            ("p_string_len", &[p()]),
            ("p_string_is_empty", &[p()]),
            ("p_string_push_str", &[p(), p()]),
            ("p_string_from", &[p()]),
            ("p_string_slice", &[p(), I64, I64]),
            ("p_string_contains", &[p(), p()]),
            ("p_string_starts_with", &[p(), p()]),
            ("p_string_ends_with", &[p(), p()]),
            ("p_string_find", &[p(), p()]),
            ("p_string_trim", &[p()]),
            ("p_string_to_uppercase", &[p()]),
            ("p_string_to_lowercase", &[p()]),
            ("p_string_repeat", &[p(), I64]),
            ("p_string_replace", &[p(), p(), p()]),
            ("p_string_split", &[p(), p()]),
            ("p_string_parse_int", &[p()]),
            ("p_string_char_at", &[p(), I64]),
            ("p_string_substring", &[p(), I64, I64]),
            ("p_to_str", &[I64]),
            ("p_char_to_str", &[I64]),
            ("p_to_str_vec", &[p()]),
            ("p_to_str_str", &[p()]),
            ("p_to_str_bool", &[Bool]),
            ("p_to_str_float", &[F64]),
            ("p_to_str_map", &[p()]),
            ("p_float_to_str", &[F64]),
            ("p_f64_to_bits", &[F64]),
            ("p_f32_to_bits", &[F32]),
            ("p_f64_from_bits", &[I64]),
            ("p_f32_from_bits", &[I64]),
            ("p_int_to_float", &[I64]),
            ("p_float_to_int", &[F64]),
            ("p_str_to_int", &[p()]),
            ("p_bool_to_str", &[Bool]),
            ("p_vec_to_str", &[p()]),
            ("p_str_concat", &[p(), p()]),
            ("p_str_join_n", &[p()]),
            ("p_sb_new", &[]),
            ("p_sb_append", &[p(), p()]),
            ("p_sb_to_str", &[p()]),
            ("p_print", &[I64]),
            ("p_print_str", &[p()]),
            ("p_eprint_str", &[p()]),
            ("p_print_int", &[I64]),
            ("p_print_bool", &[Bool]),
            ("p_print_float", &[F64]),
            ("p_print_newline", &[]),
            ("p_malloc", &[I64]),
            ("p_alloc", &[I64]),
            ("p_free", &[p()]),
            ("p_malloc_persistent", &[I64]),
            ("p_arena_save", &[]),
            ("p_arena_restore", &[I64]),
            ("p_region_free", &[p()]),
            ("p_panic", &[p()]),
            ("println", &[p(), p()]),
            ("p_vec_set", &[p(), I64, p()]),
            ("p_cli", &[]),
            ("p_sti", &[]),
            ("p_cr0_read", &[]),
            ("p_cr3_read", &[]),
            ("p_cr4_read", &[]),
            ("p_cr3_write", &[I64]),
            ("p_invlpg", &[I64]),
            ("p_page_map", &[I64, I64, I64, I64]),
            ("p_page_unmap", &[I64, I64]),
            ("p_phys_read64", &[I64]),
            ("p_phys_write64", &[I64, I64]),
            ("p_lgdt", &[I64]),
            ("p_gdt_set_entry", &[I64, I64, I64, I64, I64]),
            ("p_serial_init", &[]),
            ("p_serial_write", &[I64]),
            ("p_serial_read", &[]),
            ("p_serial_ready", &[]),
            ("p_simd_add", &[I64, I64]),
            ("p_simd_sub", &[I64, I64]),
            ("p_simd_mul", &[I64, I64]),
            ("p_simd_div", &[I64, I64]),
            ("p_simd_dot", &[I64, I64]),
            ("p_simd_sum", &[I64]),
            ("p_simd_scale", &[I64, F64]),
            ("p_simd_from_vec", &[I64]),
            ("p_simd_to_str", &[I64]),
            ("p_tensor_new", &[I64, p()]),
            ("p_tensor_from", &[p(), I64, p()]),
            ("p_tensor_zeros", &[p()]),
            ("p_tensor_ones", &[p()]),
            ("p_tensor_filled", &[p(), F64]),
            ("p_tensor_from_vec", &[p(), p()]),
            ("p_tensor_clone", &[p()]),
            ("p_tensor_at", &[p(), I64]),
            ("p_tensor_get", &[p(), p()]),
            ("p_tensor_set", &[p(), p(), F64]),
            ("p_tensor_add", &[p(), p()]),
            ("p_tensor_sub", &[p(), p()]),
            ("p_tensor_mul", &[p(), p()]),
            ("p_tensor_matmul", &[p(), p()]),
            ("p_tensor_transpose", &[p()]),
            ("p_tensor_relu", &[p()]),
            ("p_tensor_sigmoid", &[p()]),
            ("p_tensor_softmax", &[p()]),
            ("p_tensor_scale", &[p(), F64]),
            ("p_tensor_sum", &[p()]),
            ("p_tensor_mean", &[p()]),
            ("p_tensor_min", &[p()]),
            ("p_tensor_max", &[p()]),
            ("p_tensor_dot", &[p(), p()]),
            ("p_tensor_reshape", &[p(), p()]),
            ("p_tensor_len", &[p()]),
            ("p_tensor_ndim", &[p()]),
            ("p_tensor_shape", &[p()]),
            ("p_tensor_size", &[p()]),
            ("p_tensor_to_str", &[p()]),
            ("p_tensor_to_json", &[p()]),
            ("p_json_parse", &[p()]),
            ("p_json_new_object", &[]),
            ("p_json_new_array", &[]),
            ("p_json_set", &[p(), p(), p()]),
            ("p_json_set_int", &[p(), p(), I64]),
            ("p_json_set_float", &[p(), p(), F64]),
            ("p_json_set_bool", &[p(), p(), I64]),
            ("p_json_append", &[p(), p()]),
            ("p_json_append_int", &[p(), I64]),
            ("p_json_append_float", &[p(), F64]),
            ("p_json_dump", &[p()]),
            ("p_json_dump_pretty", &[p()]),
            ("p_json_pretty", &[p()]),
            ("p_json_string", &[p()]),
            ("p_json_type", &[p()]),
            ("p_json_get", &[p(), p()]),
            ("p_json_get_int", &[p(), p()]),
            ("p_json_get_float", &[p(), p()]),
            ("p_json_get_bool", &[p(), p()]),
            ("p_json_at", &[p(), I64]),
            ("p_json_len", &[p()]),
            ("p_json_object_get", &[p(), p()]),
            ("p_http_listen", &[I64]),
            ("p_socket_nonblock", &[I64, I64]),
            ("p_socket_poll", &[I64, I64, I64]),
            ("p_signal_register", &[I64]),
            ("p_signal_check", &[I64]),
            ("p_signal_raise", &[I64]),
            ("p_mmap_anon", &[I64]),
            ("p_mmap_file", &[p()]),
            ("p_mmap_len", &[I64]),
            ("p_munmap", &[I64]),
            ("p_msync", &[I64]),
            ("p_http_recv_request", &[I64]),
            ("p_http_send_response", &[I64, I64, p()]),
            ("p_http_build_response", &[I64, p(), p()]),
            ("p_http_parse_request", &[p()]),
            ("p_db_connect", &[p()]),
            ("p_db_exec", &[p(), p()]),
            ("p_db_query", &[p(), p()]),
            ("p_db_get", &[p(), p()]),
            ("p_db_set", &[p(), p(), p()]),
            ("p_db_mem_open", &[I64]),
            ("p_db_mem_exec", &[p(), p()]),
            ("p_db_mem_query", &[p(), p()]),
            ("p_db_mem_close", &[p()]),
            ("p_hlt", &[]),
            ("p_socket_write_str", &[I64, p()]),
            ("p_file_read", &[p()]),
            ("p_file_write", &[p(), p()]),
            ("p_file_exists", &[p()]),
            ("p_file_append", &[p(), p()]),
            ("p_file_delete", &[p()]),
            ("p_file_size", &[p()]),
            ("p_file_hash", &[p()]),
            ("p_dir_list", &[p()]),
            ("p_is_dir", &[p()]),
            ("p_mkdir", &[p()]),
            ("p_rmdir", &[p()]),
            ("p_rename", &[p(), p()]),
            ("p_getpid", &[]),
            ("p_process_run", &[p()]),
            ("p_process_stdout", &[I64]),
            ("p_process_stderr", &[I64]),
            ("p_process_code", &[I64]),
            ("p_process_close", &[I64]),
            // Varargs functions: register the fixed prefix (non-varargs params).
            // p_thread_spawn(func_name: const char*, num_args: i64, ...args)
            // p_executor_spawn(exec: i64, func_name: const char*, num_args: i64, ...args)
            // Varargs args (beyond the fixed prefix) are cast to int64_t by the
            // call-site fallback logic (needed for void*→int64_t via va_arg).
            ("p_thread_spawn", &[p(), I64]),
            ("p_executor_spawn", &[I64, p(), I64]),
            ("p_co_go", &[p(), I64]),
            ("p_co_done", &[I64]),
            ("p_co_result", &[I64]),
            ("p_co_async", &[p(), I64]),
            ("p_co_spawn", &[p(), I64]),
            ("p_co_tick", &[]),
            ("p_co_pool_call", &[p(), I64, p()]),
            ("p_co_sleep", &[I64]),
            ("p_co_wait_fd", &[I64, I64, I64]),
            ("p_co_detach", &[I64]),
            ("p_co_accept", &[I64]),
            ("p_co_connect", &[p(), I64]),
            ("p_co_recv", &[I64, I64, I64, I64]),
            ("p_co_send", &[I64, I64, I64]),
            // Channel functions
            ("p_chan_create", &[I64]),
            ("p_chan_send", &[I64, I64]),
            ("p_chan_recv", &[I64]),
            ("p_chan_try_recv", &[I64]),
            ("p_chan_close", &[I64]),
            ("p_chan_is_closed", &[I64]),
            // ML3: Autograd builtins
            ("p_grad_get", &[p()]),
            ("p_grad_zero", &[]),
            // ML11: Checkpoint builtins
            ("p_checkpoint_begin", &[]),
            ("p_checkpoint_end", &[]),
            // ML12: DP builtins
            ("p_dp_noise", &[p(), F64]),
            ("p_gaussian_noise", &[p(), F64]),
            ("p_dropout", &[p(), F64]),
            ("p_dp_budget_reset", &[F64]),
            ("p_dp_budget_check", &[F64, F64]),
            // ML13: Tensor parallelism builtins
            ("p_tp_rank", &[]),
            ("p_tp_world_size", &[]),
            ("p_all_reduce", &[p()]),
            ("p_broadcast", &[p()]),
            ("p_all_gather", &[p()]),
            ("p_scatter", &[p()]),
            ("p_send_tensor", &[p()]),
            ("p_recv_tensor", &[p()]),
            // ML9: KV Cache builtins
            ("p_kv_cache_new", &[I64, I64, I64, I64]),
            ("p_kv_cache_append", &[I64, I64, p(), p()]),
            ("p_kv_cache_get", &[I64, I64]),
            ("p_kv_cache_len", &[I64, I64]),
            ("p_kv_cache_clear", &[I64]),
            ("p_kv_cache_evict", &[I64, I64]),
            // ML10: Quantization builtins
            ("p_quantize_q8", &[p(), F64, I64]),
            ("p_dequantize_q8", &[p(), F64, I64]),
            ("p_qmatmul", &[p(), p()]),
            ("p_find_quant_params", &[p()]),
        ];
        for (name, params) in sigs {
            self.fn_param_types
                .insert(name.to_string(), params.to_vec());
        }
        // Runtime function return types — most return int64_t or void*,
        // but some return void (mutating operations).
        let void_ret: &[&str] = &[
            "p_vec_push", "p_vec_clear", "p_vec_insert", "p_vec_set",
            "p_vec_reverse", "p_vec_sort", "p_vec_truncate", "p_vec_extend",
            "p_map_insert", "p_map_remove", "p_map_clear",
            "p_print", "p_print_str", "p_eprint_str", "p_print_int", "p_print_bool",
            "p_print_float", "p_print_newline", "p_flush_stdout", "p_free", "p_arena_restore", "p_region_free", "p_panic",
            "p_socket_close",
            "p_cli", "p_sti", "p_cr3_write", "p_invlpg", "p_page_map", "p_page_unmap",
            "p_phys_write64", "p_lgdt", "p_gdt_set_entry",
            "p_serial_init", "p_serial_write",
            "p_tensor_set",
            "p_json_set", "p_json_set_int", "p_json_set_float", "p_json_set_bool",
            "p_json_append", "p_json_append_int", "p_json_append_float",
            "p_http_send_response",
            "p_db_exec", "p_db_set", "p_db_mem_close",
            "p_rc_decr",
            "p_grad_zero", "p_checkpoint_begin", "p_checkpoint_end",
            "p_dp_budget_reset", "p_dp_budget_check", "p_send_tensor",
            "p_kv_cache_append", "p_kv_cache_clear", "p_kv_cache_evict",
        ];
        for name in void_ret {
            self.fn_ret_types.insert(name.to_string(), IrType::Void);
        }
        // Phase 10B: p_map_keys/p_map_values/p_string_split now return i64 (Fides Vec pointer)
        self.fn_ret_types.insert("p_map_keys".to_string(), IrType::I64);
        self.fn_ret_types.insert("p_map_values".to_string(), IrType::I64);
        self.fn_ret_types.insert("p_string_split".to_string(), IrType::I64);
        // String builder functions
        self.fn_ret_types.insert("p_sb_new".to_string(), IrType::I64);
        self.fn_ret_types.insert("p_sb_to_str".to_string(), IrType::Ptr(Box::new(IrType::U8)));
        self.fn_ret_types.insert("p_str_join_n".to_string(), IrType::Ptr(Box::new(IrType::U8)));
        // Phase 10B: SIMD functions now return i64 (Fides Vec pointer)
        for name in &["p_simd_add", "p_simd_sub", "p_simd_mul", "p_simd_div", "p_simd_scale", "p_simd_from_vec"] {
            self.fn_ret_types.insert(name.to_string(), IrType::I64);
        }
        // Rc/Arc refcount functions return i64 (the pointer value)
        self.fn_ret_types.insert("p_rc_incr".to_string(), IrType::I64);
        // ML13: TP rank/world_size return i64
        self.fn_ret_types.insert("p_tp_rank".to_string(), IrType::I64);
        self.fn_ret_types.insert("p_tp_world_size".to_string(), IrType::I64);
        // ML9: KV cache builtins
        self.fn_ret_types.insert("p_kv_cache_new".to_string(), IrType::I64);
        self.fn_ret_types.insert("p_kv_cache_get".to_string(), IrType::Opaque("Tensor".to_string()));
        self.fn_ret_types.insert("p_kv_cache_len".to_string(), IrType::I64);
        // ML10: Quantization builtins
        self.fn_ret_types.insert("p_quantize_q8".to_string(), IrType::Opaque("Tensor".to_string()));
        self.fn_ret_types.insert("p_dequantize_q8".to_string(), IrType::Opaque("Tensor".to_string()));
        self.fn_ret_types.insert("p_qmatmul".to_string(), IrType::Opaque("Tensor".to_string()));
        self.fn_ret_types.insert("p_find_quant_params".to_string(), IrType::Ptr(Box::new(IrType::U8)));
        // ML3: Autograd gradient retrieval returns Tensor
        self.fn_ret_types.insert("p_grad_get".to_string(), IrType::Opaque("Tensor".to_string()));
        // ML13: all_reduce/broadcast/all_gather/scatter return Tensor
        self.fn_ret_types.insert("p_all_reduce".to_string(), IrType::Opaque("Tensor".to_string()));
        self.fn_ret_types.insert("p_broadcast".to_string(), IrType::Opaque("Tensor".to_string()));
        self.fn_ret_types.insert("p_all_gather".to_string(), IrType::Opaque("Tensor".to_string()));
        self.fn_ret_types.insert("p_scatter".to_string(), IrType::Opaque("Tensor".to_string()));
        // ML12: DP noise/dropout return Tensor
        self.fn_ret_types.insert("p_dp_noise".to_string(), IrType::Opaque("Tensor".to_string()));
        self.fn_ret_types.insert("p_gaussian_noise".to_string(), IrType::Opaque("Tensor".to_string()));
        self.fn_ret_types.insert("p_dropout".to_string(), IrType::Opaque("Tensor".to_string()));
    }

    fn emit_runtime_header(&mut self) {
        wln!(self, "// Auto-generated C code from Fides IR");
        wln!(self, "// IEEE arithmetic exactly as written: no fused multiply-add contraction.");
        wln!(self, "#if defined(__clang__)");
        wln!(self, "#pragma STDC FP_CONTRACT OFF");
        wln!(self, "#elif defined(__GNUC__)");
        wln!(self, "#pragma GCC optimize (\"fp-contract=off\")");
        wln!(self, "#endif");
        wln!(self, "#include <stdio.h>");
        wln!(self, "#include <stdlib.h>");
        wln!(self, "#include <string.h>");
        wln!(self, "#ifndef _WIN32");
        wln!(self, "#include <alloca.h>");
        wln!(self, "#else");
        wln!(self, "#include <malloc.h>");
        wln!(self, "#define alloca _alloca");
        wln!(self, "#endif");
        wln!(self, "#include <stdint.h>");
        wln!(self, "#include <stdbool.h>");
        wln!(self, "#include <ctype.h>");
        wln!(self, "#ifdef _MSC_VER");
        wln!(self, "#define _USE_MATH_DEFINES");
        wln!(self, "#include <BaseTsd.h>");
        wln!(self, "typedef SSIZE_T ssize_t;");
        wln!(self, "#define _Thread_local __declspec(thread)");
        wln!(self, "#endif");
        wln!(self, "#include <math.h>");
        // Socket support for native HTTP server (Phase 5D)
        wln!(self, "#ifdef _WIN32");
        wln!(self, "#include <winsock2.h>");
        wln!(self, "#include <ws2tcpip.h>");
        wln!(self, "#ifdef _MSC_VER");
        wln!(self, "#pragma comment(lib, \"ws2_32.lib\")");
        wln!(self, "#endif");
        wln!(self, "#include <io.h>");
        wln!(self, "#include <fcntl.h>");
        wln!(self, "// PLINK: ws2_32");
        wln!(self, "#else");
        wln!(self, "#include <sys/socket.h>");
        wln!(self, "#include <netinet/in.h>");
        wln!(self, "#include <arpa/inet.h>");
        wln!(self, "#include <netdb.h>");
        wln!(self, "typedef int SOCKET;");
        wln!(self, "#include <unistd.h>");
        wln!(self, "#include <fcntl.h>");
        wln!(self, "#endif");
        // Directory listing + process capture (fs/process stdlib builtins)
        wln!(self, "#include <sys/stat.h>");
        wln!(self, "#ifdef _WIN32");
        wln!(self, "#include <windows.h>");
        wln!(self, "#include <direct.h>");
        wln!(self, "#include <process.h>");
        wln!(self, "#else");
        wln!(self, "#include <dirent.h>");
        wln!(self, "#include <sys/wait.h>");
        wln!(self, "#endif");
        wln!(self, "");
        // Undefine MSVC macros that conflict with function names
        wln!(self, "#ifdef max");
        wln!(self, "#undef max");
        wln!(self, "#endif");
        wln!(self, "#ifdef min");
        wln!(self, "#undef min");
        wln!(self, "#endif");
        wln!(self, "#ifdef abs");
        wln!(self, "#undef abs");
        wln!(self, "#endif");
        wln!(self, "");
        // Forward-declare PTensor so it can be used in function declarations
        wln!(self, "typedef struct { double* data; int64_t len; int64_t ndim; int64_t shape[8]; } PTensor;");
        wln!(self, "");
    }

    /// Emit user-defined extern declarations (FFI)
    fn emit_extern_decls(&mut self, module: &IrModule) {
        if module.extern_decls.is_empty() {
            return;
        }

        // Emit #include directives — skip local headers that don't exist on
        // the filesystem. System headers (<...>) are always emitted (the C
        // compiler knows where to find them). For missing local headers,
        // we'll emit stub implementations below so the C code still compiles.
        let mut missing_includes: std::collections::HashSet<String> = std::collections::HashSet::new();
        let mut emitted_includes: std::collections::HashSet<String> = std::collections::HashSet::new();
        for ext in &module.extern_decls {
            if let Some(inc) = &ext.include {
                if emitted_includes.insert(inc.clone()) {
                    let is_system = inc.starts_with('<');
                    if is_system {
                        // System header — always emit, C compiler finds it
                        wln!(self, "#include {}", inc);
                    } else {
                        // Local header — check if file exists
                        let clean = inc.trim_matches(|c| c == '"' || c == '<' || c == '>');
                        let exists = std::path::Path::new(clean).exists();
                        if exists {
                            if inc.starts_with('"') {
                                wln!(self, "#include {}", inc);
                            } else {
                                wln!(self, "#include \"{}\"", inc);
                            }
                        } else {
                            missing_includes.insert(inc.clone());
                        }
                    }
                }
            }
        }
        if !emitted_includes.is_empty() {
            wln!(self, "");
        }

        // Emit link library directives (parsed by the ccompile command)
        let mut emitted_libs: std::collections::HashSet<String> = std::collections::HashSet::new();
        for ext in &module.extern_decls {
            if let Some(lib) = &ext.link_lib {
                if emitted_libs.insert(lib.clone()) {
                    wln!(self, "// PLINK: {}", lib);
                }
            }
        }

        // A Fides struct a declaration names, with no header to define it
        let mut named = std::collections::BTreeSet::new();
        for ext in module.extern_decls.iter().filter(|e| e.include.is_none()) {
            for ty in ext.params.iter().map(|p| &p.ty).chain(std::iter::once(&ext.ret_ty)) {
                let mut ty = ty;
                while let ast::Type::Ref { inner, .. } = ty {
                    ty = inner;
                }
                if let ast::Type::Named(n) = ty {
                    if module.struct_layouts.contains_key(n) {
                        named.insert(n.clone());
                    }
                }
            }
        }
        for n in &named {
            wln!(self, "typedef struct {}_s {};", n, n);
        }
        let is_struct = |t: &ast::Type| matches!(t, ast::Type::Named(n) if module.struct_layouts.contains_key(n));
        self.c_wrapped = module.extern_decls.iter()
            .filter(|e| is_struct(&e.ret_ty) || e.params.iter().any(|p| is_struct(&p.ty)))
            .map(|e| e.pledge_name.clone())
            .collect();

        // Emit extern function declarations
        wln!(self, "// ─── User-defined extern declarations (FFI) ───");
        for ext in &module.extern_decls {
            let ret_c = self.c_type_from_ast(&ext.ret_ty);
            let params_c: Vec<String> = ext.params.iter()
                .map(|p| format!("{} {}", self.c_type_from_ast(&p.ty), p.name))
                .collect();
            let params_str = if params_c.is_empty() {
                "void".to_string()
            } else {
                params_c.join(", ")
            };
            // If the include header is missing, emit a stub implementation
            let inc_missing = ext.include.as_ref()
                .map(|inc| missing_includes.contains(inc))
                .unwrap_or(false);
            // Check if this is a system header include — if so, the function
            // is already declared by the header. Only emit the #define rename,
            // not a conflicting forward declaration (e.g. printf is variadic
            // in <stdio.h> but the FFI decl has fixed args).
            let is_system_include = ext.include.as_ref()
                .map(|inc| inc.starts_with('<'))
                .unwrap_or(false);
            if inc_missing {
                let ret_default = match &ext.ret_ty {
                    ast::Type::F32 | ast::Type::F64 => "0.0",
                    _ => "0",
                };
                let body = if matches!(ext.ret_ty, ast::Type::Void) {
                    " { }".to_string()
                } else {
                    format!(" {{ return {}; }}", ret_default)
                };
                wln!(self, "{} {}({}){}", ret_c, ext.pledge_name, params_str, body);
            } else if is_system_include && ext.pledge_name != ext.c_name {
                // System header already declares the function — just emit the #define
                wln!(self, "#define {} {}", ext.pledge_name, ext.c_name);
            } else {
                wln!(self, "{} {}({});", ret_c, ext.c_name, params_str);
                if ext.pledge_name != ext.c_name {
                    wln!(self, "#define {} {}", ext.pledge_name, ext.c_name);
                }
            }
        }
        wln!(self, "");
    }

    /// Convert an AST type to a C type string
    fn c_type_from_ast(&self, ty: &ast::Type) -> String {
        match ty {
            ast::Type::I8 => "int8_t".to_string(),
            ast::Type::I16 => "int16_t".to_string(),
            ast::Type::I32 => "int32_t".to_string(),
            ast::Type::I64 => "int64_t".to_string(),
            ast::Type::I128 => "__int128".to_string(),
            ast::Type::U8 => "uint8_t".to_string(),
            ast::Type::U16 => "uint16_t".to_string(),
            ast::Type::U32 => "uint32_t".to_string(),
            ast::Type::U64 => "uint64_t".to_string(),
            ast::Type::U128 => "unsigned __int128".to_string(),
            ast::Type::F32 => "float".to_string(),
            ast::Type::F64 => "double".to_string(),
            ast::Type::Bool => "bool".to_string(),
            ast::Type::Void => "void".to_string(),
            ast::Type::Str => "const char*".to_string(),
            ast::Type::Named(n) if n == "str" => "const char*".to_string(),
            ast::Type::Named(n) => n.clone(),
            ast::Type::Ref { inner, .. } => format!("{}*", self.c_type_from_ast(inner)),
            _ => "void*".to_string(),
        }
    }

    /// Emit runtime types and function declarations (continuation of emit_runtime_header)
    fn emit_runtime_types(&mut self) {
        wln!(self, "// ─── Runtime types ───");
        wln!(self, "typedef struct {{ void** data; int64_t len; int64_t cap; int64_t code; int64_t tid; }} PVec;");
        wln!(self, "typedef struct { char** keys; int64_t* vals; int64_t len; int64_t cap; } PMap;");
        wln!(self, "");
        wln!(self, "// ─── Runtime function declarations ───");
        wln!(self, "PVec* p_vec_new(void);");
        wln!(self, "void p_vec_push(PVec* v, void* val);");
        wln!(self, "void* p_vec_get(PVec* v, int64_t idx);");
        wln!(self, "void p_vec_set(PVec* v, int64_t idx, void* val);");
        wln!(self, "int64_t p_vec_len(PVec* v);");
        wln!(self, "int64_t p_vec_pop(PVec* v);");
        wln!(self, "bool p_vec_is_empty(PVec* v);");
        wln!(self, "void p_vec_clear(PVec* v);");
        wln!(self, "int64_t p_vec_capacity(PVec* v);");
        wln!(self, "PMap* p_map_new(void);");
        wln!(self, "void p_map_insert(PMap* m, const char* key, int64_t val);");
        wln!(self, "int64_t p_map_get(PMap* m, const char* key);");
        wln!(self, "bool p_map_contains(PMap* m, const char* key);");
        wln!(self, "void p_map_remove(PMap* m, const char* key);");
        wln!(self, "int64_t p_map_len(PMap* m);");
        wln!(self, "bool p_map_is_empty(PMap* m);");
        wln!(self, "void p_map_clear(PMap* m);");
        wln!(self, "int64_t p_map_keys(PMap* m);");
        wln!(self, "int64_t p_map_values(PMap* m);");
        // ECS runtime (Phase 8B)
        wln!(self, "int64_t __ecs_create_entity(void);");
        wln!(self, "int64_t __ecs_entity_count(void);");
        wln!(self, "int64_t __ecs_has(const char* comp_name, int64_t entity);");
        wln!(self, "void* __ecs_get(const char* comp_name, int64_t entity);");
        wln!(self, "int64_t __ecs_add(const char* comp_name, int64_t entity, void* value);");
        wln!(self, "int64_t __ecs_remove(const char* comp_name, int64_t entity);");
        // Bare metal builtins (Phase 5A) — stubs for C codegen
        wln!(self, "void p_cli(void);");
        wln!(self, "void p_sti(void);");
        wln!(self, "void p_hlt(void);");
        wln!(self, "int64_t p_cr0_read(void);");
        wln!(self, "int64_t p_cr3_read(void);");
        wln!(self, "int64_t p_cr4_read(void);");
        wln!(self, "void p_cr3_write(int64_t val);");
        wln!(self, "void p_invlpg(int64_t addr);");
        wln!(self, "void p_page_map(int64_t cr3, int64_t virt, int64_t phys, int64_t flags);");
        wln!(self, "void p_page_unmap(int64_t cr3, int64_t virt);");
        wln!(self, "int64_t p_phys_read64(int64_t addr);");
        wln!(self, "void p_phys_write64(int64_t addr, int64_t val);");
        // Volatile memory access (MMIO) forward declarations
        wln!(self, "int64_t p_volatile_load(int64_t addr);");
        wln!(self, "void p_volatile_store(int64_t addr, int64_t val);");
        wln!(self, "int64_t p_volatile_load8(int64_t addr);");
        wln!(self, "int64_t p_volatile_load16(int64_t addr);");
        wln!(self, "int64_t p_volatile_load32(int64_t addr);");
        wln!(self, "void p_volatile_store8(int64_t addr, int64_t val);");
        wln!(self, "void p_volatile_store16(int64_t addr, int64_t val);");
        wln!(self, "void p_volatile_store32(int64_t addr, int64_t val);");
        wln!(self, "void p_lgdt(int64_t gdt_desc);");
        wln!(self, "void p_gdt_set_entry(int64_t gdt_ptr, int64_t index, int64_t base, int64_t limit, int64_t flags);");
        wln!(self, "void p_serial_init(void);");
        wln!(self, "void p_serial_write(int64_t c);");
        wln!(self, "int64_t p_serial_read(void);");
        wln!(self, "int64_t p_serial_ready(void);");
        // SIMD builtins (Phase 5C) — elementwise double4 operations on Fides Vec
        wln!(self, "int64_t p_simd_add(int64_t a, int64_t b);");
        wln!(self, "int64_t p_simd_sub(int64_t a, int64_t b);");
        wln!(self, "int64_t p_simd_mul(int64_t a, int64_t b);");
        wln!(self, "int64_t p_simd_div(int64_t a, int64_t b);");
        wln!(self, "double p_simd_dot(int64_t a, int64_t b);");
        wln!(self, "double p_simd_sum(int64_t a);");
        wln!(self, "int64_t p_simd_scale(int64_t a, double s);");
        wln!(self, "int64_t p_simd_from_vec(int64_t v);");
        wln!(self, "char* p_simd_to_str(int64_t a);");
        // Tensor builtins (Phase 5C)
        wln!(self, "void* p_tensor_new(int64_t ndim, int64_t* shape);");
        wln!(self, "void* p_tensor_from(void* data, int64_t ndim, int64_t* shape);");
        wln!(self, "void* p_tensor_zeros(void* shape_vec);");
        wln!(self, "void* p_tensor_ones(void* shape_vec);");
        wln!(self, "void* p_tensor_filled(void* shape_vec, double val);");
        wln!(self, "void* p_tensor_from_vec(void* v, void* shape_vec);");
        wln!(self, "void* p_tensor_clone(void* t);");
        wln!(self, "double p_tensor_at(void* t, int64_t idx);");
        wln!(self, "double p_tensor_get(void* t, void* idx_vec);");
        wln!(self, "void p_tensor_set(void* t, void* idx_vec, double val);");
        wln!(self, "void* p_tensor_add(void* a, void* b);");
        wln!(self, "void* p_tensor_sub(void* a, void* b);");
        wln!(self, "void* p_tensor_mul(void* a, void* b);");
        wln!(self, "void* p_tensor_matmul(void* a, void* b);");
        wln!(self, "void* p_tensor_transpose(void* t);");
        wln!(self, "void* p_tensor_relu(void* t);");
        wln!(self, "void* p_tensor_sigmoid(void* t);");
        wln!(self, "void* p_tensor_softmax(void* t);");
        wln!(self, "void* p_tensor_scale(void* t, double s);");
        wln!(self, "double p_tensor_sum(void* t);");
        wln!(self, "double p_tensor_mean(void* t);");
        wln!(self, "double p_tensor_min(void* t);");
        wln!(self, "double p_tensor_max(void* t);");
        wln!(self, "double p_tensor_dot(void* a, void* b);");
        wln!(self, "void* p_tensor_reshape(void* t, void* shape_vec);");
        wln!(self, "int64_t p_tensor_len(void* t);");
        wln!(self, "int64_t p_tensor_ndim(void* t);");
        wln!(self, "void* p_tensor_shape(void* t);");
        wln!(self, "int64_t p_tensor_size(void* t);");
        wln!(self, "char* p_tensor_to_str(void* t);");
        wln!(self, "char* p_tensor_to_json(void* t);");
        // ML3: Autograd builtins
        wln!(self, "void* p_grad_get(void* t);");
        wln!(self, "void p_grad_zero(void);");
        wln!(self, "void p_autograd_begin(void);");
        wln!(self, "void p_autograd_end(void);");
        wln!(self, "void p_autograd_backward(void* loss);");
        // ML11: Checkpoint builtins
        wln!(self, "void p_checkpoint_begin(void);");
        wln!(self, "void p_checkpoint_end(void);");
        // ML12: DP builtins
        wln!(self, "void* p_dp_noise(void* t, double sigma);");
        wln!(self, "void* p_gaussian_noise(void* shape_vec, double sigma);");
        wln!(self, "void* p_dropout(void* t, double drop_prob);");
        wln!(self, "void p_dp_budget_reset(double epsilon);");
        wln!(self, "void p_dp_budget_check(double epsilon, double limit);");
        // ML13: Tensor parallelism builtins
        wln!(self, "int64_t p_tp_rank(void);");
        wln!(self, "int64_t p_tp_world_size(void);");
        wln!(self, "void* p_all_reduce(void* t);");
        wln!(self, "void* p_broadcast(void* t);");
        wln!(self, "void* p_all_gather(void* t);");
        wln!(self, "void* p_scatter(void* t);");
        wln!(self, "void p_send_tensor(void* t);");
        wln!(self, "void* p_recv_tensor(void* shape_vec);");
        // ML9: KV Cache builtins
        wln!(self, "int64_t p_kv_cache_new(int64_t num_layers, int64_t max_seq_len, int64_t window_size, int64_t head_dim);");
        wln!(self, "void p_kv_cache_append(int64_t cache_id, int64_t layer, void* k, void* v);");
        wln!(self, "void* p_kv_cache_get(int64_t cache_id, int64_t layer);");
        wln!(self, "int64_t p_kv_cache_len(int64_t cache_id, int64_t layer);");
        wln!(self, "void p_kv_cache_clear(int64_t cache_id);");
        wln!(self, "void p_kv_cache_evict(int64_t cache_id, int64_t num_tokens);");
        // ML10: Quantization builtins
        wln!(self, "void* p_quantize_q8(void* t, double scale, int64_t zero_point);");
        wln!(self, "void* p_dequantize_q8(void* t, double scale, int64_t zero_point);");
        wln!(self, "void* p_qmatmul(void* a, void* b);");
        wln!(self, "char* p_find_quant_params(void* t);");
        // JSON builtins (Phase 5D)
        wln!(self, "char* p_json_parse(const char* s);");
        wln!(self, "void* p_json_new_object(void);");
        wln!(self, "void* p_json_new_array(void);");
        wln!(self, "void p_json_set(void* j, const char* key, const char* val);");
        wln!(self, "void p_json_set_int(void* j, const char* key, int64_t val);");
        wln!(self, "void p_json_set_float(void* j, const char* key, double val);");
        wln!(self, "void p_json_set_bool(void* j, const char* key, int64_t val);");
        wln!(self, "void p_json_append(void* j, const char* val);");
        wln!(self, "void p_json_append_int(void* j, int64_t val);");
        wln!(self, "void p_json_append_float(void* j, double val);");
        wln!(self, "char* p_json_dump(void* j);");
        wln!(self, "char* p_json_dump_pretty(void* j);");
        wln!(self, "char* p_json_pretty(void* j);");
        wln!(self, "char* p_json_string(void* j);");
        wln!(self, "const char* p_json_type(void* j);");
        wln!(self, "char* p_json_get(void* j, const char* key);");
        wln!(self, "int64_t p_json_get_int(void* j, const char* key);");
        wln!(self, "double p_json_get_float(void* j, const char* key);");
        wln!(self, "int64_t p_json_get_bool(void* j, const char* key);");
        wln!(self, "void* p_json_at(void* j, int64_t idx);");
        wln!(self, "int64_t p_json_len(void* j);");
        wln!(self, "void* p_json_object_get(void* j, const char* key);");
        // HTTP builtins (Phase 5D) — already have socket builtins
        wln!(self, "int64_t p_http_listen(int64_t port);");
        wln!(self, "char* p_http_recv_request(int64_t fd);");
        wln!(self, "void p_http_send_response(int64_t fd, int64_t status, const char* body);");
        wln!(self, "char* p_http_build_response(int64_t status, const char* content_type, const char* body);");
        wln!(self, "char* p_http_parse_request(const char* request);");
        // DB builtins (Phase 5D)
        wln!(self, "void* p_db_connect(const char* conn_str);");
        wln!(self, "void p_db_exec(void* db, const char* query);");
        wln!(self, "void* p_db_query(void* db, const char* query);");
        wln!(self, "char* p_db_get(void* db, const char* key);");
        wln!(self, "void p_db_set(void* db, const char* key, const char* val);");
        wln!(self, "void* p_db_mem_open(void);");
        wln!(self, "int64_t p_db_mem_exec(void* db, const char* query);");
        wln!(self, "char* p_db_mem_query(void* db, const char* query);");
        wln!(self, "void p_db_mem_close(void* db);");
        wln!(self, "int64_t p_string_len(const char* s);");
        wln!(self, "bool p_string_is_empty(const char* s);");
        wln!(self, "char* p_string_push_str(const char* s, const char* other);");
        wln!(self, "char* p_string_from(const char* s);");
        wln!(self, "char* p_string_slice(const char* s, int64_t start, int64_t end);");
        wln!(self, "bool p_string_contains(const char* s, const char* sub);");
        wln!(self, "bool p_string_starts_with(const char* s, const char* prefix);");
        wln!(self, "bool p_string_ends_with(const char* s, const char* suffix);");
        wln!(self, "int64_t p_string_find(const char* s, const char* sub);");
        wln!(self, "char* p_string_trim(const char* s);");
        wln!(self, "char* p_string_to_uppercase(const char* s);");
        wln!(self, "char* p_string_to_lowercase(const char* s);");
        wln!(self, "char* p_string_repeat(const char* s, int64_t n);");
        wln!(self, "char* p_string_replace(const char* s, const char* from, const char* to);");
        wln!(self, "int64_t p_string_split(const char* s, const char* delim);");
        wln!(self, "int64_t p_string_parse_int(const char* s);");
        wln!(self, "char* p_string_char_at(const char* s, int64_t idx);");
        wln!(self, "char* p_string_substring(const char* s, int64_t start, int64_t end);");
        wln!(self, "char* p_to_str(int64_t val);");
        wln!(self, "char* p_char_to_str(int64_t val);");
        wln!(self, "char* p_to_str_vec(PVec* v);");
        wln!(self, "char* p_to_str_str(const char* s);");
        wln!(self, "char* p_to_str_bool(bool val);");
        wln!(self, "char* p_to_str_float(double val);");
        wln!(self, "char* p_to_str_map(PMap* m);");
        wln!(self, "char* p_float_to_str(double val);");
        wln!(self, "int64_t p_f64_to_bits(double val);");
        wln!(self, "int64_t p_f32_to_bits(float val);");
        wln!(self, "double p_f64_from_bits(int64_t bits);");
        wln!(self, "float p_f32_from_bits(int64_t bits);");
        wln!(self, "double p_int_to_float(int64_t val);");
        wln!(self, "int64_t p_float_to_int(double val);");
        wln!(self, "int64_t p_str_to_int(const char* s);");
        wln!(self, "double p_str_to_float(const char* s);");
        wln!(self, "char* p_bool_to_str(bool val);");
        wln!(self, "char* p_vec_to_str(PVec* v);");
        wln!(self, "char* p_str_concat(const char* a, const char* b);");
        wln!(self, "char* p_str_join_n(PVec* parts);");
        wln!(self, "void* p_sb_new(void);");
        wln!(self, "void p_sb_append(void* sb, const char* s);");
        wln!(self, "const char* p_sb_to_str(void* sb);");
        wln!(self, "void p_print(int64_t val);");
        wln!(self, "void p_print_str(const char* s);");
        wln!(self, "void p_print_int(int64_t val);");
        wln!(self, "void p_print_bool(bool val);");
        wln!(self, "void p_print_float(double val);");
        wln!(self, "void p_print_newline(void);");
        wln!(self, "void p_eprint_str(const char* s);");
        wln!(self, "void p_flush_stdout(void);");
        wln!(self, "int64_t p_stdin_eof(void);");
        wln!(self, "char* p_read_line(void);");
        wln!(self, "char* p_read_stdin(int64_t n);");
        wln!(self, "void p_panic(const char* msg);");
        self.gen_arith_helpers();
        wln!(self, "// Per-thread runtime state (arena, tasks): no locks needed.");
        wln!(self, "#if defined(_MSC_VER)");
        wln!(self, "#define P_THREAD_LOCAL __declspec(thread)");
        wln!(self, "#elif defined(__TINYC__)");
        wln!(self, "#define P_THREAD_LOCAL /* TCC has no thread-local storage */");
        wln!(self, "#else");
        wln!(self, "#define P_THREAD_LOCAL __thread");
        wln!(self, "#endif");
        wln!(self, "void p_set_max_recursion(int limit) {{ (void)limit; }}");
        wln!(self, "void* p_malloc(int64_t size);");
        wln!(self, "void* p_alloc(int64_t size);");
        wln!(self, "void p_free(void* ptr);");
        wln!(self, "#if (defined(__GNUC__) || defined(__clang__)) && !defined(__TINYC__)");
        wln!(self, "#define P_NOINLINE __attribute__((noinline))");
        wln!(self, "#define P_UNLIKELY(x) __builtin_expect(!!(x), 0)");
        wln!(self, "#elif defined(_MSC_VER)");
        wln!(self, "#define P_NOINLINE __declspec(noinline)");
        wln!(self, "#define P_UNLIKELY(x) (x)");
        wln!(self, "#else");
        wln!(self, "#define P_NOINLINE");
        wln!(self, "#define P_UNLIKELY(x) (x)");
        wln!(self, "#endif");
        wln!(self, "/* A full Vec grows out of line, so push inlines to a store. */");
        // Copy-on-write (proposal 0001): a negative capacity (-box-1) marks
        // data other Vecs share; the box holds {owners, capacity}. Growing
        // (or owning before a write) releases one owner or copies the data.
        // The word at +24 of a Vec header holds its element code word: 0 for
        // one word per element, else P_VEC_TAG + code + 8 (core's
        // vec_code_word); codes 16 and up are structs held inline (D15).
        wln!(self, "#define P_VEC_TAG_C 0x4649445645430000LL");
        wln!(self, "#define P_VEC_CODE(h) (((h)[3] & ~0xFFLL) == P_VEC_TAG_C ? ((h)[3] & 0xFF) - 8 : 0)");
        wln!(self, "/* A buffer core allocated has its share box in front of the data,");
        wln!(self, "   behind a tag (core's vec_buf_alloc): it is freed with the");
        wln!(self, "   data, never on its own */");
        wln!(self, "#define P_VBUF_KEY_C 0x5646425546494445LL");
        wln!(self, "/* core keeps VEC_BUF_RC false for fidesc-built stages: untagged buffers do
   not have three probe words in front of them, and reading them can step
   off a page-aligned large allocation. */
#define P_VBUF_TAGGED(d) (0)");
        // J8: sensitive-buffer registry (mirrors codegen_c.fd). Buffers of a
        // marked @zeroize Vec live in __p_sens_buf; __p_vbuf_free wipes them
        // so the wipe follows the buffer through growth and shared owners.
        wln!(self, "static void* __p_sensitive[256];");
        wln!(self, "static int64_t __p_sensitive_esz[256];");
        wln!(self, "static int __p_sensitive_n = 0;");
        wln!(self, "static int64_t __p_sensitive_wipes = 0;");
        wln!(self, "static void* __p_sens_buf[256];");
        wln!(self, "static int64_t __p_sens_bufsz[256];");
        wln!(self, "static int __p_sens_bn = 0;");
        wln!(self, "static int __p_sensitive_at(const void* v) {{ for (int i = 0; i < __p_sensitive_n; i++) if (__p_sensitive[i] == v) return i; return -1; }}");
        wln!(self, "static int __p_sens_bat(const void* d) {{ for (int i = 0; i < __p_sens_bn; i++) if (__p_sens_buf[i] == d) return i; return -1; }}");
        wln!(self, "static void __p_sens_buf_add(void* d, int64_t sz) {{ if (!d) return; int i = __p_sens_bat(d); if (i >= 0) {{ __p_sens_bufsz[i] = sz; return; }} if (__p_sens_bn < 256) {{ __p_sens_buf[__p_sens_bn] = d; __p_sens_bufsz[__p_sens_bn++] = sz; }} }}");
        wln!(self, "static void __p_sens_buf_remove(void* d) {{ int i = __p_sens_bat(d); if (i < 0) return; __p_sens_buf[i] = __p_sens_buf[--__p_sens_bn]; __p_sens_bufsz[i] = __p_sens_bufsz[__p_sens_bn]; }}");
        wln!(self, "static void __p_sens_buf_free(void* d) {{ int i = __p_sens_bat(d); if (i < 0) return; volatile uint8_t* w = (volatile uint8_t*)d; int64_t n = __p_sens_bufsz[i]; for (int64_t k = 0; k < n; k++) w[k] = 0; __p_sens_buf[i] = __p_sens_buf[--__p_sens_bn]; __p_sens_bufsz[i] = __p_sens_bufsz[__p_sens_bn]; __p_sensitive_wipes++; }}");
        wln!(self, "static inline void __p_vbuf_free(int64_t* d) {{ if (!d) return; __p_sens_buf_free(d); if (P_VBUF_TAGGED(d)) {{ d[-3] = 0; p_free(d - 3); }} else p_free(d); }}");
        wln!(self, "P_NOINLINE void __p_vec_grow(int64_t* h) {{");
        wln!(self, "    int64_t cap = h[2], shared = 0;");
        wln!(self, "    if (cap < 0) {{");
        wln!(self, "        int64_t* bx = (int64_t*)(intptr_t)(-cap - 1);");
        wln!(self, "        int64_t owners = bx[0];");
        wln!(self, "        int64_t* bd = (int64_t*)(intptr_t)h[0];");
        wln!(self, "        cap = bx[1];");
        wln!(self, "        if (owners <= 1) {{ if (!(bx == bd - 2 && P_VBUF_TAGGED(bd))) p_free(bx); h[2] = cap; }}");
        wln!(self, "        else {{ bx[0] = owners - 1; shared = 1; }}");
        wln!(self, "    }}");
        wln!(self, "    if (!shared && h[1] < cap) return;");
        wln!(self, "    int64_t hc = P_VEC_CODE(h);");
        wln!(self, "    int64_t esz = hc == 0 ? 8 : (hc < 0 ? -hc : (hc >= 16 ? (hc - 15) * 8 : hc));");
        wln!(self, "    int64_t nc = h[1] < cap ? cap : (cap > 0 ? cap * 2 : 8);");
        wln!(self, "    int64_t* nd = (int64_t*)p_malloc(nc * esz);");
        wln!(self, "    int64_t* od = (int64_t*)(intptr_t)h[0];");
        wln!(self, "    if (od) {{ memcpy(nd, od, (size_t)(h[1] * esz)); if (!shared) __p_vbuf_free(od); }}");
        wln!(self, "    if (__p_sensitive_at(h) >= 0) __p_sens_buf_add(nd, nc * esz);");
        wln!(self, "    h[0] = (int64_t)(intptr_t)nd;");
        wln!(self, "    h[2] = nc;");
        wln!(self, "}}");
        // Elements stored at their size (D14): h[3] is core's element code
        // word. Codes 16 and up: structs held in the buffer, reached by
        // address; a store copies one in.
        wln!(self, "static inline int64_t __p_vec_ld(const int64_t* h, int64_t i) {{");
        wln!(self, "    const char* d = (const char*)(intptr_t)h[0];");
        wln!(self, "    int64_t __c = P_VEC_CODE(h);");
        wln!(self, "    if (__c >= 16) return (int64_t)(intptr_t)(d + i * (__c - 15) * 8);");
        wln!(self, "    switch (__c) {{");
        wln!(self, "    case 1: return ((const uint8_t*)d)[i]; case -1: return ((const int8_t*)d)[i];");
        wln!(self, "    case 2: return ((const uint16_t*)d)[i]; case -2: return ((const int16_t*)d)[i];");
        wln!(self, "    case 4: return ((const uint32_t*)d)[i]; case -4: return ((const int32_t*)d)[i];");
        wln!(self, "    default: return ((const int64_t*)d)[i]; }}");
        wln!(self, "}}");
        wln!(self, "static inline void __p_vec_st(int64_t* h, int64_t i, int64_t x) {{");
        wln!(self, "    char* d = (char*)(intptr_t)h[0];");
        wln!(self, "    int64_t __c = P_VEC_CODE(h);");
        wln!(self, "    if (__c >= 16) {{ if (x) memcpy(d + i * (__c - 15) * 8, (const void*)(intptr_t)x, (size_t)((__c - 15) * 8)); return; }}");
        wln!(self, "    switch (__c) {{");
        wln!(self, "    case 1: case -1: ((uint8_t*)d)[i] = (uint8_t)x; break;");
        wln!(self, "    case 2: case -2: ((uint16_t*)d)[i] = (uint16_t)x; break;");
        wln!(self, "    case 4: case -4: ((uint32_t*)d)[i] = (uint32_t)x; break;");
        wln!(self, "    default: ((int64_t*)d)[i] = x; }}");
        wln!(self, "}}");
        wln!(self, "#define P_VEC_AT(v, i) ((v)->code ? (void*)(intptr_t)__p_vec_ld((const int64_t*)(v), (i)) : (v)->data[i])");
        wln!(self, "/* Element access a counted loop proved in bounds (pe.rs unchecked_ops). */");
        wln!(self, "#define P_VEC_UNCHECKED \\");
        wln!(self, "static inline int64_t __p_vec_get_u(void* e, int64_t v, int64_t i) {{ (void)e; int64_t* __hh = (int64_t*)(intptr_t)v; if (P_UNLIKELY(__hh[3])) return __p_vec_ld(__hh, i); return ((int64_t*)(intptr_t)__hh[0])[i]; }} \\");
        wln!(self, "static inline void __p_vec_set_u(void* e, int64_t v, int64_t i, int64_t x) {{ (void)e; int64_t* __hh = (int64_t*)(intptr_t)v; if (P_UNLIKELY(__hh[2] < 0)) __p_vec_grow(__hh); if (P_UNLIKELY(__hh[3])) {{ __p_vec_st(__hh, i, x); return; }} ((int64_t*)(intptr_t)__hh[0])[i] = x; }} \\");
        wln!(self, "static inline void* __p_pvec_get_u(PVec* v, int64_t i) {{ return P_VEC_AT(v, i); }} \\");
        wln!(self, "static inline void __p_pvec_set_u(PVec* v, int64_t i, void* x) {{ if (v->code) {{ __p_vec_st((int64_t*)v, i, (int64_t)(intptr_t)x); return; }} v->data[i] = x; }}");
        wln!(self, "P_VEC_UNCHECKED");
        wln!(self, "int64_t p_arena_save(void);");
        wln!(self, "void p_arena_restore(int64_t mark);");
        wln!(self, "void p_region_free(void* region);");
        wln!(self, "void p_memset(void* ptr, int val, int64_t size);");
        wln!(self, "void p_str_zeroize(void* s);");
        wln!(self, "void p_vec_zeroize(void* v);");
        wln!(self, "void p_sensitive_mark(void* v);");
        wln!(self, "int64_t p_sensitive_check(int64_t v);");
        wln!(self, "void p_sensitive_unmark(void* v);");
        wln!(self, "void p_sensitive_remark(int64_t v);");
        wln!(self, "void p_sensitive_free(int64_t v, int64_t buf, int64_t cap);");
        wln!(self, "int64_t p_sensitive_wipes(void);");
        // File I/O builtins
        wln!(self, "char* p_file_read(const char* path);");
        wln!(self, "int64_t p_file_write(const char* path, const char* content);");
        wln!(self, "int64_t p_file_write_bin(const char* path, const char* data, int64_t len);");
        wln!(self, "int64_t p_file_write_vec(const char* path, PVec* v);");
        wln!(self, "PVec* p_file_read_bytes(const char* path);");
        wln!(self, "bool p_file_exists(const char* path);");
        wln!(self, "int64_t p_file_append(const char* path, const char* content);");
        wln!(self, "int64_t p_file_delete(const char* path);");
        wln!(self, "int64_t p_file_size(const char* path);");
        wln!(self, "int64_t p_file_hash(const char* path);");
        // File builtins the compiler's own sources use (ported from the
        // self-hosted generator, compiler/codegen_c.fd)
        wln!(self, "int64_t p_file_mtime_ms(const char* path);");
        wln!(self, "void* p_file_read_at(const char* path, int64_t offset, int64_t n);");
        wln!(self, "int64_t p_file_append_vec(const char* path, void* v);");
        // Dynamic library loading (L6C)
        wln!(self, "int64_t p_dl_load(const char* path);");
        wln!(self, "int64_t p_dl_find(int64_t handle, const char* name);");
        wln!(self, "int64_t p_dl_unload(int64_t handle);");
        // Region bookkeeping accessor (proposal 0005): the bootstrap runtime
        // has no region arenas, so the state stays "no regions open"
        wln!(self, "int64_t p_region_word(int64_t op, int64_t x);");
        // Environment variable builtins
        wln!(self, "char* p_getenv(const char* name);");
        // Command-line argument builtins — globals saved by main wrapper
        wln!(self, "static int __p_argc = 0;");
        wln!(self, "static char** __p_argv = NULL;");
        wln!(self, "int64_t p_argc(void);");
        wln!(self, "char* p_argv(int64_t index);");
        // Process control builtins
        wln!(self, "int64_t p_system(const char* cmd);");
        wln!(self, "int64_t p_process_run(const char* cmd);");
        wln!(self, "char* p_process_stdout(int64_t h);");
        wln!(self, "char* p_process_stderr(int64_t h);");
        wln!(self, "int64_t p_process_code(int64_t h);");
        wln!(self, "void p_process_close(int64_t h);");
        wln!(self, "int64_t fid_proc_spawn(int64_t argv_list, int64_t env_list, int64_t dir_w, int64_t out_w);");
        wln!(self, "int64_t fid_proc_wait(int64_t h, int64_t timeout_ms);");
        wln!(self, "int64_t fid_proc_code(int64_t h);");
        wln!(self, "int64_t fid_proc_kill(int64_t h);");
        wln!(self, "int64_t fid_proc_pid(int64_t h);");
        wln!(self, "int64_t fid_proc_free(int64_t h);");
        wln!(self, "int64_t fid_proc_spawn_io(int64_t argv_list, int64_t env_list, int64_t dir_w, int64_t out_w, int64_t io);");
        wln!(self, "int64_t fid_proc_write(int64_t h, int64_t data, int64_t n);");
        wln!(self, "int64_t fid_proc_read(int64_t h, int64_t which, int64_t buf, int64_t max);");
        wln!(self, "int64_t fid_proc_close_in(int64_t h);");
        wln!(self, "int64_t p_getpid(void);");
        wln!(self, "void p_exit(int64_t code);");
        // Filesystem builtins beyond p_file_*
        wln!(self, "char* p_dir_list(const char* path);");
        wln!(self, "bool p_is_dir(const char* path);");
        wln!(self, "int64_t p_mkdir(const char* path);");
        wln!(self, "int64_t p_rmdir(const char* path);");
        wln!(self, "int64_t p_rename(const char* a, const char* b);");
        // Wall-clock timing builtins
        wln!(self, "int64_t p_clock_now(void);");
        wln!(self, "int64_t p_clock_now_us(void);");
        wln!(self, "int64_t p_clock_now_ms(void);");
        wln!(self, "int64_t p_os_random_u64(void);");
        // Regex builtin
        wln!(self, "bool p_regex_match(const char* s, const char* pattern);");
        wln!(self, "const char* p_intern_str(const char* s);");
        // Async/await runtime (Phase 7.6)
        wln!(self, "int64_t p_future_ready(int64_t value);");
        wln!(self, "int64_t p_future_poll(int64_t future);");
        // Threads + atomics + mutex (Phase 8A)
        wln!(self, "int64_t p_thread_spawn(const char* func_name, int64_t num_args, ...);");
        // Phase A1: Executor + non-blocking task poll
        wln!(self, "int64_t p_executor_new(void);");
        wln!(self, "int64_t p_co_go(const char* name, int64_t arg);");
        wln!(self, "void p_co_yield(void);");
        wln!(self, "int64_t p_co_run(void);");
        wln!(self, "int64_t p_co_done(int64_t t);");
        wln!(self, "int64_t p_co_result(int64_t t);");
        wln!(self, "int64_t p_co_async(const char* name, int64_t nargs, ...);");
        wln!(self, "int64_t p_co_spawn(const char* name, int64_t nargs, ...);");
        wln!(self, "void p_co_tick(void);");
        wln!(self, "int64_t p_co_pool_call(const char* name, int64_t nargs, const int64_t* argv);");
        wln!(self, "int64_t p_co_sleep(int64_t ms);");
        wln!(self, "int64_t p_co_wait_fd(int64_t fd, int64_t write, int64_t timeout_ms);");
        wln!(self, "void p_co_detach(int64_t t);");
        wln!(self, "int64_t p_co_accept(int64_t fd);");
        wln!(self, "int64_t p_co_connect(const char* host, int64_t port);");
        wln!(self, "int64_t p_co_recv(int64_t fd, int64_t buf, int64_t len, int64_t timeout_ms);");
        wln!(self, "int64_t p_co_send(int64_t fd, int64_t buf, int64_t len);");
        wln!(self, "int64_t p_executor_spawn(int64_t exec, const char* func_name, int64_t num_args, ...);");
        wln!(self, "int64_t p_executor_block_on(int64_t exec, int64_t future);");
        wln!(self, "int64_t p_task_poll(int64_t future);");
        wln!(self, "bool p_task_is_ready(int64_t future);");
        wln!(self, "int64_t p_executor_run_all(int64_t exec);");
        wln!(self, "int64_t p_executor_cancel(int64_t exec);");
        wln!(self, "int64_t p_executor_poll_all(int64_t exec);");
        wln!(self, "int64_t p_task_poll_nonblocking(int64_t future);");
        // Phase A3: Non-blocking IO
        wln!(self, "int64_t p_net_connect(const char* host, int64_t port);");
        wln!(self, "int64_t p_net_read(int64_t sock, char* buf, int64_t len);");
        wln!(self, "int64_t p_net_write(int64_t sock, const char* buf, int64_t len);");
        wln!(self, "void p_net_close(int64_t sock);");
        wln!(self, "int64_t p_fs_read_async(const char* path, char* buf, int64_t len);");
        wln!(self, "int64_t p_shared_alloc(int64_t size);");
        wln!(self, "int64_t p_atomic_load(int64_t addr);");
        wln!(self, "void p_atomic_store(int64_t addr, int64_t val);");
        wln!(self, "bool p_atomic_cas(int64_t addr, int64_t expected, int64_t new_val);");
        wln!(self, "int64_t p_atomic_add(int64_t addr, int64_t val);");
        wln!(self, "int64_t p_atomic_sub(int64_t addr, int64_t val);");
        // CA8: timeout(ms) { } — the running task's deadline-token slot
        wln!(self, "int64_t p_clock_mono_ms(void);");
        wln!(self, "int64_t p_task_token(void);");
        wln!(self, "int64_t p_task_set_token(int64_t tok);");
        wln!(self, "int64_t p_rc_incr(int64_t rc_addr, int64_t val);");
        wln!(self, "void p_rc_decr(int64_t rc_addr, int64_t val);");
        wln!(self, "int64_t p_mutex_init(void);");
        wln!(self, "void p_mutex_lock(int64_t m);");
        wln!(self, "void p_mutex_unlock(int64_t m);");
        // Thread-local storage builtins
        wln!(self, "int64_t p_tls_create(void);");
        wln!(self, "int64_t p_tls_get(int64_t key);");
        wln!(self, "void p_tls_set(int64_t key, int64_t value);");
        // Channels (bounded MPSC queue)
        wln!(self, "int64_t p_chan_create(int64_t capacity);");
        wln!(self, "bool p_chan_send(int64_t ch, int64_t val);");
        wln!(self, "int64_t p_chan_recv(int64_t ch);");
        wln!(self, "int64_t p_chan_try_recv(int64_t ch);");
        wln!(self, "void p_chan_close(int64_t ch);");
        wln!(self, "bool p_chan_is_closed(int64_t ch);");
        wln!(self, "void p_thread_register(const char* name, int64_t (*fn)());");
        // Dynamic loading builtins (Phase 7.7)
        wln!(self, "int64_t p_dl_open(const char* path);");
        wln!(self, "int64_t p_dl_sym(int64_t handle, const char* symbol);");
        wln!(self, "void p_dl_close(int64_t handle);");
        wln!(self, "int64_t p_dl_call(int64_t func_ptr, int64_t arg);");
        // Allocator builtins (Phase 2A.8)
        wln!(self, "void* p_allocator_create(void* arg);");
        wln!(self, "int64_t p_allocator_alloc(void* alloc, int64_t size);");
        wln!(self, "void p_allocator_free(void* alloc, int64_t ptr);");
        wln!(self, "int64_t p_allocator_stats(void* alloc);");
        // Socket builtins (native HTTP server, Phase 5D)
        wln!(self, "int64_t p_socket_listen(int64_t port);");
        wln!(self, "int64_t p_socket_accept(int64_t fd);");
        wln!(self, "int64_t p_socket_read(int64_t fd, char* buf, int64_t max_len);");
        wln!(self, "int64_t p_socket_write(int64_t fd, const char* buf, int64_t len);");
        wln!(self, "int64_t p_socket_write_str(int64_t fd, const char* buf);");
        wln!(self, "void p_socket_close(int64_t fd);");
        wln!(self, "char* p_socket_recv_str(int64_t fd);");
        wln!(self, "int64_t p_socket_nonblock(int64_t fd, int64_t on);");
        wln!(self, "int64_t p_socket_poll(int64_t fd, int64_t timeout_ms, int64_t write_mode);");
        wln!(self, "int64_t p_signal_register(int64_t sig);");
        wln!(self, "int64_t p_signal_check(int64_t sig);");
        wln!(self, "int64_t p_signal_raise(int64_t sig);");
        wln!(self, "int64_t p_mmap_anon(int64_t len);");
        wln!(self, "int64_t p_mmap_file(const char* path);");
        wln!(self, "int64_t p_mmap_len(int64_t addr);");
        wln!(self, "int64_t p_munmap(int64_t addr);");
        wln!(self, "int64_t p_msync(int64_t addr);");
        wln!(self, "int64_t print(int64_t val);");
        wln!(self, "int64_t print_str(const char* s);");
        wln!(self, "void p_vec_clear(PVec* v);");
        wln!(self, "PVec* p_vec_clone(PVec* v);");
        wln!(self, "bool p_vec_contains(PVec* v, void* val);");
        wln!(self, "void p_vec_extend(PVec* v, PVec* other);");
        wln!(self, "void* p_vec_first(PVec* v);");
        wln!(self, "void* p_vec_last(PVec* v);");
        wln!(self, "void p_vec_insert(PVec* v, int64_t idx, void* val);");
        wln!(self, "void* p_vec_remove(PVec* v, int64_t idx);");
        wln!(self, "void p_vec_reverse(PVec* v);");
        wln!(self, "void p_vec_sort(PVec* v);");
        wln!(self, "void p_vec_truncate(PVec* v, int64_t len);");
        wln!(self, "PMap* p_map_clone(PMap* m);");
        wln!(self, "int64_t p_map_get_or(PMap* m, const char* key, int64_t default_val);");
        wln!(self, "");
    }

    fn emit_string_consts(&mut self, module: &IrModule) {
        wln!(self, "// ─── String constants ───");
        // Proposal 0004: a literal carries the two-word header
        // [P_STR_STATIC][len] in front of its bytes (core p_str_free reads
        // it and leaves a literal's memory alone; p_str_length reads the
        // length). A plain .rdata char[] has no header, so the words in
        // front of it are whatever sits there — core can then free s-16 or
        // read a garbage length. The struct keeps the data pointer 8-aligned
        // and the #define keeps every `_strN` reference the data bytes.
        let mut idx = 0;
        for func in module.functions.values() {
            for block in &func.blocks {
                for &inst_id in &block.instructions {
                    if let Some(Inst::ConstStr { value }) = func.instructions.get(&inst_id) {
                        if !self.string_consts.contains_key(value) {
                            let name = format!("_str{}", idx);
                            idx += 1;
                            let escaped = Self::escape_c_string(value);
                            wln!(self, "static const struct {{ uint64_t hdr; uint64_t len; char bytes[{}+1]; }} {}_s = {{ 0x4649444553545202ULL, (uint64_t){}, \"{}\" }};",
                                 value.len(), name, value.len(), escaped);
                            wln!(self, "#define {} ((const char*)&{}_s.bytes)", name, name);
                            self.string_consts.insert(value.clone(), name);
                        }
                    }
                    if let Some(Inst::ConstFnRef { name }) = func.instructions.get(&inst_id) {
                        if !self.string_consts.contains_key(name) {
                            let cname = format!("_str{}", idx);
                            idx += 1;
                            let escaped = Self::escape_c_string(name);
                            wln!(self, "static const struct {{ uint64_t hdr; uint64_t len; char bytes[{}+1]; }} {}_s = {{ 0x4649444553545202ULL, (uint64_t){}, \"{}\" }};",
                                 name.len(), cname, name.len(), escaped);
                            wln!(self, "#define {} ((const char*)&{}_s.bytes)", cname, cname);
                            self.string_consts.insert(name.clone(), cname);
                        }
                    }
                }
            }
        }
        wln!(self, "");
    }

    /// Emit module-level mutable global variables as C file-scope variables.
    fn emit_globals(&mut self, module: &IrModule) {
        if module.globals.is_empty() { return; }
        wln!(self, "// ─── Module-level mutable globals ───");
        for (name, (ty, init)) in &module.globals {
            let c_ty = Self::c_type_global(ty);
            let c_name = Self::global_c_name(name);
            // Emit as a static global with initializer.
            // For struct types, use {0} initializer (zero-init all fields).
            let init_str = match ty {
                IrType::Struct(_) => "{0}".to_string(),
                IrType::Array(_, _) => "{0}".to_string(),
                _ => self.gen_global_init_expr(init, ty),
            };
            // @cpu_local maps to thread-local storage — the closest hosted
            // semantic to per-CPU GS-relative addressing.
            let tls = if module.cpu_locals.contains(name) { "_Thread_local " } else { "" };
            wln!(self, "static {}{} {} = {};", tls, c_ty, c_name, init_str);
        }
        wln!(self, "");
    }

    /// Mangle a global name for C emission (avoid collisions with functions/locals)
    fn global_c_name(name: &str) -> String {
        format!("_g_{}", name)
    }

    /// Generate a C expression for a global initializer.
    fn gen_global_init_expr(&self, expr: &crate::ast::Expr, ty: &IrType) -> String {
        use crate::ast::Expr;
        match expr {
            Expr::IntLit(v) => format!("{}LL", v),
            Expr::FloatLit(v) => {
                if v.is_nan() { "NAN".to_string() }
                else if v.is_infinite() { if *v > 0.0 { "INFINITY".to_string() } else { "-INFINITY".to_string() } }
                else { format!("{}", v) }
            }
            Expr::BoolLit(b) => if *b { "true".to_string() } else { "false".to_string() },
            Expr::Unary { op, expr } => {
                let inner = self.gen_global_init_expr(expr, ty);
                match op {
                    UnaryOp::Neg => format!("-({})", inner),
                    UnaryOp::Not => format!("!({})", inner),
                    UnaryOp::BitNot => format!("~({})", inner),
                }
            }
            Expr::StringLit(s) => {
                let escaped = Self::escape_c_string(s);
                format!("\"{}\"", escaped)
            }
            _ => {
                // For complex initializers, emit 0 (will be initialized at runtime if needed)
                let _ = ty;
                "0".to_string()
            }
        }
    }

    fn emit_struct_defs(&mut self, module: &IrModule) {
        wln!(self, "// ─── Struct definitions ───");
        for (name, layout) in &module.struct_layouts {
            if layout.repr_c {
                // @repr(C) struct: emit with natural C types and explicit padding
                wln!(self, "struct {}_s {{", name);
                let mut prev_offset: u64 = 0;
                for (i, (_fname, field_ty, offset)) in layout.fields.iter().enumerate() {
                    // Emit padding bytes if needed to match the layout
                    if *offset as u64 > prev_offset {
                        let pad = *offset as u64 - prev_offset;
                        wln!(self, "    char _pad_{}[{}];", i, pad);
                    }
                    wln!(self, "    {} field_{};", Self::c_type(field_ty), i);
                    // Calculate field size
                    let field_size: u64 = if i + 1 < layout.fields.len() {
                        layout.fields[i + 1].2 as u64 - *offset as u64
                    } else {
                        layout.size - *offset as u64
                    };
                    prev_offset = *offset as u64 + field_size;
                }
                // Final padding to reach struct size
                if layout.size > prev_offset {
                    wln!(self, "    char _pad_end[{}];", layout.size - prev_offset);
                }
                wln!(self, "}} __attribute__((aligned({})));", layout.align);
                wln!(self, "");
                // Skip the default closing below — already emitted
                continue;
            } else {
                // Default Fides layout: uniform 8-byte slots
                wln!(self, "struct {}_s {{", name);
                for (i, (_fname, field_ty, offset)) in layout.fields.iter().enumerate() {
                    let field_size: u64 = if i + 1 < layout.fields.len() {
                        layout.fields[i + 1].2 as u64 - *offset as u64
                    } else {
                        layout.size - *offset as u64
                    };
                    if field_size > 8 {
                        let slots = field_size / 8;
                        wln!(self, "    int64_t field_{}[{}];", i, slots);
                    } else {
                        match field_ty {
                            IrType::Bool => {
                                wln!(self, "    int64_t field_{};", i);
                            }
                            _ => {
                                wln!(self, "    {} field_{};", Self::c_type(field_ty), i);
                            }
                        }
                    }
                }
            }
            wln!(self, "};");
            wln!(self, "");
        }
    }

    fn emit_prototypes(&mut self, module: &IrModule) {
        wln!(self, "// ─── Function prototypes ───");
        // Forward declaration for p_thread_register (used in main wrapper)
        wln!(self, "void p_thread_register(const char* name, int64_t (*fn)());");
        for (name, func) in &module.functions {
            let proto_name = self.sanitize_c_name(name);
            let ret_ty = if name == "main" { "int64_t".to_string() } else { Self::c_ret_type(&func.ret_ty) };
            let params: Vec<String> = func
                .params
                .iter()
                .map(|(id, ty)| Self::c_param_decl(ty, &format!("v{}", id.0)))
                .collect();
            let ps = self.out.len();
            wln!(self, "{} {}({});", ret_ty, proto_name, params.join(", "));
            self.proto_marks.push((proto_name, ps, self.out.len()));
        }
        // C takes a struct by value and Fides has a pointer to it
        for ext in module.extern_decls.iter().filter(|e| self.c_wrapped.contains(&e.pledge_name)) {
            let is_struct = |t: &ast::Type| matches!(t, ast::Type::Named(n) if module.struct_layouts.contains_key(n));
            let mut params = Vec::new();
            let mut args = Vec::new();
            if is_struct(&ext.ret_ty) {
                params.push("void* ret".to_string());
            }
            for (i, p) in ext.params.iter().enumerate() {
                let c_ty = self.c_type_from_ast(&p.ty);
                if is_struct(&p.ty) {
                    params.push(format!("void* a{}", i));
                    args.push(format!("*({}*)a{}", c_ty, i));
                } else {
                    params.push(format!("{} a{}", c_ty, i));
                    args.push(format!("a{}", i));
                }
            }
            let call = format!("{}({})", ext.pledge_name, args.join(", "));
            let c_ret = self.c_type_from_ast(&ext.ret_ty);
            let (ret, body) = if is_struct(&ext.ret_ty) {
                ("void".to_string(), format!("*({}*)ret = {};", c_ret, call))
            } else if matches!(ext.ret_ty, ast::Type::Void) {
                (c_ret, format!("{};", call))
            } else {
                (c_ret, format!("return {};", call))
            };
            let params = if params.is_empty() { "void".to_string() } else { params.join(", ") };
            wln!(self, "{} __c_wrap_{}({}) {{ {} }}", ret, ext.pledge_name, params, body);
        }
        // C calls these: they supply the `__env` Fides functions take
        for target in &module.c_callbacks {
            let Some(func) = module.functions.get(target) else { continue };
            let c_ret = Self::c_ret_type(&func.ret_ty);
            let c_name = self.sanitize_c_name(target);
            let mut params = Vec::new();
            let mut args = vec!["NULL".to_string()];
            for (i, (_, ty)) in func.params.iter().skip(1).enumerate() {
                params.push(Self::c_param_decl(ty, &format!("a{}", i)));
                args.push(format!("a{}", i));
            }
            let call = format!("{}({});", c_name, args.join(", "));
            let body = if c_ret == "void" { call } else { format!("return {}", call) };
            wln!(self, "{} {}{}({}) {{ {} }}", c_ret, crate::ir::C_FN_PREFIX, c_name, params.join(", "), body);
        }
        wln!(self, "");
    }

    fn emit_main_wrapper(&mut self, module: &IrModule) {
        if module.functions.contains_key("main") {
            wln!(self, "// ─── C entry point ───");
            // Crash and stack overflow handlers: __p_install_crash_handlers
            wln!(self, "#ifdef _WIN32");
            wln!(self, "#include <windows.h>");
            wln!(self, "#endif");
            wln!(self, "void __p_install_crash_handlers(void);");
            // Windows: wrap main in a thread with 16MB stack to prevent stack overflow
            // when processing large files (the self-hosted compiler needs >1MB stack)
            wln!(self, "int real_main(int argc, char** argv) {{");
            wln!(self, "    __p_install_crash_handlers();");
            wln!(self, "    setvbuf(stdout, NULL, _IONBF, 0);");
            wln!(self, "    setvbuf(stderr, NULL, _IONBF, 0);");
            // On Windows, set stdout/stderr to binary mode so that printf
            // doesn't translate \n to \r\n. This ensures output matches
            // the interpreter exactly (important for strings containing \r\n
            // like HTTP responses, where text-mode would double the \r).
            wln!(self, "#ifdef _WIN32");
            wln!(self, "    _setmode(_fileno(stdout), _O_BINARY);");
            wln!(self, "    _setmode(_fileno(stderr), _O_BINARY);");
            wln!(self, "#endif");
            wln!(self, "    __p_argc = argc; __p_argv = argv;");
            // Register functions for p_thread_spawn lookup.
            // Skip internal/helper functions that are never spawned as threads
            // to avoid overflowing the registration table.
            wln!(self, "    // Register functions for p_thread_spawn lookup");
            for (name, _) in &module.functions {
                if name != "main" && !is_internal_function(name) {
                    let c_name = self.sanitize_c_name(name);
                    wln!(self, "    p_thread_register(\"{}\", (int64_t(*)()){});", name, c_name);
                }
            }
            wln!(self, "    int64_t result = main_entry(NULL);");
            wln!(self, "    return (int)result;");
            wln!(self, "}}");
            wln!(self, "");
            // Windows: just call real_main directly.
            // Stack size is set via PE header patching (build-selfhost.ps1).
            wln!(self, "#ifdef _WIN32");
            wln!(self, "int main(int argc, char** argv) {{ return real_main(argc, argv); }}");
            wln!(self, "#else");
            wln!(self, "int main(int argc, char** argv) {{ return real_main(argc, argv); }}");
            wln!(self, "#endif");
            wln!(self, "");
        }
    }

    fn alloca_size(&self, ty: &IrType) -> u64 {
        let size = match ty {
            IrType::Struct(name) => self
                .struct_layouts
                .get(name)
                .map(|l| l.size)
                .unwrap_or(0),
            _ => ty.size(),
        };
        // Ensure at least 1 byte to avoid malloc(0) undefined behavior
        if size == 0 {
            8
        } else {
            size
        }
    }

    /// Checked integer arithmetic, one helper per type: the same meaning as
    /// the interpreter and the PE backend. A @wrapping function does not use
    /// add/sub/mul; dividing by zero panics everywhere.
    fn gen_arith_helpers(&mut self) {
        wln!(self, "#define P_OVF_ADD \"Integer overflow on addition\"");
        wln!(self, "#define P_OVF_SUB \"Integer overflow on subtraction\"");
        wln!(self, "#define P_OVF_MUL \"Integer overflow on multiplication\"");
        wln!(self, "#if (defined(__GNUC__) || defined(__clang__)) && !defined(__TINYC__)");
        wln!(self, "#define P_ARITH(T, N) \\");
        wln!(self, "static inline T p_add_##N(T a, T b) {{ T r; if (__builtin_add_overflow(a, b, &r)) p_panic(P_OVF_ADD); return r; }} \\");
        wln!(self, "static inline T p_sub_##N(T a, T b) {{ T r; if (__builtin_sub_overflow(a, b, &r)) p_panic(P_OVF_SUB); return r; }} \\");
        wln!(self, "static inline T p_mul_##N(T a, T b) {{ T r; if (__builtin_mul_overflow(a, b, &r)) p_panic(P_OVF_MUL); return r; }}");
        wln!(self, "P_ARITH(int8_t, i8) P_ARITH(int16_t, i16) P_ARITH(int32_t, i32) P_ARITH(int64_t, i64)");
        wln!(self, "P_ARITH(uint8_t, u8) P_ARITH(uint16_t, u16) P_ARITH(uint32_t, u32) P_ARITH(uint64_t, u64)");
        wln!(self, "#else");
        wln!(self, "#define P_NARROW(T, N, LO, HI) \\");
        wln!(self, "static inline T p_add_##N(T a, T b) {{ int64_t r = (int64_t)a + b; if (r < (LO) || r > (HI)) p_panic(P_OVF_ADD); return (T)r; }} \\");
        wln!(self, "static inline T p_sub_##N(T a, T b) {{ int64_t r = (int64_t)a - b; if (r < (LO) || r > (HI)) p_panic(P_OVF_SUB); return (T)r; }}");
        wln!(self, "#define P_NARROW_MUL(T, N, LO, HI) \\");
        wln!(self, "static inline T p_mul_##N(T a, T b) {{ int64_t r = (int64_t)a * b; if (r < (LO) || r > (HI)) p_panic(P_OVF_MUL); return (T)r; }}");
        wln!(self, "P_NARROW(int8_t, i8, -128, 127) P_NARROW_MUL(int8_t, i8, -128, 127)");
        wln!(self, "P_NARROW(int16_t, i16, -32768, 32767) P_NARROW_MUL(int16_t, i16, -32768, 32767)");
        wln!(self, "P_NARROW(int32_t, i32, -2147483648LL, 2147483647LL) P_NARROW_MUL(int32_t, i32, -2147483648LL, 2147483647LL)");
        wln!(self, "P_NARROW(uint8_t, u8, 0, 255) P_NARROW_MUL(uint8_t, u8, 0, 255)");
        wln!(self, "P_NARROW(uint16_t, u16, 0, 65535) P_NARROW_MUL(uint16_t, u16, 0, 65535)");
        wln!(self, "P_NARROW(uint32_t, u32, 0, 4294967295LL)");
        wln!(self, "#define P_WIDE \\");
        wln!(self, "static inline uint32_t p_mul_u32(uint32_t a, uint32_t b) {{ uint64_t r = (uint64_t)a * b; if (r > 4294967295ULL) p_panic(P_OVF_MUL); return (uint32_t)r; }} \\");
        wln!(self, "static inline int64_t p_add_i64(int64_t a, int64_t b) {{ int64_t r = (int64_t)((uint64_t)a + (uint64_t)b); if (((a ^ r) & (b ^ r)) < 0) p_panic(P_OVF_ADD); return r; }} \\");
        wln!(self, "static inline int64_t p_sub_i64(int64_t a, int64_t b) {{ int64_t r = (int64_t)((uint64_t)a - (uint64_t)b); if (((a ^ b) & (a ^ r)) < 0) p_panic(P_OVF_SUB); return r; }} \\");
        wln!(self, "static inline int64_t p_mul_i64(int64_t a, int64_t b) {{ int64_t r = (int64_t)((uint64_t)a * (uint64_t)b); if (a != 0 && ((a == -1 && b == INT64_MIN) || r / a != b)) p_panic(P_OVF_MUL); return r; }} \\");
        wln!(self, "static inline uint64_t p_add_u64(uint64_t a, uint64_t b) {{ uint64_t r = a + b; if (r < a) p_panic(P_OVF_ADD); return r; }} \\");
        wln!(self, "static inline uint64_t p_sub_u64(uint64_t a, uint64_t b) {{ if (b > a) p_panic(P_OVF_SUB); return a - b; }} \\");
        wln!(self, "static inline uint64_t p_mul_u64(uint64_t a, uint64_t b) {{ uint64_t r = a * b; if (a != 0 && r / a != b) p_panic(P_OVF_MUL); return r; }}");
        wln!(self, "P_WIDE");
        wln!(self, "#endif");
        wln!(self, "#define P_DIVS(T, N) \\");
        wln!(self, "static inline T p_div_##N(T a, T b) {{ if (b == 0) p_panic(\"Division by zero\"); if (b == -1) {{ if (a == (T)((uint64_t)1 << (sizeof(T) * 8 - 1))) p_panic(\"Integer overflow on division\"); return (T)(0 - (uint64_t)a); }} return (T)(a / b); }} \\");
        wln!(self, "static inline T p_wdiv_##N(T a, T b) {{ if (b == 0) p_panic(\"Division by zero\"); if (b == -1) return (T)(0 - (uint64_t)a); return (T)(a / b); }} \\");
        wln!(self, "static inline T p_mod_##N(T a, T b) {{ if (b == 0) p_panic(\"Modulo by zero\"); if (b == -1) return 0; return (T)(a % b); }}");
        wln!(self, "#define P_DIVU(T, N) \\");
        wln!(self, "static inline T p_div_##N(T a, T b) {{ if (b == 0) p_panic(\"Division by zero\"); return (T)(a / b); }} \\");
        wln!(self, "static inline T p_wdiv_##N(T a, T b) {{ return p_div_##N(a, b); }} \\");
        wln!(self, "static inline T p_mod_##N(T a, T b) {{ if (b == 0) p_panic(\"Modulo by zero\"); return (T)(a % b); }}");
        wln!(self, "P_DIVS(int8_t, i8) P_DIVS(int16_t, i16) P_DIVS(int32_t, i32) P_DIVS(int64_t, i64)");
        wln!(self, "P_DIVU(uint8_t, u8) P_DIVU(uint16_t, u16) P_DIVU(uint32_t, u32) P_DIVU(uint64_t, u64)");
    }

    fn gen_function(&mut self, name: &str, func: &IrFunction) {
        self.unchecked = crate::pe::unchecked_ops(func);
        self.value_names.clear();
        self.temp_counter = 0;
        self.label_counter = 0;

        // Rename functions that conflict with C keywords or C runtime names
        let c_name = self.sanitize_c_name(name);

        // Register params
        for (id, _) in &func.params {
            self.value_names.insert(id.0, format!("v{}", id.0));
        }

        let ret_ty = if name == "main" {
            "int64_t".to_string()
        } else {
            Self::c_ret_type(&func.ret_ty)
        };

        // Track whether the C return type is void, so that `Return { value:
        // None }` (which appears in void IR functions, struct-returning
        // functions using the out-param convention, and dead blocks) emits the
        // correct C statement.
        self.cur_fn_c_ret_is_void = ret_ty == "void";
        self.cur_fn_c_ret_type = ret_ty.clone();

        let func_name = c_name;

        let params: Vec<String> = func
            .params
            .iter()
            .map(|(id, ty)| Self::c_param_decl(ty, &format!("v{}", id.0)))
            .collect();

        wln!(self, "{} {}({}) {{", ret_ty, func_name, params.join(", "));

        // Core's hottest Vec functions: a few C statements instead of the
        // lowered Fides body (much faster in the -O0 self-hosted build).
        if let Some(body) = fast_core_vec_body(name, func, &ret_ty) {
            for line in body {
                self.out.push_str(&line);
                self.out.push('\n');
            }
            wln!(self, "}");
            wln!(self, "");
            return;
        }

        // Declare all SSA values as local variables (skip void/never and params),
        // in id order so the output does not depend on HashMap order.
        let mut values: Vec<_> = func.values.iter().collect();
        values.sort_by_key(|(id, _)| **id);
        for (id, meta) in values {
            if !func.params.iter().any(|(pid, _)| pid == id) {
                match meta.ty {
                    IrType::Void | IrType::Never => {
                        // Skip void variables — use placeholder
                        wln!(self, "    int64_t v{} = 0; /* placeholder for void */", id.0);
                    }
                    _ => {
                        let ty = Self::c_type(&meta.ty);
                        // Zero-initialize to prevent uninitialized variable bugs
                        // when code paths skip the assignment (e.g. conditional branches)
                        wln!(self, "    {} v{} = 0;", ty, id.0);
                    }
                }
                self.value_names.insert(id.0, format!("v{}", id.0));
            }
        }

        // Prologue alloca pre-pass: bind one stack slot per Inst::Alloca at
        // function entry. An alloca emitted inside a loop block burns fresh
        // stack on every iteration — alloca memory is only reclaimed at
        // function return — so high-trip-count loops overflow the native
        // stack. The slot is reused across iterations; the zero-init memset
        // stays at the instruction's own site so each iteration still sees
        // cleared storage.
        for block in &func.blocks {
            for &inst_id in &block.instructions {
                if let Some(Inst::Alloca { ty, .. }) = func.instructions.get(&inst_id) {
                    let size = self.alloca_size(ty);
                    wln!(self, "    v{} = alloca({});", inst_id.0, size);
                }
            }
        }

        // Generate blocks
        self.c_line_last = 0;
        for (i, block) in func.blocks.iter().enumerate() {
            if i > 0 {
                wln!(self, "  bb{}:", block.id.0);
            }
            for &inst_id in &block.instructions {
                if let Some(inst) = func.instructions.get(&inst_id) {
                    // --debug: the C for this instruction stands for the .fd
                    // line in its IR metadata; one directive per change.
                    if let Some(f) = self.line_file.clone() {
                        if let Some(line) = func.values.get(&inst_id).and_then(|m| m.source_line) {
                            if line != self.c_line_last {
                                wln!(self, "#line {} \"{}\"", line, f);
                                self.c_line_last = line;
                            }
                        }
                    }
                    self.gen_inst(inst, inst_id, func);
                }
            }
        }

        // Default return for functions that fall through without explicit return
        if self.cur_fn_c_ret_is_void {
            wln!(self, "    return;");
        } else {
            wln!(self, "    return 0;");
        }
        wln!(self, "}");
        if self.line_file.is_some() {
            // Whatever follows is generated code again, not .fd source —
            // point the directives back at the generator's own name so
            // runtime helpers don't show up as user lines.
            wln!(self, "#line 1 \"fidesc-cgen\"");
        }
        wln!(self, "");
    }

    fn gen_inst(&mut self, inst: &Inst, id: ValueId, func: &IrFunction) {
        let dst = self.val_name(id);
        match inst {
            Inst::ConstInt { value, ty: _ } => {
                wln!(self, "    {} = {}LL;", dst, value);
            }
            Inst::ConstFloat { bits, ty } => {
                // Use a union compound literal to reinterpret the IEEE 754
                // bits as a float — assigning the integer directly to a
                // double variable would convert it, not preserve the bits.
                let suffix = if *ty == IrType::F32 { "U" } else { "ULL" };
                let union_ty = if *ty == IrType::F32 { "float" } else { "double" };
                wln!(self, "    {} = ((union {{ uint{}_t u; {} f; }}){{ .u = {}{} }}).f;",
                    dst, if *ty == IrType::F32 { 32 } else { 64 }, union_ty, bits, suffix);
            }
            Inst::ConstBool { value } => {
                wln!(self, "    {} = {};", dst, if *value { "true" } else { "false" });
            }
            Inst::ConstStr { value } => {
                let const_name = self.string_consts.get(value).cloned().unwrap_or_else(|| {
                    // Fallback: inline string
                    let escaped = Self::escape_c_string(value);
                    format!("\"{}\"", escaped)
                });
                wln!(self, "    {} = {};", dst, const_name);
            }
            Inst::ConstFnRef { name } if name.starts_with(crate::ir::C_FN_PREFIX) => {
                let target = self.sanitize_c_name(crate::ir::c_fn_target(name));
                wln!(self, "    {} = (int64_t){}{};", dst, crate::ir::C_FN_PREFIX, target);
            }
            Inst::ConstFnRef { name } => {
                // Function reference — emit the function name as a string for name-based lookup
                let const_name = self.string_consts.get(name).cloned().unwrap_or_else(|| {
                    let escaped = Self::escape_c_string(name);
                    format!("\"{}\"", escaped)
                });
                wln!(self, "    {} = (int64_t){};", dst, const_name);
            }
            Inst::ConstNull { .. } => {
                wln!(self, "    {} = NULL;", dst);
            }
            Inst::GlobalAddr { name, .. } => {
                // Take the address of the C global variable
                let cast = Self::int_ptr_cast(func.values.get(&id).map(|m| &m.ty))
                    .unwrap_or_else(|| "(int64_t)(intptr_t)".to_string());
                wln!(self, "    {} = {}&{};", dst, cast, Self::global_c_name(name));
            }
            Inst::BinOp { op, left, right, ty } => {
                let l_raw = self.val_name(*left);
                let r_raw = self.val_name(*right);
                // Cast pointer-typed operands to int64_t for arithmetic —
                // the IR treats opaque/generic values as integers, but C
                // doesn't allow arithmetic on void*.
                let l_ty = func.values.get(left).map(|m| &m.ty);
                let r_ty = func.values.get(right).map(|m| &m.ty);
                let is_ptr = |ty: Option<&IrType>| {
                    matches!(ty, Some(IrType::Ptr(_)) | Some(IrType::Opaque(_)) | Some(IrType::Generic(_, _)))
                };
                let l = if is_ptr(l_ty) { format!("(int64_t){}", l_raw) } else { l_raw };
                let r = if is_ptr(r_ty) { format!("(int64_t){}", r_raw) } else { r_raw };
                let cop = match op {
                    BinOp::Add => "+",
                    BinOp::Sub => "-",
                    BinOp::Mul => "*",
                    BinOp::Div => "/",
                    BinOp::Mod => "%",
                    BinOp::BitAnd => "&",
                    BinOp::BitOr => "|",
                    BinOp::BitXor => "^",
                    BinOp::Shl => "<<",
                    BinOp::Shr => ">>",
                    BinOp::Eq => "==",
                    BinOp::Neq => "!=",
                    BinOp::Lt => "<",
                    BinOp::LtEq => "<=",
                    BinOp::Gt => ">",
                    BinOp::GtEq => ">=",
                    BinOp::And => "&&",
                    BinOp::Or => "||",
                };
                // If the result type is a pointer/opaque, cast back from int64_t
                let result_is_ptr = is_ptr(Some(ty));
                // Float modulo: C doesn't support % on doubles, use fmod()
                let is_float_mod = matches!(op, BinOp::Mod) && matches!(ty, IrType::F64);
                // Integer arithmetic has one meaning (see gen_arith_helpers).
                let plain_operands = !is_ptr(l_ty) && !is_ptr(r_ty);
                let int_ty = if plain_operands { c_int_helper(ty) } else { None };
                let unsigned_cmp = matches!(op, BinOp::Lt | BinOp::LtEq | BinOp::Gt | BinOp::GtEq)
                    && (l_ty == Some(&IrType::U64) || r_ty == Some(&IrType::U64));
                if let (Some((n, t)), BinOp::Add | BinOp::Sub | BinOp::Mul | BinOp::Div | BinOp::Mod | BinOp::Shl | BinOp::Shr) = (int_ty, op) {
                    // A counted loop's increment cannot overflow (pe::unchecked_ops)
                    let wrapping = func.is_wrapping || self.unchecked.contains(&id.0);
                    match op {
                        BinOp::Add | BinOp::Sub | BinOp::Mul if wrapping => {
                            wln!(self, "    {} = ({})((uint64_t){} {} (uint64_t){});", dst, t, l, cop, r);
                        }
                        BinOp::Add => wln!(self, "    {} = p_add_{}({}, {});", dst, n, l, r),
                        BinOp::Sub => wln!(self, "    {} = p_sub_{}({}, {});", dst, n, l, r),
                        BinOp::Mul => wln!(self, "    {} = p_mul_{}({}, {});", dst, n, l, r),
                        BinOp::Div if wrapping => wln!(self, "    {} = p_wdiv_{}({}, {});", dst, n, l, r),
                        BinOp::Div => wln!(self, "    {} = p_div_{}({}, {});", dst, n, l, r),
                        BinOp::Mod => wln!(self, "    {} = p_mod_{}({}, {});", dst, n, l, r),
                        BinOp::Shl => wln!(self, "    {} = ({})((uint64_t){} << ({} & 63));", dst, t, l, r),
                        _ if n.starts_with('u') => wln!(self, "    {} = ({})((uint64_t){} >> ({} & 63));", dst, t, l, r),
                        _ => wln!(self, "    {} = ({})((int64_t){} >> ({} & 63));", dst, t, l, r),
                    }
                } else if unsigned_cmp {
                    wln!(self, "    {} = (uint64_t){} {} (uint64_t){};", dst, l, cop, r);
                } else if is_float_mod {
                    wln!(self, "    {} = fmod({}, {});", dst, l, r);
                } else if result_is_ptr {
                    wln!(self, "    {} = (void*)(intptr_t)({} {} {});", dst, l, cop, r);
                } else {
                    wln!(self, "    {} = {} {} {};", dst, l, cop, r);
                }
            }
            Inst::UnaryOp { op, operand, ty: _ } => {
                let o = self.val_name(*operand);
                let uop = match op {
                    UnaryOp::Neg => "-",
                    UnaryOp::Not => "!",
                    UnaryOp::BitNot => "~",
                };
                wln!(self, "    {} = {}{};", dst, uop, o);
            }
            Inst::Alloca { ty, .. } => {
                // The alloca() call itself was emitted once in the function
                // prologue (see gen_function's alloca pre-pass). Only the
                // zero-init runs here so each loop iteration still sees
                // cleared storage while the stack grows once per call.
                let size = self.alloca_size(ty);
                wln!(self, "    memset({}, 0, {});", dst, size);
            }
            Inst::Load { ptr, ty } => {
                let p = self.val_name(*ptr);
                match ty {
                    IrType::Opaque(_) | IrType::Generic(_, _) => {
                        wln!(self, "    {} = *(void**){};", dst, p);
                    }
                    _ => {
                        let ct = Self::c_type(ty);
                        wln!(self, "    {} = *({}*){};", dst, ct, p);
                    }
                }
            }
            Inst::Store { ptr, value, store_ty: explicit_store_ty } => {
                let p = self.val_name(*ptr);
                let v = self.val_name(*value);
                // Type-aware store: use the pointer's pointee type (if
                // available) to determine the store size.  This is critical
                // for correctness — a BinOp may produce an int64_t result
                // even when the operands are int32_t, and storing 8 bytes
                // into a 4-byte field would corrupt adjacent data.
                // Falls back to the value's type if the pointer type is
                // unknown (e.g. opaque pointers).
                let ptr_ty = func.values.get(ptr).and_then(|m| match &m.ty {
                    IrType::Ptr(inner) => Some(inner.as_ref().clone()),
                    _ => None,
                });
                let val_ty = func.values.get(value).map(|m| m.ty.clone());
                // Prefer the explicit store_ty (from the instruction), then
                // the pointer's pointee type, then the value type.
                let store_ty = explicit_store_ty.clone()
                    .or(ptr_ty)
                    .or(val_ty)
                    .unwrap_or(IrType::I64);
                match &store_ty {
                    IrType::Ptr(_) | IrType::Opaque(_) | IrType::Generic(_, _) => {
                        wln!(self, "    *(void**){} = (void*){};", p, v);
                    }
                    IrType::F64 => {
                        wln!(self, "    *(double*){} = {};", p, v);
                    }
                    IrType::F32 => {
                        wln!(self, "    *(float*){} = {};", p, v);
                    }
                    IrType::Bool => {
                        wln!(self, "    *(bool*){} = {};", p, v);
                    }
                    IrType::I8 => {
                        wln!(self, "    *(int8_t*){} = (int8_t){};", p, v);
                    }
                    IrType::I16 => {
                        wln!(self, "    *(int16_t*){} = (int16_t){};", p, v);
                    }
                    IrType::I32 => {
                        wln!(self, "    *(int32_t*){} = (int32_t){};", p, v);
                    }
                    IrType::U8 => {
                        wln!(self, "    *(uint8_t*){} = (uint8_t){};", p, v);
                    }
                    IrType::U16 => {
                        wln!(self, "    *(uint16_t*){} = (uint16_t){};", p, v);
                    }
                    IrType::U32 => {
                        wln!(self, "    *(uint32_t*){} = (uint32_t){};", p, v);
                    }
                    IrType::U64 => {
                        wln!(self, "    *(uint64_t*){} = (uint64_t){};", p, v);
                    }
                    IrType::Struct(name) => {
                        // Struct store: copy the full struct content, not just
                        // 8 bytes. The value is a pointer to the struct (structs
                        // are passed by pointer in Fides). Use memcpy to copy
                        // the struct's full size from the source pointer.
                        let size = self.struct_layouts.get(name).map(|l| l.size).unwrap_or(8);
                        wln!(self, "    memcpy({}, {}, {});", p, v, size);
                    }
                    _ => {
                        // I64, Void, Never, Array — store as int64_t
                        wln!(self, "    *(int64_t*){} = (int64_t){};", p, v);
                    }
                }
            }
            Inst::StructCopy { dst, src, ty } => {
                let d = self.val_name(*dst);
                let s = self.val_name(*src);
                let size = match ty {
                    IrType::Struct(name) => {
                        self.struct_layouts.get(name).map(|l| l.size).unwrap_or(8)
                    }
                    _ => ty.size(),
                };
                wln!(self, "    memcpy({}, {}, {});", d, s, size);
            }
            Inst::GetFieldPtr { struct_ptr, field_index, .. } => {
                let s = self.val_name(*struct_ptr);
                // Look up the actual field offset from the struct layout.
                // The struct type is inferred from the pointer's IR type.
                // Falls back to field_index * 8 if the struct can't be
                // determined (e.g. opaque pointers to unknown structs).
                let offset = func.values.get(struct_ptr)
                    .and_then(|m| match &m.ty {
                        IrType::Ptr(inner) => Some(inner.as_ref().clone()),
                        _ => None,
                    })
                    .and_then(|pt| match pt {
                        IrType::Struct(name) => {
                            self.struct_layouts.get(&name).and_then(|layout| {
                                layout.fields.get(*field_index as usize).map(|(_, _, off)| *off as u64)
                            })
                        }
                        _ => None,
                    })
                    .unwrap_or((*field_index as u64) * 8);
                wln!(self, "    {} = (char*){} + {};", dst, s, offset);
            }
            Inst::GetElemPtr { array_ptr, index, elem_ty, .. } => {
                let a = self.val_name(*array_ptr);
                let i = self.val_name(*index);
                let size = elem_ty.size();
                wln!(self, "    {} = (char*){} + ({} * {});", dst, a, i, size);
            }
            Inst::Jump { target } => {
                wln!(self, "    goto bb{};", target.0);
            }
            Inst::Branch { cond, then, else_ } => {
                let c = self.val_name(*cond);
                wln!(self, "    if ({}) goto bb{};", c, then.0);
                wln!(self, "    else goto bb{};", else_.0);
            }
            Inst::Return { value } => {
                match value {
                    Some(v) => {
                        // If the C function returns void, discard the value
                        if self.cur_fn_c_ret_is_void {
                            wln!(self, "    return;");
                        } else {
                            let vn = self.val_name(*v);
                            let val_ty = func.values.get(v).map(|m| m.ty.clone());
                            let ret = &self.cur_fn_c_ret_type;
                            // Cast the return value if its IR type doesn't match
                            // the C return type (e.g. returning a pointer from an
                            // int64_t function, or an integer from a pointer
                            // function).
                            let val_is_ptr = matches!(val_ty, Some(IrType::Ptr(_)) | Some(IrType::Opaque(_)) | Some(IrType::Generic(_, _)));
                            let ret_is_ptr = ret == "void*" || ret.starts_with("struct ");
                            let expr = match (val_is_ptr, ret_is_ptr) {
                                (true, false) => format!("({}){}", ret, vn),
                                (false, true) => format!("(void*){}", vn),
                                _ => vn,
                            };
                            wln!(self, "    return {};", expr);
                        }
                    }
                    None => {
                        if self.cur_fn_c_ret_is_void {
                            wln!(self, "    return;");
                        } else {
                            // Return { value: None } in a non-void C function.
                            // This only happens in dead/unreachable blocks
                            // (the real returns have `value: Some(..)`), so
                            // emit a safe default value.
                            wln!(self, "    return 0;");
                        }
                    }
                }
            }
            Inst::Unreachable => {
                wln!(self, "    abort();");
            }
            Inst::Call { func: fname, args, ret_ty, .. } => {
                // Special-case: print is polymorphic — dispatch based on arg type
                if fname == "print" && !args.is_empty() {
                    let arg_val = args[0];
                    let arg_ty = func.values.get(&arg_val).map(|m| &m.ty);
                    let arg_str = self.val_name(arg_val);
                    match arg_ty {
                        Some(IrType::Opaque(name)) if name == "any" => {
                            wln!(self, "    p_print_int((int64_t){});", arg_str);
                        }
                        Some(IrType::Generic(name, _)) if name == "Vec" => {
                            // Phase 10B: Vec is now a Fides type — call Vec_to_str
                            wln!(self, "    {{ char* _s = (char*)Vec_to_str(0, (int64_t){}); p_print_str(_s); }}", arg_str);
                        }
                        Some(IrType::Opaque(name)) if name == "Vec" => {
                            wln!(self, "    {{ char* _s = (char*)Vec_to_str(0, (int64_t){}); p_print_str(_s); }}", arg_str);
                        }
                        Some(IrType::Generic(name, _)) if name == "HashMap" => {
                            wln!(self, "    {{ char* _s = p_to_str_map((PMap*){}); p_print_str(_s); free(_s); }}", arg_str);
                        }
                        Some(IrType::Opaque(name)) if name == "HashMap" => {
                            wln!(self, "    {{ char* _s = p_to_str_map((PMap*){}); p_print_str(_s); free(_s); }}", arg_str);
                        }
                        Some(IrType::Opaque(name)) if name == "Tensor" => {
                            wln!(self, "    {{ char* _s = p_tensor_to_str((PTensor*){}); p_print_str(_s); free(_s); }}", arg_str);
                        }
                        Some(IrType::Generic(_, _)) => {
                            wln!(self, "    p_print_int((int64_t){});", arg_str);
                        }
                        Some(IrType::Ptr(_)) | Some(IrType::Opaque(_)) => {
                            wln!(self, "    p_print_str({});", arg_str);
                        }
                        Some(IrType::F64) => {
                            wln!(self, "    p_print_float({});", arg_str);
                        }
                        Some(IrType::Bool) => {
                            wln!(self, "    p_print_bool({});", arg_str);
                        }
                        _ => {
                            wln!(self, "    p_print_int((int64_t){});", arg_str);
                        }
                    }
                    // Note: print does NOT add a newline — println does that.
                    wln!(self, "    {} = 0;", dst);
                    return;
                }
                // Special-case: println is polymorphic — dispatch based on arg type
                // println has 2 args: (ctx, value) — we dispatch on the value
                if fname == "println" && args.len() >= 2 {
                    let arg_val = args[1];
                    let arg_ty = func.values.get(&arg_val).map(|m| &m.ty);
                    let arg_str = self.val_name(arg_val);
                    match arg_ty {
                        Some(IrType::Opaque(name)) if name == "any" => {
                            wln!(self, "    p_print_int((int64_t){});", arg_str);
                        }
                        Some(IrType::Generic(name, _)) if name == "Vec" => {
                            // Phase 10B: Vec is now a Fides type — call Vec_to_str
                            wln!(self, "    {{ char* _s = (char*)Vec_to_str(0, (int64_t){}); p_print_str(_s); }}", arg_str);
                        }
                        Some(IrType::Opaque(name)) if name == "Vec" => {
                            wln!(self, "    {{ char* _s = (char*)Vec_to_str(0, (int64_t){}); p_print_str(_s); }}", arg_str);
                        }
                        Some(IrType::Generic(name, _)) if name == "HashMap" => {
                            wln!(self, "    {{ char* _s = p_to_str_map((PMap*){}); p_print_str(_s); free(_s); }}", arg_str);
                        }
                        Some(IrType::Opaque(name)) if name == "HashMap" => {
                            wln!(self, "    {{ char* _s = p_to_str_map((PMap*){}); p_print_str(_s); free(_s); }}", arg_str);
                        }
                        Some(IrType::Opaque(name)) if name == "Tensor" => {
                            wln!(self, "    {{ char* _s = p_tensor_to_str((PTensor*){}); p_print_str(_s); free(_s); }}", arg_str);
                        }
                        Some(IrType::Generic(_, _)) => {
                            wln!(self, "    p_print_int((int64_t){});", arg_str);
                        }
                        Some(IrType::Ptr(_)) | Some(IrType::Opaque(_)) => {
                            wln!(self, "    p_print_str({});", arg_str);
                        }
                        Some(IrType::F64) => {
                            wln!(self, "    p_print_float({});", arg_str);
                        }
                        Some(IrType::Bool) => {
                            wln!(self, "    p_print_bool({});", arg_str);
                        }
                        _ => {
                            wln!(self, "    p_print_int((int64_t){});", arg_str);
                        }
                    }
                    wln!(self, "    p_print_newline();");
                    if !matches!(ret_ty, IrType::Void | IrType::Never) {
                        wln!(self, "    {} = 0;", dst);
                    }
                    return;
                }
                // Special-case: p_to_str is polymorphic — dispatch based on arg type
                // The frontend emits p_to_str for all types, but we need to call
                // the right variant (p_to_str, p_to_str_float, p_to_str_vec, p_to_str_map)
                if fname == "p_to_str" && !args.is_empty() {
                    let arg_val = args[0];
                    let arg_ty = func.values.get(&arg_val).map(|m| &m.ty);
                    let arg_str = self.val_name(arg_val);
                    // The destination is always a char* (void* in C),
                    // so cast the return to void* not int64_t.
                    match arg_ty {
                        Some(IrType::F64) | Some(IrType::F32) => {
                            wln!(self, "    {} = (void*)p_to_str_float({});", dst, arg_str);
                        }
                        Some(IrType::Generic(name, _)) if name == "Vec" => {
                            // Phase 10B: Vec is now a Fides type — call Vec_to_str
                            wln!(self, "    {} = (void*)Vec_to_str(0, (int64_t){});", dst, arg_str);
                        }
                        Some(IrType::Opaque(name)) if name == "Vec" => {
                            wln!(self, "    {} = (void*)Vec_to_str(0, (int64_t){});", dst, arg_str);
                        }
                        Some(IrType::Generic(name, _)) if name == "HashMap" => {
                            wln!(self, "    {} = (void*)p_to_str_map((PMap*){});", dst, arg_str);
                        }
                        Some(IrType::Opaque(name)) if name == "HashMap" => {
                            wln!(self, "    {} = (void*)p_to_str_map((PMap*){});", dst, arg_str);
                        }
                        Some(IrType::Opaque(name)) if name == "Tensor" => {
                            wln!(self, "    {} = (void*)p_tensor_to_str((PTensor*){});", dst, arg_str);
                        }
                        Some(IrType::Bool) => {
                            wln!(self, "    {} = (void*)p_to_str_bool({});", dst, arg_str);
                        }
                        Some(IrType::Ptr(_)) | Some(IrType::Opaque(_)) => {
                            wln!(self, "    {} = (void*)p_to_str_str((char*){});", dst, arg_str);
                        }
                        _ => {
                            wln!(self, "    {} = (void*)p_to_str((int64_t){});", dst, arg_str);
                        }
                    }
                    return;
                }
                // Special-case: p_socket_write is called with 2 args (fd, str) by stdlib
                // but the C implementation needs 3 args (fd, buf, len)
                if fname == "p_socket_write" && args.len() == 2 {
                    let arg0 = self.val_name(args[0]);
                    let arg1 = self.val_name(args[1]);
                    wln!(self, "    {} = p_socket_write_str({}, {});", dst, arg0, arg1);
                    return;
                }
                let c_fname = match fname.as_str() {
                    // In bounds: a counted loop proved it
                    "Vec_get" if self.unchecked.contains(&id.0) => "__p_vec_get_u".to_string(),
                    "Vec_set" if self.unchecked.contains(&id.0) => "__p_vec_set_u".to_string(),
                    "p_vec_get" if self.unchecked.contains(&id.0) => "__p_pvec_get_u".to_string(),
                    "p_vec_set" if self.unchecked.contains(&id.0) => "__p_pvec_set_u".to_string(),
                    _ => self.sanitize_c_name(fname),
                };
                // Look up the called function's parameter types so we can
                // cast arguments to the correct C type (e.g. the hidden
                // context pointer is passed as I64 0 but the parameter is
                // void*).
                // Check runtime function signatures first, then user functions.
                let param_types = self.fn_param_types.get(fname)
                    .or_else(|| self.user_fn_param_types.get(fname));
                let arg_strs: Vec<String> = args
                    .iter()
                    .enumerate()
                    .map(|(i, a)| {
                        let base = self.val_name(*a);
                        let arg_ty = func.values.get(a).map(|m| m.ty.clone()).unwrap_or(IrType::I64);
                        match param_types {
                            Some(pts) if i < pts.len() => {
                                Self::cast_arg(&base, &arg_ty, &pts[i])
                            }
                            _ => {
                                // No parameter type info for this arg position.
                                // For varargs functions (p_thread_spawn, p_executor_spawn),
                                // cast pointer-typed args to int64_t so they pass
                                // correctly through C varargs (va_arg(ap, int64_t)).
                                // Without this, void* values (Vec, HashMap, etc.)
                                // are misread by va_arg on some platforms.
                                // For other functions (e.g. FFI externs), pass as-is
                                // to avoid breaking pointer-parameter calls.
                                let is_varargs = fname == "p_thread_spawn" || fname == "p_executor_spawn" || fname == "p_co_async";
                                let is_rc_func = fname == "p_rc_incr" || fname == "p_rc_decr";
                                if (is_varargs || is_rc_func) && matches!(arg_ty, IrType::Ptr(_) | IrType::Opaque(_) | IrType::Generic(_, _)) {
                                    format!("(int64_t){}", base)
                                } else {
                                    base
                                }
                            }
                        }
                    })
                    .collect();
                let args_joined = arg_strs.join(", ");
                // Check the called function's actual C return type.
                // The IR ret_ty may say I64 but the function actually
                // returns void (e.g. println).  In that case, call the
                // function without assignment and set dst to 0.
                let callee_c_ret = self.fn_ret_types
                    .get(fname)
                    .map(|t| Self::c_ret_type(t))
                    .unwrap_or_else(|| Self::c_ret_type(ret_ty));
                if callee_c_ret == "void" {
                    wln!(self, "    {}({});", c_fname, args_joined);
                    if !matches!(ret_ty, IrType::Void | IrType::Never) {
                        wln!(self, "    {} = 0;", dst);
                    }
                } else {
                    match ret_ty {
                        IrType::Void | IrType::Never => {
                            wln!(self, "    {}({});", c_fname, args_joined);
                        }
                        _ => {
                            let dst_ty = func.values.get(&id).map(|m| &m.ty);
                            // Phase 10B: when destination is a pointer type but
                            // the callee returns int64_t (e.g. Fides Vec functions
                            // that return i64 but are typed as Opaque("Vec")),
                            // add a (void*) cast to satisfy C type checking.
                            let dst_is_ptr = matches!(dst_ty, Some(IrType::Ptr(_)) | Some(IrType::Opaque(_)) | Some(IrType::Generic(_, _)));
                            let callee_returns_int = callee_c_ret == "int64_t" || callee_c_ret == "int32_t" || callee_c_ret == "int16_t" || callee_c_ret == "int8_t";
                            // A float destination fed by an int- or pointer-returning
                            // callee holds the 8-byte word a generic container stored
                            // (Vec_get on a Vec<f64>): reinterpret the bits, as the
                            // self-hosted backend does, instead of converting them.
                            let callee_returns_word = callee_returns_int || callee_c_ret.ends_with('*');
                            let pun = match dst_ty {
                                Some(IrType::F64) if callee_returns_word => Some(("int64_t", "double", "d")),
                                Some(IrType::F32) if callee_returns_word => Some(("int32_t", "float", "f")),
                                _ => None,
                            };
                            if let Some((int_ty, float_ty, member)) = pun {
                                wln!(self, "    {} = ((union {{ {} i; {} {}; }}){{ .i = ({})(intptr_t){}({}) }}).{};",
                                    dst, int_ty, float_ty, member, int_ty, c_fname, args_joined, member);
                                return;
                            }
                            let cast = match dst_ty {
                                Some(IrType::Ptr(_)) | Some(IrType::Opaque(_)) | Some(IrType::Generic(_, _)) => {
                                    if dst_is_ptr && callee_returns_int {
                                        "(void*)".to_string()
                                    } else {
                                        "".to_string()
                                    }
                                }
                                Some(IrType::F64) => "(double)".to_string(),
                                Some(IrType::F32) => "(float)".to_string(),
                                Some(IrType::Bool) => "(bool)".to_string(),
                                _ => "(int64_t)".to_string(),
                            };
                            wln!(self, "    {} = {}{}({});", dst, cast, c_fname, args_joined);
                        }
                    }
                }
            }
            Inst::CallPtr { fn_ptr, args, ret_ty, has_env, .. } => {
                let fp = self.val_name(*fn_ptr);
                // Closures in Fides use string-based dispatch: the closure
                // struct's field 0 is a char* pointing to the function name.
                // We generate an inline if/else chain that compares the name
                // and calls the appropriate C function.
                let arg_strs: Vec<String> = args
                    .iter()
                    .map(|a| self.val_name(*a))
                    .collect();

                // Find candidate functions: user functions whose param count
                // matches args.len() + 1 (the +1 is for the ctx/env param)
                // AND whose return type matches the CallPtr's ret_ty.
                let expected_param_count = args.len() + 1;
                let mut candidates: Vec<&String> = self.fn_param_types
                    .iter()
                    .filter(|(name, pts)| {
                        self.user_functions.contains(*name)
                            && pts.len() == expected_param_count
                            && self.fn_ret_types.get(*name).map_or(false, |rt| {
                                // Match by C return type category (void vs non-void)
                                let c_rt = Self::c_ret_type(rt);
                                let c_expected = Self::c_ret_type(ret_ty);
                                c_rt == c_expected || (Self::is_word_c(&c_rt) && Self::is_word_c(&c_expected))
                            })
                    })
                    .map(|(name, _)| name)
                    .collect();
                candidates.sort(); // HashMap order: keep the output reproducible

                // Build the dispatch block — generate an if/else if chain
                // using a single string to avoid brace matching issues with
                // the wln! macro (which doesn't process {{ }} in the
                // single-argument form).
                let mut dispatch = String::new();
                dispatch.push_str("    {\n");
                dispatch.push_str(&format!("        if (!{}) abort();\n", fp));
                dispatch.push_str(&format!("        char* _fn_name = *(char**){};\n", fp));
                dispatch.push_str("        if (!_fn_name) abort();\n");
                let mut first = true;
                for &fname in &candidates {
                    let c_fname = self.sanitize_c_name(fname);
                    let param_types = self.fn_param_types.get(fname);
                    // Check the actual function's return type, not just the
                    // CallPtr's expected type. This prevents assigning void
                    // function results to a variable.
                    let fn_ret = self.fn_ret_types.get(fname).cloned().unwrap_or(ret_ty.clone());
                    // Build call args, casting each to the candidate function's
                    // parameter type.  The first param is always the ctx/env
                    // pointer (void*).
                    let mut call_args: Vec<String> = Vec::new();
                    // Arg 0: env pointer or 0
                    if *has_env {
                        call_args.push(format!("(void*){}", fp));
                    } else {
                        call_args.push("(void*)0".to_string());
                    }
                    // Args 1..N: the explicit CallPtr args, cast to match
                    // the candidate function's param types.
                    for (i, arg) in arg_strs.iter().enumerate() {
                        let param_idx = i + 1; // skip ctx param
                        let cast = param_types
                            .and_then(|pts| pts.get(param_idx))
                            .map(|pt| Self::c_type(pt))
                            .unwrap_or_else(|| "int64_t".to_string());
                        let arg_float = func.values.get(&args[i]).map_or(false, |m| m.ty.is_float());
                        if arg_float {
                            // A float stays one; this candidate may not take it
                            if cast == "double" || cast == "float" {
                                call_args.push(format!("({}){}", cast, arg));
                            } else if cast == "void*" || cast.starts_with("struct ") || cast.contains('[') {
                                call_args.push(format!("(void*)(intptr_t){}", arg));
                            } else {
                                call_args.push(format!("({}){}", cast, arg));
                            }
                        } else if cast == "void*" || cast.starts_with("struct ") {
                            call_args.push(format!("(void*){}", arg));
                        } else if cast == "double" {
                            call_args.push(format!("(double)(intptr_t){}", arg));
                        } else if cast == "float" {
                            call_args.push(format!("(float)(intptr_t){}", arg));
                        } else if cast == "bool" {
                            call_args.push(format!("(bool){}", arg));
                        } else if cast.contains('[') {
                            // Array types (e.g. int64_t[3]) — can't cast to array
                            // type in C. Pass as pointer instead.
                            call_args.push(format!("(void*){}", arg));
                        } else {
                            call_args.push(format!("({}){}", cast, arg));
                        }
                    }
                    let call_expr = format!("{}({})", c_fname, call_args.join(", "));
                    if first {
                        dispatch.push_str(&format!(
                            "        if (strcmp(_fn_name, \"{}\") == 0) {{\n",
                            fname
                        ));
                        first = false;
                    } else {
                        dispatch.push_str(&format!(
                            "        }} else if (strcmp(_fn_name, \"{}\") == 0) {{\n",
                            fname
                        ));
                    }
                    match &fn_ret {
                        IrType::Void | IrType::Never => {
                            dispatch.push_str(&format!("            {};\n", call_expr));
                        }
                        ty if Self::is_aggregate_ret(ty) => {
                            // Aggregate types are returned via output pointer
                            // in C, so the function returns void.
                            dispatch.push_str(&format!("            {};\n", call_expr));
                        }
                        _ => {
                            // A word of another type (a function value may only know i64)
                            dispatch.push_str(&format!("            {} = ({}){};\n", dst, Self::c_type(ret_ty), call_expr));
                        }
                    }
                }
                if first {
                    // No candidates found — this can happen if the closure
                    // targets a runtime function (not a user function).
                    // Fall back to a direct function pointer call with
                    // best-effort casting.  This is unsafe but matches the
                    // interpreter's behavior of calling through the pointer.
                    let args_cast: Vec<String> = args
                        .iter()
                        .map(|a| {
                            let base = self.val_name(*a);
                            format!("(void*){}", base)
                        })
                        .collect();
                    let args_joined = args_cast.join(", ");
                    // Pass env pointer as first arg
                    let full_args = if *has_env {
                        format!("(void*){}, {}", fp, args_joined)
                    } else {
                        args_joined
                    };
                    match ret_ty {
                        IrType::Void | IrType::Never => {
                            dispatch.push_str(&format!(
                                "        ((void(*)(void*)){})({});\n",
                                fp, full_args
                            ));
                        }
                        _ => {
                            dispatch.push_str(&format!(
                                "        {} = (int64_t)((int64_t(*)(void*)){})({});\n",
                                dst, fp, full_args
                            ));
                        }
                    }
                } else {
                    dispatch.push_str("        } else { abort(); }\n");
                }
                dispatch.push_str("    }\n");
                self.out.push_str(&dispatch);
            }
            Inst::MakeDyn { value, type_name, trait_name, .. } => {
                let val_str = self.val_name(*value);
                // Represent dyn as a malloc'd struct: { char* type_name; void* ptr; }
                // Use raw push_str to avoid {{ escaping in inline struct definition
                self.out.push_str(&format!("    {{ /* make dyn {} as {} */\n", type_name, trait_name));
                self.out.push_str("        struct { const char* type_name; void* ptr; }* _dyn = malloc(sizeof(*_dyn));\n");
                self.out.push_str(&format!("        _dyn->type_name = \"{}\";\n", type_name));
                self.out.push_str(&format!("        _dyn->ptr = (void*){};\n", val_str));
                self.out.push_str(&format!("        {} = (void*)_dyn;\n", dst));
                self.out.push_str("    }\n");
            }
            Inst::DynCall { trait_name, method, args, ret_ty, .. } => {
                let arg_strs: Vec<String> = args.iter().map(|a| self.val_name(*a)).collect();
                let void_ret = Self::c_ret_type(ret_ty) == "void";
                let mut dispatch = format!("    /* dyncall {}::{} */\n", trait_name, method);
                if !arg_strs.is_empty() {
                    let type_arg = &arg_strs[0];
                    let mut candidates: Vec<String> = self.user_functions.iter()
                        .filter(|name| name.ends_with(&format!("_{}", method)))
                        .cloned()
                        .collect();
                    candidates.sort(); // HashSet order: keep the output reproducible
                    // The first arg is a dyn object: { const char* type_name; void* ptr; }
                    dispatch.push_str(&format!("    {{ struct {{ const char* type_name; void* ptr; }}* _dyn = (void*){};\n", type_arg));
                    dispatch.push_str("    const char* _t = _dyn ? _dyn->type_name : \"\";\n");
                    dispatch.push_str("    void* _recv = _dyn ? _dyn->ptr : NULL;\n");
                    dispatch.push_str("    if (false) {}\n");
                    for cname in &candidates {
                        let type_name = cname.rsplitn(2, '_').nth(1).unwrap_or("");
                        // Pass NULL (ctx) + receiver + remaining args
                        let mut call_args = vec!["NULL".to_string(), "_recv".to_string()];
                        call_args.extend(arg_strs[1..].iter().cloned());
                        let call_args_str = call_args.join(", ");
                        if void_ret {
                            dispatch.push_str(&format!(
                                "    else if (strcmp(_t, \"{}\") == 0) {}({});\n",
                                type_name, cname, call_args_str
                            ));
                        } else {
                            dispatch.push_str(&format!(
                                "    else if (strcmp(_t, \"{}\") == 0) {} = {}({});\n",
                                type_name, dst, cname, call_args_str
                            ));
                        }
                    }
                    if !void_ret { dispatch.push_str("    else { abort(); }\n"); }
                    dispatch.push_str("    }\n");
                }
                self.out.push_str(&dispatch);
            }
            Inst::BitCast { value, from, to } => {
                let v = self.val_name(*value);
                // For int→int or float→float of same size, no cast needed.
                // For pointer→pointer, cast through void*.
                // For int→pointer or pointer→int, use appropriate cast.
                let from_is_ptr = matches!(from, IrType::Ptr(_) | IrType::Opaque(_) | IrType::Generic(_, _));
                let to_is_ptr = matches!(to, IrType::Ptr(_) | IrType::Opaque(_) | IrType::Generic(_, _));
                if from_is_ptr || to_is_ptr {
                    let declared = func.values.get(&id).map(|m| m.ty.clone()).unwrap_or_else(|| to.clone());
                    match Self::int_ptr_cast(Some(&declared)) {
                        Some(cast) => wln!(self, "    {} = {}{};", dst, cast, v),
                        None => wln!(self, "    {} = (void*){};", dst, v),
                    }
                } else {
                    wln!(self, "    {} = {};", dst, v);
                }
            }
            Inst::IntExtend { value, from: _, to: _ } => {
                let v = self.val_name(*value);
                wln!(self, "    {} = (int64_t){};", dst, v);
            }
            Inst::IntTrunc { value, from: _, to: _ } => {
                let v = self.val_name(*value);
                wln!(self, "    {} = (int32_t){};", dst, v);
            }
            Inst::IntToFloat { value, from: _, to: _ } => {
                let v = self.val_name(*value);
                wln!(self, "    {} = (double){};", dst, v);
            }
            Inst::FloatToInt { value, from: _, to: _ } => {
                let v = self.val_name(*value);
                wln!(self, "    {} = (int64_t){};", dst, v);
            }
            Inst::TryUnwrap { .. } => {
                wln!(self, "    // TryUnwrap not implemented in C backend");
            }
            Inst::Print { value, ty, .. } => {
                let v = self.val_name(*value);
                // Dispatch based on type — print does NOT add a newline
                match ty {
                    IrType::F64 => {
                        wln!(self, "    p_print_float({});", v);
                    }
                    IrType::Bool => {
                        wln!(self, "    p_print_bool({});", v);
                    }
                    IrType::Ptr(_) => {
                        wln!(self, "    p_print_str({});", v);
                    }
                    IrType::Generic(name, _) if name == "Vec" => {
                        // Phase 10B: Vec is now a raw i64 pointer — call Fides Vec_to_str
                        // Note: Vec_to_str returns arena-allocated string (via p_str_concat/p_malloc) — do NOT free
                        wln!(self, "    {{ char* _s = (char*)Vec_to_str(0, (int64_t){}); p_print_str(_s); }}", v);
                    }
                    IrType::Opaque(name) if name == "Vec" => {
                        // Phase 10B: Vec is now a raw i64 pointer — call Fides Vec_to_str
                        // Note: Vec_to_str returns arena-allocated string (via p_str_concat/p_malloc) — do NOT free
                        wln!(self, "    {{ char* _s = (char*)Vec_to_str(0, (int64_t){}); p_print_str(_s); }}", v);
                    }
                    IrType::Generic(name, _) if name == "HashMap" => {
                        // Phase 10B: HashMap is now a raw i64 pointer — call Fides HashMap_to_str
                        // Note: HashMap_to_str returns arena-allocated string — do NOT free
                        wln!(self, "    {{ char* _s = (char*)HashMap_to_str(0, (int64_t){}); p_print_str(_s); }}", v);
                    }
                    IrType::Opaque(name) if name == "String" => {
                        // Phase 10B: String from Vec_get is an i64 pointer — cast to char*
                        wln!(self, "    p_print_str((char*){});", v);
                    }
                    IrType::Opaque(name) if name == "Tensor" => {
                        wln!(self, "    {{ char* _s = p_tensor_to_str((void*){}); p_print_str(_s); free(_s); }}", v);
                    }
                    _ => {
                        wln!(self, "    p_print_int((int64_t){});", v);
                    }
                }
            }
            Inst::PersistLoad { default, .. } => {
                // Persistent load — just use the default value (no persistence in C backend)
                let d = self.val_name(*default);
                wln!(self, "    {} = {};", dst, d);
            }
            Inst::PersistSave { .. } => {
                // Persistent save — no-op in C backend
            }
            Inst::TxnBegin | Inst::TxnEnd => {
                // Transaction begin/end — no-op in C backend (rollback not supported)
            }
            Inst::UnsafeBegin | Inst::UnsafeEnd => {
                // Unsafe block markers — no-op in C backend
            }
            Inst::GradBegin { .. } => {
                // ML3: Enable gradient tracking — clear tape and grads, set mode on
                wln!(self, "    p_autograd_begin();");
            }
            Inst::GradEnd => {
                // ML3: Disable gradient tracking
                wln!(self, "    p_autograd_end();");
            }
            Inst::Backward { loss } => {
                // ML3: Run backward pass — walk tape in reverse, compute gradients
                // The loss value is ignored (seed is always 1.0), pass NULL
                let _ = loss;
                wln!(self, "    p_autograd_backward(NULL);");
            }
            Inst::Panic { message, .. } => {
                wln!(self, "    p_panic(\"{}\");", message);
            }
            Inst::Asm { template, ret_ty, .. } => {
                // C backend: emit asm as a comment — the interpreter treats asm as a no-op
                // (just prints to stderr), so emitting real __asm__ would cause mismatches
                // and potentially crash on privileged instructions (hlt, cli, sti).
                // For x86-64 target, we could emit __asm__ volatile for safe instructions,
                // but matching interpreter behavior (no-op) is more correct for testing.
                let escaped = template.replace("/*", "").replace("*/", "");
                wln!(self, "    /* asm: {} */", escaped);
                // If asm has a return value, assign 0 (matches interpreter behavior)
                if !matches!(ret_ty, IrType::Void) {
                    wln!(self, "    {} = 0LL;", dst);
                }
            }
            Inst::RegionBegin { name, is_gpu, .. } => {
                // Region begin — no-op in C backend for CPU regions.
                // GPU regions (ML1) emit a marker comment for tooling.
                if *is_gpu {
                    wln!(self, "    /* GPU region begin: {} */", name);
                }
            }
            Inst::RegionEnd { name, is_gpu, .. } => {
                // Region end — no-op in C backend for CPU regions.
                // GPU regions (ML1) would free GPU memory here.
                if *is_gpu {
                    wln!(self, "    /* GPU region end: {} (all GPU memory freed) */", name);
                }
            }
        }
    }

    fn emit_runtime_impl(&mut self) {
        wln!(self, "");
        wln!(self, "// ─── Runtime implementation ───");
        wln!(self, "");
        // Vec runtime
        wln!(self, "PVec* p_vec_new(void) {{");
        wln!(self, "    PVec* v = (PVec*)p_malloc(sizeof(PVec));");
        wln!(self, "    v->data = NULL; v->len = 0; v->cap = 0; v->code = 0; v->tid = 0;");
        wln!(self, "    return v;");
        wln!(self, "}}");
        wln!(self, "");
        wln!(self, "void p_vec_push(PVec* v, void* val) {{");
        wln!(self, "    if (!v) return;");
        wln!(self, "    if (v->len >= v->cap) {{");
        wln!(self, "        v->cap = v->cap == 0 ? 8 : v->cap * 2;");
        wln!(self, "        void** new_data = (void**)p_malloc(v->cap * (int64_t)sizeof(void*));");
        wln!(self, "        if (v->data && v->len > 0) {{ memcpy(new_data, v->data, v->len * sizeof(void*)); }}");
        wln!(self, "        v->data = new_data;");
        wln!(self, "    }}");
        wln!(self, "    v->data[v->len++] = val;");
        wln!(self, "}}");
        wln!(self, "");
        wln!(self, "void* p_vec_get(PVec* v, int64_t idx) {{");
        wln!(self, "    if (!v || idx < 0 || idx >= v->len) return NULL;");
        wln!(self, "    return P_VEC_AT(v, idx);");
        wln!(self, "}}");
        wln!(self, "");
        wln!(self, "void p_vec_set(PVec* v, int64_t idx, void* val) {{");
        wln!(self, "    if (!v || idx < 0 || idx >= v->len) return;");
        wln!(self, "    if (v->code) {{ __p_vec_st((int64_t*)v, idx, (int64_t)(intptr_t)val); return; }}");
        wln!(self, "    v->data[idx] = val;");
        wln!(self, "}}");
        wln!(self, "");
        wln!(self, "int64_t p_vec_len(PVec* v) {{ return v ? v->len : 0; }}");
        wln!(self, "bool p_vec_is_empty(PVec* v) {{ return v ? v->len == 0 : true; }}");
        wln!(self, "void p_vec_clear(PVec* v) {{ if (v) v->len = 0; }}");
        wln!(self, "int64_t p_vec_pop(PVec* v) {{");
        wln!(self, "    if (!v || v->len == 0) return 0;");
        wln!(self, "    v->len--;");
        wln!(self, "    return (int64_t)v->data[v->len];");
        wln!(self, "}}");
        wln!(self, "");
        // Map runtime (simple linear probe)
        wln!(self, "PMap* p_map_new(void) {{");
        wln!(self, "    PMap* m = (PMap*)p_malloc(sizeof(PMap));");
        wln!(self, "    m->keys = NULL; m->vals = NULL; m->len = 0; m->cap = 0;");
        wln!(self, "    return m;");
        wln!(self, "}}");
        wln!(self, "");
        wln!(self, "void p_map_insert(PMap* m, const char* key, int64_t val) {{");
        wln!(self, "    if (!m || !key) return;");
        wln!(self, "    for (int64_t i = 0; i < m->len; i++) {{");
        wln!(self, "        if (strcmp(m->keys[i], key) == 0) {{ m->vals[i] = val; return; }}");
        wln!(self, "    }}");
        wln!(self, "    if (m->len >= m->cap) {{");
        wln!(self, "        m->cap = m->cap == 0 ? 8 : m->cap * 2;");
        wln!(self, "        char** new_keys = (char**)p_malloc(m->cap * (int64_t)sizeof(char*));");
        wln!(self, "        int64_t* new_vals = (int64_t*)p_malloc(m->cap * (int64_t)sizeof(int64_t));");
        wln!(self, "        if (m->keys && m->len > 0) {{ memcpy(new_keys, m->keys, m->len * sizeof(char*)); memcpy(new_vals, m->vals, m->len * sizeof(int64_t)); }}");
        wln!(self, "        m->keys = new_keys;");
        wln!(self, "        m->vals = new_vals;");
        wln!(self, "    }}");
        wln!(self, "    {{ size_t klen = strlen(key); char* kcopy = (char*)p_malloc((int64_t)(klen + 1)); memcpy(kcopy, key, klen + 1); m->keys[m->len] = kcopy; }}");
        wln!(self, "    m->vals[m->len] = val;");
        wln!(self, "    m->len++;");
        wln!(self, "}}");
        wln!(self, "");
        wln!(self, "int64_t p_map_get(PMap* m, const char* key) {{");
        wln!(self, "    if (!m || !key) return 0;");
        wln!(self, "    for (int64_t i = 0; i < m->len; i++) {{");
        wln!(self, "        if (strcmp(m->keys[i], key) == 0) return m->vals[i];");
        wln!(self, "    }}");
        wln!(self, "    return 0;");
        wln!(self, "}}");
        wln!(self, "");
        wln!(self, "bool p_map_contains(PMap* m, const char* key) {{");
        wln!(self, "    if (!m || !key) return false;");
        wln!(self, "    for (int64_t i = 0; i < m->len; i++) {{");
        wln!(self, "        if (strcmp(m->keys[i], key) == 0) return true;");
        wln!(self, "    }}");
        wln!(self, "    return false;");
        wln!(self, "}}");
        wln!(self, "");
        wln!(self, "void p_map_remove(PMap* m, const char* key) {{");
        wln!(self, "    if (!m || !key) return;");
        wln!(self, "    for (int64_t i = 0; i < m->len; i++) {{");
        wln!(self, "        if (strcmp(m->keys[i], key) == 0) {{");
        wln!(self, "            free(m->keys[i]);");
        wln!(self, "            m->keys[i] = m->keys[m->len-1];");
        wln!(self, "            m->vals[i] = m->vals[m->len-1];");
        wln!(self, "            m->len--;");
        wln!(self, "            return;");
        wln!(self, "        }}");
        wln!(self, "    }}");
        wln!(self, "}}");
        wln!(self, "");
        wln!(self, "int64_t p_map_len(PMap* m) {{ return m ? m->len : 0; }}");
        wln!(self, "bool p_map_is_empty(PMap* m) {{ return m ? m->len == 0 : true; }}");
        wln!(self, "void p_map_clear(PMap* m) {{ if (m) m->len = 0; }}");
        wln!(self, "");
        wln!(self, "// Phase 10B: p_map_keys returns a Fides Vec (i64 pointer)");
        wln!(self, "int64_t p_map_keys(PMap* m) {{");
        wln!(self, "    PVec* v = p_vec_new();");
        wln!(self, "    for (int64_t i = 0; i < m->len; i++)");
        wln!(self, "        p_vec_push(v, (void*)m->keys[i]);");
        wln!(self, "    return (int64_t)v;");
        wln!(self, "}}");
        wln!(self, "");
        wln!(self, "int64_t p_map_values(PMap* m) {{");
        wln!(self, "    PVec* v = p_vec_new();");
        wln!(self, "    for (int64_t i = 0; i < m->len; i++) {{");
        wln!(self, "        p_vec_push(v, (void*)m->vals[i]);");
        wln!(self, "    }}");
        wln!(self, "    return (int64_t)v;");
        wln!(self, "}}");
        wln!(self, "");
        // Counted-string helpers (proposal 0004). Values of Fides type str
        // carry [P_STR_RC + owners][len] immediately before their bytes;
        // string literals carry the static form emitted above. Runtime
        // producers that return str must use this layout: core's Str_drop
        // and Str_dup rightly panic on a raw malloc block.
        wln!(self, "static char* __p_str_copy_n_c(const char* s, size_t n) {{");
        wln!(self, "    uint64_t* b = (uint64_t*)p_malloc((int64_t)(16 + n + 1));");
        wln!(self, "    if (!b) return NULL;");
        wln!(self, "    b[0] = 0x4649444500000000ULL + 1; /* P_STR_RC, one owner */");
        wln!(self, "    b[1] = (uint64_t)n;");
        wln!(self, "    char* out = (char*)(b + 2);");
        wln!(self, "    if (n) memcpy(out, s ? s : \"\", n);");
        wln!(self, "    out[n] = 0;");
        wln!(self, "    return out;");
        wln!(self, "}}");
        wln!(self, "static char* __p_str_copy_c(const char* s) {{");
        wln!(self, "    return __p_str_copy_n_c(s ? s : \"\", s ? strlen(s) : 0);");
        wln!(self, "}}");
        // A counted copy of a block the C library made, which is given back
        // here: the caller then owns the copy and may drop it.
        wln!(self, "static char* __p_str_own_libc_c(char* s) {{");
        wln!(self, "    if (!s) return NULL;");
        wln!(self, "    char* r = __p_str_copy_c(s);");
        wln!(self, "    (free)(s);");
        wln!(self, "    return r;");
        wln!(self, "}}");
        wln!(self, "");
        // __p_counted_string_patch: runtime-produced strings use the counted layout.
        wln!(self, "static char* p_str_own_c(char* s);");
        // String runtime
        wln!(self, "int64_t p_string_len(const char* s) {{ return s ? (int64_t)strlen(s) : 0; }}");
        wln!(self, "bool p_string_is_empty(const char* s) {{ return !s || s[0] == 0; }}");
        wln!(self, "");
        wln!(self, "static char* p_string_push_str__raw(const char* s, const char* other);");
        wln!(self, "char* p_string_push_str(const char* s, const char* other) {{ return __p_str_own_libc_c(p_string_push_str__raw(s, other)); }}");
        wln!(self, "static char* p_string_push_str__raw(const char* s, const char* other) {{");
        wln!(self, "    if (!s) s = \"\"; if (!other) other = \"\";");
        wln!(self, "    size_t len = strlen(s) + strlen(other);");
        wln!(self, "    char* result = (char*)malloc(len + 1);");
        wln!(self, "    strcpy(result, s);");
        wln!(self, "    strcat(result, other);");
        wln!(self, "    return result;");
        wln!(self, "}}");
        wln!(self, "");
        wln!(self, "static char* p_string_from__raw(const char* s);");
        wln!(self, "char* p_string_from(const char* s) {{ return __p_str_own_libc_c(p_string_from__raw(s)); }}");
        wln!(self, "static char* p_string_from__raw(const char* s) {{ return s ? strdup(s) : strdup(\"\"); }}");
        wln!(self, "");
        wln!(self, "static char* p_string_slice__raw(const char* s, int64_t start, int64_t end);");
        wln!(self, "char* p_string_slice(const char* s, int64_t start, int64_t end) {{ return __p_str_own_libc_c(p_string_slice__raw(s, start, end)); }}");
        wln!(self, "static char* p_string_slice__raw(const char* s, int64_t start, int64_t end) {{");
        wln!(self, "    if (!s) return strdup(\"\");");
        wln!(self, "    int64_t len = (int64_t)strlen(s);");
        wln!(self, "    if (start < 0) start = 0;");
        wln!(self, "    if (end > len) end = len;");
        wln!(self, "    if (start > end) start = end;");
        wln!(self, "    int64_t slen = end - start;");
        wln!(self, "    char* result = (char*)malloc(slen + 1);");
        wln!(self, "    memcpy(result, s + start, slen);");
        wln!(self, "    result[slen] = 0;");
        wln!(self, "    return result;");
        wln!(self, "}}");
        wln!(self, "");
        wln!(self, "char* p_to_str(int64_t val) {{");
        wln!(self, "    char tmp[32];");
        wln!(self, "    snprintf(tmp, sizeof tmp, \"%lld\", (long long)val);");
        wln!(self, "    return __p_str_copy_c(tmp);");
        wln!(self, "}}");
        wln!(self, "");
        // p_getenv, p_argv, p_read_line and p_read_stdin return NULL for an
        // unset name, an index out of range and the end of the input; the
        // compiler's own sources concatenate them (`"|cr" + p_getenv(..)`),
        // so either side may be NULL and reads as the empty string.
        wln!(self, "char* p_str_concat(const char* a, const char* b) {{");
        wln!(self, "    size_t la = a ? strlen(a) : 0, lb = b ? strlen(b) : 0;");
        wln!(self, "    if (la > SIZE_MAX - lb - 1) return __p_str_copy_c(\"\");");
        wln!(self, "    size_t len = la + lb;");
        wln!(self, "    uint64_t* h = (uint64_t*)p_malloc((int64_t)(16 + len + 1));");
        wln!(self, "    if (!h) return __p_str_copy_c(\"\");");
        wln!(self, "    h[0] = 0x4649444500000000ULL + 1; /* P_STR_RC, one owner */");
        wln!(self, "    h[1] = (uint64_t)len;");
        wln!(self, "    char* result = (char*)(h + 2);");
        wln!(self, "    if (la) memcpy(result, a, la);");
        wln!(self, "    if (lb) memcpy(result + la, b, lb);");
        wln!(self, "    result[len] = 0;");
        wln!(self, "    return result;");
        wln!(self, "}}");
        wln!(self, "");
        // Efficient join: calculates total length first, allocates once, copies.
        // p_str_own_c is defined below the renames; declare it here, the
        // joined text is given to it as a counted string the caller owns.
        wln!(self, "static char* p_str_own_c(char* s);");
        wln!(self, "char* p_str_join_n(PVec* parts) {{");
        wln!(self, "    size_t total = 1;");
        wln!(self, "    for (int64_t i = 0; i < parts->len; i++) {{");
        wln!(self, "        size_t pl = strlen((char*)parts->data[i]);");
        wln!(self, "        if (pl > SIZE_MAX - total) pl = SIZE_MAX - total; // Issue 25: overflow guard");
        wln!(self, "        total += pl;");
        wln!(self, "    }}");
        wln!(self, "    char* result = (char*)p_malloc((int64_t)total);");
        wln!(self, "    if (!result) {{ char* r = (char*)p_malloc(1); r[0] = 0; return p_str_own_c(r); }}");
        wln!(self, "    result[0] = 0;");
        wln!(self, "    for (int64_t i = 0; i < parts->len; i++) {{");
        wln!(self, "        strcat(result, (char*)parts->data[i]);");
        wln!(self, "    }}");
        wln!(self, "    return p_str_own_c(result);");
        wln!(self, "}}");
        wln!(self, "");
        // Mutable string builder — uses malloc (not arena) for efficient appending.
        // Avoids the quadratic memory blowup from p_str_concat in long sequences.
        wln!(self, "typedef struct {{ char* buf; int64_t len; int64_t cap; }} p_sb;");
        wln!(self, "void* p_sb_new(void) {{");
        wln!(self, "    p_sb* sb = (p_sb*)malloc(sizeof(p_sb));");
        wln!(self, "    sb->cap = 4096;");
        wln!(self, "    sb->len = 0;");
        wln!(self, "    sb->buf = (char*)malloc(sb->cap);");
        wln!(self, "    sb->buf[0] = 0;");
        wln!(self, "    return sb;");
        wln!(self, "}}");
        wln!(self, "void p_sb_append(void* vsb, const char* s) {{");
        wln!(self, "    p_sb* sb = (p_sb*)vsb;");
        wln!(self, "    size_t slen = strlen(s);");
        wln!(self, "    if (sb->len + (int64_t)slen + 1 > sb->cap) {{");
        wln!(self, "        while (sb->len + (int64_t)slen + 1 > sb->cap) sb->cap *= 2;");
        wln!(self, "        sb->buf = (char*)realloc(sb->buf, sb->cap);");
        wln!(self, "    }}");
        wln!(self, "    memcpy(sb->buf + sb->len, s, slen);");
        wln!(self, "    sb->len += (int64_t)slen;");
        wln!(self, "    sb->buf[sb->len] = 0;");
        wln!(self, "}}");
        wln!(self, "const char* p_sb_to_str(void* vsb) {{");
        wln!(self, "    p_sb* sb = (p_sb*)vsb;");
        wln!(self, "    return __p_str_copy_n_c(sb->buf, (size_t)sb->len);");
        wln!(self, "}}");
        wln!(self, "");
        // One write per print: stdout is unbuffered, and printf then writes each
        // byte on its own on Windows (a 2 MB string took 8 seconds).
        wln!(self, "void p_print(int64_t val) { char b[32]; int n = snprintf(b, sizeof b, \"%lld\", (long long)val); fwrite(b, 1, (size_t)n, stdout); }");
        wln!(self, "void p_print_str(const char* s) { fwrite(s, 1, strlen(s), stdout); }");
        wln!(self, "void p_eprint_str(const char* s) { fwrite(s, 1, strlen(s), stderr); fflush(stderr); }");
        wln!(self, "void p_flush_stdout(void) { fflush(stdout); }");
        wln!(self, "int64_t p_stdin_eof(void) { return (int64_t)feof(stdin); }");
        // A counted copy the caller owns and may drop, as fid's runtime
        // gives: the lowering types this result as str and drops it.
        wln!(self, "char* p_read_line(void) {");
        wln!(self, "    static char buf[65536];");
        wln!(self, "    if (fgets(buf, sizeof(buf), stdin) == NULL) return NULL;");
        wln!(self, "    size_t len = strlen(buf);");
        wln!(self, "    if (len > 0 && buf[len-1] == '\\n') buf[len-1] = '\\0';");
        wln!(self, "    return __p_str_copy_c(buf);");
        wln!(self, "}");
        wln!(self, "char* p_read_stdin(int64_t n) {");
        wln!(self, "    char* buf = (char*)(malloc)(n + 1);");
        wln!(self, "    if (!buf) return NULL;");
        wln!(self, "    int64_t read = 0;");
        wln!(self, "    while (read < n) {");
        wln!(self, "        int c = fgetc(stdin);");
        wln!(self, "        if (c == EOF) break;");
        wln!(self, "        buf[read] = (char)c;");
        wln!(self, "        read++;");
        wln!(self, "    }");
        wln!(self, "    buf[read] = '\\0';");
        wln!(self, "    return __p_str_own_libc_c(buf);");
        wln!(self, "}");
        wln!(self, "void p_print_int(int64_t val) { char b[32]; int n = snprintf(b, sizeof b, \"%lld\", (long long)val); fwrite(b, 1, (size_t)n, stdout); }");
        wln!(self, "void p_print_bool(bool val) { if (val) fwrite(\"true\", 1, 4, stdout); else fwrite(\"false\", 1, 5, stdout); }");
        wln!(self, "void p_print_float(double val) {{ char* _s = p_to_str_float(val); fwrite(_s, 1, strlen(_s), stdout); if (_s) p_free((uint64_t*)_s - 2); }}");
        wln!(self, "void p_print_newline(void) { fwrite(\"\\n\", 1, 1, stdout); }");
        wln!(self, "/* Crashes, stack overflow and panic traces. Nothing is recorded per call:");
        wln!(self, "   a trace walks the machine stack and names each frame that starts at a");
        wln!(self, "   Fides function; a stack overflow hits the OS guard page, and its handler");
        wln!(self, "   runs on reserved stack. */");
        wln!(self, "typedef struct {{ const void* addr; const char* name; }} __p_fn_entry;");
        wln!(self, "extern const __p_fn_entry __p_fns[];");
        wln!(self, "extern const int __p_fn_count;");
        wln!(self, "static __p_fn_entry* __p_fns_sorted = NULL;");
        wln!(self, "static int __p_fn_cmp(const void* a, const void* b) {{");
        wln!(self, "    uintptr_t x = (uintptr_t)((const __p_fn_entry*)a)->addr, y = (uintptr_t)((const __p_fn_entry*)b)->addr;");
        wln!(self, "    return x < y ? -1 : x > y;");
        wln!(self, "}}");
        wln!(self, "static const char* __p_fn_name(uintptr_t start) {{");
        wln!(self, "    if (!__p_fns_sorted) {{");
        wln!(self, "        __p_fns_sorted = (__p_fn_entry*)malloc(sizeof(__p_fn_entry) * (size_t)(__p_fn_count + 1));");
        wln!(self, "        if (!__p_fns_sorted) return NULL;");
        wln!(self, "        memcpy(__p_fns_sorted, __p_fns, sizeof(__p_fn_entry) * (size_t)__p_fn_count);");
        wln!(self, "        qsort(__p_fns_sorted, (size_t)__p_fn_count, sizeof(__p_fn_entry), __p_fn_cmp);");
        wln!(self, "    }}");
        wln!(self, "    int lo = 0, hi = __p_fn_count - 1;");
        wln!(self, "    while (lo <= hi) {{");
        wln!(self, "        int mid = (lo + hi) / 2;");
        wln!(self, "        uintptr_t a = (uintptr_t)__p_fns_sorted[mid].addr;");
        wln!(self, "        if (a == start) return __p_fns_sorted[mid].name;");
        wln!(self, "        if (a < start) lo = mid + 1; else hi = mid - 1;");
        wln!(self, "    }}");
        wln!(self, "    return NULL;");
        wln!(self, "}}");
        wln!(self, "#if defined(_WIN32) && (defined(_M_X64) || defined(__x86_64__)) && !defined(__TINYC__)");
        wln!(self, "#include <windows.h>");
        wln!(self, "/* Where the function of each frame starts, from the unwind tables. ctx: a");
        wln!(self, "   CONTEXT to start from (exact: its pc is the faulting one), or NULL. */");
        wln!(self, "static int __p_frames(void* ctx, int exact, uintptr_t* out, int max) {{");
        wln!(self, "    CONTEXT c;");
        wln!(self, "    if (ctx) c = *(CONTEXT*)ctx; else {{ RtlCaptureContext(&c); exact = 0; }}");
        wln!(self, "    int k = 0;");
        wln!(self, "    for (int i = 0; i < 256 && k < max && c.Rip; i++) {{");
        wln!(self, "        DWORD64 pc = (i == 0 && exact) ? c.Rip : c.Rip - 1;");
        wln!(self, "        DWORD64 base = 0; PVOID hd = NULL; DWORD64 est = 0;");
        wln!(self, "        PRUNTIME_FUNCTION rf = RtlLookupFunctionEntry(pc, &base, NULL);");
        wln!(self, "        if (!rf) {{ c.Rip = *(DWORD64*)c.Rsp; c.Rsp += 8; continue; }}");
        wln!(self, "        out[k++] = (uintptr_t)(base + rf->BeginAddress);");
        wln!(self, "        RtlVirtualUnwind(0, base, pc, rf, &c, &hd, &est, NULL);");
        wln!(self, "    }}");
        wln!(self, "    return k;");
        wln!(self, "}}");
        wln!(self, "#elif (defined(__GNUC__) || defined(__clang__)) && !defined(__TINYC__) && !defined(_WIN32)");
        wln!(self, "#include <unwind.h>");
        wln!(self, "typedef struct {{ uintptr_t* out; int n; int max; }} __p_unw;");
        wln!(self, "static _Unwind_Reason_Code __p_unw_step(struct _Unwind_Context* uc, void* arg) {{");
        wln!(self, "    __p_unw* u = (__p_unw*)arg;");
        wln!(self, "    if (u->n >= u->max) return _URC_END_OF_STACK;");
        wln!(self, "    uintptr_t s = (uintptr_t)_Unwind_GetRegionStart(uc);");
        wln!(self, "    if (s) u->out[u->n++] = s;");
        wln!(self, "    return _URC_NO_REASON;");
        wln!(self, "}}");
        wln!(self, "static int __p_frames(void* ctx, int exact, uintptr_t* out, int max) {{");
        wln!(self, "    (void)ctx; (void)exact;");
        wln!(self, "    __p_unw u = {{ out, 0, max }};");
        wln!(self, "    _Unwind_Backtrace(__p_unw_step, &u);");
        wln!(self, "    return u.n;");
        wln!(self, "}}");
        wln!(self, "#else");
        wln!(self, "static int __p_frames(void* ctx, int exact, uintptr_t* out, int max) {{ (void)ctx; (void)exact; (void)out; (void)max; return 0; }}");
        wln!(self, "#endif");
        wln!(self, "void __p_print_trace_ctx(void* ctx, int exact) {{");
        wln!(self, "    uintptr_t f[64];");
        wln!(self, "    const char* names[64];");
        wln!(self, "    int n = __p_frames(ctx, exact, f, 64), m = 0;");
        wln!(self, "    for (int i = 0; i < n; i++) {{");
        wln!(self, "        const char* name = __p_fn_name(f[i]);");
        wln!(self, "        if (name) names[m++] = name;");
        wln!(self, "    }}");
        wln!(self, "    if (m == 0) return;");
        wln!(self, "    fprintf(stderr, \"stack trace:\\n    → %s\\n\", names[0]);");
        wln!(self, "    for (int i = 1; i < m; ) {{");
        wln!(self, "        int j = i + 1;");
        wln!(self, "        while (j < m && strcmp(names[j], names[i]) == 0) j++;");
        wln!(self, "        if (j - i > 1) fprintf(stderr, \"    ↳ called from %s (%d times)\\n\", names[i], j - i);");
        wln!(self, "        else fprintf(stderr, \"    ↳ called from %s\\n\", names[i]);");
        wln!(self, "        i = j;");
        wln!(self, "    }}");
        wln!(self, "}}");
        wln!(self, "#ifdef _WIN32");
        wln!(self, "void __p_thread_guard_init(void) {{");
        wln!(self, "#if !defined(__TINYC__)");
        wln!(self, "    ULONG g = 64 * 1024;");
        wln!(self, "    SetThreadStackGuarantee(&g);");
        wln!(self, "#endif");
        wln!(self, "}}");
        wln!(self, "void __p_thread_guard_done(void) {{}}");
        wln!(self, "LONG WINAPI __p_crash_handler(PEXCEPTION_POINTERS ep) {{");
        wln!(self, "    DWORD code = ep->ExceptionRecord->ExceptionCode;");
        wln!(self, "    if (code == EXCEPTION_STACK_OVERFLOW) {{");
        wln!(self, "        fprintf(stderr, \"\\nStack overflow: the recursion is too deep\\n\");");
        wln!(self, "    }} else if (code == EXCEPTION_ACCESS_VIOLATION) {{");
        wln!(self, "        fprintf(stderr, \"\\n=== CRASH: 0x%lX ===\\n\", (unsigned long)code);");
        wln!(self, "        fprintf(stderr, \"Access violation at address 0x%llX\\n\", (unsigned long long)ep->ExceptionRecord->ExceptionInformation[1]);");
        wln!(self, "    }} else {{");
        wln!(self, "        return EXCEPTION_CONTINUE_SEARCH;");
        wln!(self, "    }}");
        wln!(self, "    __p_print_trace_ctx(ep->ContextRecord, 1);");
        wln!(self, "    fflush(stderr);");
        wln!(self, "    return EXCEPTION_CONTINUE_SEARCH;");
        wln!(self, "}}");
        wln!(self, "void __p_install_crash_handlers(void) {{");
        wln!(self, "    SetUnhandledExceptionFilter(__p_crash_handler);");
        wln!(self, "    __p_thread_guard_init();");
        wln!(self, "}}");
        wln!(self, "#else");
        wln!(self, "#include <signal.h>");
        wln!(self, "static P_THREAD_LOCAL char* __p_stack_top;");
        wln!(self, "static void __p_sig_handler(int sig, siginfo_t* si, void* uc) {{");
        wln!(self, "    (void)uc;");
        wln!(self, "    const char* name = sig == SIGSEGV ? \"SIGSEGV\" : sig == SIGBUS ? \"SIGBUS\" : sig == SIGABRT ? \"SIGABRT\" : sig == SIGFPE ? \"SIGFPE\" : \"UNKNOWN\";");
        wln!(self, "    char* a = (char*)si->si_addr;");
        wln!(self, "    if ((sig == SIGSEGV || sig == SIGBUS) && __p_stack_top && a < __p_stack_top && a >= __p_stack_top - (64 << 20))");
        wln!(self, "        fprintf(stderr, \"\\nStack overflow: the recursion is too deep\\n\");");
        wln!(self, "    else");
        wln!(self, "        fprintf(stderr, \"\\n=== CRASH: signal %d (%s) ===\\n\", sig, name);");
        wln!(self, "    __p_print_trace_ctx(NULL, 0);");
        wln!(self, "    fflush(stderr);");
        wln!(self, "    _exit(128 + sig);");
        wln!(self, "}}");
        wln!(self, "/* Each thread: a reserved stack for the handler, so it runs on overflow. */");
        wln!(self, "void __p_thread_guard_init(void) {{");
        wln!(self, "    char here;");
        wln!(self, "    __p_stack_top = &here;");
        wln!(self, "    stack_t ss;");
        wln!(self, "    memset(&ss, 0, sizeof ss);");
        wln!(self, "    ss.ss_sp = malloc(64 * 1024);");
        wln!(self, "    ss.ss_size = 64 * 1024;");
        wln!(self, "    if (ss.ss_sp) sigaltstack(&ss, NULL);");
        wln!(self, "}}");
        wln!(self, "void __p_thread_guard_done(void) {{");
        wln!(self, "    stack_t ss, old;");
        wln!(self, "    memset(&ss, 0, sizeof ss);");
        wln!(self, "    ss.ss_flags = SS_DISABLE;");
        wln!(self, "    if (sigaltstack(&ss, &old) == 0 && old.ss_sp) free(old.ss_sp);");
        wln!(self, "}}");
        wln!(self, "void __p_install_crash_handlers(void) {{");
        wln!(self, "    struct sigaction sa;");
        wln!(self, "    memset(&sa, 0, sizeof sa);");
        wln!(self, "    sa.sa_sigaction = __p_sig_handler;");
        wln!(self, "    sa.sa_flags = SA_SIGINFO | SA_ONSTACK;");
        wln!(self, "    sigemptyset(&sa.sa_mask);");
        wln!(self, "    sigaction(SIGSEGV, &sa, NULL);");
        wln!(self, "    sigaction(SIGBUS, &sa, NULL);");
        wln!(self, "    sigaction(SIGABRT, &sa, NULL);");
        wln!(self, "    sigaction(SIGFPE, &sa, NULL);");
        wln!(self, "    __p_thread_guard_init();");
        wln!(self, "}}");
        wln!(self, "#endif");
        wln!(self, "void p_panic(const char* msg) {{");
        wln!(self, "    fprintf(stderr, \"Panic: %s\\n\", msg);");
        wln!(self, "    __p_print_trace_ctx(NULL, 0);");
        wln!(self, "    fflush(stdout);");
        wln!(self, "    exit(1);");
        wln!(self, "}}");
        // Chunk-based arena: linked list of fixed-size blocks.
        // New chunks are added to the chain when the current chunk is full.
        // This NEVER invalidates existing pointers (unlike realloc-based growth).
        // p_arena_save/restore work by tracking the chunk index + offset.
        wln!(self, "#define __P_ARENA_CHUNK_SIZE (4*1024*1024)");
        wln!(self, "typedef struct __p_arena_chunk { char* base; char* ptr; char* end; struct __p_arena_chunk* next; } __p_arena_chunk;");
        wln!(self, "static P_THREAD_LOCAL __p_arena_chunk* __p_arena_head = NULL;");
        wln!(self, "static P_THREAD_LOCAL __p_arena_chunk* __p_arena_cur = NULL;");
        wln!(self, "static void __p_gc_chunk_add(__p_arena_chunk* c);");
        wln!(self, "static int __p_gc_on; /* 0: P_GC is not read yet, 1: off, 2: on */");
        // The allocator family up to p_strdup_p is written before the
        // malloc/calloc/free renames below, so its own calls reach the C
        // library. A build that splits the generated C into units (`fid
        // split-c`, scripts/build-selfhost.sh) moves every #define into the
        // one header all units include, and the renames then cover this
        // family too: __p_arena_new_chunk's malloc became p_malloc, which
        // asked it for a chunk again at the first allocation (stack overflow
        // at start), and every block over 1 MB recursed the same way. The
        // parenthesised name is never expanded as a function-like macro.
        wln!(self, "static __p_arena_chunk* __p_arena_new_chunk(void) {");
        wln!(self, "    __p_arena_chunk* c = (__p_arena_chunk*)(malloc)(sizeof(__p_arena_chunk));");
        wln!(self, "    if (!c) return NULL;");
        wln!(self, "    c->base = (char*)(malloc)(__P_ARENA_CHUNK_SIZE);");
        wln!(self, "    if (!c->base) { (free)(c); return NULL; }");
        wln!(self, "    c->ptr = c->base;");
        wln!(self, "    c->end = c->base + __P_ARENA_CHUNK_SIZE;");
        wln!(self, "    c->next = NULL;");
        wln!(self, "    if (__p_gc_on == 2) __p_gc_chunk_add(c);");
        wln!(self, "    return c;");
        wln!(self, "}");
        // Blocks: an 8-byte header (P_BLOCK_MAGIC | size class) and the payload.
        // Classes are powers of two up to 1 MB and three quarters of them
        // (class 2k and 2k - 1 for 2^k bytes), refilled from the arena and
        // reused through per-thread free lists; larger blocks go to malloc.
        // p_free turns the header into P_BLOCK_FREED | class and panics on
        // anything else. A reused block is zeroed, as fresh memory is.
        wln!(self, "#define P_BLOCK_MAGIC 0xF1DE5A0000000000ULL");
        wln!(self, "#define P_BLOCK_FREED 0xF1DE5B0000000000ULL");
        wln!(self, "#define P_CLASS_LARGE 63");
        wln!(self, "static P_THREAD_LOCAL uint64_t* __p_free_lists[41];");
        for line in ARENA_COLLECTOR.lines() {
            self.out.push_str(line);
            self.out.push('\n');
        }
        wln!(self, "void* p_malloc(int64_t size) {");
        wln!(self, "    if (size < 0) { fprintf(stderr, \"p_malloc: negative size %lld\\n\", (long long)size); abort(); }");
        wln!(self, "    if (!__p_gc_on) __p_gc_init();");
        wln!(self, "    if (__p_gc_on == 2) { __p_gc_since += (uint64_t)size + 8; if (__p_gc_since >= __p_gc_threshold) __p_gc_collect(); }");
        wln!(self, "    size_t total = (size_t)size + 8;");
        wln!(self, "    if (total > ((size_t)1 << 20)) {");
        wln!(self, "        uint64_t* big = __p_gc_on == 2 ? __p_gc_large_alloc(total + 8) : (uint64_t*)(calloc)(1, total + 8);");
        wln!(self, "        if (!big) { fprintf(stderr, \"p_malloc: OOM allocating %zu bytes\\n\", total); abort(); }");
        wln!(self, "        big[0] = P_BLOCK_MAGIC | P_CLASS_LARGE;");
        wln!(self, "        big[1] = (uint64_t)total; /* p_realloc reads it */");
        wln!(self, "        if (__p_gc_on == 2) __p_gc_large_add(big);");
        wln!(self, "        return big + 2;");
        wln!(self, "    }");
        wln!(self, "    int k = 4;");
        wln!(self, "    while (((size_t)1 << k) < total) k++;");
        wln!(self, "    size_t sz = (size_t)1 << k;");
        wln!(self, "    k *= 2;");
        wln!(self, "    if (k > 8 && total <= sz - sz / 4) { sz -= sz / 4; k--; }");
        wln!(self, "    uint64_t* reused = __p_free_lists[k];");
        wln!(self, "    if (reused) {");
        wln!(self, "        __p_free_lists[k] = (uint64_t*)reused[0];");
        wln!(self, "        memset(reused, 0, sz - 8);");
        wln!(self, "        reused[-1] = P_BLOCK_MAGIC | (uint64_t)k;");
        wln!(self, "        return reused;");
        wln!(self, "    }");
        wln!(self, "    if (!__p_arena_cur) { __p_arena_cur = __p_arena_new_chunk(); __p_arena_head = __p_arena_cur; }");
        wln!(self, "    if (!__p_arena_cur) { fprintf(stderr, \"p_malloc: OOM — failed to create first arena chunk\\n\"); abort(); }");
        wln!(self, "    if (__p_arena_cur->ptr + sz > __p_arena_cur->end) {");
        wln!(self, "        __p_arena_chunk* nc = __p_arena_new_chunk();");
        wln!(self, "        if (!nc) { fprintf(stderr, \"p_malloc: OOM — failed to allocate new arena chunk\\n\"); abort(); }");
        wln!(self, "        __p_arena_cur->next = nc;");
        wln!(self, "        __p_arena_cur = nc;");
        wln!(self, "    }");
        wln!(self, "    uint64_t* block = (uint64_t*)__p_arena_cur->ptr;");
        wln!(self, "    __p_arena_cur->ptr += sz;");
        wln!(self, "    block[0] = P_BLOCK_MAGIC | (uint64_t)k;");
        wln!(self, "    return block + 1;");
        wln!(self, "}");
        wln!(self, "void* p_malloc_persistent(int64_t size) { if (size < 0) return NULL; return (malloc)((size_t)size); }");
        wln!(self, "void* p_alloc(int64_t size) { return p_malloc(size); }");
        // Note: p_alloc is also forward-declared as int64_t p_alloc(int64_t) from
        // the fn_param_types table. TCC treats void* and int64_t as compatible
        // pointer-sized types, but to be safe we match the forward declaration.
        wln!(self, "void p_free(void* ptr) {");
        wln!(self, "    if (!ptr) return;");
        wln!(self, "    uint64_t* b = (uint64_t*)ptr;");
        wln!(self, "    uint64_t h = b[-1];");
        wln!(self, "    /* small: [magic|k] at -8; large: [magic|63][total] at -16/-8 */");
        wln!(self, "    if ((h & ~(uint64_t)0xFF) == P_BLOCK_MAGIC && (h & 0xFF) != P_CLASS_LARGE) {");
        wln!(self, "        int k = (int)(h & 0xFF);");
        wln!(self, "        b[-1] = P_BLOCK_FREED | (uint64_t)k;");
        wln!(self, "        b[0] = (uint64_t)__p_free_lists[k];");
        wln!(self, "        __p_free_lists[k] = b;");
        wln!(self, "        return;");
        wln!(self, "    }");
        wln!(self, "    uint64_t h2 = b[-2];");
        wln!(self, "    if ((h2 & ~(uint64_t)0xFF) == P_BLOCK_MAGIC && (h2 & 0xFF) == P_CLASS_LARGE) { b[-2] = P_BLOCK_FREED | P_CLASS_LARGE; if (__p_gc_on == 2) { __p_gc_large_retire(b - 2); return; } (free)(b - 2); return; }");
        wln!(self, "    if ((h & ~(uint64_t)0xFF) == P_BLOCK_FREED || (h2 & ~(uint64_t)0xFF) == P_BLOCK_FREED) p_panic(\"Double free\");");
        wln!(self, "    p_panic(\"Invalid free: not an allocated block\");");
        wln!(self, "}");
        // ─── 0004 allocator unification ───────────────────────────────────────
        // The runtime's own string/buffer producers used the C library's
        // malloc/strdup, so their results were plain blocks: the 0004 drop
        // code (p_str_free / Vec_drop) probed the words in front of them,
        // sometimes matched a plausible header, wrote P_STR_DEAD into a
        // block header and freed mid-block — the heap corrupted a few
        // allocations later (the fid emit crash in pe_dll_found). From here
        // on the runtime allocates through the p_ family only.
        // Block layouts: small [magic|k] at -8 (k even, from 2*klass);
        // large (>1 MB) [magic|63][total] at -16/-8, data at -0.
        wln!(self, "void* p_realloc(void* p, int64_t n) {{");
        wln!(self, "    if (!p) return p_malloc(n);");
        wln!(self, "    if (n <= 0) {{ p_free(p); return NULL; }}");
        wln!(self, "    uint64_t* w = (uint64_t*)p;");
        wln!(self, "    int64_t old = 0;");
        wln!(self, "    uint64_t m2 = w[-2];");
        wln!(self, "    if ((m2 & ~(uint64_t)0xFF) == P_BLOCK_MAGIC && (m2 & 0xFF) == P_CLASS_LARGE) {{");
        wln!(self, "        /* large blocks store payload + 8; old is the payload size */");
        wln!(self, "        old = (int64_t)w[-1] - 8;");
        wln!(self, "    }} else {{");
        wln!(self, "        uint64_t m1 = w[-1];");
        wln!(self, "        int k = (int)(m1 & 0xFF);");
        wln!(self, "        /* stored k is 2*class (or 2*class-1 for the shrunk class) */");
        wln!(self, "        int c = (k + 1) / 2;");
        wln!(self, "        old = (int64_t)1 << c;");
        wln!(self, "        if (k == 2 * c - 1) {{ old -= old / 4; }}");
        wln!(self, "        old -= 8;");
        wln!(self, "    }}");
        wln!(self, "    if (old < 0) old = 0;");
        wln!(self, "    void* r = p_malloc(n);");
        wln!(self, "    if (!r) return NULL;");
        wln!(self, "    memcpy(r, p, (size_t)(old < n ? old : n));");
        wln!(self, "    p_free(p);");
        wln!(self, "    return r;");
        wln!(self, "}}");
        wln!(self, "void* p_calloc(int64_t n, int64_t sz) {{");
        wln!(self, "    void* r = p_malloc(n * sz);");
        wln!(self, "    if (r) memset(r, 0, (size_t)(n * sz));");
        wln!(self, "    return r;");
        wln!(self, "}}");
        wln!(self, "char* p_strdup_p(const char* s) {{");
        wln!(self, "    if (!s) return NULL;");
        wln!(self, "    size_t l = strlen(s);");
        wln!(self, "    char* r = (char*)p_malloc((int64_t)(l + 1));");
        wln!(self, "    if (r) memcpy(r, s, l + 1);");
        wln!(self, "    return r;");
        wln!(self, "}}");
        wln!(self, "#define malloc(n) p_malloc((int64_t)(n))");
        wln!(self, "#define calloc(n, sz) p_calloc((int64_t)(n), (int64_t)(sz))");
        wln!(self, "#define realloc(p, n) p_realloc((p), (int64_t)(n))");
        wln!(self, "#define free(p) p_free(p)");
        wln!(self, "#define strdup(s) p_strdup_p(s)");
        // stdlib regions allocate from the arena, so it releases them too.
        wln!(self, "void p_region_free(void* region) { (void)region; }");
        wln!(self, "void p_memset(void* ptr, int val, int64_t size) { if (ptr && size > 0) memset(ptr, val, (size_t)size); }");
        // @zeroize: wipe a string's bytes when it lives in the arena (string
        // literals are read-only and part of the binary anyway), and a Vec's
        // whole element buffer. Volatile stores so the wipe is not elided.
        wln!(self, "void p_str_zeroize(void* s) {{");
        wln!(self, "    if (!s) return;");
        wln!(self, "    for (__p_arena_chunk* c = __p_arena_head; c; c = c->next) {{");
        wln!(self, "        if ((char*)s >= c->base && (char*)s < c->end) {{");
        wln!(self, "            volatile char* p = (volatile char*)s;");
        wln!(self, "            while (p < (volatile char*)c->end && *p) {{ *p = 0; p++; }}");
        wln!(self, "            return;");
        wln!(self, "        }}");
        wln!(self, "    }}");
        wln!(self, "}}");
        wln!(self, "void p_vec_zeroize(void* v) {{");
        wln!(self, "    PVec* pv = (PVec*)v;");
        wln!(self, "    if (!pv || !pv->data) return;");
        wln!(self, "    volatile char* p = (volatile char*)pv->data;");
        wln!(self, "    for (int64_t i = 0; i < pv->cap * (int64_t)sizeof(void*); i++) p[i] = 0;");
        wln!(self, "    p_sensitive_unmark((int64_t)pv->data);");
        wln!(self, "}}");
        // J8: public sensitive-registry entry points (tables and buffer set
        // are defined earlier, before __p_vbuf_free).
        wln!(self, "static int64_t __p_sens_esz(const int64_t* h) {{ int64_t pc = P_VEC_CODE(h); return pc == 0 ? 8 : (pc < 0 ? -pc : (pc >= 16 ? (pc - 15) * 8 : pc)); }}");
        wln!(self, "void p_sensitive_mark(void* v) {{");
        wln!(self, "    if (!v || __p_sensitive_n >= 256 || __p_sensitive_at(v) >= 0) return;");
        wln!(self, "    int64_t* h = (int64_t*)v;");
        wln!(self, "    __p_sensitive[__p_sensitive_n] = v;");
        wln!(self, "    int64_t esz = __p_sens_esz(h);");
        wln!(self, "    __p_sensitive_esz[__p_sensitive_n++] = esz;");
        wln!(self, "    if (h[0]) __p_sens_buf_add((void*)(intptr_t)h[0], (h[2] < 0 ? h[1] : h[2]) * esz);");
        wln!(self, "}}");
        wln!(self, "void p_sensitive_remark(int64_t v) {{");
        wln!(self, "    if (__p_sensitive_at((void*)v) < 0) return;");
        wln!(self, "    int64_t* h = (int64_t*)(intptr_t)v;");
        wln!(self, "    if (h[0]) __p_sens_buf_add((void*)(intptr_t)h[0], (h[2] < 0 ? h[1] : h[2]) * __p_sens_esz(h));");
        wln!(self, "}}");
        wln!(self, "int64_t p_sensitive_check(int64_t v) {{ return __p_sensitive_at((void*)v) >= 0 ? 1 : 0; }}");
        wln!(self, "void p_sensitive_unmark(void* v) {{");
        wln!(self, "    int i = __p_sensitive_at(v);");
        wln!(self, "    if (i < 0) return;");
        wln!(self, "    __p_sens_buf_remove((void*)(intptr_t)((int64_t*)v)[0]);");
        wln!(self, "    __p_sensitive[i] = __p_sensitive[--__p_sensitive_n];");
        wln!(self, "    __p_sensitive_esz[i] = __p_sensitive_esz[__p_sensitive_n];");
        wln!(self, "}}");
        wln!(self, "void p_sensitive_free(int64_t v, int64_t buf, int64_t cap) {{");
        wln!(self, "    int i = __p_sensitive_at((void*)v);");
        wln!(self, "    if (i < 0 || !buf) return;");
        wln!(self, "    __p_sens_buf_remove((void*)(intptr_t)buf);");
        wln!(self, "    volatile char* p = (volatile char*)(intptr_t)buf;");
        wln!(self, "    if (cap < 0) cap = -cap;");
        wln!(self, "    for (int64_t j = 0; j < cap * __p_sensitive_esz[i]; j++) p[j] = 0;");
        wln!(self, "    __p_sensitive_wipes++;");
        wln!(self, "}}");
        wln!(self, "int64_t p_sensitive_wipes(void) {{ return __p_sensitive_wipes; }}");
        // Arena mark: (1-based chunk index << 32) | offset in that chunk.
        // Restoring frees the chunks after the marked one: they only hold
        // memory allocated after the save.
        wln!(self, "int64_t p_arena_save(void) {");
        wln!(self, "    int64_t idx = 0;");
        wln!(self, "    for (__p_arena_chunk* c = __p_arena_head; c; c = c->next) {");
        wln!(self, "        idx++;");
        wln!(self, "        if (c == __p_arena_cur) return (idx << 32) | (int64_t)(c->ptr - c->base);");
        wln!(self, "    }");
        wln!(self, "    return 0;");
        wln!(self, "}");
        wln!(self, "void p_arena_restore(int64_t mark) {");
        // Blocks past the mark may sit in the free lists: drop those lists.
        wln!(self, "    if (__p_gc_on != 2) memset(__p_free_lists, 0, sizeof(__p_free_lists));");
        wln!(self, "    int64_t idx = mark >> 32, off = mark & 0xffffffffLL, i = 0;");
        wln!(self, "    __p_arena_chunk* keep = __p_arena_head;");
        wln!(self, "    if (!keep) return;");
        wln!(self, "    if (idx == 0) { keep->ptr = keep->base; }");
        wln!(self, "    else {");
        wln!(self, "        for (__p_arena_chunk* c = __p_arena_head; c; c = c->next) { if (++i == idx) { keep = c; break; } }");
        wln!(self, "        if (i != idx) return;");
        wln!(self, "        keep->ptr = keep->base + off;");
        wln!(self, "    }");
        wln!(self, "    __p_arena_chunk* c = keep->next;");
        wln!(self, "    keep->next = NULL;");
        wln!(self, "    while (c) { __p_arena_chunk* n = c->next; if (__p_gc_on == 2) { __p_gc_chunk_retire(c); } else { (free)(c->base); (free)(c); } c = n; }");
        wln!(self, "    __p_arena_cur = keep;");
        // With the collector a sweep may have put blocks into these lists
        // while this thread stood still, blocks of the chunks just given up
        // included: drop the lists now that they are out of its registry.
        wln!(self, "    if (__p_gc_on == 2) __p_gc_lists_drop();");
        wln!(self, "}");
        // File I/O builtins
        wln!(self, "static char* p_str_own_c(char* s);");
        wln!(self, "static char* p_file_read__raw(const char* path) {{");
        wln!(self, "    FILE* f = fopen(path, \"rb\");");
        wln!(self, "    if (!f) return NULL;");
        wln!(self, "    fseek(f, 0, SEEK_END); long sz = ftell(f);");
        wln!(self, "    if (sz < 0) {{ fclose(f); return NULL; }}");
        wln!(self, "    fseek(f, 0, SEEK_SET);");
        wln!(self, "    char* buf = (char*)p_malloc((int64_t)sz + 1);");
        wln!(self, "    if (!buf) {{ fclose(f); return NULL; }}");
        wln!(self, "    size_t rd = fread(buf, 1, (size_t)sz, f); buf[rd] = 0; fclose(f);");
        wln!(self, "    return buf;");
        wln!(self, "}}");
        wln!(self, "char* p_file_read(const char* path) {{ return p_str_own_c(p_file_read__raw(path)); }}");
        wln!(self, "int64_t p_file_write(const char* path, const char* content) {{");
        wln!(self, "    FILE* f = fopen(path, \"wb\");");
        wln!(self, "    if (!f) return -1;");
        wln!(self, "    fputs(content, f); fclose(f); return 0;");
        wln!(self, "}}");
        wln!(self, "int64_t p_file_write_bin(const char* path, const char* data, int64_t len) {{");
        wln!(self, "    FILE* f = fopen(path, \"wb\");");
        wln!(self, "    if (!f) return -1;");
        wln!(self, "    fwrite(data, 1, (size_t)len, f); fclose(f); return 0;");
        wln!(self, "}}");
        // Every byte of a file as one Vec element (binary-safe: keeps 0x00).
        wln!(self, "PVec* p_file_read_bytes(const char* path) {{");
        wln!(self, "    PVec* v = p_vec_new();");
        wln!(self, "    FILE* f = fopen(path, \"rb\");");
        wln!(self, "    if (!f) return v;");
        wln!(self, "    int c;");
        wln!(self, "    while ((c = fgetc(f)) != EOF) p_vec_push(v, (void*)(intptr_t)c);");
        wln!(self, "    fclose(f); return v;");
        wln!(self, "}}");
        wln!(self, "int64_t p_file_write_vec(const char* path, PVec* v) {{");
        wln!(self, "    FILE* f = fopen(path, \"wb\");");
        wln!(self, "    if (!f) return -1;");
        wln!(self, "    if (v) {{ int64_t i; for (i = 0; i < v->len; i++) {{ unsigned char b = (unsigned char)(int64_t)v->data[i]; fwrite(&b, 1, 1, f); }} }}");
        wln!(self, "    fclose(f); return 0;");
        wln!(self, "}}");
        wln!(self, "bool p_file_exists(const char* path) {{ FILE* f = fopen(path, \"rb\"); if (f) {{ fclose(f); return true; }} return false; }}");
        wln!(self, "int64_t p_file_append(const char* path, const char* content) {{");
        wln!(self, "    FILE* f = fopen(path, \"ab\");");
        wln!(self, "    if (!f) return -1;");
        wln!(self, "    fputs(content, f); fclose(f); return 0;");
        wln!(self, "}}");
        wln!(self, "int64_t p_file_delete(const char* path) {{ return remove(path) == 0 ? 0 : -1; }}");
        wln!(self, "int64_t p_file_size(const char* path) {{ FILE* f = fopen(path, \"rb\"); if (!f) return -1; fseek(f, 0, SEEK_END); int64_t sz = ftell(f); fclose(f); return sz < 0 ? -1 : sz; }}");
        wln!(self, "int64_t p_file_hash(const char* path) { FILE* f = fopen(path, \"rb\"); if (!f) return 0; uint64_t h = 0xcbf29ce484222325ULL; unsigned char buf[65536]; size_t n; while ((n = fread(buf, 1, sizeof buf, f)) > 0) { for (size_t i = 0; i < n; i++) { h ^= buf[i]; h *= 0x100000001b3ULL; } } fclose(f); return (int64_t)h; }");
        // File builtins the compiler's own sources use (ported from the
        // self-hosted generator, compiler/codegen_c.fd)
        wln!(self, "int64_t p_file_mtime_ms(const char* path) {{");
        wln!(self, "    struct stat st;");
        wln!(self, "    if (stat(path, &st) != 0) return -1;");
        wln!(self, "#if defined(__APPLE__)");
        wln!(self, "    return (int64_t)st.st_mtimespec.tv_sec * 1000 + (int64_t)st.st_mtimespec.tv_nsec / 1000000;");
        wln!(self, "#elif (defined(__linux__) && (defined(__USE_XOPEN2K8) || !defined(__GLIBC__))) || defined(__FreeBSD__)");
        wln!(self, "    return (int64_t)st.st_mtim.tv_sec * 1000 + (int64_t)st.st_mtim.tv_nsec / 1000000;");
        wln!(self, "#else");
        wln!(self, "    return (int64_t)st.st_mtime * 1000;");
        wln!(self, "#endif");
        wln!(self, "}}");
        wln!(self, "void* p_file_read_at(const char* path, int64_t offset, int64_t n) {{");
        wln!(self, "    PVec* v = p_vec_new();");
        wln!(self, "    if (!path || offset < 0 || n <= 0) return (void*)v;");
        wln!(self, "    if (n > ((int64_t)1 << 30)) n = (int64_t)1 << 30;");
        wln!(self, "    FILE* f = fopen(path, \"rb\");");
        wln!(self, "    if (!f) return (void*)v;");
        wln!(self, "#ifdef _WIN32");
        wln!(self, "    int sk = _fseeki64(f, (long long)offset, SEEK_SET);");
        wln!(self, "#else");
        wln!(self, "    int sk = fseeko(f, (off_t)offset, SEEK_SET);");
        wln!(self, "#endif");
        wln!(self, "    if (sk != 0) {{ fclose(f); return (void*)v; }}");
        wln!(self, "    size_t chunk = n < 65536 ? (size_t)n : 65536;");
        wln!(self, "    unsigned char* buf = (unsigned char*)malloc(chunk);");
        wln!(self, "    if (!buf) {{ fclose(f); return (void*)v; }}");
        wln!(self, "    int64_t left = n;");
        wln!(self, "    while (left > 0) {{");
        wln!(self, "        size_t want = left < (int64_t)chunk ? (size_t)left : chunk;");
        wln!(self, "        size_t got = fread(buf, 1, want, f);");
        wln!(self, "        for (size_t i = 0; i < got; i++) p_vec_push(v, (void*)(intptr_t)buf[i]);");
        wln!(self, "        left -= (int64_t)got;");
        wln!(self, "        if (got < want) break;");
        wln!(self, "    }}");
        wln!(self, "    free(buf); fclose(f); return (void*)v;");
        wln!(self, "}}");
        wln!(self, "int64_t p_file_append_vec(const char* path, void* vp) {{");
        wln!(self, "    PVec* v = (PVec*)vp;");
        wln!(self, "    if (!path) return -1;");
        wln!(self, "    FILE* f = fopen(path, \"ab\");");
        wln!(self, "    if (!f) return -1;");
        wln!(self, "    int64_t len = v ? v->len : 0;");
        wln!(self, "    if (len <= 0) {{ fclose(f); return 0; }}");
        wln!(self, "    unsigned char* buf = (unsigned char*)malloc((size_t)len);");
        wln!(self, "    if (!buf) {{ fclose(f); return -1; }}");
        wln!(self, "    for (int64_t i = 0; i < len; i++) buf[i] = (unsigned char)(int64_t)P_VEC_AT(v, i);");
        wln!(self, "    size_t w = fwrite(buf, 1, (size_t)len, f);");
        wln!(self, "    free(buf);");
        wln!(self, "    int c = fclose(f);");
        wln!(self, "    return (w == (size_t)len && c == 0) ? 0 : -1;");
        wln!(self, "}}");
        // Dynamic library loading (L6C), ported from compiler/codegen_c.fd
        wln!(self, "#ifdef _WIN32");
        wln!(self, "int64_t p_dl_load(const char* path) {{");
        wln!(self, "    if (!path || !*path) return 0;");
        wln!(self, "    UINT old = SetErrorMode(SEM_FAILCRITICALERRORS | SEM_NOOPENFILEERRORBOX);");
        wln!(self, "    HMODULE h = LoadLibraryA(path);");
        wln!(self, "    SetErrorMode(old);");
        wln!(self, "    return (int64_t)(intptr_t)h;");
        wln!(self, "}}");
        wln!(self, "int64_t p_dl_find(int64_t handle, const char* name) {{");
        wln!(self, "    if (!handle || !name || !*name) return 0;");
        wln!(self, "    return (int64_t)(intptr_t)GetProcAddress((HMODULE)(intptr_t)handle, name);");
        wln!(self, "}}");
        wln!(self, "int64_t p_dl_unload(int64_t handle) {{");
        wln!(self, "    if (!handle) return -1;");
        wln!(self, "    return FreeLibrary((HMODULE)(intptr_t)handle) ? 0 : -1;");
        wln!(self, "}}");
        wln!(self, "#elif defined(__wasi__)");
        wln!(self, "int64_t p_dl_load(const char* path) { (void)path; return 0; }");
        wln!(self, "int64_t p_dl_find(int64_t handle, const char* name) { (void)handle; (void)name; return 0; }");
        wln!(self, "int64_t p_dl_unload(int64_t handle) { (void)handle; return -1; }");
        wln!(self, "#else");
        wln!(self, "#include <dlfcn.h>");
        wln!(self, "int64_t p_dl_load(const char* path) {{");
        wln!(self, "    if (!path || !*path) return 0;");
        wln!(self, "    return (int64_t)(intptr_t)dlopen(path, RTLD_NOW | RTLD_LOCAL);");
        wln!(self, "}}");
        wln!(self, "int64_t p_dl_find(int64_t handle, const char* name) {{");
        wln!(self, "    if (!handle || !name || !*name) return 0;");
        wln!(self, "    return (int64_t)(intptr_t)dlsym((void*)(intptr_t)handle, name);");
        wln!(self, "}}");
        wln!(self, "int64_t p_dl_unload(int64_t handle) {{");
        wln!(self, "    if (!handle) return -1;");
        wln!(self, "    return dlclose((void*)(intptr_t)handle) == 0 ? 0 : -1;");
        wln!(self, "}}");
        wln!(self, "#endif");
        // Region bookkeeping accessor (proposal 0005): the bootstrap runtime
        // opens no region arenas, so op 0 (regions open) and op 1 (current)
        // stay 0 and core's region-aware paths take the plain malloc/free
        // route; op 2 (set current) reports "no previous one".
        wln!(self, "int64_t p_region_word(int64_t op, int64_t x) {{ (void)x; if (op == 2) return 0; return 0; }}");
        // Environment variable builtins
        wln!(self, "// 0004: take ownership of a raw p_malloc string (counted copy, raw freed)");
        wln!(self, "static char* p_str_own_c(char* s) {{");
        wln!(self, "    if (!s) return s;");
        wln!(self, "    char* r = __p_str_copy_c(s);");
        wln!(self, "    p_free(s);");
        wln!(self, "    return r;");
        wln!(self, "}}");
        // p_getenv and p_argv give a counted string the caller owns (proposal
        // 0004 layout: [P_STR_RC + 1][len] bytes NUL): a new copy at each
        // call, as fid's runtime does, or NULL for an unset name and an
        // index out of range. The lowering types both results as str and
        // drops what it can (STR_FRESH_CALLS), so one copy shared between
        // calls would be freed under a later one.
        wln!(self, "char* p_getenv(const char* name) {{ const char* v = getenv(name); return v ? __p_str_copy_c(v) : NULL; }}");
        // Command-line argument builtins — globals declared in emit_runtime_types
        wln!(self, "int64_t p_argc(void) {{ return (int64_t)__p_argc; }}");
        wln!(self, "char* p_argv(int64_t index) {{ if (index < 0 || index >= __p_argc) return NULL; return __p_str_copy_c(__p_argv[index]); }}");
        // Process control builtins
        wln!(self, "int64_t p_system(const char* cmd) {{");
        wln!(self, "    int st = system(cmd);");
        wln!(self, "#ifdef _WIN32");
        wln!(self, "    return (int64_t)st;");
        wln!(self, "#else");
        wln!(self, "    return WIFEXITED(st) ? (int64_t)WEXITSTATUS(st) : -1;");
        wln!(self, "#endif");
        wln!(self, "}}");
        wln!(self, "int64_t p_getpid(void) {{");
        wln!(self, "#ifdef _WIN32");
        wln!(self, "    return (int64_t)_getpid();");
        wln!(self, "#else");
        wln!(self, "    return (int64_t)getpid();");
        wln!(self, "#endif");
        wln!(self, "}}");
        // Captured subprocess results: run stores (out, err, code) in a slot
        // table; the readers return the fields; close frees the slot.
        wln!(self, "typedef struct {{ char* out; char* err; int64_t code; int used; }} PProc;");
        wln!(self, "static PProc __p_proc_table[128];");
        wln!(self, "static char* __p_read_all(const char* path) {{");
        wln!(self, "    FILE* f = fopen(path, \"rb\");");
        wln!(self, "    if (!f) {{ char* e = (char*)malloc(1); e[0] = 0; return e; }}");
        wln!(self, "    fseek(f, 0, SEEK_END); long n = ftell(f); fseek(f, 0, SEEK_SET);");
        wln!(self, "    if (n < 0) n = 0;");
        wln!(self, "    char* buf = (char*)malloc((size_t)n + 1);");
        wln!(self, "    size_t got = fread(buf, 1, (size_t)n, f);");
        wln!(self, "    buf[got] = 0; fclose(f); return buf;");
        wln!(self, "}}");
        // A counted copy, as fid's runtime gives: the compiler's sources
        // keep the output of a process as a str.
        wln!(self, "static char* __p_proc_text(const char* s) {{");
        wln!(self, "    return __p_str_copy_c(s);");
        wln!(self, "}}");
        wln!(self, "int64_t p_process_run(const char* cmd) {{");
        wln!(self, "    if (!cmd || !*cmd) return 0;");
        wln!(self, "    static int ctr = 0;");
        wln!(self, "    int slot = -1;");
        wln!(self, "    for (int i = 0; i < 128; i++) if (!__p_proc_table[i].used) {{ slot = i; break; }}");
        wln!(self, "    if (slot < 0) return 0;");
        wln!(self, "    char of[128], ef[128], full[8192];");
        wln!(self, "    snprintf(of, sizeof of, \".fides_proc_%ld_%d.out\", (long)p_getpid(), ctr);");
        wln!(self, "    snprintf(ef, sizeof ef, \".fides_proc_%ld_%d.err\", (long)p_getpid(), ctr);");
        wln!(self, "    ctr++;");
        wln!(self, "    snprintf(full, sizeof full, \"( %s ) > \\\"%s\\\" 2> \\\"%s\\\"\", cmd, of, ef);");
        wln!(self, "    int st = system(full);");
        wln!(self, "#ifdef _WIN32");
        wln!(self, "    __p_proc_table[slot].code = (int64_t)st;");
        wln!(self, "#else");
        wln!(self, "    __p_proc_table[slot].code = WIFEXITED(st) ? (int64_t)WEXITSTATUS(st) : -1;");
        wln!(self, "#endif");
        wln!(self, "    __p_proc_table[slot].out = __p_read_all(of);");
        wln!(self, "    __p_proc_table[slot].err = __p_read_all(ef);");
        wln!(self, "    remove(of); remove(ef);");
        wln!(self, "    __p_proc_table[slot].used = 1;");
        wln!(self, "    return (int64_t)slot + 1;");
        wln!(self, "}}");
        wln!(self, "char* p_process_stdout(int64_t h) {{");
        wln!(self, "    if (h < 1 || h > 128 || !__p_proc_table[h-1].used) return __p_str_copy_c(\"\");");
        wln!(self, "    return __p_proc_text(__p_proc_table[h-1].out);");
        wln!(self, "}}");
        wln!(self, "char* p_process_stderr(int64_t h) {{");
        wln!(self, "    if (h < 1 || h > 128 || !__p_proc_table[h-1].used) return __p_str_copy_c(\"\");");
        wln!(self, "    return __p_proc_text(__p_proc_table[h-1].err);");
        wln!(self, "}}");
        wln!(self, "int64_t p_process_code(int64_t h) {{");
        wln!(self, "    if (h < 1 || h > 128 || !__p_proc_table[h-1].used) return -1;");
        wln!(self, "    return __p_proc_table[h-1].code;");
        wln!(self, "}}");
        wln!(self, "void p_process_close(int64_t h) {{");
        wln!(self, "    if (h < 1 || h > 128 || !__p_proc_table[h-1].used) return;");
        wln!(self, "    free(__p_proc_table[h-1].out); free(__p_proc_table[h-1].err);");
        wln!(self, "    __p_proc_table[h-1].used = 0;");
        wln!(self, "}}");
        self.out.push_str(FID_PROC_RUNTIME_C);
        wln!(self, "void p_exit(int64_t code) {{ exit((int)code); }}");
        // Filesystem builtins beyond p_file_*
        wln!(self, "int64_t p_mkdir(const char* path) {{");
        wln!(self, "#ifdef _WIN32");
        wln!(self, "    return _mkdir(path) == 0 ? 0 : -1;");
        wln!(self, "#else");
        wln!(self, "    return mkdir(path, 0755) == 0 ? 0 : -1;");
        wln!(self, "#endif");
        wln!(self, "}}");
        wln!(self, "int64_t p_rmdir(const char* path) {{");
        wln!(self, "#ifdef _WIN32");
        wln!(self, "    return _rmdir(path) == 0 ? 0 : -1;");
        wln!(self, "#else");
        wln!(self, "    return rmdir(path) == 0 ? 0 : -1;");
        wln!(self, "#endif");
        wln!(self, "}}");
        wln!(self, "int64_t p_rename(const char* a, const char* b) {{ return rename(a, b) == 0 ? 0 : -1; }}");
        wln!(self, "bool p_is_dir(const char* path) {{");
        wln!(self, "    struct stat st;");
        wln!(self, "    if (stat(path, &st) != 0) return false;");
        wln!(self, "    return (st.st_mode & S_IFMT) == S_IFDIR;");
        wln!(self, "}}");
        // A counted string the caller owns, as fid's runtime gives: the
        // compiler's sources keep a directory listing as a str.
        wln!(self, "static char* p_dir_list__raw(const char* path) {{");
        wln!(self, "    // entry names joined by '\\n', no \".\"/\"..\"; \"\" on failure");
        wln!(self, "    size_t need = 1;");
        wln!(self, "#ifdef _WIN32");
        wln!(self, "    WIN32_FIND_DATAA fd; char pat[2056];");
        wln!(self, "    snprintf(pat, sizeof pat, \"%s\\\\*\", path);");
        wln!(self, "    HANDLE h = FindFirstFileA(pat, &fd);");
        wln!(self, "    if (h == INVALID_HANDLE_VALUE) {{ char* e = (char*)malloc(1); e[0] = 0; return e; }}");
        wln!(self, "    do {{");
        wln!(self, "        if (strcmp(fd.cFileName, \".\") && strcmp(fd.cFileName, \"..\"))");
        wln!(self, "            need += strlen(fd.cFileName) + 1;");
        wln!(self, "    }} while (FindNextFileA(h, &fd));");
        wln!(self, "    FindClose(h);");
        wln!(self, "    char* out = (char*)malloc(need);");
        wln!(self, "    out[0] = 0;");
        wln!(self, "    h = FindFirstFileA(pat, &fd);");
        wln!(self, "    if (h == INVALID_HANDLE_VALUE) return out;");
        wln!(self, "    int first = 1;");
        wln!(self, "    do {{");
        wln!(self, "        if (strcmp(fd.cFileName, \".\") && strcmp(fd.cFileName, \"..\")) {{");
        wln!(self, "            if (!first) strcat(out, \"\\n\");");
        wln!(self, "            strcat(out, fd.cFileName); first = 0;");
        wln!(self, "        }}");
        wln!(self, "    }} while (FindNextFileA(h, &fd));");
        wln!(self, "    FindClose(h);");
        wln!(self, "    return out;");
        wln!(self, "#else");
        wln!(self, "    DIR* d = opendir(path);");
        wln!(self, "    if (!d) {{ char* e = (char*)malloc(1); e[0] = 0; return e; }}");
        wln!(self, "    struct dirent* ent;");
        wln!(self, "    while ((ent = readdir(d)) != NULL) {{");
        wln!(self, "        if (strcmp(ent->d_name, \".\") && strcmp(ent->d_name, \"..\"))");
        wln!(self, "            need += strlen(ent->d_name) + 1;");
        wln!(self, "    }}");
        wln!(self, "    rewinddir(d);");
        wln!(self, "    char* out = (char*)malloc(need);");
        wln!(self, "    out[0] = 0;");
        wln!(self, "    int first = 1;");
        wln!(self, "    while ((ent = readdir(d)) != NULL) {{");
        wln!(self, "        if (strcmp(ent->d_name, \".\") && strcmp(ent->d_name, \"..\")) {{");
        wln!(self, "            if (!first) strcat(out, \"\\n\");");
        wln!(self, "            strcat(out, ent->d_name); first = 0;");
        wln!(self, "        }}");
        wln!(self, "    }}");
        wln!(self, "    closedir(d);");
        wln!(self, "    return out;");
        wln!(self, "#endif");
        wln!(self, "}}");
        wln!(self, "char* p_dir_list(const char* path) {{ return p_str_own_c(p_dir_list__raw(path)); }}");
        // Wall-clock timing builtins — use clock_gettime(CLOCK_REALTIME)
        wln!(self, "#if defined(__linux__) || defined(__APPLE__)");
        wln!(self, "#include <time.h>");
        wln!(self, "int64_t p_clock_now(void) {{ struct timespec ts; clock_gettime(CLOCK_REALTIME, &ts); return (int64_t)ts.tv_sec * 1000000000LL + (int64_t)ts.tv_nsec; }}");
        wln!(self, "int64_t p_clock_now_us(void) {{ struct timespec ts; clock_gettime(CLOCK_REALTIME, &ts); return (int64_t)ts.tv_sec * 1000000LL + (int64_t)ts.tv_nsec / 1000; }}");
        wln!(self, "int64_t p_clock_now_ms(void) {{ struct timespec ts; clock_gettime(CLOCK_REALTIME, &ts); return (int64_t)ts.tv_sec * 1000LL + (int64_t)ts.tv_nsec / 1000000; }}");
        wln!(self, "/* CA8: monotonic clock for timeout(ms) { } deadlines (never steps back) */");
        wln!(self, "int64_t p_clock_mono_ms(void) {{ struct timespec ts; clock_gettime(CLOCK_MONOTONIC, &ts); return (int64_t)ts.tv_sec * 1000LL + (int64_t)ts.tv_nsec / 1000000; }}");
        wln!(self, "#elif defined(_WIN32)");
        wln!(self, "#include <windows.h>");
        wln!(self, "/* 100 ns units since 1970: the precise clock (time() has 1 s resolution) */");
        wln!(self, "static int64_t __p_now_100ns(void) {{");
        wln!(self, "    FILETIME ft;");
        wln!(self, "#if defined(__TINYC__)");
        wln!(self, "    GetSystemTimeAsFileTime(&ft);");
        wln!(self, "#else");
        wln!(self, "    GetSystemTimePreciseAsFileTime(&ft);");
        wln!(self, "#endif");
        wln!(self, "    return (int64_t)((((uint64_t)ft.dwHighDateTime) << 32) | ft.dwLowDateTime) - 116444736000000000LL;");
        wln!(self, "}}");
        wln!(self, "int64_t p_clock_now(void) {{ return __p_now_100ns() * 100; }}");
        wln!(self, "int64_t p_clock_now_us(void) {{ return __p_now_100ns() / 10; }}");
        wln!(self, "int64_t p_clock_now_ms(void) {{ return __p_now_100ns() / 10000; }}");
        wln!(self, "/* CA8: monotonic clock for timeout(ms) { } deadlines */");
        wln!(self, "static int64_t __p_mono_ms(void) {{");
        wln!(self, "    static LARGE_INTEGER freq; static int have_freq = 0;");
        wln!(self, "    LARGE_INTEGER c;");
        wln!(self, "    if (!have_freq) {{ QueryPerformanceFrequency(&freq); have_freq = 1; }}");
        wln!(self, "    QueryPerformanceCounter(&c);");
        wln!(self, "    return (int64_t)((uint64_t)c.QuadPart * 1000ull / (uint64_t)freq.QuadPart);");
        wln!(self, "}}");
        wln!(self, "int64_t p_clock_mono_ms(void) {{ return __p_mono_ms(); }}");
        wln!(self, "#else");
        wln!(self, "#include <time.h>");
        wln!(self, "int64_t p_clock_now(void) {{ return (int64_t)time(NULL) * 1000000000LL; }}");
        wln!(self, "int64_t p_clock_now_us(void) {{ return (int64_t)time(NULL) * 1000000LL; }}");
        wln!(self, "int64_t p_clock_now_ms(void) {{ return (int64_t)time(NULL) * 1000LL; }}");
        wln!(self, "/* CA8: best monotonic clock this platform gives */");
        wln!(self, "int64_t p_clock_mono_ms(void) {{ return (int64_t)clock() * 1000 / CLOCKS_PER_SEC; }}");
        wln!(self, "#endif");
        wln!(self, "/* 64 random bits from the operating system's secure generator */");
        wln!(self, "#ifdef _WIN32");
        wln!(self, "int rand_s(unsigned int* v);");
        wln!(self, "int64_t p_os_random_u64(void) {{");
        wln!(self, "    unsigned int a = 0, b = 0;");
        wln!(self, "    if (rand_s(&a) != 0 || rand_s(&b) != 0) p_panic(\"no random source in the operating system\");");
        wln!(self, "    return (int64_t)(((uint64_t)a << 32) | b);");
        wln!(self, "}}");
        wln!(self, "#else");
        wln!(self, "#include <fcntl.h>");
        wln!(self, "#include <unistd.h>");
        wln!(self, "int64_t p_os_random_u64(void) {{");
        wln!(self, "    uint64_t v = 0;");
        wln!(self, "    int fd = open(\"/dev/urandom\", O_RDONLY);");
        wln!(self, "    if (fd < 0 || read(fd, &v, sizeof v) != (ssize_t)sizeof v) p_panic(\"no random source in the operating system\");");
        wln!(self, "    close(fd);");
        wln!(self, "    return (int64_t)v;");
        wln!(self, "}}");
        wln!(self, "#endif");
        // Regex builtin — simple wildcard match (? and *)
        wln!(self, "bool p_regex_match(const char* s, const char* pattern) {{");
        wln!(self, "    if (!s || !pattern) return false;");
        wln!(self, "    int64_t si = 0, pi = 0, s_len = (int64_t)strlen(s), p_len = (int64_t)strlen(pattern);");
        wln!(self, "    int64_t star_s = -1, star_p = -1;");
        wln!(self, "    while (si < s_len) {{");
        wln!(self, "        if (pi < p_len && (pattern[pi] == '?' || pattern[pi] == s[si])) {{ si++; pi++; }}");
        wln!(self, "        else if (pi < p_len && pattern[pi] == '*') {{ star_p = pi; star_s = si; pi++; }}");
        wln!(self, "        else if (star_p >= 0) {{ pi = star_p + 1; si = star_s + 1; star_s = si; }}");
        wln!(self, "        else return false;");
        wln!(self, "    }}");
        wln!(self, "    while (pi < p_len && pattern[pi] == '*') pi++;");
        wln!(self, "    return pi == p_len;");
        wln!(self, "}}");
        // ── Global string interner ──────────────────────────────────────────
        wln!(self, "static char** __p_intern_table = NULL;");
        wln!(self, "static int64_t __p_intern_cap = 0;");
        wln!(self, "static int64_t __p_intern_count = 0;");
        wln!(self, "static int64_t __p_intern_hash(const char* s) {{");
        wln!(self, "    int64_t h = 1469598103934665603ULL;");
        wln!(self, "    while (*s) {{ h ^= (unsigned char)*s; h *= 1099511628211ULL; s++; }}");
        wln!(self, "    return h;");
        wln!(self, "}}");
        wln!(self, "static void __p_intern_grow(void) {{");
        wln!(self, "    int64_t new_cap = __p_intern_cap == 0 ? 4096 : __p_intern_cap * 2;");
        wln!(self, "    char** new_table = (char**)calloc(new_cap, sizeof(char*));");
        wln!(self, "    if (!new_table) {{ fprintf(stderr, \"p_intern: OOM\\n\"); abort(); }}");
        wln!(self, "    for (int64_t i = 0; i < __p_intern_cap; i++) {{");
        wln!(self, "        if (__p_intern_table[i]) {{");
        wln!(self, "            int64_t h = __p_intern_hash(__p_intern_table[i]) & (new_cap - 1);");
        wln!(self, "            while (new_table[h]) h = (h + 1) & (new_cap - 1);");
        wln!(self, "            new_table[h] = __p_intern_table[i];");
        wln!(self, "        }}");
        wln!(self, "    }}");
        wln!(self, "    free(__p_intern_table);");
        wln!(self, "    __p_intern_table = new_table;");
        wln!(self, "    __p_intern_cap = new_cap;");
        wln!(self, "}}");
        wln!(self, "const char* p_intern_str(const char* s) {{");
        wln!(self, "    if (!s) return NULL;");
        wln!(self, "    if (__p_intern_count * 2 >= __p_intern_cap) __p_intern_grow();");
        wln!(self, "    int64_t mask = __p_intern_cap - 1;");
        wln!(self, "    int64_t h = __p_intern_hash(s) & mask;");
        wln!(self, "    while (__p_intern_table[h]) {{");
        wln!(self, "        if (strcmp(__p_intern_table[h], s) == 0) {{");
        wln!(self, "            return __p_intern_table[h];");
        wln!(self, "        }}");
        wln!(self, "        h = (h + 1) & mask;");
        wln!(self, "    }}");
        wln!(self, "    __p_intern_table[h] = (char*)s;");
        wln!(self, "    __p_intern_count++;");
        wln!(self, "    return s;");
        wln!(self, "}}");
        // Async/await runtime (Phase 7.6 + 8A)
        // Future model: p_future_ready wraps a value directly (eager).
        // p_thread_spawn returns a negative handle (-1, -2, ...) for thread-based futures.
        // p_future_poll: if future >= 0, return it (eager). If negative, join the thread.
        wln!(self, "#ifdef _WIN32");
        wln!(self, "typedef struct { HANDLE h; void* ret; void* (*fn)(void*); void* arg; } __p_win_thread;");
        wln!(self, "typedef __p_win_thread* pthread_t;");
        wln!(self, "typedef CRITICAL_SECTION pthread_mutex_t;");
        wln!(self, "typedef CONDITION_VARIABLE pthread_cond_t;");
        wln!(self, "typedef DWORD pthread_key_t;");
        wln!(self, "static DWORD WINAPI __p_thread_start(LPVOID p) { __p_win_thread* t = (__p_win_thread*)p; t->ret = t->fn(t->arg); return 0; }");
        wln!(self, "static inline int pthread_create(pthread_t* t, void* attr, void* (*fn)(void*), void* arg) { (void)attr; __p_win_thread* w = (__p_win_thread*)malloc(sizeof(__p_win_thread)); if (!w) return -1; w->ret = NULL; w->fn = fn; w->arg = arg; w->h = CreateThread(NULL, 64 * 1024 * 1024, __p_thread_start, w, STACK_SIZE_PARAM_IS_A_RESERVATION, NULL); if (!w->h) { free(w); p_panic(\"could not start a thread\"); } *t = w; return 0; }");
        wln!(self, "static inline int pthread_join(pthread_t t, void** ret) { WaitForSingleObject(t->h, INFINITE); CloseHandle(t->h); if (ret) *ret = t->ret; free(t); return 0; }");
        wln!(self, "static inline int pthread_mutex_init(pthread_mutex_t* m, void* a) { (void)a; InitializeCriticalSection(m); return 0; }");
        wln!(self, "static inline int pthread_mutex_lock(pthread_mutex_t* m) { EnterCriticalSection(m); return 0; }");
        wln!(self, "static inline int pthread_mutex_unlock(pthread_mutex_t* m) { LeaveCriticalSection(m); return 0; }");
        wln!(self, "static inline int pthread_cond_init(pthread_cond_t* c, void* a) { (void)a; InitializeConditionVariable(c); return 0; }");
        wln!(self, "static inline int pthread_cond_wait(pthread_cond_t* c, pthread_mutex_t* m) { SleepConditionVariableCS(c, m, INFINITE); return 0; }");
        wln!(self, "static inline int pthread_cond_signal(pthread_cond_t* c) { WakeConditionVariable(c); return 0; }");
        wln!(self, "static inline int pthread_cond_broadcast(pthread_cond_t* c) { WakeAllConditionVariable(c); return 0; }");
        wln!(self, "static inline int pthread_key_create(pthread_key_t* k, void(*d)(void*)) { (void)d; *k = TlsAlloc(); return *k == TLS_OUT_OF_INDEXES ? -1 : 0; }");
        wln!(self, "static inline void* pthread_getspecific(pthread_key_t k) { return TlsGetValue(k); }");
        wln!(self, "static inline int pthread_setspecific(pthread_key_t k, const void* v) { return TlsSetValue(k, (LPVOID)v) ? 0 : -1; }");
        wln!(self, "#else");
        wln!(self, "#include <pthread.h>");
        wln!(self, "#endif");
        wln!(self, "int64_t p_future_ready(int64_t value) { return value; }");
        // Thread join table — maps negative handle to pthread_t
        wln!(self, "static pthread_t p_thread_handles[256];");
        wln!(self, "static int p_thread_handle_count = 0;");
        wln!(self, "static int64_t p_task_results[256];");
        wln!(self, "static int64_t __p_co_await(int64_t future);");
        wln!(self, "int64_t p_future_poll(int64_t future) {");
        wln!(self, "    if (((uint64_t)future >> 48) == 0x7FA5) return __p_co_await(future);");
        wln!(self, "    if (future >= 0) return future; // eager future");
        wln!(self, "    // Thread-based future: join and get result");
        wln!(self, "    int idx = -(future + 1);");
        wln!(self, "    if (idx < 0 || idx >= p_thread_handle_count) return 0;");
        wln!(self, "    if (p_thread_handles[idx] == 0) return p_task_results[idx]; // already joined");
        wln!(self, "    void* ret = NULL;");
        wln!(self, "    pthread_join(p_thread_handles[idx], &ret);");
        wln!(self, "    p_task_results[idx] = (int64_t)(intptr_t)ret;");
        wln!(self, "    p_thread_handles[idx] = 0;");
        wln!(self, "    return p_task_results[idx];");
        wln!(self, "}");
        // ─── Phase 8A: Threads + atomics + mutex (using pthread) ───
        wln!(self, "#ifndef _WIN32");
        wln!(self, "#include <stdatomic.h>");
        wln!(self, "#endif");
        wln!(self, "#ifdef _WIN32");
        wln!(self, "typedef long long atomic_int;");
        wln!(self, "typedef long long atomic_int_least64_t;");
        wln!(self, "static inline long long _p_atomic_load64(atomic_int_least64_t* a) { return InterlockedCompareExchange64(a, 0, 0); }");
        wln!(self, "static inline void _p_atomic_store64(atomic_int_least64_t* a, long long v) { InterlockedExchange64(a, v); }");
        wln!(self, "static inline long long _p_atomic_add64(atomic_int_least64_t* a, long long v) { return InterlockedExchangeAdd64(a, v); }");
        wln!(self, "static inline long long _p_atomic_sub64(atomic_int_least64_t* a, long long v) { return InterlockedExchangeAdd64(a, -v); }");
        wln!(self, "static inline int _p_atomic_cas64(atomic_int_least64_t* a, long long* e, long long v) { long long o = InterlockedCompareExchange64(a, v, *e); if (o == *e) return 1; *e = o; return 0; }");
        wln!(self, "#define atomic_load(a) _p_atomic_load64((atomic_int_least64_t*)(a))");
        wln!(self, "#define atomic_store(a, v) _p_atomic_store64((atomic_int_least64_t*)(a), (v))");
        wln!(self, "#define atomic_fetch_add(a, v) _p_atomic_add64((atomic_int_least64_t*)(a), (v))");
        wln!(self, "#define atomic_fetch_sub(a, v) _p_atomic_sub64((atomic_int_least64_t*)(a), (v))");
        wln!(self, "#define atomic_compare_exchange_strong(a, e, v) _p_atomic_cas64((atomic_int_least64_t*)(a), (e), (v))");
        wln!(self, "#define atomic_init(a, v) (*(a) = (v))");
        wln!(self, "#endif");
        wln!(self, "#include <stdarg.h>");
        // Thread entry point — calls a Fides function by name with i64 args.
        // The function lookup uses a simple dispatch table generated below.
        wln!(self, "typedef struct { const char* name; int64_t (*fn)(); } p_thread_entry_t;");
        wln!(self, "static p_thread_entry_t p_thread_entries[8192];");
        wln!(self, "static int p_thread_entry_count = 0;");
        wln!(self, "void p_thread_register(const char* name, int64_t (*fn)()) {");
        wln!(self, "    if (p_thread_entry_count < 8192) {");
        wln!(self, "        p_thread_entries[p_thread_entry_count].name = name;");
        wln!(self, "        p_thread_entries[p_thread_entry_count].fn = fn;");
        wln!(self, "        p_thread_entry_count++;");
        wln!(self, "    }");
        wln!(self, "}");
        wln!(self, "typedef struct { int64_t (*fn)(); int64_t nargs; int64_t args[8]; atomic_int* done; } p_thread_arg_t;");
        wln!(self, "#if !defined(_WIN32) && !defined(__APPLE__)");
        wln!(self, "#include <ucontext.h>");
        wln!(self, "#endif");
        wln!(self, "#ifndef _WIN32");
        wln!(self, "#include <poll.h>");
        wln!(self, "#include <time.h>");
        wln!(self, "#endif");
        wln!(self, "#if !defined(_WIN32)");
        wln!(self, "#if defined(__APPLE__)");
        wln!(self, "typedef struct {{ void* sp; }} __p_ctx_t;");
        wln!(self, "#else");
        wln!(self, "typedef ucontext_t __p_ctx_t;");
        wln!(self, "#endif");
        wln!(self, "#endif");
        wln!(self, "typedef struct __p_co {{ int64_t (*fn)(); int64_t nargs; int64_t args[8]; int64_t result; int done; int detached;");
        wln!(self, "    struct __p_co* awaits; struct __p_co* back;");
        wln!(self, "    int64_t fd; int64_t fd_write; int64_t ready; int64_t wake_ms;");
        wln!(self, "#ifdef _WIN32");
        wln!(self, "    void* fiber;");
        wln!(self, "#else");
        wln!(self, "    __p_ctx_t ctx; char* stack;");
        wln!(self, "#endif");
        wln!(self, "}} __p_co;");
        wln!(self, "static P_THREAD_LOCAL __p_co** __p_cos = NULL;");
        wln!(self, "static P_THREAD_LOCAL int64_t __p_co_count = 0;");
        wln!(self, "static P_THREAD_LOCAL int64_t __p_co_cap = 0;");
        wln!(self, "static P_THREAD_LOCAL int64_t __p_co_total = 0;");
        wln!(self, "static P_THREAD_LOCAL __p_co* __p_co_cur = NULL;");
        wln!(self, "#ifdef _WIN32");
        wln!(self, "static P_THREAD_LOCAL void* __p_co_sched = NULL;");
        wln!(self, "#else");
        wln!(self, "static P_THREAD_LOCAL __p_ctx_t __p_co_sched;");
        wln!(self, "#endif");
        wln!(self, "#define __P_CO_TAG 0x7FA5");
        wln!(self, "static int64_t __p_co_now(void) {{");
        wln!(self, "#ifdef _WIN32");
        wln!(self, "    return (int64_t)GetTickCount64();");
        wln!(self, "#else");
        wln!(self, "    struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t);");
        wln!(self, "    return (int64_t)t.tv_sec * 1000 + t.tv_nsec / 1000000;");
        wln!(self, "#endif");
        wln!(self, "}}");
        wln!(self, "#ifndef _WIN32");
        wln!(self, "#include <sys/mman.h>");
        wln!(self, "#endif");
        wln!(self, "/* A task stack on POSIX, with a guard page at its low end. */");
        wln!(self, "#define P_CO_STACK (256 * 1024 + 4096)");
        wln!(self, "/* macOS/iOS have no ucontext on arm64 (and only deprecated it on x86_64),");
        wln!(self, "   so coroutines there use a direct callee-saved register + sp switch.");
        wln!(self, "   A new task starts through __p_co_enter_start, which pulls the __p_co*");
        wln!(self, "   out of a fabricated frame register (x19 on arm64, r15 on x86_64). */");
        wln!(self, "#if defined(__APPLE__)");
        wln!(self, "void __p_co_switch(void** save_sp, void** load_sp);");
        wln!(self, "void __p_co_enter_start(void);");
        wln!(self, "#if defined(__x86_64__)");
        wln!(self, "__asm__(");
        wln!(self, "    \".text\\n\"");
        wln!(self, "    \".global ___p_co_switch\\n\"");
        wln!(self, "    \".p2align 4\\n\"");
        wln!(self, "    \"___p_co_switch:\\n\"");
        wln!(self, "    \"    pushq %rbp\\n\"");
        wln!(self, "    \"    pushq %rbx\\n\"");
        wln!(self, "    \"    pushq %r12\\n\"");
        wln!(self, "    \"    pushq %r13\\n\"");
        wln!(self, "    \"    pushq %r14\\n\"");
        wln!(self, "    \"    pushq %r15\\n\"");
        wln!(self, "    \"    movq %rsp, (%rdi)\\n\"");
        wln!(self, "    \"    movq (%rsi), %rsp\\n\"");
        wln!(self, "    \"    popq %r15\\n\"");
        wln!(self, "    \"    popq %r14\\n\"");
        wln!(self, "    \"    popq %r13\\n\"");
        wln!(self, "    \"    popq %r12\\n\"");
        wln!(self, "    \"    popq %rbx\\n\"");
        wln!(self, "    \"    popq %rbp\\n\"");
        wln!(self, "    \"    retq\\n\"");
        wln!(self, "    \".global ___p_co_enter_start\\n\"");
        wln!(self, "    \".p2align 4\\n\"");
        wln!(self, "    \"___p_co_enter_start:\\n\"");
        wln!(self, "    \"    movq %r15, %rdi\\n\"");
        wln!(self, "    \"    jmp ___p_co_body_arg\\n\"");
        wln!(self, ");");
        wln!(self, "#elif defined(__aarch64__)");
        wln!(self, "__asm__(");
        wln!(self, "    \".text\\n\"");
        wln!(self, "    \".global ___p_co_switch\\n\"");
        wln!(self, "    \".p2align 4\\n\"");
        wln!(self, "    \"___p_co_switch:\\n\"");
        wln!(self, "    \"    sub sp, sp, #112\\n\"");
        wln!(self, "    \"    stp x19, x20, [sp, #0]\\n\"");
        wln!(self, "    \"    stp x21, x22, [sp, #16]\\n\"");
        wln!(self, "    \"    stp x23, x24, [sp, #32]\\n\"");
        wln!(self, "    \"    stp x25, x26, [sp, #48]\\n\"");
        wln!(self, "    \"    stp x27, x28, [sp, #64]\\n\"");
        wln!(self, "    \"    stp x29, x30, [sp, #80]\\n\"");
        wln!(self, "    \"    mov x9, sp\\n\"");
        wln!(self, "    \"    str x9, [x0]\\n\"");
        wln!(self, "    \"    ldr x9, [x1]\\n\"");
        wln!(self, "    \"    mov sp, x9\\n\"");
        wln!(self, "    \"    ldp x19, x20, [sp, #0]\\n\"");
        wln!(self, "    \"    ldp x21, x22, [sp, #16]\\n\"");
        wln!(self, "    \"    ldp x23, x24, [sp, #32]\\n\"");
        wln!(self, "    \"    ldp x25, x26, [sp, #48]\\n\"");
        wln!(self, "    \"    ldp x27, x28, [sp, #64]\\n\"");
        wln!(self, "    \"    ldp x29, x30, [sp, #80]\\n\"");
        wln!(self, "    \"    add sp, sp, #112\\n\"");
        wln!(self, "    \"    ret\\n\"");
        wln!(self, "    \".global ___p_co_enter_start\\n\"");
        wln!(self, "    \".p2align 4\\n\"");
        wln!(self, "    \"___p_co_enter_start:\\n\"");
        wln!(self, "    \"    mov x0, x19\\n\"");
        wln!(self, "    \"    b ___p_co_body_arg\\n\"");
        wln!(self, ");");
        wln!(self, "#else");
        wln!(self, "#error \"unsupported Apple architecture for coroutine switch\"");
        wln!(self, "#endif");
        wln!(self, "#endif");
        wln!(self, "static void __p_co_leave(void) {{");
        wln!(self, "    __p_co* c = __p_co_cur;");
        wln!(self, "    __p_co* back = c->back;");
        wln!(self, "    c->back = NULL;");
        wln!(self, "    __p_co_cur = back;");
        wln!(self, "#ifdef _WIN32");
        wln!(self, "    SwitchToFiber(back ? back->fiber : __p_co_sched);");
        wln!(self, "#elif defined(__APPLE__)");
        wln!(self, "    __p_co_switch(&c->ctx.sp, back ? &back->ctx.sp : &__p_co_sched.sp);");
        wln!(self, "#else");
        wln!(self, "    swapcontext(&c->ctx, back ? &back->ctx : &__p_co_sched);");
        wln!(self, "#endif");
        wln!(self, "}}");
        wln!(self, "static void __p_co_enter(__p_co* c) {{");
        wln!(self, "    __p_co* from = __p_co_cur;");
        wln!(self, "    __p_co_cur = c;");
        wln!(self, "#ifdef _WIN32");
        wln!(self, "    (void)from;");
        wln!(self, "    SwitchToFiber(c->fiber);");
        wln!(self, "#elif defined(__APPLE__)");
        wln!(self, "    __p_co_switch(from ? &from->ctx.sp : &__p_co_sched.sp, &c->ctx.sp);");
        wln!(self, "#else");
        wln!(self, "    swapcontext(from ? &from->ctx : &__p_co_sched, &c->ctx);");
        wln!(self, "#endif");
        wln!(self, "    if (c->done) {{");
        wln!(self, "#ifdef _WIN32");
        wln!(self, "        DeleteFiber(c->fiber);");
        wln!(self, "#else");
        wln!(self, "        munmap(c->stack, P_CO_STACK);");
        wln!(self, "#endif");
        wln!(self, "    }}");
        wln!(self, "}}");
        wln!(self, "static void __p_co_body(__p_co* c) {{");
        wln!(self, "    int64_t (*f)() = c->fn;");
        wln!(self, "    int64_t* a = c->args;");
        wln!(self, "    switch (c->nargs) {{");
        wln!(self, "        case 0: c->result = ((int64_t (*)(void*))f)(NULL); break;");
        wln!(self, "        case 1: c->result = ((int64_t (*)(void*, int64_t))f)(NULL, a[0]); break;");
        wln!(self, "        case 2: c->result = ((int64_t (*)(void*, int64_t, int64_t))f)(NULL, a[0], a[1]); break;");
        wln!(self, "        case 3: c->result = ((int64_t (*)(void*, int64_t, int64_t, int64_t))f)(NULL, a[0], a[1], a[2]); break;");
        wln!(self, "        case 4: c->result = ((int64_t (*)(void*, int64_t, int64_t, int64_t, int64_t))f)(NULL, a[0], a[1], a[2], a[3]); break;");
        wln!(self, "        case 5: c->result = ((int64_t (*)(void*, int64_t, int64_t, int64_t, int64_t, int64_t))f)(NULL, a[0], a[1], a[2], a[3], a[4]); break;");
        wln!(self, "        case 6: c->result = ((int64_t (*)(void*, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t))f)(NULL, a[0], a[1], a[2], a[3], a[4], a[5]); break;");
        wln!(self, "        case 7: c->result = ((int64_t (*)(void*, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t))f)(NULL, a[0], a[1], a[2], a[3], a[4], a[5], a[6]); break;");
        wln!(self, "        default: c->result = ((int64_t (*)(void*, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t))f)(NULL, a[0], a[1], a[2], a[3], a[4], a[5], a[6], a[7]); break;");
        wln!(self, "    }}");
        wln!(self, "    c->done = 1;");
        wln!(self, "    __p_co_leave();");
        wln!(self, "}}");
        wln!(self, "#ifdef _WIN32");
        wln!(self, "static void WINAPI __p_co_start(void* p) {{ __p_co_body((__p_co*)p); }}");
        wln!(self, "#elif defined(__APPLE__)");
        wln!(self, "static void __p_co_body_arg(__p_co* c) __attribute__((used));");
        wln!(self, "static void __p_co_body_arg(__p_co* c) {{ __p_co_body(c); }}");
        wln!(self, "#else");
        wln!(self, "static void __p_co_start(unsigned lo, unsigned hi) {{ __p_co_body((__p_co*)(((uintptr_t)hi << 32) | lo)); }}");
        wln!(self, "#endif");
        wln!(self, "static __p_co* __p_co_new(const char* name, int64_t nargs, const int64_t* args) {{");
        wln!(self, "    int64_t (*fn)() = NULL;");
        wln!(self, "    for (int i = 0; i < p_thread_entry_count; i++) {{");
        wln!(self, "        if (strcmp(p_thread_entries[i].name, name) == 0) {{ fn = p_thread_entries[i].fn; break; }}");
        wln!(self, "    }}");
        wln!(self, "    if (!fn) p_panic(\"task: no such function\");");
        wln!(self, "#ifdef _WIN32");
        wln!(self, "    if (!__p_co_sched) __p_co_sched = ConvertThreadToFiber(NULL);");
        wln!(self, "#endif");
        wln!(self, "    if (__p_co_count == __p_co_cap) {{");
        wln!(self, "        __p_co_cap = __p_co_cap ? __p_co_cap * 2 : 64;");
        wln!(self, "        __p_cos = (__p_co**)realloc(__p_cos, (size_t)__p_co_cap * sizeof(__p_co*));");
        wln!(self, "    }}");
        wln!(self, "    __p_co* c = (__p_co*)calloc(1, sizeof(__p_co));");
        wln!(self, "    c->fn = fn; c->nargs = nargs; c->fd = -1;");
        wln!(self, "    for (int64_t i = 0; i < nargs && i < 8; i++) c->args[i] = args[i];");
        wln!(self, "#ifdef _WIN32");
        wln!(self, "    c->fiber = CreateFiberEx(16384, 1024 * 1024, 0, __p_co_start, c);");
        wln!(self, "    if (!c->fiber) p_panic(\"task: out of memory\");");
        wln!(self, "#else");
        wln!(self, "    c->stack = (char*)mmap(NULL, P_CO_STACK, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);");
        wln!(self, "    if (c->stack == MAP_FAILED) p_panic(\"task: out of memory\");");
        wln!(self, "    mprotect(c->stack, 4096, PROT_NONE);");
        wln!(self, "#if defined(__APPLE__)");
        wln!(self, "    {{");
        wln!(self, "        char* __top = c->stack + P_CO_STACK;");
        wln!(self, "#if defined(__x86_64__)");
        wln!(self, "        uint64_t* __fr = (uint64_t*)(__top - 64);");
        wln!(self, "        __fr[0] = (uint64_t)(uintptr_t)c;");
        wln!(self, "        __fr[6] = (uint64_t)(uintptr_t)__p_co_enter_start;");
        wln!(self, "#else");
        wln!(self, "        uint64_t* __fr = (uint64_t*)(__top - 112);");
        wln!(self, "        memset(__fr, 0, 112);");
        wln!(self, "        __fr[0] = (uint64_t)(uintptr_t)c;");
        wln!(self, "        __fr[11] = (uint64_t)(uintptr_t)__p_co_enter_start;");
        wln!(self, "#endif");
        wln!(self, "        c->ctx.sp = __fr;");
        wln!(self, "    }}");
        wln!(self, "#else");
        wln!(self, "    getcontext(&c->ctx);");
        wln!(self, "    c->ctx.uc_stack.ss_sp = c->stack;");
        wln!(self, "    c->ctx.uc_stack.ss_size = P_CO_STACK;");
        wln!(self, "    c->ctx.uc_link = NULL;");
        wln!(self, "    makecontext(&c->ctx, (void (*)(void))__p_co_start, 2, (unsigned)(uintptr_t)c, (unsigned)((uintptr_t)c >> 32));");
        wln!(self, "#endif");
        wln!(self, "#endif");
        wln!(self, "    __p_cos[__p_co_count++] = c;");
        wln!(self, "    __p_co_total++;");
        wln!(self, "    return c;");
        wln!(self, "}}");
        wln!(self, "/* One turn of every task that can run. Returns how many are unfinished;");
        wln!(self, "   ran says how many took their turn. */");
        wln!(self, "static int64_t __p_co_round(int64_t* ran) {{");
        wln!(self, "    int64_t kept = 0;");
        wln!(self, "    *ran = 0;");
        wln!(self, "    for (int64_t i = 0; i < __p_co_count; i++) {{");
        wln!(self, "        __p_co* c = __p_cos[i];");
        wln!(self, "        if (c->done) {{ if (c->detached) free(c); continue; }}");
        wln!(self, "        if (c->awaits && c->awaits->done) c->awaits = NULL;");
        wln!(self, "        if (!c->awaits && c->fd < 0 && !c->wake_ms) {{");
        wln!(self, "            (*ran)++;");
        wln!(self, "            __p_co_enter(c);");
        wln!(self, "            if (c->done) {{ if (c->detached) free(c); continue; }}");
        wln!(self, "        }}");
        wln!(self, "        __p_cos[kept++] = c;");
        wln!(self, "    }}");
        wln!(self, "    __p_co_count = kept;");
        wln!(self, "    return kept;");
        wln!(self, "}}");
        wln!(self, "/* Sleep until a waiting task can run, at most limit ms (-1: no limit). With");
        wln!(self, "   ran set, only look. Panics if no task ever will. Wakes the earliest");
        wln!(self, "   deadline only: the next pass takes the next, so timers fire in order. */");
        wln!(self, "static void __p_co_wait(int64_t ran, int64_t limit) {{");
        wln!(self, "    int64_t n = 0;");
        wln!(self, "    int64_t timeout = ran ? 0 : limit;");
        wln!(self, "    int64_t first = 0;");
        wln!(self, "    int64_t now = __p_co_now();");
        wln!(self, "#ifdef _WIN32");
        wln!(self, "    static P_THREAD_LOCAL WSAPOLLFD* fds = NULL;");
        wln!(self, "#else");
        wln!(self, "    static P_THREAD_LOCAL struct pollfd* fds = NULL;");
        wln!(self, "#endif");
        wln!(self, "    static P_THREAD_LOCAL int64_t cap = 0;");
        wln!(self, "    if (__p_co_count > cap) {{");
        wln!(self, "        cap = __p_co_count * 2;");
        wln!(self, "        fds = realloc(fds, (size_t)cap * sizeof(*fds));");
        wln!(self, "    }}");
        wln!(self, "    for (int64_t i = 0; i < __p_co_count; i++) {{");
        wln!(self, "        __p_co* c = __p_cos[i];");
        wln!(self, "        if (c->fd >= 0) {{");
        wln!(self, "            fds[n].fd = (c->fd);");
        wln!(self, "            fds[n].events = c->fd_write ? POLLOUT : POLLIN;");
        wln!(self, "            fds[n].revents = 0;");
        wln!(self, "            n++;");
        wln!(self, "        }}");
        wln!(self, "        if (c->wake_ms) {{");
        wln!(self, "            if (!first || c->wake_ms < first) first = c->wake_ms;");
        wln!(self, "            int64_t left = c->wake_ms > now ? c->wake_ms - now : 0;");
        wln!(self, "            if (timeout < 0 || left < timeout) timeout = left;");
        wln!(self, "        }}");
        wln!(self, "    }}");
        wln!(self, "    if (n == 0 && timeout < 0) p_panic(\"Tasks are deadlocked: each one awaits another\");");
        wln!(self, "    if (n > 0) {{");
        wln!(self, "#ifdef _WIN32");
        wln!(self, "        WSAPoll(fds, (ULONG)n, (INT)timeout);");
        wln!(self, "#else");
        wln!(self, "        poll(fds, (nfds_t)n, (int)timeout);");
        wln!(self, "#endif");
        wln!(self, "    }} else if (timeout > 0) {{");
        wln!(self, "#ifdef _WIN32");
        wln!(self, "        Sleep((DWORD)timeout);");
        wln!(self, "#else");
        wln!(self, "        poll(NULL, 0, (int)timeout);");
        wln!(self, "#endif");
        wln!(self, "    }}");
        wln!(self, "    now = __p_co_now();");
        wln!(self, "    int64_t k = 0;");
        wln!(self, "    for (int64_t i = 0; i < __p_co_count; i++) {{");
        wln!(self, "        __p_co* c = __p_cos[i];");
        wln!(self, "        int hit = 0;");
        wln!(self, "        if (c->fd >= 0) {{ hit = fds[k].revents != 0; k++; }}");
        wln!(self, "        if (hit) {{ c->ready = 1; c->fd = -1; c->wake_ms = 0; }}");
        wln!(self, "        else if (c->wake_ms == first && first && first <= now) {{ c->ready = 0; c->fd = -1; c->wake_ms = 0; }}");
        wln!(self, "    }}");
        wln!(self, "}}");
        wln!(self, "int64_t p_co_go(const char* name, int64_t arg) {{ return (int64_t)__p_co_new(name, 1, &arg); }}");
        wln!(self, "int64_t p_co_async(const char* name, int64_t nargs, ...) {{");
        wln!(self, "    int64_t args[8] = {{0}};");
        wln!(self, "    va_list ap;");
        wln!(self, "    va_start(ap, nargs);");
        wln!(self, "    for (int64_t i = 0; i < nargs && i < 8; i++) args[i] = va_arg(ap, int64_t);");
        wln!(self, "    va_end(ap);");
        wln!(self, "    __p_co* c = __p_co_new(name, nargs, args);");
        wln!(self, "    c->back = __p_co_cur;");
        wln!(self, "    __p_co_enter(c);");
        wln!(self, "    return (int64_t)((uint64_t)__P_CO_TAG << 48 | (uint64_t)(uintptr_t)c);");
        wln!(self, "}}");
        // p_co_spawn(name, nargs, args...): `spawn f()` — a green task (M3).
        // Runs to its first yield immediately, like p_co_async.
        wln!(self, "int64_t p_co_spawn(const char* name, int64_t nargs, ...) {{");
        wln!(self, "    va_list ap; va_start(ap, nargs);");
        wln!(self, "    int64_t args[8];");
        wln!(self, "    for (int64_t i = 0; i < nargs && i < 8; i++) args[i] = va_arg(ap, int64_t);");
        wln!(self, "    va_end(ap);");
        wln!(self, "    __p_co* c = __p_co_new(name, nargs, args);");
        wln!(self, "    c->back = __p_co_cur;");
        wln!(self, "    __p_co_enter(c);");
        wln!(self, "    return (int64_t)((uint64_t)__P_CO_TAG << 48 | (uint64_t)(uintptr_t)c);");
        wln!(self, "}}");
        // p_co_tick(): loop-backedge safepoint (M5) — yield when a sibling
        // task waits for this thread's single scheduler.
        wln!(self, "void p_co_tick(void) {{ if (__p_co_cur && __p_co_count > 1) __p_co_leave(); }}");
        // p_co_pool_call(name, nargs, argv): the blocking pool exists only in
        // the native Windows runtime — run the call inline here.
        wln!(self, "int64_t p_co_pool_call(const char* name, int64_t nargs, const int64_t* argv) {{");
        wln!(self, "    int64_t (*fn)() = NULL;");
        wln!(self, "    for (int i = 0; i < p_thread_entry_count; i++) {{");
        wln!(self, "        if (strcmp(p_thread_entries[i].name, name) == 0) {{ fn = p_thread_entries[i].fn; break; }}");
        wln!(self, "    }}");
        wln!(self, "    if (!fn) {{ p_panic(\"pool call: no such function\"); return 0; }}");
        wln!(self, "    const int64_t* a = argv;");
        wln!(self, "    switch (nargs) {{");
        wln!(self, "        case 0: return ((int64_t (*)(void*))fn)(NULL);");
        wln!(self, "        case 1: return ((int64_t (*)(void*, int64_t))fn)(NULL, a[0]);");
        wln!(self, "        case 2: return ((int64_t (*)(void*, int64_t, int64_t))fn)(NULL, a[0], a[1]);");
        wln!(self, "        case 3: return ((int64_t (*)(void*, int64_t, int64_t, int64_t))fn)(NULL, a[0], a[1], a[2]);");
        wln!(self, "        default: return ((int64_t (*)(void*, int64_t, int64_t, int64_t, int64_t))fn)(NULL, a[0], a[1], a[2], a[3]);");
        wln!(self, "    }}");
        wln!(self, "}}");
        wln!(self, "void p_co_yield(void) {{ if (__p_co_cur) __p_co_leave(); }}");
        wln!(self, "int64_t p_co_run(void) {{");
        wln!(self, "    for (;;) {{");
        wln!(self, "        int64_t ran;");
        wln!(self, "        if (__p_co_round(&ran) == 0) return __p_co_total;");
        wln!(self, "        __p_co_wait(ran, -1);");
        wln!(self, "    }}");
        wln!(self, "}}");
        wln!(self, "static int64_t __p_co_await(int64_t future) {{");
        wln!(self, "    __p_co* c = (__p_co*)(uintptr_t)((uint64_t)future & 0xFFFFFFFFFFFFULL);");
        wln!(self, "    while (!c->done) {{");
        wln!(self, "        if (__p_co_cur) {{");
        wln!(self, "            __p_co_cur->awaits = c;");
        wln!(self, "            __p_co_leave();");
        wln!(self, "        }} else {{");
        wln!(self, "            int64_t ran;");
        wln!(self, "            __p_co_round(&ran);");
        wln!(self, "            if (!c->done) __p_co_wait(ran, -1);");
        wln!(self, "        }}");
        wln!(self, "    }}");
        wln!(self, "    return c->result;");
        wln!(self, "}}");
        wln!(self, "int64_t p_co_sleep(int64_t ms) {{");
        wln!(self, "    if (__p_co_cur) {{");
        wln!(self, "        __p_co_cur->wake_ms = __p_co_now() + (ms > 0 ? ms : 0) + 1;");
        wln!(self, "        __p_co_leave();");
        wln!(self, "        return 0;");
        wln!(self, "    }}");
        wln!(self, "    int64_t end = __p_co_now() + ms;");
        wln!(self, "    for (;;) {{");
        wln!(self, "        int64_t ran;");
        wln!(self, "        int64_t live = __p_co_round(&ran);");
        wln!(self, "        int64_t left = end - __p_co_now();");
        wln!(self, "        if (left <= 0) return 0;");
        wln!(self, "        if (live) __p_co_wait(ran, left);");
        wln!(self, "        else {{");
        wln!(self, "#ifdef _WIN32");
        wln!(self, "            Sleep((DWORD)left);");
        wln!(self, "#else");
        wln!(self, "            poll(NULL, 0, (int)left);");
        wln!(self, "#endif");
        wln!(self, "        }}");
        wln!(self, "    }}");
        wln!(self, "}}");
        wln!(self, "int64_t p_co_wait_fd(int64_t fd, int64_t write, int64_t timeout_ms) {{");
        wln!(self, "    if (__p_co_cur) {{");
        wln!(self, "        __p_co_cur->fd = fd;");
        wln!(self, "        __p_co_cur->fd_write = write;");
        wln!(self, "        __p_co_cur->wake_ms = timeout_ms >= 0 ? __p_co_now() + timeout_ms + 1 : 0;");
        wln!(self, "        __p_co_leave();");
        wln!(self, "        return __p_co_cur->ready;");
        wln!(self, "    }}");
        wln!(self, "#ifdef _WIN32");
        wln!(self, "    WSAPOLLFD one;");
        wln!(self, "    one.fd = (SOCKET)fd; one.events = write ? POLLOUT : POLLIN; one.revents = 0;");
        wln!(self, "    return WSAPoll(&one, 1, (INT)timeout_ms) > 0;");
        wln!(self, "#else");
        wln!(self, "    struct pollfd one;");
        wln!(self, "    one.fd = (int)fd; one.events = write ? POLLOUT : POLLIN; one.revents = 0;");
        wln!(self, "    return poll(&one, 1, (int)timeout_ms) > 0;");
        wln!(self, "#endif");
        wln!(self, "}}");
        wln!(self, "void p_co_detach(int64_t t) {{");
        wln!(self, "    __p_co* c = (__p_co*)(uintptr_t)t;");
        wln!(self, "    if (c->done) free(c);");
        wln!(self, "    else c->detached = 1;");
        wln!(self, "}}");
        wln!(self, "int64_t p_co_done(int64_t t) {{ return (int64_t)((__p_co*)(uintptr_t)t)->done; }}");
        wln!(self, "int64_t p_co_result(int64_t t) {{ return ((__p_co*)(uintptr_t)t)->result; }}");
        wln!(self, "#ifdef _WIN32");
        wln!(self, "#define __P_CO_BLOCKED() (WSAGetLastError() == WSAEWOULDBLOCK)");
        wln!(self, "#else");
        wln!(self, "#include <errno.h>");
        wln!(self, "#include <fcntl.h>");
        wln!(self, "#define __P_CO_BLOCKED() (errno == EAGAIN || errno == EWOULDBLOCK)");
        wln!(self, "#endif");
        wln!(self, "static void __p_co_nonblock(int64_t fd) {{");
        wln!(self, "#ifdef _WIN32");
        wln!(self, "    u_long on = 1;");
        wln!(self, "    ioctlsocket((SOCKET)fd, FIONBIO, &on);");
        wln!(self, "#else");
        wln!(self, "    fcntl((int)fd, F_SETFL, fcntl((int)fd, F_GETFL, 0) | O_NONBLOCK);");
        wln!(self, "#endif");
        wln!(self, "}}");
        wln!(self, "int64_t p_co_accept(int64_t fd) {{");
        wln!(self, "    p_co_wait_fd(fd, 0, -1);");
        wln!(self, "    int64_t c = p_socket_accept(fd);");
        wln!(self, "    if (c >= 0) __p_co_nonblock(c);");
        wln!(self, "    return c;");
        wln!(self, "}}");
        wln!(self, "#ifdef _WIN32");
        wln!(self, "static void init_winsock(void);");
        wln!(self, "#endif");
        wln!(self, "int64_t p_co_connect(const char* host, int64_t port) {{");
        wln!(self, "#ifdef _WIN32");
        wln!(self, "    init_winsock();");
        wln!(self, "#endif");
        wln!(self, "    char service[16];");
        wln!(self, "    struct addrinfo hints, *res = NULL;");
        wln!(self, "    memset(&hints, 0, sizeof(hints));");
        wln!(self, "    hints.ai_family = AF_INET;");
        wln!(self, "    hints.ai_socktype = SOCK_STREAM;");
        wln!(self, "    snprintf(service, sizeof(service), \"%lld\", (long long)port);");
        wln!(self, "    if (getaddrinfo(host, service, &hints, &res) != 0 || !res) return -1;");
        wln!(self, "    int64_t s = (int64_t)socket(res->ai_family, res->ai_socktype, 0);");
        wln!(self, "    if (s >= 0 && connect((SOCKET)s, res->ai_addr, (int)res->ai_addrlen) != 0) {{");
        wln!(self, "        p_socket_close(s);");
        wln!(self, "        s = -1;");
        wln!(self, "    }}");
        wln!(self, "    freeaddrinfo(res);");
        wln!(self, "    if (s >= 0) __p_co_nonblock(s);");
        wln!(self, "    return s;");
        wln!(self, "}}");
        wln!(self, "int64_t p_co_recv(int64_t fd, int64_t buf, int64_t len, int64_t timeout_ms) {{");
        wln!(self, "    for (;;) {{");
        wln!(self, "        int64_t n = p_socket_read(fd, (char*)(uintptr_t)buf, len);");
        wln!(self, "        if (n >= 0) return n;");
        wln!(self, "        if (!__P_CO_BLOCKED()) return -1;");
        wln!(self, "        if (!p_co_wait_fd(fd, 0, timeout_ms)) return -2;");
        wln!(self, "    }}");
        wln!(self, "}}");
        wln!(self, "int64_t p_co_send(int64_t fd, int64_t buf, int64_t len) {{");
        wln!(self, "    int64_t done = 0;");
        wln!(self, "    while (done < len) {{");
        wln!(self, "        int64_t n = p_socket_write(fd, (const char*)(uintptr_t)buf + done, len - done);");
        wln!(self, "        if (n > 0) done += n;");
        wln!(self, "        else if (n < 0 && !__P_CO_BLOCKED()) return -1;");
        wln!(self, "        else if (!p_co_wait_fd(fd, 1, 30000)) return -1;");
        wln!(self, "    }}");
        wln!(self, "    return done;");
        wln!(self, "}}");
        wln!(self, "static void* p_thread_wrapper(void* arg) {");
        wln!(self, "    p_thread_arg_t* ta = (p_thread_arg_t*)arg;");
        wln!(self, "    __p_thread_guard_init();");
        wln!(self, "    int64_t result = 0;");
        wln!(self, "    // Fides functions have an implicit __env param (void*) as first arg.");
        wln!(self, "    // Pass NULL for __env, then the user-provided args.");
        wln!(self, "    switch (ta->nargs) {");
        wln!(self, "        case 0: { typedef int64_t (*f0)(void*); f0 f = (f0)ta->fn; result = f(NULL); break; }");
        wln!(self, "        case 1: { typedef int64_t (*f1)(void*,int64_t); f1 f = (f1)ta->fn; result = f(NULL, ta->args[0]); break; }");
        wln!(self, "        case 2: { typedef int64_t (*f2)(void*,int64_t,int64_t); f2 f = (f2)ta->fn; result = f(NULL, ta->args[0], ta->args[1]); break; }");
        wln!(self, "        case 3: { typedef int64_t (*f3)(void*,int64_t,int64_t,int64_t); f3 f = (f3)ta->fn; result = f(NULL, ta->args[0], ta->args[1], ta->args[2]); break; }");
        wln!(self, "        default: { typedef int64_t (*f4)(void*,int64_t,int64_t,int64_t,int64_t); f4 f = (f4)ta->fn; result = f(NULL, ta->args[0], ta->args[1], ta->args[2], ta->args[3]); break; }");
        wln!(self, "    }");
        wln!(self, "    if (ta->done) atomic_store(ta->done, 1);");
        wln!(self, "    __p_thread_guard_done();");
        wln!(self, "    return (void*)(intptr_t)result;");
        wln!(self, "}");
        // Phase A1: Executor + non-blocking task poll
        // Executor: just an ID — tasks are tracked via the thread handle table.
        // Task done flags: maps future handle (negative index) to done flag.
        wln!(self, "static atomic_int p_task_done_flags[256];");
        wln!(self, "static int p_executor_count = 0;");
        wln!(self, "int64_t p_executor_new(void) { return (int64_t)(p_executor_count++); }");
        wln!(self, "int64_t p_executor_spawn(int64_t exec, const char* func_name, int64_t num_args, ...) {");
        wln!(self, "    (void)exec;");
        wln!(self, "    int64_t (*fn)() = NULL;");
        wln!(self, "    for (int i = 0; i < p_thread_entry_count; i++) {");
        wln!(self, "        if (strcmp(p_thread_entries[i].name, func_name) == 0) { fn = p_thread_entries[i].fn; break; }");
        wln!(self, "    }");
        wln!(self, "    if (!fn) return -1;");
        wln!(self, "    p_thread_arg_t* ta = (p_thread_arg_t*)malloc(sizeof(p_thread_arg_t));");
        wln!(self, "    ta->fn = fn; ta->nargs = num_args;");
        wln!(self, "    va_list ap; va_start(ap, num_args);");
        wln!(self, "    for (int64_t i = 0; i < num_args && i < 8; i++) ta->args[i] = va_arg(ap, int64_t);");
        wln!(self, "    va_end(ap);");
        wln!(self, "    int idx = p_thread_handle_count++;");
        wln!(self, "    atomic_init(&p_task_done_flags[idx], 0);");
        wln!(self, "    ta->done = &p_task_done_flags[idx];");
        wln!(self, "    pthread_t tid; pthread_create(&tid, NULL, p_thread_wrapper, ta);");
        wln!(self, "    p_thread_handles[idx] = tid;");
        wln!(self, "    return -(int64_t)(idx + 1);");
        wln!(self, "}");
        wln!(self, "int64_t p_task_poll(int64_t future) {");
        wln!(self, "    if (((uint64_t)future >> 48) == 0x7FA5) return p_future_poll(future);");
        wln!(self, "    if (future >= 0) return future; // eager future");
        wln!(self, "    int idx = -(future + 1);");
        wln!(self, "    if (idx < 0 || idx >= p_thread_handle_count) return 0;");
        wln!(self, "    if (p_thread_handles[idx] == 0) return p_task_results[idx]; // already joined");
        wln!(self, "    // A1: block until done (join). A2 will add non-blocking poll.");
        wln!(self, "    void* ret = NULL; pthread_join(p_thread_handles[idx], &ret);");
        wln!(self, "    p_task_results[idx] = (int64_t)(intptr_t)ret;");
        wln!(self, "    p_thread_handles[idx] = 0;");
        wln!(self, "    return p_task_results[idx];");
        wln!(self, "}");
        wln!(self, "bool p_task_is_ready(int64_t future) {");
        wln!(self, "    if (((uint64_t)future >> 48) == 0x7FA5) return p_co_done(future & 0xFFFFFFFFFFFFLL) != 0;");
        wln!(self, "    if (future >= 0) return true;");
        wln!(self, "    int idx = -(future + 1);");
        wln!(self, "    if (idx < 0 || idx >= p_thread_handle_count) return false;");
        wln!(self, "    return atomic_load(&p_task_done_flags[idx]) != 0;");
        wln!(self, "}");
        wln!(self, "int64_t p_executor_block_on(int64_t exec, int64_t future) {");
        wln!(self, "    (void)exec;");
        wln!(self, "    return p_future_poll(future);");
        wln!(self, "}");
        // Cancel the tasks of a scope: a task cannot be stopped mid-way, so
        // wait for any still running (no task outlives its scope), drop their
        // results (0, as in the interpreter), and return how many were cancelled.
        wln!(self, "int64_t p_executor_cancel(int64_t exec) {");
        wln!(self, "    (void)exec;");
        wln!(self, "    int64_t count = 0;");
        wln!(self, "    for (int i = 0; i < p_thread_handle_count; i++) {");
        wln!(self, "        if (p_thread_handles[i] == 0) continue; // already joined");
        wln!(self, "        int was_done = atomic_load(&p_task_done_flags[i]);");
        wln!(self, "        void* ret = NULL; pthread_join(p_thread_handles[i], &ret);");
        wln!(self, "        p_task_results[i] = was_done ? (int64_t)(intptr_t)ret : 0;");
        wln!(self, "        if (!was_done) count++;");
        wln!(self, "        p_thread_handles[i] = 0;");
        wln!(self, "    }");
        wln!(self, "    return count;");
        wln!(self, "}");
        wln!(self, "int64_t p_executor_run_all(int64_t exec) {");
        wln!(self, "    (void)exec;");
        wln!(self, "    int64_t count = 0;");
        wln!(self, "    for (int i = 0; i < p_thread_handle_count; i++) {");
        wln!(self, "        if (p_thread_handles[i] == 0) continue; // already joined");
        wln!(self, "        void* ret = NULL; pthread_join(p_thread_handles[i], &ret);");
        wln!(self, "        p_task_results[i] = (int64_t)(intptr_t)ret;");
        wln!(self, "        p_thread_handles[i] = 0; count++;");
        wln!(self, "    }");
        // spawn f() is a green task (M3): run every live task out before the
        // scope exits, then count the joined ones.
        wln!(self, "    count += p_co_run();");
        wln!(self, "    return count;");
        wln!(self, "}");
        // A2: Non-blocking poll — returns PENDING_SENTINEL if task not done
        wln!(self, "int64_t p_task_poll_nonblocking(int64_t future) {");
        wln!(self, "    if (((uint64_t)future >> 48) == 0x7FA5) return p_co_done(future & 0xFFFFFFFFFFFFLL) ? p_future_poll(future) : (int64_t)0x8000000000000001LL;");
        wln!(self, "    if (future >= 0) return future; // eager future");
        wln!(self, "    int idx = -(future + 1);");
        wln!(self, "    if (idx < 0 || idx >= p_thread_handle_count) return 0;");
        wln!(self, "    if (atomic_load(&p_task_done_flags[idx]) == 0) {");
        wln!(self, "        return (int64_t)0x8000000000000001LL; // PENDING_SENTINEL");
        wln!(self, "    }");
        wln!(self, "    if (p_thread_handles[idx] == 0) return p_task_results[idx]; // already joined");
        wln!(self, "    void* ret = NULL; pthread_join(p_thread_handles[idx], &ret);");
        wln!(self, "    p_task_results[idx] = (int64_t)(intptr_t)ret;");
        wln!(self, "    p_thread_handles[idx] = 0;");
        wln!(self, "    return p_task_results[idx];");
        wln!(self, "}");
        // A2: Non-blocking poll all — returns count of still-pending tasks
        wln!(self, "int64_t p_executor_poll_all(int64_t exec) {");
        wln!(self, "    (void)exec;");
        wln!(self, "    int64_t pending = 0;");
        wln!(self, "    for (int i = 0; i < p_thread_handle_count; i++) {");
        wln!(self, "        if (p_thread_handles[i] == 0) continue; // already joined");
        wln!(self, "        if (atomic_load(&p_task_done_flags[i]) == 0) { pending++; }");
        wln!(self, "        else { void* ret = NULL; pthread_join(p_thread_handles[i], &ret); p_task_results[i] = (int64_t)(intptr_t)ret; p_thread_handles[i] = 0; }");
        wln!(self, "    }");
        wln!(self, "    return pending;");
        wln!(self, "}");
        // ─── Phase A3: Non-blocking IO (using threads for async) ───
        // Each async IO operation spawns a thread that performs the IO
        // and stores the result. The returned Future handle can be polled.
        wln!(self, "#ifndef _WIN32");
        wln!(self, "#include <sys/socket.h>");
        wln!(self, "#include <netinet/in.h>");
        wln!(self, "#include <arpa/inet.h>");
        wln!(self, "#include <unistd.h>");
        wln!(self, "#include <fcntl.h>");
        wln!(self, "#endif");
        // Thread arg for async IO
        wln!(self, "typedef struct { int64_t sock; char* buf; int64_t len; int64_t result; atomic_int* done; int op; } p_io_arg_t;");
        wln!(self, "// op: 0=connect, 1=read, 2=write, 3=fs_read");
        wln!(self, "static void* p_io_worker(void* arg) {");
        wln!(self, "    p_io_arg_t* ia = (p_io_arg_t*)arg;");
        wln!(self, "    int64_t result = 0;");
        wln!(self, "    switch (ia->op) {");
        wln!(self, "        case 1: { // read");
        wln!(self, "            ssize_t n = recv((int)ia->sock, ia->buf, (size_t)ia->len, 0);");
        wln!(self, "            result = (n < 0) ? -1 : (int64_t)n;");
        wln!(self, "            break;");
        wln!(self, "        }");
        wln!(self, "        case 2: { // write");
        wln!(self, "            ssize_t n = send((int)ia->sock, ia->buf, (size_t)ia->len, 0);");
        wln!(self, "            result = (n < 0) ? -1 : (int64_t)n;");
        wln!(self, "            break;");
        wln!(self, "        }");
        wln!(self, "        case 3: { // fs_read");
        wln!(self, "            FILE* f = fopen((const char*)ia->sock, \"rb\");");
        wln!(self, "            if (f) {");
        wln!(self, "                size_t n = fread(ia->buf, 1, (size_t)ia->len, f);");
        wln!(self, "                result = (int64_t)n;");
        wln!(self, "                fclose(f);");
        wln!(self, "            } else { result = -1; }");
        wln!(self, "            break;");
        wln!(self, "        }");
        wln!(self, "        default: result = 0;");
        wln!(self, "    }");
        wln!(self, "    ia->result = result;");
        wln!(self, "    if (ia->done) atomic_store(ia->done, 1);");
        wln!(self, "    return (void*)(intptr_t)result;");
        wln!(self, "}");
        wln!(self, "// Helper: spawn an IO thread and return a Future handle");
        wln!(self, "static int64_t p_io_spawn(int op, int64_t sock, char* buf, int64_t len) {");
        wln!(self, "    int idx = p_thread_handle_count++;");
        wln!(self, "    atomic_init(&p_task_done_flags[idx], 0);");
        wln!(self, "    p_io_arg_t* ia = (p_io_arg_t*)malloc(sizeof(p_io_arg_t));");
        wln!(self, "    ia->sock = sock; ia->buf = buf; ia->len = len; ia->result = 0;");
        wln!(self, "    ia->done = &p_task_done_flags[idx]; ia->op = op;");
        wln!(self, "    pthread_t tid; pthread_create(&tid, NULL, p_io_worker, ia);");
        wln!(self, "    p_thread_handles[idx] = tid;");
        wln!(self, "    p_task_results[idx] = 0; // will be set by p_task_poll after join");
        wln!(self, "    return -(int64_t)(idx + 1);");
        wln!(self, "}");
        wln!(self, "int64_t p_net_connect(const char* host, int64_t port) {");
        wln!(self, "#ifdef _WIN32");
        wln!(self, "    { WSADATA d; static int ws = 0; if (!ws) { WSAStartup(MAKEWORD(2,2), &d); ws = 1; } }");
        wln!(self, "#endif");
        wln!(self, "    struct sockaddr_in addr = {0};");
        wln!(self, "    addr.sin_family = AF_INET;");
        wln!(self, "    addr.sin_port = htons((uint16_t)port);");
        wln!(self, "#ifdef _WIN32");
        wln!(self, "    if (InetPtonA(AF_INET, host, &addr.sin_addr) != 1) {");
        wln!(self, "#else");
        wln!(self, "    if (inet_pton(AF_INET, host, &addr.sin_addr) != 1) {");
        wln!(self, "#endif");
        wln!(self, "        // Not a dotted IP — resolve via getaddrinfo.");
        wln!(self, "        struct addrinfo hints = {0}, *res = NULL;");
        wln!(self, "        hints.ai_family = AF_INET; hints.ai_socktype = SOCK_STREAM;");
        wln!(self, "        char portbuf[16]; snprintf(portbuf, sizeof(portbuf), \"%lld\", (long long)port);");
        wln!(self, "        if (getaddrinfo(host, portbuf, &hints, &res) != 0 || !res) return -1;");
        wln!(self, "        addr = *(struct sockaddr_in*)res->ai_addr;");
        wln!(self, "        freeaddrinfo(res);");
        wln!(self, "    }");
        wln!(self, "    int sock = socket(AF_INET, SOCK_STREAM, 0);");
        wln!(self, "    if (sock < 0) return -1;");
        wln!(self, "    if (connect(sock, (struct sockaddr*)&addr, sizeof(addr)) < 0) {");
        wln!(self, "#ifdef _WIN32");
        wln!(self, "        closesocket(sock);");
        wln!(self, "#else");
        wln!(self, "        close(sock);");
        wln!(self, "#endif");
        wln!(self, "        return -1;");
        wln!(self, "    }");
        wln!(self, "    // Return the socket FD as an eager future (positive = ready)");
        wln!(self, "    return (int64_t)sock;");
        wln!(self, "}");
        wln!(self, "int64_t p_net_read(int64_t sock, char* buf, int64_t len) {");
        wln!(self, "    return p_io_spawn(1, sock, buf, len);");
        wln!(self, "}");
        wln!(self, "int64_t p_net_write(int64_t sock, const char* buf, int64_t len) {");
        wln!(self, "    return p_io_spawn(2, sock, (char*)buf, len);");
        wln!(self, "}");
        wln!(self, "void p_net_close(int64_t sock) {");
        wln!(self, "#ifdef _WIN32");
        wln!(self, "    closesocket((SOCKET)sock);");
        wln!(self, "#else");
        wln!(self, "    close((int)sock);");
        wln!(self, "#endif");
        wln!(self, "}");
        wln!(self, "int64_t p_fs_read_async(const char* path, char* buf, int64_t len) {");
        wln!(self, "    // Use sock field to pass the path pointer (op=3 reads it as path)");
        wln!(self, "    return p_io_spawn(3, (int64_t)(intptr_t)path, buf, len);");
        wln!(self, "}");
        wln!(self, "int64_t p_thread_spawn(const char* func_name, int64_t num_args, ...) {");
        wln!(self, "    // Look up function by name");
        wln!(self, "    int64_t (*fn)() = NULL;");
        wln!(self, "    for (int i = 0; i < p_thread_entry_count; i++) {");
        wln!(self, "        if (strcmp(p_thread_entries[i].name, func_name) == 0) {");
        wln!(self, "            fn = p_thread_entries[i].fn;");
        wln!(self, "            break;");
        wln!(self, "        }");
        wln!(self, "    }");
        wln!(self, "    if (!fn) return -1;");
        wln!(self, "    p_thread_arg_t* ta = (p_thread_arg_t*)malloc(sizeof(p_thread_arg_t));");
        wln!(self, "    ta->fn = fn;");
        wln!(self, "    ta->nargs = num_args;");
        wln!(self, "    va_list ap; va_start(ap, num_args);");
        wln!(self, "    for (int64_t i = 0; i < num_args && i < 8; i++) ta->args[i] = va_arg(ap, int64_t);");
        wln!(self, "    va_end(ap);");
        wln!(self, "    int idx = p_thread_handle_count++;");
        wln!(self, "    atomic_init(&p_task_done_flags[idx], 0);");
        wln!(self, "    ta->done = &p_task_done_flags[idx];");
        wln!(self, "    pthread_t tid;");
        wln!(self, "    pthread_create(&tid, NULL, p_thread_wrapper, ta);");
        wln!(self, "    // Store thread handle and return negative index as Future");
        wln!(self, "    p_thread_handles[idx] = tid;");
        wln!(self, "    return -(int64_t)(idx + 1);");
        wln!(self, "}");
        // Shared memory — simple malloc-based, atomics use C11 stdatomic
        wln!(self, "int64_t p_shared_alloc(int64_t size) { if (size < 0) return 0; void* r = p_malloc(size); if (!r) { p_panic(\"p_shared_alloc: out of memory\"); } return (int64_t)(intptr_t)r; }");
        wln!(self, "int64_t p_atomic_load(int64_t addr) { return atomic_load((atomic_int_least64_t*)(intptr_t)addr); }");
        wln!(self, "void p_atomic_store(int64_t addr, int64_t val) { atomic_store((atomic_int_least64_t*)(intptr_t)addr, val); }");
        wln!(self, "bool p_atomic_cas(int64_t addr, int64_t expected, int64_t new_val) {");
        wln!(self, "    return atomic_compare_exchange_strong((atomic_int_least64_t*)(intptr_t)addr, &expected, new_val);");
        wln!(self, "}");
        wln!(self, "int64_t p_atomic_add(int64_t addr, int64_t val) { return atomic_fetch_add((atomic_int_least64_t*)(intptr_t)addr, val); }");
        wln!(self, "int64_t p_atomic_sub(int64_t addr, int64_t val) { return atomic_fetch_sub((atomic_int_least64_t*)(intptr_t)addr, val); }");
        // CA8: timeout(ms) { } — the running task's deadline-token slot.
        // One slot per OS thread (a plain slot under toolchains without TLS;
        // the compiler's own sources only use timeout blocks on one thread).
        wln!(self, "#if defined(__STDC_VERSION__) && __STDC_VERSION__ >= 201112L");
        wln!(self, "static _Thread_local int64_t __p_task_token;");
        wln!(self, "#elif defined(_WIN32)");
        wln!(self, "static __declspec(thread) int64_t __p_task_token;");
        wln!(self, "#else");
        wln!(self, "static int64_t __p_task_token;");
        wln!(self, "#endif");
        wln!(self, "int64_t p_task_token(void) { return __p_task_token; }");
        wln!(self, "int64_t p_task_set_token(int64_t tok) { int64_t old = __p_task_token; __p_task_token = tok; return old; }");
        wln!(self, "int64_t p_rc_incr(int64_t rc_addr, int64_t val) { (*(int64_t*)(intptr_t)rc_addr)++; return val; }");
        wln!(self, "void p_rc_decr(int64_t rc_addr, int64_t val) {");
        wln!(self, "    (void)val;");
        wln!(self, "    int64_t* rc = (int64_t*)(intptr_t)rc_addr;");
        wln!(self, "    (*rc)--;");
        wln!(self, "    if (*rc <= 0) { free((void*)(intptr_t)rc_addr); }");
        wln!(self, "}");
        // Mutex — use pthread_mutex_t allocated on heap
        wln!(self, "int64_t p_mutex_init(void) {");
        wln!(self, "    pthread_mutex_t* m = (pthread_mutex_t*)malloc(sizeof(pthread_mutex_t));");
        wln!(self, "    pthread_mutex_init(m, NULL);");
        wln!(self, "    return (int64_t)(intptr_t)m;");
        wln!(self, "}");
        wln!(self, "void p_mutex_lock(int64_t m) { pthread_mutex_lock((pthread_mutex_t*)(intptr_t)m); }");
        wln!(self, "void p_mutex_unlock(int64_t m) { pthread_mutex_unlock((pthread_mutex_t*)(intptr_t)m); }");
        // ─── Thread-local storage (pthread keys) ───
        wln!(self, "int64_t p_tls_create(void) {{ pthread_key_t key; pthread_key_create(&key, NULL); return (int64_t)key; }}");
        wln!(self, "int64_t p_tls_get(int64_t key) {{ return (int64_t)(intptr_t)pthread_getspecific((pthread_key_t)key); }}");
        wln!(self, "void p_tls_set(int64_t key, int64_t value) {{ pthread_setspecific((pthread_key_t)key, (void*)(intptr_t)value); }}");
        // ─── Channels (bounded MPSC queue with mutex + condvar) ───
        // Channel layout: { mutex, cond_not_empty, cond_not_full, head, tail, count, capacity, closed, buffer[capacity] }
        // head = next read index, tail = next write index, count = current items
        // (pthread types already defined above)
        wln!(self, "typedef struct {");
        wln!(self, "    pthread_mutex_t mutex;");
        wln!(self, "    pthread_cond_t not_empty;");
        wln!(self, "    pthread_cond_t not_full;");
        wln!(self, "    int64_t head;");
        wln!(self, "    int64_t tail;");
        wln!(self, "    int64_t count;");
        wln!(self, "    int64_t capacity;");
        wln!(self, "    int closed;");
        wln!(self, "    int64_t buffer[]; // flexible array member");
        wln!(self, "} p_channel_t;");
        wln!(self, "// PENDING_SENTINEL — returned by p_chan_try_recv when channel is empty");
        wln!(self, "#define P_CHAN_PENDING ((int64_t)0x8000000000000001LL)");
        wln!(self, "int64_t p_chan_create(int64_t capacity) {");
        wln!(self, "    if (capacity < 1) capacity = 1;");
        wln!(self, "    p_channel_t* ch = (p_channel_t*)malloc(sizeof(p_channel_t) + capacity * sizeof(int64_t));");
        wln!(self, "    pthread_mutex_init(&ch->mutex, NULL);");
        wln!(self, "    pthread_cond_init(&ch->not_empty, NULL);");
        wln!(self, "    pthread_cond_init(&ch->not_full, NULL);");
        wln!(self, "    ch->head = 0; ch->tail = 0; ch->count = 0;");
        wln!(self, "    ch->capacity = capacity;");
        wln!(self, "    ch->closed = 0;");
        wln!(self, "    return (int64_t)(intptr_t)ch;");
        wln!(self, "}");
        wln!(self, "bool p_chan_send(int64_t handle, int64_t val) {");
        wln!(self, "    p_channel_t* ch = (p_channel_t*)(intptr_t)handle;");
        wln!(self, "    if (!ch) return false;");
        wln!(self, "    pthread_mutex_lock(&ch->mutex);");
        wln!(self, "    // Block until there's space or the channel is closed");
        wln!(self, "    while (ch->count == ch->capacity && !ch->closed) {");
        wln!(self, "        pthread_cond_wait(&ch->not_full, &ch->mutex);");
        wln!(self, "    }");
        wln!(self, "    if (ch->closed) {");
        wln!(self, "        pthread_mutex_unlock(&ch->mutex);");
        wln!(self, "        return false;");
        wln!(self, "    }");
        wln!(self, "    ch->buffer[ch->tail] = val;");
        wln!(self, "    ch->tail = (ch->tail + 1) % ch->capacity;");
        wln!(self, "    ch->count++;");
        wln!(self, "    pthread_cond_signal(&ch->not_empty);");
        wln!(self, "    pthread_mutex_unlock(&ch->mutex);");
        wln!(self, "    return true;");
        wln!(self, "}");
        wln!(self, "int64_t p_chan_recv(int64_t handle) {");
        wln!(self, "    p_channel_t* ch = (p_channel_t*)(intptr_t)handle;");
        wln!(self, "    if (!ch) return 0;");
        wln!(self, "    pthread_mutex_lock(&ch->mutex);");
        wln!(self, "    // Block until there's an item or the channel is closed and empty");
        wln!(self, "    while (ch->count == 0 && !ch->closed) {");
        wln!(self, "        pthread_cond_wait(&ch->not_empty, &ch->mutex);");
        wln!(self, "    }");
        wln!(self, "    if (ch->count == 0) {");
        wln!(self, "        // Closed and empty");
        wln!(self, "        pthread_mutex_unlock(&ch->mutex);");
        wln!(self, "        return P_CHAN_PENDING;");
        wln!(self, "    }");
        wln!(self, "    int64_t val = ch->buffer[ch->head];");
        wln!(self, "    ch->head = (ch->head + 1) % ch->capacity;");
        wln!(self, "    ch->count--;");
        wln!(self, "    pthread_cond_signal(&ch->not_full);");
        wln!(self, "    pthread_mutex_unlock(&ch->mutex);");
        wln!(self, "    return val;");
        wln!(self, "}");
        wln!(self, "int64_t p_chan_try_recv(int64_t handle) {");
        wln!(self, "    p_channel_t* ch = (p_channel_t*)(intptr_t)handle;");
        wln!(self, "    if (!ch) return P_CHAN_PENDING;");
        wln!(self, "    pthread_mutex_lock(&ch->mutex);");
        wln!(self, "    if (ch->count == 0) {");
        wln!(self, "        int closed = ch->closed;");
        wln!(self, "        pthread_mutex_unlock(&ch->mutex);");
        wln!(self, "        return closed ? 0 : P_CHAN_PENDING;");
        wln!(self, "    }");
        wln!(self, "    int64_t val = ch->buffer[ch->head];");
        wln!(self, "    ch->head = (ch->head + 1) % ch->capacity;");
        wln!(self, "    ch->count--;");
        wln!(self, "    pthread_cond_signal(&ch->not_full);");
        wln!(self, "    pthread_mutex_unlock(&ch->mutex);");
        wln!(self, "    return val;");
        wln!(self, "}");
        wln!(self, "void p_chan_close(int64_t handle) {");
        wln!(self, "    p_channel_t* ch = (p_channel_t*)(intptr_t)handle;");
        wln!(self, "    if (!ch) return;");
        wln!(self, "    pthread_mutex_lock(&ch->mutex);");
        wln!(self, "    ch->closed = 1;");
        wln!(self, "    // Wake up all blocked senders and receivers");
        wln!(self, "    pthread_cond_broadcast(&ch->not_empty);");
        wln!(self, "    pthread_cond_broadcast(&ch->not_full);");
        wln!(self, "    pthread_mutex_unlock(&ch->mutex);");
        wln!(self, "}");
        wln!(self, "bool p_chan_is_closed(int64_t handle) {");
        wln!(self, "    p_channel_t* ch = (p_channel_t*)(intptr_t)handle;");
        wln!(self, "    if (!ch) return true;");
        wln!(self, "    pthread_mutex_lock(&ch->mutex);");
        wln!(self, "    int closed = ch->closed;");
        wln!(self, "    pthread_mutex_unlock(&ch->mutex);");
        wln!(self, "    return closed;");
        wln!(self, "}");
        // Dynamic loading builtins (Phase 7.7) — simulated to match interpreter
        wln!(self, "// Simulated dlopen: returns sequential handles (1, 2, ...) to match interpreter");
        wln!(self, "static int64_t dl_handle_counter = 0;");
        wln!(self, "int64_t p_dl_open(const char* path) {");
        wln!(self, "    if (!path || !*path) return 0;");
        wln!(self, "    return ++dl_handle_counter;");
        wln!(self, "}");
        wln!(self, "int64_t p_dl_sym(int64_t handle, const char* symbol) {");
        wln!(self, "    if (handle == 0) return 0;");
        wln!(self, "    if (!symbol || !*symbol) return 0;");
        wln!(self, "    return 0x1000 + handle * 0x100;");
        wln!(self, "}");
        wln!(self, "void p_dl_close(int64_t handle) {");
        wln!(self, "    (void)handle; // no-op in simulation");
        wln!(self, "}");
        wln!(self, "int64_t p_dl_call(int64_t func_ptr, int64_t arg) {");
        wln!(self, "    (void)func_ptr; // simulated: return arg unchanged");
        wln!(self, "    return arg;");
        wln!(self, "}");
        // Allocator builtins (Phase 2A.8) — simplified stubs
        wln!(self, "void* p_allocator_create(void* arg) { (void)arg; return (void*)1; }");
        wln!(self, "int64_t p_allocator_alloc(void* alloc, int64_t size) { (void)alloc; if (size < 0) return 0; return (int64_t)(intptr_t)malloc((size_t)size); }");
        wln!(self, "void p_allocator_free(void* alloc, int64_t ptr) { (void)alloc; free((void*)(intptr_t)ptr); }");
        wln!(self, "int64_t p_allocator_stats(void* alloc) { (void)alloc; return 0; }");
        wln!(self, "int64_t print(int64_t val) { char b[32]; int n = snprintf(b, sizeof b, \"%lld\", (long long)val); fwrite(b, 1, (size_t)n, stdout); return 0; }");
        wln!(self, "int64_t print_str(const char* s) { fwrite(s, 1, strlen(s), stdout); return 0; }");
        wln!(self, "");
        // String functions
        wln!(self, "bool p_string_contains(const char* s, const char* sub) {{ return s && sub && strstr(s, sub) != NULL; }}");
        wln!(self, "bool p_string_starts_with(const char* s, const char* prefix) {{");
        wln!(self, "    if (!s || !prefix) return false;");
        wln!(self, "    size_t plen = strlen(prefix);");
        wln!(self, "    return strncmp(s, prefix, plen) == 0;");
        wln!(self, "}}");
        wln!(self, "bool p_string_ends_with(const char* s, const char* suffix) {{");
        wln!(self, "    if (!s || !suffix) return false;");
        wln!(self, "    size_t slen = strlen(s), flen = strlen(suffix);");
        wln!(self, "    if (flen > slen) return false;");
        wln!(self, "    return strcmp(s + slen - flen, suffix) == 0;");
        wln!(self, "}}");
        wln!(self, "int64_t p_string_find(const char* s, const char* sub) {{");
        wln!(self, "    if (!s || !sub) return -1;");
        wln!(self, "    const char* p = strstr(s, sub);");
        wln!(self, "    return p ? (int64_t)(p - s) : -1;");
        wln!(self, "}}");
        wln!(self, "static char* p_string_trim__raw(const char* s);");
        wln!(self, "char* p_string_trim(const char* s) {{ return p_str_own_c(p_string_trim__raw(s)); }}");
        wln!(self, "static char* p_string_trim__raw(const char* s) {{");
        wln!(self, "    if (!s) return strdup(\"\");");
        wln!(self, "    while (*s == ' ' || *s == '\\t' || *s == '\\n' || *s == '\\r') s++;");
        wln!(self, "    size_t len = strlen(s);");
        wln!(self, "    while (len > 0 && (s[len-1] == ' ' || s[len-1] == '\\t' || s[len-1] == '\\n' || s[len-1] == '\\r')) len--;");
        wln!(self, "    char* result = (char*)malloc(len + 1);");
        wln!(self, "    memcpy(result, s, len);");
        wln!(self, "    result[len] = 0;");
        wln!(self, "    return result;");
        wln!(self, "}}");
        wln!(self, "static char* p_string_to_uppercase__raw(const char* s);");
        wln!(self, "char* p_string_to_uppercase(const char* s) {{ return p_str_own_c(p_string_to_uppercase__raw(s)); }}");
        wln!(self, "static char* p_string_to_uppercase__raw(const char* s) {{");
        wln!(self, "    if (!s) return strdup(\"\");");
        wln!(self, "    size_t len = strlen(s);");
        wln!(self, "    char* result = (char*)malloc(len + 1);");
        wln!(self, "    for (size_t i = 0; i < len; i++) result[i] = toupper((unsigned char)s[i]);");
        wln!(self, "    result[len] = 0;");
        wln!(self, "    return result;");
        wln!(self, "}}");
        wln!(self, "static char* p_string_to_lowercase__raw(const char* s);");
        wln!(self, "char* p_string_to_lowercase(const char* s) {{ return p_str_own_c(p_string_to_lowercase__raw(s)); }}");
        wln!(self, "static char* p_string_to_lowercase__raw(const char* s) {{");
        wln!(self, "    if (!s) return strdup(\"\");");
        wln!(self, "    size_t len = strlen(s);");
        wln!(self, "    char* result = (char*)malloc(len + 1);");
        wln!(self, "    for (size_t i = 0; i < len; i++) result[i] = tolower((unsigned char)s[i]);");
        wln!(self, "    result[len] = 0;");
        wln!(self, "    return result;");
        wln!(self, "}}");
        wln!(self, "static char* p_string_repeat__raw(const char* s, int64_t n);");
        wln!(self, "char* p_string_repeat(const char* s, int64_t n) {{ return p_str_own_c(p_string_repeat__raw(s, n)); }}");
        wln!(self, "static char* p_string_repeat__raw(const char* s, int64_t n) {{");
        wln!(self, "    if (!s || n < 0) return strdup(\"\");");
        wln!(self, "    size_t slen = strlen(s);");
        wln!(self, "    if (slen == 0 || n == 0) return strdup(\"\");");
        wln!(self, "    if (slen > SIZE_MAX / (size_t)n) return strdup(\"\");");
        wln!(self, "    size_t total = slen * (size_t)n + 1;");
        wln!(self, "    char* result = (char*)malloc(total);");
        wln!(self, "    if (!result) return strdup(\"\");");
        wln!(self, "    result[0] = 0;");
        wln!(self, "    for (int64_t i = 0; i < n; i++) strcat(result, s);");
        wln!(self, "    return result;");
        wln!(self, "}}");
        wln!(self, "static char* p_string_replace__raw(const char* s, const char* from, const char* to);");
        wln!(self, "char* p_string_replace(const char* s, const char* from, const char* to) {{ return p_str_own_c(p_string_replace__raw(s, from, to)); }}");
        wln!(self, "static char* p_string_replace__raw(const char* s, const char* from, const char* to) {{");
        wln!(self, "    if (!s) return strdup(\"\");");
        wln!(self, "    if (!from || !to || !*from) return strdup(s);");
        wln!(self, "    size_t slen = strlen(s), flen = strlen(from), tlen = strlen(to);");
        wln!(self, "    char* result = (char*)malloc(slen * (tlen > flen ? tlen : flen) + 1);");  // overestimate
        wln!(self, "    size_t ri = 0; size_t si = 0;");
        wln!(self, "    while (si < slen) {{");
        wln!(self, "        if (slen - si >= flen && strncmp(s + si, from, flen) == 0) {{");
        wln!(self, "            memcpy(result + ri, to, tlen); ri += tlen; si += flen;");
        wln!(self, "        }} else {{ result[ri++] = s[si++]; }}");
        wln!(self, "    }}");
        wln!(self, "    result[ri] = 0;");
        wln!(self, "    return result;");
        wln!(self, "}}");
        wln!(self, "int64_t p_string_split(const char* s, const char* delim) {{");
        wln!(self, "    PVec* v = p_vec_new();");
        wln!(self, "    if (!s || !delim) return (int64_t)v;");
        wln!(self, "    const char* start = s;");
        wln!(self, "    size_t dlen = strlen(delim);");
        wln!(self, "    while (*start) {{");
        wln!(self, "        const char* p = strstr(start, delim);");
        wln!(self, "        if (!p) {{ p_vec_push(v, (void*)__p_str_copy_c(start)); break; }}");
        wln!(self, "        size_t len = p - start;");
        wln!(self, "        char* part = __p_str_copy_n_c(start, len);");
        wln!(self, "        ");
        wln!(self, "        p_vec_push(v, (void*)part);");
        wln!(self, "        start = p + dlen;");
        wln!(self, "    }}");
        wln!(self, "    return (int64_t)v;");
        wln!(self, "}}");
        wln!(self, "int64_t p_string_parse_int(const char* s) {{ return s ? (int64_t)atoll(s) : 0; }}");
        wln!(self, "static char* p_string_char_at__raw(const char* s, int64_t idx);");
        wln!(self, "char* p_string_char_at(const char* s, int64_t idx) {{ return p_str_own_c(p_string_char_at__raw(s, idx)); }}");
        wln!(self, "static char* p_string_char_at__raw(const char* s, int64_t idx) {{");
        wln!(self, "    if (!s) return strdup(\"\");");
        wln!(self, "    char* result = (char*)malloc(2);");
        wln!(self, "    result[0] = s[idx]; result[1] = 0;");
        wln!(self, "    return result;");
        wln!(self, "}}");
        wln!(self, "char* p_string_substring(const char* s, int64_t start, int64_t end) {{");
        wln!(self, "    return p_string_slice(s, start, end);");
        wln!(self, "}}");
        wln!(self, "");
        // Additional vec functions
        wln!(self, "int64_t p_vec_capacity(PVec* v) {{ return v ? v->cap : 0; }}");
        wln!(self, "PVec* p_vec_clone(PVec* v) {{");
        wln!(self, "    PVec* c = p_vec_new();");
        wln!(self, "    for (int64_t i = 0; i < v->len; i++) p_vec_push(c, v->data[i]);");
        wln!(self, "    return c;");
        wln!(self, "}}");
        wln!(self, "bool p_vec_contains(PVec* v, void* val) {{");
        wln!(self, "    for (int64_t i = 0; i < v->len; i++) if (v->data[i] == val) return true;");
        wln!(self, "    return false;");
        wln!(self, "}}");
        wln!(self, "void p_vec_extend(PVec* v, PVec* other) {{");
        wln!(self, "    for (int64_t i = 0; i < other->len; i++) p_vec_push(v, other->data[i]);");
        wln!(self, "}}");
        wln!(self, "void* p_vec_first(PVec* v) {{ return v->len > 0 ? v->data[0] : NULL; }}");
        wln!(self, "void* p_vec_last(PVec* v) {{ return v->len > 0 ? v->data[v->len - 1] : NULL; }}");
        wln!(self, "void p_vec_insert(PVec* v, int64_t idx, void* val) {{");
        wln!(self, "    if (idx < 0 || idx > v->len) return;");
        wln!(self, "    if (v->len >= v->cap) {{ v->cap = v->cap == 0 ? 8 : v->cap * 2; v->data = (void**)realloc(v->data, v->cap * sizeof(void*)); }}");
        wln!(self, "    memmove(&v->data[idx+1], &v->data[idx], (v->len - idx) * sizeof(void*));");
        wln!(self, "    v->data[idx] = val; v->len++;");
        wln!(self, "}}");
        wln!(self, "void* p_vec_remove(PVec* v, int64_t idx) {{");
        wln!(self, "    if (idx < 0 || idx >= v->len) return NULL;");
        wln!(self, "    void* val = v->data[idx];");
        wln!(self, "    memmove(&v->data[idx], &v->data[idx+1], (v->len - idx - 1) * sizeof(void*));");
        wln!(self, "    v->len--;");
        wln!(self, "    return val;");
        wln!(self, "}}");
        wln!(self, "void p_vec_reverse(PVec* v) {{");
        wln!(self, "    for (int64_t i = 0, j = v->len - 1; i < j; i++, j--) {{ void* t = v->data[i]; v->data[i] = v->data[j]; v->data[j] = t; }}");
        wln!(self, "}}");
        wln!(self, "void p_vec_sort(PVec* v) {{");
        wln!(self, "    for (int64_t i = 0; i < v->len; i++)");
        wln!(self, "        for (int64_t j = i+1; j < v->len; j++)");
        wln!(self, "            if ((int64_t)v->data[i] > (int64_t)v->data[j]) {{ void* t = v->data[i]; v->data[i] = v->data[j]; v->data[j] = t; }}");
        wln!(self, "}}");
        wln!(self, "void p_vec_truncate(PVec* v, int64_t len) {{ if (len < v->len) v->len = len; }}");
        wln!(self, "");
        // Additional map functions
        wln!(self, "PMap* p_map_clone(PMap* m) {{");
        wln!(self, "    PMap* c = p_map_new();");
        wln!(self, "    for (int64_t i = 0; i < m->len; i++) p_map_insert(c, m->keys[i], m->vals[i]);");
        wln!(self, "    return c;");
        wln!(self, "}}");
        wln!(self, "int64_t p_map_get_or(PMap* m, const char* key, int64_t default_val) {{");
        wln!(self, "    for (int64_t i = 0; i < m->len; i++) if (strcmp(m->keys[i], key) == 0) return m->vals[i];");
        wln!(self, "    return default_val;");
        wln!(self, "}}");
        wln!(self, "");
        // p_to_str variants
        wln!(self, "char* p_to_str_vec(PVec* v) {{");
        wln!(self, "    char* result = strdup(\"[\");");
        wln!(self, "    for (int64_t i = 0; i < v->len; i++) {{");
        wln!(self, "        if (i > 0) {{ char* tmp = p_str_concat(result, \", \"); p_free((uint64_t*)result - 2); result = tmp; }}");
        wln!(self, "        char* s = p_to_str((int64_t)v->data[i]);");
        wln!(self, "        char* tmp = p_str_concat(result, s); p_free((uint64_t*)result - 2); p_free((uint64_t*)s - 2); result = tmp;");
        wln!(self, "    }}");
        wln!(self, "    char* tmp = p_str_concat(result, \"]\"); p_free((uint64_t*)result - 2); result = tmp;");
        wln!(self, "    return result;");
        wln!(self, "}}");
        wln!(self, "char* p_to_str_map(PMap* m) {{");
        wln!(self, "    if (!m) return strdup(\"{}\");");
        wln!(self, "    // Sort keys for deterministic output");
        wln!(self, "    int64_t* order = (int64_t*)malloc(m->len * sizeof(int64_t));");
        wln!(self, "    for (int64_t i = 0; i < m->len; i++) order[i] = i;");
        wln!(self, "    for (int64_t i = 0; i < m->len; i++)");
        wln!(self, "        for (int64_t j = i+1; j < m->len; j++)");
        wln!(self, "            if (strcmp(m->keys[order[i]], m->keys[order[j]]) > 0) {{ int64_t t = order[i]; order[i] = order[j]; order[j] = t; }}");
        wln!(self, "    char* result = strdup(\"{\");");
        wln!(self, "    for (int64_t i = 0; i < m->len; i++) {{");
        wln!(self, "        if (i > 0) {{ char* tmp = p_str_concat(result, \", \"); p_free((uint64_t*)result - 2); result = tmp; }}");
        wln!(self, "        char* tmp = p_str_concat(result, m->keys[order[i]]); p_free((uint64_t*)result - 2); result = tmp;");
        wln!(self, "        tmp = p_str_concat(result, \": \"); p_free((uint64_t*)result - 2); result = tmp;");
        wln!(self, "        char* vs = p_to_str(m->vals[order[i]]);");
        wln!(self, "        tmp = p_str_concat(result, vs); p_free((uint64_t*)result - 2); p_free((uint64_t*)vs - 2); result = tmp;");
        wln!(self, "    }}");
        wln!(self, "    char* tmp = p_str_concat(result, \"}\"); p_free((uint64_t*)result - 2); result = tmp;");
        wln!(self, "    free(order);");
        wln!(self, "    return result;");
        wln!(self, "}}");
        wln!(self, "char* p_to_str_str(const char* s) {{ return __p_str_copy_c(s ? s : \"\"); }}");
        // RT3, as fid's runtime: every one-byte string is one of 256 static
        // strings in the literal layout ([P_STR_STATIC][1] byte NUL), so
        // p_char_to_str (and core's one-byte slices, which call it) never
        // allocate. The 2-byte block it returned had no header, and a str is
        // checked for one when it is stored.
        wln!(self, "typedef struct { int64_t m; int64_t l; char s[8]; } __p_chr1_t;");
        wln!(self, "#define P_C1(c) { 0x4649444553545202ULL, 1LL, { (char)(c), 0 } }");
        wln!(self, "#define P_C1x8(c) P_C1(c), P_C1((c) + 1), P_C1((c) + 2), P_C1((c) + 3), P_C1((c) + 4), P_C1((c) + 5), P_C1((c) + 6), P_C1((c) + 7)");
        wln!(self, "#define P_C1x64(c) P_C1x8(c), P_C1x8((c) + 8), P_C1x8((c) + 16), P_C1x8((c) + 24), P_C1x8((c) + 32), P_C1x8((c) + 40), P_C1x8((c) + 48), P_C1x8((c) + 56)");
        wln!(self, "static const __p_chr1_t __p_chr1[256] = { P_C1x64(0), P_C1x64(64), P_C1x64(128), P_C1x64(192) };");
        wln!(self, "#undef P_C1x64");
        wln!(self, "#undef P_C1x8");
        wln!(self, "#undef P_C1");
        wln!(self, "char* p_char_to_str(int64_t val) { return (char*)__p_chr1[(uint8_t)val].s; }");
        wln!(self, "char* p_to_str_bool(bool val) {{ return __p_str_copy_c(val ? \"true\" : \"false\"); }}");
        // A counted string the caller owns, as fid's runtime gives: the
        // compiler's sources keep a number's text as a str.
        wln!(self, "static char* p_to_str_float__raw(double val) {{");
        wln!(self, "    char* buf = (char*)malloc(512);");
        wln!(self, "    // Match Rust's {{}} format: shortest representation that round-trips.");
        wln!(self, "    // Rust's Display for f64 always uses fixed-point (never scientific notation).");
        wln!(self, "    if (val == 0.0) {{ snprintf(buf, 512, \"0\"); return buf; }}");
        wln!(self, "    // Calculate required max precision from exponent.");
        wln!(self, "    // For 2.22e-16, we need prec=32 (16 zeros + 16 sig digits).");
        wln!(self, "    int exp = 0;");
        wln!(self, "    double absval = fabs(val);");
        wln!(self, "    if (absval >= 1.0) {{ while (absval >= 10.0) {{ absval /= 10.0; exp++; }} }}");
        wln!(self, "    else {{ while (absval < 1.0) {{ absval *= 10.0; exp--; }} }}");
        wln!(self, "    int max_prec = 17 + (exp < 0 ? -exp : 0);");
        wln!(self, "    if (max_prec > 350) max_prec = 350;");
        wln!(self, "    // Try increasing precision with %f format (no scientific notation)");
        wln!(self, "    for (int prec = 0; prec <= max_prec; prec++) {{");
        wln!(self, "        snprintf(buf, 512, \"%.*f\", prec, val);");
        wln!(self, "        double parsed = strtod(buf, NULL);");
        wln!(self, "        if (parsed == val) {{");
        wln!(self, "            // Trim trailing zeros after decimal point (e.g., \"10.0\" -> \"10\")");
        wln!(self, "            char* dot = strchr(buf, '.');");
        wln!(self, "            if (dot) {{");
        wln!(self, "                char* end = buf + strlen(buf) - 1;");
        wln!(self, "                while (end > dot && *end == '0') *end-- = '\\0';");
        wln!(self, "                if (end == dot) *end = '\\0'; /* remove trailing dot */");
        wln!(self, "            }}");
        wln!(self, "            return buf;");
        wln!(self, "        }}");
        wln!(self, "    }}");
        wln!(self, "    // If no precision round-trips, use max precision");
        wln!(self, "    snprintf(buf, 512, \"%.*f\", max_prec, val);");
        wln!(self, "    return buf;");
        wln!(self, "}}");
        wln!(self, "char* p_to_str_float(double val) {{ return p_str_own_c(p_to_str_float__raw(val)); }}");
        // Aliases for the new naming convention used by fstring lowering
        wln!(self, "char* p_float_to_str(double val) {{ return p_to_str_float(val); }}");
        wln!(self, "char* p_bool_to_str(bool val) {{ return p_to_str_bool(val); }}");
        wln!(self, "char* p_vec_to_str(PVec* v) {{ return p_to_str_vec(v); }}");
        // SH-4.1: String to float parsing
        wln!(self, "double p_str_to_float(const char* s) {{ if (!s) return 0.0; return atof(s); }}");
        // Float bit-pattern conversion (B5: preserve NaN/Inf/-0.0 in ConstFloat)
        wln!(self, "int64_t p_f64_to_bits(double val) {{ union {{ double d; int64_t i; }} u; u.d = val; return u.i; }}");
        wln!(self, "int64_t p_f32_to_bits(float val) {{ union {{ float f; int32_t i; }} u; u.f = val; return (int64_t)u.i; }}");
        wln!(self, "double p_f64_from_bits(int64_t bits) {{ union {{ double d; int64_t i; }} u; u.i = bits; return u.d; }}");
        wln!(self, "float p_f32_from_bits(int64_t bits) {{ union {{ float f; int32_t i; }} u; u.i = (int32_t)bits; return u.f; }}");
        wln!(self, "double p_int_to_float(int64_t val) {{ return (double)val; }}");
        wln!(self, "int64_t p_float_to_int(double val) {{ return (int64_t)val; }}");
        wln!(self, "int64_t p_str_to_int(const char* s) {{ if (!s) return 0; return atoll(s); }}");

        // ─── Socket builtins (native HTTP server, Phase 5D) ───
        wln!(self, "");
        wln!(self, "// Socket operations — native POSIX/Winsock implementation");
        wln!(self, "#ifdef _WIN32");
        wln!(self, "static int ws_initialized = 0;");
        wln!(self, "static void init_winsock(void) {");
        wln!(self, "    if (!ws_initialized) { WSADATA d; WSAStartup(MAKEWORD(2,2), &d); ws_initialized = 1; }");
        wln!(self, "}");
        wln!(self, "#endif");
        wln!(self, "");
        wln!(self, "int64_t p_socket_listen(int64_t port) {");
        wln!(self, "#ifdef _WIN32");
        wln!(self, "    init_winsock();");
        wln!(self, "    SOCKET s = socket(AF_INET, SOCK_STREAM, 0);");
        wln!(self, "    if (s == INVALID_SOCKET) return -1;");
        wln!(self, "#else");
        wln!(self, "    int s = socket(AF_INET, SOCK_STREAM, 0);");
        wln!(self, "    if (s < 0) return -1;");
        wln!(self, "#endif");
        wln!(self, "    int opt = 1;");
        wln!(self, "    setsockopt((int)s, SOL_SOCKET, SO_REUSEADDR, (char*)&opt, sizeof(opt));");
        wln!(self, "    struct sockaddr_in addr;");
        wln!(self, "    memset(&addr, 0, sizeof(addr));");
        wln!(self, "    addr.sin_family = AF_INET;");
        wln!(self, "    addr.sin_addr.s_addr = INADDR_ANY;");
        wln!(self, "    addr.sin_port = htons((int)port);");
        wln!(self, "    if (bind((int)s, (struct sockaddr*)&addr, sizeof(addr)) < 0) {");
        wln!(self, "#ifdef _WIN32");
        wln!(self, "        closesocket(s);");
        wln!(self, "#else");
        wln!(self, "        close(s);");
        wln!(self, "#endif");
        wln!(self, "        return -1;");
        wln!(self, "    }");
        wln!(self, "    if (listen((int)s, 10) < 0) {");
        wln!(self, "#ifdef _WIN32");
        wln!(self, "        closesocket(s);");
        wln!(self, "#else");
        wln!(self, "        close(s);");
        wln!(self, "#endif");
        wln!(self, "        return -1;");
        wln!(self, "    }");
        wln!(self, "    return (int64_t)s;");
        wln!(self, "}");
        wln!(self, "");
        wln!(self, "int64_t p_socket_accept(int64_t fd) {");
        wln!(self, "    struct sockaddr_in client;");
        wln!(self, "#ifdef _WIN32");
        wln!(self, "    int clen = sizeof(client);");
        wln!(self, "    SOCKET c = accept((SOCKET)fd, (struct sockaddr*)&client, &clen);");
        wln!(self, "    return (c == INVALID_SOCKET) ? -1 : (int64_t)c;");
        wln!(self, "#else");
        wln!(self, "    socklen_t clen = sizeof(client);");
        wln!(self, "    int c = accept((int)fd, (struct sockaddr*)&client, &clen);");
        wln!(self, "    return (int64_t)c;");
        wln!(self, "#endif");
        wln!(self, "}");
        wln!(self, "");
        wln!(self, "int64_t p_socket_read(int64_t fd, char* buf, int64_t max_len) {");
        wln!(self, "#ifdef _WIN32");
        wln!(self, "    int n = recv((SOCKET)fd, buf, (int)max_len, 0);");
        wln!(self, "#else");
        wln!(self, "    ssize_t n = read((int)fd, buf, (size_t)max_len);");
        wln!(self, "#endif");
        wln!(self, "    return (n < 0) ? -1 : (int64_t)n;");
        wln!(self, "}");
        wln!(self, "");
        wln!(self, "int64_t p_socket_write(int64_t fd, const char* buf, int64_t len) {");
        wln!(self, "#ifdef _WIN32");
        wln!(self, "    int n = send((SOCKET)fd, buf, (int)len, 0);");
        wln!(self, "#else");
        wln!(self, "    ssize_t n = write((int)fd, buf, (size_t)len);");
        wln!(self, "#endif");
        wln!(self, "    return (n < 0) ? -1 : (int64_t)n;");
        wln!(self, "}");
        wln!(self, "");
        // Counted-string length, else strlen: a counted str may hold binary
        // data (HTTP request bodies), and strlen stops at its first NUL.
        wln!(self, "static inline int64_t __p_sock_slen(const char* s) {");
        wln!(self, "    if (!s || ((uintptr_t)s & 7)) return -1;");
        wln!(self, "    const int64_t* h = (const int64_t*)(s - 16);");
        wln!(self, "    uint64_t w = (uint64_t)h[0] - 0x4649444500000000ULL;");
        wln!(self, "    if ((h[0] == 0x4649444553545201LL || h[0] == 0x4649444553545202LL || (w < 0x100000000ULL && !(w & 0x40000000ULL) && (w & 0x3FFFFFFFULL) >= 1)) && h[1] >= 0 && h[1] < 0x10000000000LL) return h[1];");
        wln!(self, "    return -1;");
        wln!(self, "}");
        wln!(self, "int64_t p_socket_write_str(int64_t fd, const char* buf) {");
        wln!(self, "    int64_t n = __p_sock_slen(buf);");
        wln!(self, "    return p_socket_write(fd, buf, n >= 0 ? (size_t)n : strlen(buf));");
        wln!(self, "}");
        wln!(self, "");
        wln!(self, "void p_socket_close(int64_t fd) {");
        wln!(self, "#ifdef _WIN32");
        wln!(self, "    closesocket((SOCKET)fd);");
        wln!(self, "#else");
        wln!(self, "    close((int)fd);");
        wln!(self, "#endif");
        wln!(self, "}");
        wln!(self, "");
        wln!(self, "char* p_socket_recv_str(int64_t fd) {");
        wln!(self, "    char buf[4096];");
        wln!(self, "    int64_t n = p_socket_read(fd, buf, sizeof(buf)-1);");
        wln!(self, "    if (n <= 0) return strdup(\"\");");
        wln!(self, "    if (n >= (int64_t)sizeof(buf)) n = sizeof(buf) - 1;");
        wln!(self, "    buf[n] = 0;");
        wln!(self, "    return __p_str_copy_c(buf);");
        wln!(self, "}");
        wln!(self, "");
        wln!(self, "// ─── Nonblocking sockets + readiness poll (async event loop) ───");
        wln!(self, "int64_t p_socket_nonblock(int64_t fd, int64_t on) {");
        wln!(self, "#ifdef _WIN32");
        wln!(self, "    u_long m = on ? 1u : 0u;");
        wln!(self, "    return ioctlsocket((SOCKET)fd, FIONBIO, &m);");
        wln!(self, "#else");
        wln!(self, "    int fl = fcntl((int)fd, F_GETFL, 0);");
        wln!(self, "    if (fl < 0) return -1;");
        wln!(self, "    return fcntl((int)fd, F_SETFL, on ? (fl | O_NONBLOCK) : (fl & ~O_NONBLOCK));");
        wln!(self, "#endif");
        wln!(self, "}");
        wln!(self, "int64_t p_socket_poll(int64_t fd, int64_t timeout_ms, int64_t write_mode) {");
        wln!(self, "    fd_set rset, wset; struct timeval tv;");
        wln!(self, "    FD_ZERO(&rset); FD_ZERO(&wset);");
        wln!(self, "    if (write_mode) FD_SET((SOCKET)fd, &wset); else FD_SET((SOCKET)fd, &rset);");
        wln!(self, "    tv.tv_sec = (long)(timeout_ms / 1000);");
        wln!(self, "    tv.tv_usec = (long)((timeout_ms % 1000) * 1000);");
        wln!(self, "    int n = select((int)(fd + 1), &rset, &wset, NULL, timeout_ms < 0 ? NULL : &tv);");
        wln!(self, "    return (int64_t)n;");
        wln!(self, "}");
        wln!(self, "");
        wln!(self, "// ─── Signals ───");
        wln!(self, "#include <signal.h>");
        wln!(self, "static volatile sig_atomic_t p_signal_flags[64] = {0};");
        wln!(self, "static void p_signal_trampoline(int s) { if (s >= 0 && s < 64) p_signal_flags[s] = 1; }");
        wln!(self, "int64_t p_signal_register(int64_t sig) {");
        wln!(self, "    if (sig < 0 || sig >= 64) return -1;");
        wln!(self, "    if (signal((int)sig, p_signal_trampoline) == SIG_ERR) return -1;");
        wln!(self, "    return 0;");
        wln!(self, "}");
        wln!(self, "int64_t p_signal_check(int64_t sig) {");
        wln!(self, "    if (sig < 0 || sig >= 64) return 0;");
        wln!(self, "    int64_t f = p_signal_flags[sig]; p_signal_flags[sig] = 0;");
        wln!(self, "    return f;");
        wln!(self, "}");
        wln!(self, "int64_t p_signal_raise(int64_t sig) { return raise((int)sig); }");
        wln!(self, "");
        wln!(self, "// ─── Memory-mapped files / anonymous mappings ───");
        wln!(self, "#ifndef _WIN32");
        wln!(self, "#include <sys/mman.h>");
        wln!(self, "#include <sys/stat.h>");
        wln!(self, "#include <fcntl.h>");
        wln!(self, "#endif");
        wln!(self, "typedef struct { void* addr; int64_t len; int64_t h1; int64_t h2; int is_file; } p_mmap_entry_t;");
        wln!(self, "static p_mmap_entry_t p_mmap_table[256];");
        wln!(self, "static int p_mmap_find(void* addr) { for (int i = 0; i < 256; i++) if (p_mmap_table[i].addr == addr) return i; return -1; }");
        wln!(self, "static int p_mmap_slot(void) { for (int i = 0; i < 256; i++) if (!p_mmap_table[i].addr) return i; return -1; }");
        wln!(self, "int64_t p_mmap_anon(int64_t len) {");
        wln!(self, "    if (len <= 0) return 0;");
        wln!(self, "#ifdef _WIN32");
        wln!(self, "    void* p = VirtualAlloc(NULL, (SIZE_T)len, MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE);");
        wln!(self, "#else");
        wln!(self, "    void* p = mmap(NULL, (size_t)len, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);");
        wln!(self, "    if (p == MAP_FAILED) p = NULL;");
        wln!(self, "#endif");
        wln!(self, "    if (!p) return 0;");
        wln!(self, "    int s = p_mmap_slot(); if (s < 0) return 0;");
        wln!(self, "    p_mmap_table[s].addr = p; p_mmap_table[s].len = len; p_mmap_table[s].is_file = 0;");
        wln!(self, "    return (int64_t)(intptr_t)p;");
        wln!(self, "}");
        wln!(self, "int64_t p_mmap_file(const char* path) {");
        wln!(self, "#ifdef _WIN32");
        wln!(self, "    HANDLE f = CreateFileA(path, GENERIC_READ | GENERIC_WRITE, FILE_SHARE_READ, NULL, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, NULL);");
        wln!(self, "    if (f == INVALID_HANDLE_VALUE) f = CreateFileA(path, GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, NULL);");
        wln!(self, "    if (f == INVALID_HANDLE_VALUE) return 0;");
        wln!(self, "    LARGE_INTEGER sz; if (!GetFileSizeEx(f, &sz) || sz.QuadPart == 0) { CloseHandle(f); return 0; }");
        wln!(self, "    HANDLE m = CreateFileMappingA(f, NULL, PAGE_READWRITE, 0, 0, NULL);");
        wln!(self, "    if (!m) m = CreateFileMappingA(f, NULL, PAGE_READONLY, 0, 0, NULL);");
        wln!(self, "    if (!m) { CloseHandle(f); return 0; }");
        wln!(self, "    void* p = MapViewOfFile(m, FILE_MAP_ALL_ACCESS, 0, 0, 0);");
        wln!(self, "    if (!p) p = MapViewOfFile(m, FILE_MAP_READ, 0, 0, 0);");
        wln!(self, "    if (!p) { CloseHandle(m); CloseHandle(f); return 0; }");
        wln!(self, "    int s = p_mmap_slot(); if (s < 0) return 0;");
        wln!(self, "    p_mmap_table[s].addr = p; p_mmap_table[s].len = (int64_t)sz.QuadPart;");
        wln!(self, "    p_mmap_table[s].h1 = (int64_t)(intptr_t)m; p_mmap_table[s].h2 = (int64_t)(intptr_t)f;");
        wln!(self, "    p_mmap_table[s].is_file = 1;");
        wln!(self, "    return (int64_t)(intptr_t)p;");
        wln!(self, "#else");
        wln!(self, "    int fd = open(path, O_RDWR); if (fd < 0) fd = open(path, O_RDONLY);");
        wln!(self, "    if (fd < 0) return 0;");
        wln!(self, "    struct stat st; if (fstat(fd, &st) < 0 || st.st_size == 0) { close(fd); return 0; }");
        wln!(self, "    void* p = mmap(NULL, (size_t)st.st_size, PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);");
        wln!(self, "    if (p == MAP_FAILED) p = mmap(NULL, (size_t)st.st_size, PROT_READ, MAP_SHARED, fd, 0);");
        wln!(self, "    if (p == MAP_FAILED) { close(fd); return 0; }");
        wln!(self, "    int s = p_mmap_slot(); if (s < 0) return 0;");
        wln!(self, "    p_mmap_table[s].addr = p; p_mmap_table[s].len = (int64_t)st.st_size;");
        wln!(self, "    p_mmap_table[s].h1 = fd; p_mmap_table[s].is_file = 1;");
        wln!(self, "    return (int64_t)(intptr_t)p;");
        wln!(self, "#endif");
        wln!(self, "}");
        wln!(self, "int64_t p_mmap_len(int64_t addr) { int s = p_mmap_find((void*)(intptr_t)addr); return s < 0 ? 0 : p_mmap_table[s].len; }");
        wln!(self, "int64_t p_munmap(int64_t addr) {");
        wln!(self, "    int s = p_mmap_find((void*)(intptr_t)addr); if (s < 0) return -1;");
        wln!(self, "    p_mmap_entry_t e = p_mmap_table[s]; p_mmap_table[s].addr = NULL;");
        wln!(self, "#ifdef _WIN32");
        wln!(self, "    if (e.is_file) { UnmapViewOfFile(e.addr); CloseHandle((HANDLE)(intptr_t)e.h1); CloseHandle((HANDLE)(intptr_t)e.h2); }");
        wln!(self, "    else VirtualFree(e.addr, 0, MEM_RELEASE);");
        wln!(self, "#else");
        wln!(self, "    munmap(e.addr, (size_t)e.len); if (e.is_file) close((int)e.h1);");
        wln!(self, "#endif");
        wln!(self, "    return 0;");
        wln!(self, "}");
        wln!(self, "int64_t p_msync(int64_t addr) {");
        wln!(self, "    int s = p_mmap_find((void*)(intptr_t)addr); if (s < 0) return -1;");
        wln!(self, "#ifdef _WIN32");
        wln!(self, "    return FlushViewOfFile(p_mmap_table[s].addr, 0) ? 0 : -1;");
        wln!(self, "#else");
        wln!(self, "    return msync(p_mmap_table[s].addr, (size_t)p_mmap_table[s].len, MS_SYNC);");
        wln!(self, "#endif");
        wln!(self, "}");

        // ─── Bare metal builtins (Phase 5A) — stubs for C codegen ───
        wln!(self, "");
        wln!(self, "// Bare metal stubs — no-ops in C codegen (use --bare for real hardware)");
        wln!(self, "void p_cli(void) {{}}");
        wln!(self, "void p_sti(void) {{}}");
        wln!(self, "void p_hlt(void) {{}}");
        wln!(self, "int64_t p_cr0_read(void) {{ return 0; }}");
        wln!(self, "int64_t p_cr3_read(void) {{ return 0; }}");
        wln!(self, "int64_t p_cr4_read(void) {{ return 0; }}");
        wln!(self, "void p_cr3_write(int64_t val) {{ (void)val; }}");
        wln!(self, "void p_invlpg(int64_t addr) {{ (void)addr; }}");
        wln!(self, "void p_page_map(int64_t cr3, int64_t virt, int64_t phys, int64_t flags) {{ (void)cr3; (void)virt; (void)phys; (void)flags; }}");
        wln!(self, "void p_page_unmap(int64_t cr3, int64_t virt) {{ (void)cr3; (void)virt; }}");
        wln!(self, "static int64_t _phys_mem[65536];");
        wln!(self, "int64_t p_phys_read64(int64_t addr) {{ return _phys_mem[(addr/8) & 65535]; }}");
        wln!(self, "void p_phys_write64(int64_t addr, int64_t val) {{ _phys_mem[(addr/8) & 65535] = val; }}");
        // Volatile memory access (MMIO) — uses volatile pointers to prevent optimization
        wln!(self, "int64_t p_volatile_load(int64_t addr) {{ volatile int64_t* p = (volatile int64_t*)(intptr_t)addr; return *p; }}");
        wln!(self, "void p_volatile_store(int64_t addr, int64_t val) {{ volatile int64_t* p = (volatile int64_t*)(intptr_t)addr; *p = val; }}");
        wln!(self, "int64_t p_volatile_load8(int64_t addr) {{ volatile uint8_t* p = (volatile uint8_t*)(intptr_t)addr; return (int64_t)*p; }}");
        wln!(self, "int64_t p_volatile_load16(int64_t addr) {{ volatile uint16_t* p = (volatile uint16_t*)(intptr_t)addr; return (int64_t)*p; }}");
        wln!(self, "int64_t p_volatile_load32(int64_t addr) {{ volatile uint32_t* p = (volatile uint32_t*)(intptr_t)addr; return (int64_t)*p; }}");
        wln!(self, "void p_volatile_store8(int64_t addr, int64_t val) {{ volatile uint8_t* p = (volatile uint8_t*)(intptr_t)addr; *p = (uint8_t)val; }}");
        wln!(self, "void p_volatile_store16(int64_t addr, int64_t val) {{ volatile uint16_t* p = (volatile uint16_t*)(intptr_t)addr; *p = (uint16_t)val; }}");
        wln!(self, "void p_volatile_store32(int64_t addr, int64_t val) {{ volatile uint32_t* p = (volatile uint32_t*)(intptr_t)addr; *p = (uint32_t)val; }}");
        wln!(self, "void p_lgdt(int64_t gdt_desc) {{ (void)gdt_desc; }}");
        wln!(self, "void p_gdt_set_entry(int64_t gdt_ptr, int64_t index, int64_t base, int64_t limit, int64_t flags) {{ (void)gdt_ptr; (void)index; (void)base; (void)limit; (void)flags; }}");
        wln!(self, "void p_serial_init(void) {{}}");
        wln!(self, "void p_serial_write(int64_t c) {{ (void)c; }}");
        wln!(self, "int64_t p_serial_read(void) {{ return 0; }}");
        wln!(self, "int64_t p_serial_ready(void) {{ return 0; }}");

        // ─── SIMD builtins (Phase 5C) — operate on Vec<f64> ───
        wln!(self, "");
        wln!(self, "// SIMD builtins — operate on Fides Vec (i64 pointer, f64 stored as i64 bits)");
        wln!(self, "// Helper: read double from Fides Vec element (stored as i64 bit pattern)");
        self.out.push_str("static double _fvec_get_f64(int64_t v, int i) {\n");
        self.out.push_str("    int64_t val = (int64_t)p_vec_get((PVec*)v, i);\n");
        self.out.push_str("    union { int64_t i; double d; } u; u.i = val; return u.d;\n");
        self.out.push_str("}\n");
        self.out.push_str("static int64_t _fvec_new() { return (int64_t)p_vec_new(); }\n");
        self.out.push_str("static void _fvec_push_f64(int64_t v, double d) {\n");
        self.out.push_str("    union { double d; int64_t i; } u; u.d = d; p_vec_push((PVec*)v, (void*)u.i);\n");
        self.out.push_str("}\n");
        wln!(self, "int64_t p_simd_add(int64_t a, int64_t b) {{");
        wln!(self, "    int64_t r = _fvec_new();");
        wln!(self, "    int n = (int)p_vec_len((PVec*)a);");
        wln!(self, "    for (int i = 0; i < n; i++) _fvec_push_f64(r, _fvec_get_f64(a,i) + _fvec_get_f64(b,i));");
        wln!(self, "    return r;");
        wln!(self, "}}");
        wln!(self, "int64_t p_simd_sub(int64_t a, int64_t b) {{");
        wln!(self, "    int64_t r = _fvec_new();");
        wln!(self, "    int n = (int)p_vec_len((PVec*)a);");
        wln!(self, "    for (int i = 0; i < n; i++) _fvec_push_f64(r, _fvec_get_f64(a,i) - _fvec_get_f64(b,i));");
        wln!(self, "    return r;");
        wln!(self, "}}");
        wln!(self, "int64_t p_simd_mul(int64_t a, int64_t b) {{");
        wln!(self, "    int64_t r = _fvec_new();");
        wln!(self, "    int n = (int)p_vec_len((PVec*)a);");
        wln!(self, "    for (int i = 0; i < n; i++) _fvec_push_f64(r, _fvec_get_f64(a,i) * _fvec_get_f64(b,i));");
        wln!(self, "    return r;");
        wln!(self, "}}");
        wln!(self, "int64_t p_simd_div(int64_t a, int64_t b) {{");
        wln!(self, "    int64_t r = _fvec_new();");
        wln!(self, "    int n = (int)p_vec_len((PVec*)a);");
        wln!(self, "    for (int i = 0; i < n; i++) {{ double db = _fvec_get_f64(b,i); _fvec_push_f64(r, db != 0 ? _fvec_get_f64(a,i) / db : 0); }}");
        wln!(self, "    return r;");
        wln!(self, "}}");
        wln!(self, "double p_simd_dot(int64_t a, int64_t b) {{");
        wln!(self, "    int n = (int)p_vec_len((PVec*)a); double s = 0;");
        wln!(self, "    for (int i = 0; i < n; i++) s += _fvec_get_f64(a,i) * _fvec_get_f64(b,i);");
        wln!(self, "    return s;");
        wln!(self, "}}");
        wln!(self, "double p_simd_sum(int64_t a) {{");
        wln!(self, "    int n = (int)p_vec_len((PVec*)a); double s = 0;");
        wln!(self, "    for (int i = 0; i < n; i++) s += _fvec_get_f64(a,i);");
        wln!(self, "    return s;");
        wln!(self, "}}");
        wln!(self, "int64_t p_simd_scale(int64_t a, double s) {{");
        wln!(self, "    int64_t r = _fvec_new();");
        wln!(self, "    int n = (int)p_vec_len((PVec*)a);");
        wln!(self, "    for (int i = 0; i < n; i++) _fvec_push_f64(r, _fvec_get_f64(a,i) * s);");
        wln!(self, "    return r;");
        wln!(self, "}}");
        wln!(self, "int64_t p_simd_from_vec(int64_t v) {{");
        wln!(self, "    int64_t r = _fvec_new();");
        wln!(self, "    int n = (int)p_vec_len((PVec*)v);");
        wln!(self, "    for (int i = 0; i < n; i++) _fvec_push_f64(r, (double)(int64_t)p_vec_get((PVec*)v, i));");
        wln!(self, "    return r;");
        wln!(self, "}}");
        wln!(self, "char* p_simd_to_str(int64_t a) {{");
        wln!(self, "    if (!a) return strdup(\"[]\");");
        wln!(self, "    size_t cap = 64; char* result = (char*)malloc(cap); size_t pos = 0;");
        wln!(self, "    result[pos++] = '[';");
        wln!(self, "    int64_t n = p_vec_len((PVec*)a);");
        wln!(self, "    for (int64_t i = 0; i < n; i++) {{");
        wln!(self, "        if (i > 0) {{ if (pos+2>=cap){{cap*=2;result=(char*)realloc(result,cap);}} result[pos++]=','; result[pos++]=' '; }}");
        wln!(self, "        double d = _fvec_get_f64(a, i);");
        wln!(self, "        char buf[32];");
        wln!(self, "        if (d == (int64_t)d) snprintf(buf,sizeof(buf),\"%lld\",(long long)d);");
        wln!(self, "        else snprintf(buf,sizeof(buf),\"%g\",d);");
        wln!(self, "        size_t bl=strlen(buf);");
        wln!(self, "        if (pos+bl+1>=cap){{cap=(cap+bl)*2;result=(char*)realloc(result,cap);}}");
        wln!(self, "        memcpy(result+pos,buf,bl); pos+=bl;");
        wln!(self, "    }}");
        wln!(self, "    if (pos+2>=cap){{cap+=2;result=(char*)realloc(result,cap);}}");
        wln!(self, "    result[pos++]=']'; result[pos]=0;");
        wln!(self, "    return result;");
        wln!(self, "}}");

        // ─── Tensor builtins (Phase 5C) ───
        wln!(self, "");
        wln!(self, "// Tensor builtins — simple flat array with shape metadata");
        wln!(self, "// PTensor typedef already emitted in header section");

        // ─── ML3: Autograd tape data structures (must be before tensor builtins) ───
        wln!(self, "typedef enum { AG_ADD, AG_SUB, AG_MUL, AG_MATMUL, AG_SCALE, AG_RELU, AG_SIGMOID, AG_SUM, AG_MEAN, AG_NEG } AGOpKind;");
        wln!(self, "typedef struct {");
        wln!(self, "    AGOpKind op;");
        wln!(self, "    void* result;  void* a;  void* b;  double scalar;");
        wln!(self, "    int64_t a_shape[8]; int64_t a_ndim;");
        wln!(self, "    int64_t b_shape[8]; int64_t b_ndim;");
        wln!(self, "    double* stored_data; int64_t stored_len; int is_checkpoint;");
        wln!(self, "} AGEntry;");
        wln!(self, "static AGEntry* ag_tape = NULL;");
        wln!(self, "static int64_t ag_tape_cap = 0;");
        wln!(self, "static int64_t ag_tape_len = 0;");
        wln!(self, "static int ag_mode = 0;");
        wln!(self, "static int ag_checkpoint_mode = 0;");
        wln!(self, "static void** ag_grad_ptrs = NULL;");
        wln!(self, "static PTensor** ag_grads = NULL;");
        wln!(self, "static int64_t ag_grad_cap = 0;");
        wln!(self, "static int64_t ag_grad_len = 0;");
        wln!(self, "static double ag_dp_budget = 0.0;");
        wln!(self, "static double ag_dp_limit = 0.0;");
        wln!(self, "static int ag_tp_rank = 0;");
        wln!(self, "static int ag_tp_world_size = 1;");
        wln!(self, "static PTensor* ag_get_grad(void* ptr) {{");
        wln!(self, "    for (int64_t i = 0; i < ag_grad_len; i++) if (ag_grad_ptrs[i] == ptr) return ag_grads[i];");
        wln!(self, "    return NULL;");
        wln!(self, "}}");
        wln!(self, "static void ag_accum_grad(void* ptr, PTensor* grad) {{");
        wln!(self, "    PTensor* ex = ag_get_grad(ptr);");
        wln!(self, "    if (ex) {{ for (int64_t i = 0; i < ex->len && i < grad->len; i++) ex->data[i] += grad->data[i]; }}");
        wln!(self, "    else {{");
        wln!(self, "        if (ag_grad_len >= ag_grad_cap) {{");
        wln!(self, "            int64_t new_cap = ag_grad_cap == 0 ? 64 : ag_grad_cap * 2;");
        wln!(self, "            ag_grad_ptrs = (void**)realloc(ag_grad_ptrs, new_cap * sizeof(void*));");
        wln!(self, "            ag_grads = (PTensor**)realloc(ag_grads, new_cap * sizeof(PTensor*));");
        wln!(self, "            ag_grad_cap = new_cap;");
        wln!(self, "        }}");
        wln!(self, "        ag_grad_ptrs[ag_grad_len] = ptr; ag_grads[ag_grad_len] = grad; ag_grad_len++;");
        wln!(self, "    }}");
        wln!(self, "}}");
        wln!(self, "static PTensor* ag_clone_tensor(PTensor* t) {{");
        wln!(self, "    if (!t) return NULL;");
        wln!(self, "    PTensor* r = (PTensor*)malloc(sizeof(PTensor));");
        wln!(self, "    r->ndim = t->ndim; r->len = t->len;");
        wln!(self, "    for (int64_t i = 0; i < t->ndim && i < 8; i++) r->shape[i] = t->shape[i];");
        wln!(self, "    r->data = (double*)malloc(r->len * sizeof(double));");
        wln!(self, "    for (int64_t i = 0; i < r->len; i++) r->data[i] = t->data[i];");
        wln!(self, "    return r;");
        wln!(self, "}}");
        wln!(self, "static PTensor* ag_zeros_like(PTensor* t) {{");
        wln!(self, "    if (!t) return NULL;");
        wln!(self, "    PTensor* r = (PTensor*)malloc(sizeof(PTensor));");
        wln!(self, "    r->ndim = t->ndim; r->len = t->len;");
        wln!(self, "    for (int64_t i = 0; i < t->ndim && i < 8; i++) r->shape[i] = t->shape[i];");
        wln!(self, "    r->data = (double*)calloc(r->len, sizeof(double));");
        wln!(self, "    return r;");
        wln!(self, "}}");
        wln!(self, "static PTensor* ag_filled_shape(int64_t* shape, int64_t ndim, double val) {{");
        wln!(self, "    PTensor* r = (PTensor*)malloc(sizeof(PTensor));");
        wln!(self, "    r->ndim = ndim; int64_t len = 1;");
        wln!(self, "    for (int64_t i = 0; i < ndim && i < 8; i++) {{ r->shape[i] = shape[i]; len *= shape[i]; }}");
        wln!(self, "    r->len = len; r->data = (double*)malloc(len * sizeof(double));");
        wln!(self, "    for (int64_t i = 0; i < len; i++) r->data[i] = val;");
        wln!(self, "    return r;");
        wln!(self, "}}");
        wln!(self, "static void ag_record(AGOpKind op, void* result, void* a, void* b, double s) {{");
        wln!(self, "    if (!ag_mode) return;");
        wln!(self, "    if (ag_tape_len >= ag_tape_cap) {{");
        wln!(self, "        int64_t new_cap = ag_tape_cap == 0 ? 64 : ag_tape_cap * 2;");
        wln!(self, "        ag_tape = (AGEntry*)realloc(ag_tape, new_cap * sizeof(AGEntry));");
        wln!(self, "        ag_tape_cap = new_cap;");
        wln!(self, "    }}");
        wln!(self, "    AGEntry* e = &ag_tape[ag_tape_len++];");
        wln!(self, "    e->op = op; e->result = result; e->a = a; e->b = b; e->scalar = s;");
        wln!(self, "    e->stored_data = NULL; e->stored_len = 0; e->is_checkpoint = 0;");
        wln!(self, "    PTensor* ta = (PTensor*)a;");
        wln!(self, "    if (ta) {{ e->a_ndim = ta->ndim; for (int64_t i = 0; i < ta->ndim && i < 8; i++) e->a_shape[i] = ta->shape[i]; }} else e->a_ndim = 0;");
        wln!(self, "    PTensor* tb = (PTensor*)b;");
        wln!(self, "    if (tb) {{ e->b_ndim = tb->ndim; for (int64_t i = 0; i < tb->ndim && i < 8; i++) e->b_shape[i] = tb->shape[i]; }} else e->b_ndim = 0;");
        wln!(self, "}}");

        // Helper: ensure ag_tape has room for one more entry. Returns pointer
        // to the next slot and increments ag_tape_len. Returns NULL if not in
        // ag_mode or allocation fails.
        wln!(self, "static AGEntry* ag_grow(void) {{");
        wln!(self, "    if (!ag_mode) return NULL;");
        wln!(self, "    if (ag_tape_len >= ag_tape_cap) {{");
        wln!(self, "        int64_t new_cap = ag_tape_cap == 0 ? 64 : ag_tape_cap * 2;");
        wln!(self, "        AGEntry* nt = (AGEntry*)realloc(ag_tape, new_cap * sizeof(AGEntry));");
        wln!(self, "        if (!nt) return NULL;");
        wln!(self, "        ag_tape = nt; ag_tape_cap = new_cap;");
        wln!(self, "    }}");
        wln!(self, "    return &ag_tape[ag_tape_len++];");
        wln!(self, "}}");

        wln!(self, "void* p_tensor_new(int64_t ndim, int64_t* shape) {{");
        wln!(self, "    PTensor* t = (PTensor*)malloc(sizeof(PTensor));");
        wln!(self, "    t->ndim = ndim;");
        wln!(self, "    t->len = 1;");
        wln!(self, "    for (int64_t i = 0; i < ndim && i < 8; i++) {{ t->shape[i] = shape[i]; t->len *= shape[i]; }}");
        wln!(self, "    t->data = (double*)calloc(t->len, sizeof(double));");
        wln!(self, "    return t;");
        wln!(self, "}}");
        wln!(self, "void* p_tensor_from(void* data, int64_t ndim, int64_t* shape) {{");
        wln!(self, "    (void)data;");
        wln!(self, "    return p_tensor_new(ndim, shape);");
        wln!(self, "}}");
        wln!(self, "double p_tensor_at(void* t, int64_t idx) {{");
        wln!(self, "    PTensor* pt = (PTensor*)t;");
        wln!(self, "    if (!pt || idx < 0 || idx >= pt->len) return 0;");
        wln!(self, "    return pt->data[idx];");
        wln!(self, "}}");
        wln!(self, "void* p_tensor_add(void* a, void* b) {{");
        wln!(self, "    PTensor* ta = (PTensor*)a; PTensor* tb = (PTensor*)b;");
        wln!(self, "    if (!ta || !tb) return NULL;");
        wln!(self, "    PTensor* r = (PTensor*)malloc(sizeof(PTensor));");
        wln!(self, "    r->ndim = ta->ndim; r->len = ta->len;");
        wln!(self, "    for (int64_t i = 0; i < r->ndim && i < 8; i++) r->shape[i] = ta->shape[i];");
        wln!(self, "    r->data = (double*)malloc(r->len * sizeof(double));");
        wln!(self, "    for (int64_t i = 0; i < r->len; i++) r->data[i] = ta->data[i] + tb->data[i];");
        wln!(self, "    ag_record(AG_ADD, r, a, b, 0);");
        wln!(self, "    return r;");
        wln!(self, "}}");
        wln!(self, "void* p_tensor_mul(void* a, void* b) {{");
        wln!(self, "    PTensor* ta = (PTensor*)a; PTensor* tb = (PTensor*)b;");
        wln!(self, "    if (!ta || !tb) return NULL;");
        wln!(self, "    PTensor* r = (PTensor*)malloc(sizeof(PTensor));");
        wln!(self, "    r->ndim = ta->ndim; r->len = ta->len;");
        wln!(self, "    for (int64_t i = 0; i < r->ndim && i < 8; i++) r->shape[i] = ta->shape[i];");
        wln!(self, "    r->data = (double*)malloc(r->len * sizeof(double));");
        wln!(self, "    for (int64_t i = 0; i < r->len; i++) r->data[i] = ta->data[i] * tb->data[i];");
        wln!(self, "    ag_record(AG_MUL, r, a, b, 0);");
        wln!(self, "    return r;");
        wln!(self, "}}");
        wln!(self, "void* p_tensor_matmul(void* a, void* b) {{");
        wln!(self, "    PTensor* ta = (PTensor*)a; PTensor* tb = (PTensor*)b;");
        wln!(self, "    if (!ta || !tb || ta->ndim < 2 || tb->ndim < 2) return NULL;");
        wln!(self, "    int64_t M = ta->shape[0], K = ta->shape[1], N = tb->shape[1];");
        wln!(self, "    PTensor* r = (PTensor*)malloc(sizeof(PTensor));");
        wln!(self, "    r->ndim = 2; r->len = M * N; r->shape[0] = M; r->shape[1] = N;");
        wln!(self, "    r->data = (double*)calloc(r->len, sizeof(double));");
        wln!(self, "    for (int64_t i = 0; i < M; i++)");
        wln!(self, "        for (int64_t j = 0; j < N; j++)");
        wln!(self, "            for (int64_t k = 0; k < K; k++)");
        wln!(self, "                r->data[i*N+j] += ta->data[i*K+k] * tb->data[k*N+j];");
        wln!(self, "    ag_record(AG_MATMUL, r, a, b, 0);");
        wln!(self, "    return r;");
        wln!(self, "}}");
        wln!(self, "void* p_tensor_transpose(void* t) {{");
        wln!(self, "    PTensor* pt = (PTensor*)t;");
        wln!(self, "    if (!pt || pt->ndim < 2) return t;");
        wln!(self, "    int64_t M = pt->shape[0], N = pt->shape[1];");
        wln!(self, "    PTensor* r = (PTensor*)malloc(sizeof(PTensor));");
        wln!(self, "    r->ndim = 2; r->len = M * N; r->shape[0] = N; r->shape[1] = M;");
        wln!(self, "    r->data = (double*)malloc(r->len * sizeof(double));");
        wln!(self, "    for (int64_t i = 0; i < M; i++)");
        wln!(self, "        for (int64_t j = 0; j < N; j++)");
        wln!(self, "            r->data[j*M+i] = pt->data[i*N+j];");
        wln!(self, "    return r;");
        wln!(self, "}}");
        wln!(self, "void* p_tensor_relu(void* t) {{");
        wln!(self, "    PTensor* pt = (PTensor*)t;");
        wln!(self, "    if (!pt) return NULL;");
        wln!(self, "    PTensor* r = (PTensor*)malloc(sizeof(PTensor));");
        wln!(self, "    r->ndim = pt->ndim; r->len = pt->len;");
        wln!(self, "    for (int64_t i = 0; i < r->ndim && i < 8; i++) r->shape[i] = pt->shape[i];");
        wln!(self, "    r->data = (double*)malloc(r->len * sizeof(double));");
        wln!(self, "    for (int64_t i = 0; i < r->len; i++) r->data[i] = pt->data[i] > 0 ? pt->data[i] : 0;");
        wln!(self, "    {{ AGEntry* e = ag_grow();");
        wln!(self, "        if (e) {{");
        wln!(self, "        e->op = AG_RELU; e->result = r; e->a = t; e->b = NULL; e->scalar = 0;");
        wln!(self, "        e->a_ndim = pt->ndim; for (int64_t i = 0; i < pt->ndim && i < 8; i++) e->a_shape[i] = pt->shape[i];");
        wln!(self, "        e->b_ndim = 0;");
        wln!(self, "        if (ag_checkpoint_mode) {{ e->is_checkpoint = 1; e->stored_len = pt->len; e->stored_data = (double*)malloc(pt->len * sizeof(double)); for (int64_t i = 0; i < pt->len; i++) e->stored_data[i] = pt->data[i]; }}");
        wln!(self, "        else {{ e->is_checkpoint = 0; e->stored_len = r->len; e->stored_data = (double*)malloc(r->len * sizeof(double)); for (int64_t i = 0; i < r->len; i++) e->stored_data[i] = r->data[i]; }}");
        wln!(self, "        }}");
        wln!(self, "    }}");
        wln!(self, "    return r;");
        wln!(self, "}}");
        wln!(self, "void* p_tensor_softmax(void* t) {{");
        wln!(self, "    PTensor* pt = (PTensor*)t;");
        wln!(self, "    if (!pt) return NULL;");
        wln!(self, "    PTensor* r = (PTensor*)malloc(sizeof(PTensor));");
        wln!(self, "    r->ndim = pt->ndim; r->len = pt->len;");
        wln!(self, "    for (int64_t i = 0; i < r->ndim && i < 8; i++) r->shape[i] = pt->shape[i];");
        wln!(self, "    r->data = (double*)malloc(r->len * sizeof(double));");
        wln!(self, "    double max = pt->data[0];");
        wln!(self, "    for (int64_t i = 1; i < pt->len; i++) if (pt->data[i] > max) max = pt->data[i];");
        wln!(self, "    double sum = 0;");
        wln!(self, "    for (int64_t i = 0; i < pt->len; i++) {{ r->data[i] = exp(pt->data[i] - max); sum += r->data[i]; }}");
        wln!(self, "    for (int64_t i = 0; i < pt->len; i++) r->data[i] /= sum;");
        wln!(self, "    return r;");
        wln!(self, "}}");
        wln!(self, "int64_t p_tensor_len(void* t) {{ PTensor* pt = (PTensor*)t; return pt ? pt->len : 0; }}");
        wln!(self, "int64_t p_tensor_ndim(void* t) {{ PTensor* pt = (PTensor*)t; return pt ? pt->ndim : 0; }}");
        wln!(self, "void* p_tensor_shape(void* t) {{");
        wln!(self, "    PTensor* pt = (PTensor*)t;");
        wln!(self, "    PVec* v = (PVec*)p_vec_new();");
        wln!(self, "    if (pt) for (int64_t i = 0; i < pt->ndim; i++) {{ int64_t d = pt->shape[i]; p_vec_push(v, (void*)d); }}");
        wln!(self, "    return v;");
        wln!(self, "}}");
        wln!(self, "int64_t p_tensor_size(void* t) {{ return p_tensor_len(t); }}");
        wln!(self, "void* p_tensor_zeros(void* shape_vec) {{");
        wln!(self, "    PVec* sv = (PVec*)shape_vec;");
        wln!(self, "    if (!sv) return p_tensor_new(0, NULL);");
        wln!(self, "    int64_t shape[8]; int64_t ndim = sv->len < 8 ? sv->len : 8;");
        wln!(self, "    for (int64_t i = 0; i < ndim; i++) shape[i] = (int64_t)sv->data[i];");
        wln!(self, "    return p_tensor_new(ndim, shape);");
        wln!(self, "}}");
        wln!(self, "void* p_tensor_ones(void* shape_vec) {{");
        wln!(self, "    PVec* sv = (PVec*)shape_vec;");
        wln!(self, "    if (!sv) return p_tensor_new(0, NULL);");
        wln!(self, "    int64_t shape[8]; int64_t ndim = sv->len < 8 ? sv->len : 8;");
        wln!(self, "    for (int64_t i = 0; i < ndim; i++) shape[i] = (int64_t)sv->data[i];");
        wln!(self, "    PTensor* t = (PTensor*)p_tensor_new(ndim, shape);");
        wln!(self, "    if (t) for (int64_t i = 0; i < t->len; i++) t->data[i] = 1.0;");
        wln!(self, "    return t;");
        wln!(self, "}}");
        wln!(self, "void* p_tensor_filled(void* shape_vec, double val) {{");
        wln!(self, "    PVec* sv = (PVec*)shape_vec;");
        wln!(self, "    if (!sv) return p_tensor_new(0, NULL);");
        wln!(self, "    int64_t shape[8]; int64_t ndim = sv->len < 8 ? sv->len : 8;");
        wln!(self, "    for (int64_t i = 0; i < ndim; i++) shape[i] = (int64_t)sv->data[i];");
        wln!(self, "    PTensor* t = (PTensor*)p_tensor_new(ndim, shape);");
        wln!(self, "    if (t) for (int64_t i = 0; i < t->len; i++) t->data[i] = val;");
        wln!(self, "    return t;");
        wln!(self, "}}");
        wln!(self, "void* p_tensor_from_vec(void* v, void* shape_vec) {{");
        wln!(self, "    PVec* sv = (PVec*)shape_vec;");
        wln!(self, "    if (!sv) return p_tensor_new(0, NULL);");
        wln!(self, "    int64_t shape[8]; int64_t ndim = sv->len < 8 ? sv->len : 8;");
        wln!(self, "    for (int64_t i = 0; i < ndim; i++) shape[i] = (int64_t)sv->data[i];");
        wln!(self, "    PTensor* t = (PTensor*)p_tensor_new(ndim, shape);");
        wln!(self, "    PVec* pv = (PVec*)v;");
        wln!(self, "    if (t && pv) for (int64_t i = 0; i < t->len && i < pv->len; i++) t->data[i] = (double)(int64_t)pv->data[i];");
        wln!(self, "    return t;");
        wln!(self, "}}");
        wln!(self, "void* p_tensor_clone(void* t) {{");
        wln!(self, "    PTensor* pt = (PTensor*)t;");
        wln!(self, "    if (!pt) return NULL;");
        wln!(self, "    PTensor* r = (PTensor*)malloc(sizeof(PTensor));");
        wln!(self, "    r->ndim = pt->ndim; r->len = pt->len;");
        wln!(self, "    for (int64_t i = 0; i < r->ndim && i < 8; i++) r->shape[i] = pt->shape[i];");
        wln!(self, "    r->data = (double*)malloc(r->len * sizeof(double));");
        wln!(self, "    for (int64_t i = 0; i < r->len; i++) r->data[i] = pt->data[i];");
        wln!(self, "    return r;");
        wln!(self, "}}");
        wln!(self, "double p_tensor_get(void* t, void* idx_vec) {{");
        wln!(self, "    PTensor* pt = (PTensor*)t;");
        wln!(self, "    PVec* iv = (PVec*)idx_vec;");
        wln!(self, "    if (!pt || !iv || iv->len == 0) return 0;");
        wln!(self, "    int64_t idx = 0;");
        wln!(self, "    for (int64_t i = 0; i < pt->ndim && i < (int64_t)iv->len; i++) {{");
        wln!(self, "        int64_t dim = (int64_t)iv->data[i];");
        wln!(self, "        int64_t stride = 1;");
        wln!(self, "        for (int64_t j = i+1; j < pt->ndim; j++) stride *= pt->shape[j];");
        wln!(self, "        idx += dim * stride;");
        wln!(self, "    }}");
        wln!(self, "    if (idx < 0 || idx >= pt->len) return 0;");
        wln!(self, "    return pt->data[idx];");
        wln!(self, "}}");
        wln!(self, "void p_tensor_set(void* t, void* idx_vec, double val) {{");
        wln!(self, "    PTensor* pt = (PTensor*)t;");
        wln!(self, "    PVec* iv = (PVec*)idx_vec;");
        wln!(self, "    if (!pt || !iv || iv->len == 0) return;");
        wln!(self, "    int64_t idx = 0;");
        wln!(self, "    for (int64_t i = 0; i < pt->ndim && i < (int64_t)iv->len; i++) {{");
        wln!(self, "        int64_t dim = (int64_t)iv->data[i];");
        wln!(self, "        int64_t stride = 1;");
        wln!(self, "        for (int64_t j = i+1; j < pt->ndim; j++) stride *= pt->shape[j];");
        wln!(self, "        idx += dim * stride;");
        wln!(self, "    }}");
        wln!(self, "    if (idx < 0 || idx >= pt->len) return;");
        wln!(self, "    pt->data[idx] = val;");
        wln!(self, "}}");
        wln!(self, "void* p_tensor_sub(void* a, void* b) {{");
        wln!(self, "    PTensor* ta = (PTensor*)a; PTensor* tb = (PTensor*)b;");
        wln!(self, "    if (!ta || !tb) return NULL;");
        wln!(self, "    PTensor* r = (PTensor*)malloc(sizeof(PTensor));");
        wln!(self, "    r->ndim = ta->ndim; r->len = ta->len;");
        wln!(self, "    for (int64_t i = 0; i < r->ndim && i < 8; i++) r->shape[i] = ta->shape[i];");
        wln!(self, "    r->data = (double*)malloc(r->len * sizeof(double));");
        wln!(self, "    for (int64_t i = 0; i < r->len; i++) r->data[i] = ta->data[i] - tb->data[i];");
        wln!(self, "    return r;");
        wln!(self, "}}");
        wln!(self, "void* p_tensor_sigmoid(void* t) {{");
        wln!(self, "    PTensor* pt = (PTensor*)t;");
        wln!(self, "    if (!pt) return NULL;");
        wln!(self, "    PTensor* r = (PTensor*)malloc(sizeof(PTensor));");
        wln!(self, "    r->ndim = pt->ndim; r->len = pt->len;");
        wln!(self, "    for (int64_t i = 0; i < r->ndim && i < 8; i++) r->shape[i] = pt->shape[i];");
        wln!(self, "    r->data = (double*)malloc(r->len * sizeof(double));");
        wln!(self, "    for (int64_t i = 0; i < r->len; i++) r->data[i] = 1.0 / (1.0 + exp(-pt->data[i]));");
        wln!(self, "    {{ AGEntry* e = ag_grow();");
        wln!(self, "        if (e) {{");
        wln!(self, "        e->op = AG_SIGMOID; e->result = r; e->a = t; e->b = NULL; e->scalar = 0;");
        wln!(self, "        e->a_ndim = pt->ndim; for (int64_t i = 0; i < pt->ndim && i < 8; i++) e->a_shape[i] = pt->shape[i];");
        wln!(self, "        e->b_ndim = 0;");
        wln!(self, "        if (ag_checkpoint_mode) {{ e->is_checkpoint = 1; e->stored_len = pt->len; e->stored_data = (double*)malloc(pt->len * sizeof(double)); for (int64_t i = 0; i < pt->len; i++) e->stored_data[i] = pt->data[i]; }}");
        wln!(self, "        else {{ e->is_checkpoint = 0; e->stored_len = r->len; e->stored_data = (double*)malloc(r->len * sizeof(double)); for (int64_t i = 0; i < r->len; i++) e->stored_data[i] = r->data[i]; }}");
        wln!(self, "        }}");
        wln!(self, "    }}");
        wln!(self, "    return r;");
        wln!(self, "}}");
        wln!(self, "void* p_tensor_scale(void* t, double s) {{");
        wln!(self, "    PTensor* pt = (PTensor*)t;");
        wln!(self, "    if (!pt) return NULL;");
        wln!(self, "    PTensor* r = (PTensor*)malloc(sizeof(PTensor));");
        wln!(self, "    r->ndim = pt->ndim; r->len = pt->len;");
        wln!(self, "    for (int64_t i = 0; i < r->ndim && i < 8; i++) r->shape[i] = pt->shape[i];");
        wln!(self, "    r->data = (double*)malloc(r->len * sizeof(double));");
        wln!(self, "    for (int64_t i = 0; i < r->len; i++) r->data[i] = pt->data[i] * s;");
        wln!(self, "    ag_record(AG_SCALE, r, t, NULL, s);");
        wln!(self, "    return r;");
        wln!(self, "}}");
        wln!(self, "double p_tensor_sum(void* t) {{ PTensor* pt = (PTensor*)t; if (!pt) return 0; double s=0; for (int64_t i=0;i<pt->len;i++) s+=pt->data[i]; ag_record(AG_SUM, (void*)pt, t, NULL, 0); return s; }}");
        wln!(self, "double p_tensor_mean(void* t) {{ PTensor* pt = (PTensor*)t; if (!pt || pt->len==0) return 0; double r=p_tensor_sum(t)/pt->len; if (ag_mode && ag_tape_len > 0) {{ AGEntry* e=&ag_tape[ag_tape_len-1]; e->op=AG_MEAN; e->scalar=(double)pt->len; }} return r; }}");
        wln!(self, "double p_tensor_min(void* t) {{ PTensor* pt = (PTensor*)t; if (!pt || pt->len==0) return 0; double m=pt->data[0]; for (int64_t i=1;i<pt->len;i++) if (pt->data[i]<m) m=pt->data[i]; return m; }}");
        wln!(self, "double p_tensor_max(void* t) {{ PTensor* pt = (PTensor*)t; if (!pt || pt->len==0) return 0; double m=pt->data[0]; for (int64_t i=1;i<pt->len;i++) if (pt->data[i]>m) m=pt->data[i]; return m; }}");
        wln!(self, "double p_tensor_dot(void* a, void* b) {{ PTensor* ta=(PTensor*)a; PTensor* tb=(PTensor*)b; if (!ta||!tb) return 0; double s=0; for (int64_t i=0;i<ta->len&&i<tb->len;i++) s+=ta->data[i]*tb->data[i]; return s; }}");
        wln!(self, "void* p_tensor_reshape(void* t, void* shape_vec) {{");
        wln!(self, "    PTensor* pt = (PTensor*)t; if (!pt) return NULL;");
        wln!(self, "    PVec* sv = (PVec*)shape_vec;");
        wln!(self, "    PTensor* r = (PTensor*)p_tensor_clone(t);");
        wln!(self, "    if (sv) {{");
        wln!(self, "        r->ndim = sv->len < 8 ? sv->len : 8; r->len = 1;");
        wln!(self, "        for (int64_t i = 0; i < r->ndim; i++) {{ r->shape[i] = (int64_t)sv->data[i]; r->len *= r->shape[i]; }}");
        wln!(self, "    }}");
        wln!(self, "    return r;");
        wln!(self, "}}");
        wln!(self, "char* p_tensor_to_json(void* t) {{");
        wln!(self, "    // Same text as the interpreter (src/tensor.rs to_json): integral");
        wln!(self, "    // values print as integers, others in shortest fixed-point form.");
        wln!(self, "    PTensor* pt = (PTensor*)t;");
        wln!(self, "    if (!pt) return strdup(\"{{}}\");");
        wln!(self, "    size_t cap = 64 + (size_t)pt->ndim * 24 + (size_t)pt->len * 8; char* result = (char*)malloc(cap); size_t pos = 0;");
        wln!(self, "    pos += snprintf(result+pos, cap-pos, \"{{\\\"shape\\\":[\");");
        wln!(self, "    for (int64_t i = 0; i < pt->ndim; i++) {{");
        wln!(self, "        if (i > 0) result[pos++] = ',';");
        wln!(self, "        pos += snprintf(result+pos, cap-pos, \"%lld\", (long long)pt->shape[i]);");
        wln!(self, "    }}");
        wln!(self, "    pos += snprintf(result+pos, cap-pos, \"],\\\"data\\\":[\");");
        wln!(self, "    for (int64_t i = 0; i < pt->len; i++) {{");
        wln!(self, "        double d = pt->data[i];");
        wln!(self, "        char nb[40]; const char* s;");
        wln!(self, "        if (d == trunc(d) && isfinite(d) && fabs(d) < 1e15) {{ snprintf(nb, sizeof nb, \"%lld\", (long long)d); s = nb; }}");
        wln!(self, "        else s = p_to_str_float(d);");
        wln!(self, "        size_t l = strlen(s);");
        wln!(self, "        if (pos + l + 4 > cap) {{ while (pos + l + 4 > cap) cap *= 2; result = (char*)realloc(result, cap); }}");
        wln!(self, "        if (i > 0) result[pos++] = ',';");
        wln!(self, "        memcpy(result+pos, s, l); pos += l;");
        wln!(self, "    }}");
        wln!(self, "    result[pos++] = ']'; result[pos++] = '}}'; result[pos] = 0;");
        wln!(self, "    return result;");
        wln!(self, "}}");
        wln!(self, "char* p_tensor_to_str(void* t) {{");
        wln!(self, "    PTensor* pt = (PTensor*)t;");
        wln!(self, "    if (!pt) return strdup(\"[]\");");
        wln!(self, "    size_t cap = 128; char* result = (char*)malloc(cap); size_t pos = 0;");
        wln!(self, "    if (pt->ndim <= 1) {{");
        wln!(self, "        result[pos++] = '[';");
        wln!(self, "        for (int64_t i = 0; i < pt->len; i++) {{");
        wln!(self, "            if (i > 0) {{ if (pos+2>=cap){{cap*=2;result=(char*)realloc(result,cap);}} result[pos++]=','; result[pos++]=' '; }}");
        wln!(self, "            char buf[32]; double _v=pt->data[i]; if (_v==floor(_v)&&isfinite(_v)&&fabs(_v)<1e15) snprintf(buf,sizeof(buf),\"%lld\",(long long)_v); else snprintf(buf,sizeof(buf),\"%.4f\",_v); size_t bl=strlen(buf);");
        wln!(self, "            if (pos+bl+1>=cap){{cap=(cap+bl)*2;result=(char*)realloc(result,cap);}}");
        wln!(self, "            memcpy(result+pos,buf,bl); pos+=bl;");
        wln!(self, "        }}");
        wln!(self, "        if (pos+2>=cap){{cap+=2;result=(char*)realloc(result,cap);}}");
        wln!(self, "        result[pos++]=']'; result[pos]=0;");
        wln!(self, "        return result;");
        wln!(self, "    }}");
        wln!(self, "    // 2D tensor: print as nested brackets");
        wln!(self, "    int64_t rows = pt->shape[0], cols = pt->ndim >= 2 ? pt->shape[1] : 1;");
        wln!(self, "    result[pos++] = '[';");
        wln!(self, "    for (int64_t r = 0; r < rows; r++) {{");
        wln!(self, "        if (r > 0) {{ if (pos+2>=cap){{cap*=2;result=(char*)realloc(result,cap);}} result[pos++]=','; result[pos++]=' '; }}");
        wln!(self, "        if (pos+1>=cap){{cap+=2;result=(char*)realloc(result,cap);}} result[pos++]='[';");
        wln!(self, "        for (int64_t c = 0; c < cols; c++) {{");
        wln!(self, "            if (c > 0) {{ if (pos+2>=cap){{cap*=2;result=(char*)realloc(result,cap);}} result[pos++]=','; result[pos++]=' '; }}");
        wln!(self, "            char buf[32]; double _v=pt->data[r*cols+c]; if (_v==floor(_v)&&isfinite(_v)&&fabs(_v)<1e15) snprintf(buf,sizeof(buf),\"%lld\",(long long)_v); else snprintf(buf,sizeof(buf),\"%.4f\",_v); size_t bl=strlen(buf);");
        wln!(self, "            if (pos+bl+1>=cap){{cap=(cap+bl)*2;result=(char*)realloc(result,cap);}}");
        wln!(self, "            memcpy(result+pos,buf,bl); pos+=bl;");
        wln!(self, "        }}");
        wln!(self, "        if (pos+1>=cap){{cap+=2;result=(char*)realloc(result,cap);}} result[pos++]=']';");
        wln!(self, "    }}");
        wln!(self, "    if (pos+2>=cap){{cap+=2;result=(char*)realloc(result,cap);}}");
        wln!(self, "    result[pos++]=']'; result[pos]=0;");
        wln!(self, "    return result;");
        wln!(self, "}}");

        // ─── ML3: Autograd tape runtime (functions only — data structures defined above) ───
        wln!(self, "");

        // Begin/end autograd mode
        wln!(self, "void p_autograd_begin(void) {{");
        wln!(self, "    ag_mode = 1; ag_tape_len = 0; ag_grad_len = 0;");
        wln!(self, "}}");
        wln!(self, "void p_autograd_end(void) {{");
        wln!(self, "    ag_mode = 0;");
        wln!(self, "}}");

        // Backward pass: walk tape in reverse
        wln!(self, "void p_autograd_backward(void* loss) {{");
        wln!(self, "    (void)loss; // seed is always 1.0 (d(loss)/d(loss) = 1)");
        wln!(self, "    double seed = 1.0;");
        wln!(self, "    // Find the last scalar-producing op (sum/mean) to seed");
        wln!(self, "    int64_t seeded_idx = -1;");
        wln!(self, "    for (int64_t i = ag_tape_len - 1; i >= 0; i--) {{");
        wln!(self, "        if (ag_tape[i].op == AG_SUM) {{");
        wln!(self, "            PTensor* g = ag_filled_shape(ag_tape[i].a_shape, ag_tape[i].a_ndim, seed);");
        wln!(self, "            ag_accum_grad(ag_tape[i].a, g); seeded_idx = i; break;");
        wln!(self, "        }}");
        wln!(self, "        if (ag_tape[i].op == AG_MEAN) {{");
        wln!(self, "            PTensor* g = ag_filled_shape(ag_tape[i].a_shape, ag_tape[i].a_ndim, seed / ag_tape[i].scalar);");
        wln!(self, "            ag_accum_grad(ag_tape[i].a, g); seeded_idx = i; break;");
        wln!(self, "        }}");
        wln!(self, "    }}");
        wln!(self, "    if (seeded_idx < 0 && ag_tape_len > 0) {{");
        wln!(self, "        PTensor* g = (PTensor*)malloc(sizeof(PTensor)); g->ndim=1; g->len=1; g->shape[0]=1; g->data=(double*)malloc(sizeof(double)); g->data[0]=seed;");
        wln!(self, "        ag_accum_grad(ag_tape[ag_tape_len-1].result, g);");
        wln!(self, "    }}");
        wln!(self, "    // Walk tape in reverse");
        wln!(self, "    for (int64_t i = ag_tape_len - 1; i >= 0; i--) {{");
        wln!(self, "        if (i == seeded_idx) continue; // skip already-seeded op");
        wln!(self, "        AGEntry* e = &ag_tape[i];");
        wln!(self, "        PTensor* grad_out = ag_get_grad(e->result);");
        wln!(self, "        if (!grad_out) continue;");
        wln!(self, "        switch (e->op) {{");
        wln!(self, "            case AG_ADD: {{");
        wln!(self, "                ag_accum_grad(e->a, ag_clone_tensor(grad_out));");
        wln!(self, "                ag_accum_grad(e->b, ag_clone_tensor(grad_out));");
        wln!(self, "                break;");
        wln!(self, "            }}");
        wln!(self, "            case AG_SUB: {{");
        wln!(self, "                ag_accum_grad(e->a, ag_clone_tensor(grad_out));");
        wln!(self, "                PTensor* ng = ag_clone_tensor(grad_out); for (int64_t j=0;j<ng->len;j++) ng->data[j]=-ng->data[j];");
        wln!(self, "                ag_accum_grad(e->b, ng);");
        wln!(self, "                break;");
        wln!(self, "            }}");
        wln!(self, "            case AG_MUL: {{");
        wln!(self, "                ag_accum_grad(e->a, ag_clone_tensor(grad_out));");
        wln!(self, "                ag_accum_grad(e->b, ag_clone_tensor(grad_out));");
        wln!(self, "                break;");
        wln!(self, "            }}");
        wln!(self, "            case AG_MATMUL: {{");
        wln!(self, "                PTensor* ag = ag_filled_shape(e->a_shape, e->a_ndim, 1.0);");
        wln!(self, "                PTensor* bg = ag_filled_shape(e->b_shape, e->b_ndim, 1.0);");
        wln!(self, "                ag_accum_grad(e->a, ag); ag_accum_grad(e->b, bg);");
        wln!(self, "                break;");
        wln!(self, "            }}");
        wln!(self, "            case AG_SCALE: {{");
        wln!(self, "                PTensor* ga = ag_clone_tensor(grad_out); for (int64_t j=0;j<ga->len;j++) ga->data[j]*=e->scalar;");
        wln!(self, "                ag_accum_grad(e->a, ga);");
        wln!(self, "                break;");
        wln!(self, "            }}");
        wln!(self, "            case AG_RELU: {{");
        wln!(self, "                // Recompute mask from stored data");
        wln!(self, "                PTensor* ga = ag_clone_tensor(grad_out);");
        wln!(self, "                if (e->stored_data) {{");
        wln!(self, "                    for (int64_t j=0;j<ga->len && j<e->stored_len;j++) {{");
        wln!(self, "                        double val = e->is_checkpoint ? (e->stored_data[j] > 0 ? e->stored_data[j] : 0) : e->stored_data[j];");
        wln!(self, "                        ga->data[j] *= (val > 0) ? 1.0 : 0.0;");
        wln!(self, "                    }}");
        wln!(self, "                }}");
        wln!(self, "                ag_accum_grad(e->a, ga);");
        wln!(self, "                break;");
        wln!(self, "            }}");
        wln!(self, "            case AG_SIGMOID: {{");
        wln!(self, "                PTensor* ga = ag_clone_tensor(grad_out);");
        wln!(self, "                if (e->stored_data) {{");
        wln!(self, "                    for (int64_t j=0;j<ga->len && j<e->stored_len;j++) {{");
        wln!(self, "                        double s = e->is_checkpoint ? (1.0/(1.0+exp(-e->stored_data[j]))) : e->stored_data[j];");
        wln!(self, "                        ga->data[j] *= s * (1.0 - s);");
        wln!(self, "                    }}");
        wln!(self, "                }}");
        wln!(self, "                ag_accum_grad(e->a, ga);");
        wln!(self, "                break;");
        wln!(self, "            }}");
        wln!(self, "            case AG_SUM: {{");
        wln!(self, "                PTensor* g = ag_filled_shape(e->a_shape, e->a_ndim, seed);");
        wln!(self, "                ag_accum_grad(e->a, g);");
        wln!(self, "                break;");
        wln!(self, "            }}");
        wln!(self, "            case AG_MEAN: {{");
        wln!(self, "                PTensor* g = ag_filled_shape(e->a_shape, e->a_ndim, seed / e->scalar);");
        wln!(self, "                ag_accum_grad(e->a, g);");
        wln!(self, "                break;");
        wln!(self, "            }}");
        wln!(self, "            case AG_NEG: {{");
        wln!(self, "                PTensor* ng = ag_clone_tensor(grad_out); for (int64_t j=0;j<ng->len;j++) ng->data[j]=-ng->data[j];");
        wln!(self, "                ag_accum_grad(e->a, ng);");
        wln!(self, "                break;");
        wln!(self, "            }}");
        wln!(self, "        }}");
        wln!(self, "    }}");
        wln!(self, "}}");

        // Get gradient for a tensor
        wln!(self, "void* p_grad_get(void* t) {{");
        wln!(self, "    PTensor* g = ag_get_grad(t);");
        wln!(self, "    if (g) return g;");
        wln!(self, "    // No gradient — return zero tensor of same shape");
        wln!(self, "    PTensor* pt = (PTensor*)t;");
        wln!(self, "    if (!pt) return NULL;");
        wln!(self, "    return (void*)ag_zeros_like(pt);");
        wln!(self, "}}");
        wln!(self, "void p_grad_zero(void) {{");
        wln!(self, "    ag_grad_len = 0;");
        wln!(self, "}}");

        // ML11: Checkpoint mode
        wln!(self, "void p_checkpoint_begin(void) {{ ag_checkpoint_mode = 1; }}");
        wln!(self, "void p_checkpoint_end(void) {{ ag_checkpoint_mode = 0; }}");

        // ML12: DP builtins
        wln!(self, "void p_dp_budget_reset(double epsilon) {{ ag_dp_budget = 0.0; ag_dp_limit = epsilon; }}");
        wln!(self, "void p_dp_budget_check(double epsilon, double limit) {{");
        wln!(self, "    ag_dp_budget += epsilon;");
        wln!(self, "    if (ag_dp_budget > limit) {{ fprintf(stderr, \"DP budget exhausted: consumed %g > limit %g\\n\", ag_dp_budget, limit); exit(1); }}");
        wln!(self, "}}");
        wln!(self, "void* p_dp_noise(void* t, double sigma) {{");
        wln!(self, "    PTensor* pt = (PTensor*)t; if (!pt) return NULL;");
        wln!(self, "    PTensor* r = (PTensor*)malloc(sizeof(PTensor));");
        wln!(self, "    r->ndim = pt->ndim; r->len = pt->len;");
        wln!(self, "    for (int64_t i = 0; i < pt->ndim && i < 8; i++) r->shape[i] = pt->shape[i];");
        wln!(self, "    r->data = (double*)malloc(r->len * sizeof(double));");
        wln!(self, "    for (int64_t i = 0; i < r->len; i++) {{");
        wln!(self, "        double val = pt->data[i];");
        wln!(self, "        double u1 = 0.0001 + fabs(fmod(val * 1000.0, 1.0)) * 0.9998;");
        wln!(self, "        double u2 = 0.0001 + fabs(fmod(sin(val) * 1000.0, 1.0)) * 0.9998;");
        wln!(self, "        double z = sqrt(-2.0 * log(u1)) * cos(2.0 * M_PI * u2);");
        wln!(self, "        r->data[i] = val + sigma * z;");
        wln!(self, "    }}");
        wln!(self, "    return r;");
        wln!(self, "}}");
        wln!(self, "void* p_gaussian_noise(void* shape_vec, double sigma) {{");
        wln!(self, "    // shape_vec is a Fides Vec (i64 pointer to 24-byte block)");
        wln!(self, "    int64_t* sv = (int64_t*)shape_vec;");
        wln!(self, "    int64_t ndim = sv ? sv[1] : 0;");
        wln!(self, "    int64_t* data_ptr = sv ? (int64_t*)sv[0] : NULL;");
        wln!(self, "    int64_t shape[8]; int64_t len = 1;");
        wln!(self, "    for (int64_t i = 0; i < ndim && i < 8; i++) {{ shape[i] = data_ptr ? data_ptr[i] : 1; len *= shape[i]; }}");
        wln!(self, "    PTensor* r = (PTensor*)malloc(sizeof(PTensor));");
        wln!(self, "    r->ndim = ndim; r->len = len;");
        wln!(self, "    for (int64_t i = 0; i < ndim && i < 8; i++) r->shape[i] = shape[i];");
        wln!(self, "    r->data = (double*)malloc(len * sizeof(double));");
        wln!(self, "    for (int64_t i = 0; i < len; i++) {{");
        wln!(self, "        double seed = (double)i * 0.1;");
        wln!(self, "        double u1 = 0.0001 + fabs(sin(seed)) * 0.9998;");
        wln!(self, "        double u2 = 0.0001 + fabs(cos(seed)) * 0.9998;");
        wln!(self, "        double z = sqrt(-2.0 * log(u1)) * cos(2.0 * M_PI * u2);");
        wln!(self, "        r->data[i] = sigma * z;");
        wln!(self, "    }}");
        wln!(self, "    return r;");
        wln!(self, "}}");
        wln!(self, "void* p_dropout(void* t, double drop_prob) {{");
        wln!(self, "    PTensor* pt = (PTensor*)t; if (!pt) return NULL;");
        wln!(self, "    PTensor* r = ag_clone_tensor(pt);");
        wln!(self, "    double scale = 1.0 / (1.0 - drop_prob);");
        wln!(self, "    for (int64_t i = 0; i < r->len; i++) {{");
        wln!(self, "        double s = fabs(sin((double)i * 7.0));");
        wln!(self, "        if (s < drop_prob) r->data[i] = 0.0; else r->data[i] *= scale;");
        wln!(self, "    }}");
        wln!(self, "    return r;");
        wln!(self, "}}");

        // ML13: Tensor parallelism builtins (single-rank: identity/no-ops)
        wln!(self, "int64_t p_tp_rank(void) {{ return ag_tp_rank; }}");
        wln!(self, "int64_t p_tp_world_size(void) {{ return ag_tp_world_size; }}");
        wln!(self, "void* p_all_reduce(void* t) {{");
        wln!(self, "    PTensor* pt = (PTensor*)t; if (!pt) return NULL;");
        wln!(self, "    return (void*)ag_clone_tensor(pt);");
        wln!(self, "}}");
        wln!(self, "void* p_broadcast(void* t) {{");
        wln!(self, "    PTensor* pt = (PTensor*)t; if (!pt) return NULL;");
        wln!(self, "    return (void*)ag_clone_tensor(pt);");
        wln!(self, "}}");
        wln!(self, "void* p_all_gather(void* t) {{");
        wln!(self, "    PTensor* pt = (PTensor*)t; if (!pt) return NULL;");
        wln!(self, "    return (void*)ag_clone_tensor(pt);");
        wln!(self, "}}");
        wln!(self, "void* p_scatter(void* t) {{");
        wln!(self, "    PTensor* pt = (PTensor*)t; if (!pt) return NULL;");
        wln!(self, "    return (void*)ag_clone_tensor(pt);");
        wln!(self, "}}");
        wln!(self, "void p_send_tensor(void* t) {{ (void)t; /* no-op in single-rank */ }}");
        wln!(self, "void* p_recv_tensor(void* shape_vec) {{");
        wln!(self, "    int64_t* sv = (int64_t*)shape_vec;");
        wln!(self, "    int64_t ndim = sv ? sv[1] : 0;");
        wln!(self, "    int64_t* data_ptr = sv ? (int64_t*)sv[0] : NULL;");
        wln!(self, "    int64_t shape[8]; int64_t len = 1;");
        wln!(self, "    for (int64_t i = 0; i < ndim && i < 8; i++) {{ shape[i] = data_ptr ? data_ptr[i] : 1; len *= shape[i]; }}");
        wln!(self, "    PTensor* r = (PTensor*)malloc(sizeof(PTensor));");
        wln!(self, "    r->ndim = ndim; r->len = len;");
        wln!(self, "    for (int64_t i = 0; i < ndim && i < 8; i++) r->shape[i] = shape[i];");
        wln!(self, "    r->data = (double*)calloc(len, sizeof(double));");
        wln!(self, "    return r;");
        wln!(self, "}}");

        // ─── ML9: KV Cache runtime ───
        wln!(self, "");
        wln!(self, "typedef struct { int64_t seq_len; PTensor* k_data; PTensor* v_data; } KVLayer;");
        wln!(self, "typedef struct { int64_t num_layers; int64_t max_seq_len; int64_t window_size; int64_t head_dim; KVLayer* layers; } KVCache;");
        wln!(self, "static KVCache* kv_caches[16];");
        wln!(self, "static int64_t kv_cache_count = 0;");
        wln!(self, "int64_t p_kv_cache_new(int64_t num_layers, int64_t max_seq_len, int64_t window_size, int64_t head_dim) {{");
        wln!(self, "    (void)max_seq_len;");
        wln!(self, "    if (kv_cache_count >= 16) return -1;");
        wln!(self, "    KVCache* c = (KVCache*)malloc(sizeof(KVCache));");
        wln!(self, "    c->num_layers = num_layers; c->max_seq_len = max_seq_len;");
        wln!(self, "    c->window_size = window_size; c->head_dim = head_dim;");
        wln!(self, "    c->layers = (KVLayer*)calloc(num_layers, sizeof(KVLayer));");
        wln!(self, "    for (int64_t i = 0; i < num_layers; i++) {{ c->layers[i].seq_len = 0; c->layers[i].k_data = NULL; c->layers[i].v_data = NULL; }}");
        wln!(self, "    int64_t id = kv_cache_count; kv_caches[kv_cache_count++] = c;");
        wln!(self, "    return id;");
        wln!(self, "}}");
        wln!(self, "void p_kv_cache_append(int64_t cache_id, int64_t layer, void* k, void* v) {");
        wln!(self, "    if (cache_id < 0 || cache_id >= kv_cache_count) return;");
        wln!(self, "    KVCache* c = kv_caches[cache_id];");
        wln!(self, "    if (layer < 0 || layer >= c->num_layers) return;");
        wln!(self, "    PTensor* kt = (PTensor*)k; PTensor* vt = (PTensor*)v;");
        wln!(self, "    if (!kt || !vt) return;");
        wln!(self, "    KVLayer* L = &c->layers[layer];");
        wln!(self, "    if (!L->k_data) {");
        wln!(self, "        L->k_data = (PTensor*)calloc(1, sizeof(PTensor)); L->k_data->ndim = 2; L->k_data->shape[1] = c->head_dim;");
        wln!(self, "        L->v_data = (PTensor*)calloc(1, sizeof(PTensor)); L->v_data->ndim = 2; L->v_data->shape[1] = c->head_dim;");
        wln!(self, "    }");
        wln!(self, "    // Append every new value, then drop the oldest beyond the limit.");
        wln!(self, "    PTensor* dst[2] = { L->k_data, L->v_data };");
        wln!(self, "    PTensor* src[2] = { kt, vt };");
        wln!(self, "    int64_t max_tokens = c->window_size > 0 && c->window_size < c->max_seq_len ? c->window_size : c->max_seq_len;");
        wln!(self, "    int64_t max_vals = max_tokens * c->head_dim;");
        wln!(self, "    if (max_vals < 0) max_vals = 0;");
        wln!(self, "    for (int t = 0; t < 2; t++) {");
        wln!(self, "        int64_t total = dst[t]->len + src[t]->len;");
        wln!(self, "        dst[t]->data = (double*)realloc(dst[t]->data, (total > 0 ? total : 1) * sizeof(double));");
        wln!(self, "        for (int64_t i = 0; i < src[t]->len; i++) dst[t]->data[dst[t]->len + i] = src[t]->data[i];");
        wln!(self, "        dst[t]->len = total;");
        wln!(self, "        if (dst[t]->len > max_vals) {");
        wln!(self, "            int64_t excess = dst[t]->len - max_vals;");
        wln!(self, "            memmove(dst[t]->data, dst[t]->data + excess, max_vals * sizeof(double));");
        wln!(self, "            dst[t]->len = max_vals;");
        wln!(self, "        }");
        wln!(self, "    }");
        wln!(self, "    int64_t hd = c->head_dim > 0 ? c->head_dim : 1;");
        wln!(self, "    L->seq_len = L->k_data->len / hd;");
        wln!(self, "    L->k_data->shape[0] = L->seq_len; L->v_data->shape[0] = L->seq_len;");
        wln!(self, "}");
        wln!(self, "void* p_kv_cache_get(int64_t cache_id, int64_t layer) {{");
        wln!(self, "    if (cache_id < 0 || cache_id >= kv_cache_count) return NULL;");
        wln!(self, "    KVCache* c = kv_caches[cache_id];");
        wln!(self, "    if (layer < 0 || layer >= c->num_layers) return NULL;");
        wln!(self, "    if (!c->layers[layer].k_data) return NULL;");
        wln!(self, "    int64_t sl = c->layers[layer].seq_len; int64_t hd = c->head_dim;");
        wln!(self, "    PTensor* r = (PTensor*)malloc(sizeof(PTensor));");
        wln!(self, "    r->ndim = 2; r->shape[0] = sl; r->shape[1] = hd * 2; r->len = sl * hd * 2;");
        wln!(self, "    r->data = (double*)malloc(r->len * sizeof(double));");
        wln!(self, "    for (int64_t i = 0; i < sl * hd; i++) {{ r->data[i] = c->layers[layer].k_data->data[i]; r->data[sl * hd + i] = c->layers[layer].v_data->data[i]; }}");
        wln!(self, "    return r;");
        wln!(self, "}}");
        wln!(self, "int64_t p_kv_cache_len(int64_t cache_id, int64_t layer) {{");
        wln!(self, "    if (cache_id < 0 || cache_id >= kv_cache_count) return 0;");
        wln!(self, "    KVCache* c = kv_caches[cache_id];");
        wln!(self, "    if (layer < 0 || layer >= c->num_layers) return 0;");
        wln!(self, "    return c->layers[layer].seq_len;");
        wln!(self, "}}");
        wln!(self, "void p_kv_cache_clear(int64_t cache_id) {{");
        wln!(self, "    if (cache_id < 0 || cache_id >= kv_cache_count) return;");
        wln!(self, "    KVCache* c = kv_caches[cache_id];");
        wln!(self, "    for (int64_t i = 0; i < c->num_layers; i++) c->layers[i].seq_len = 0;");
        wln!(self, "}}");
        wln!(self, "void p_kv_cache_evict(int64_t cache_id, int64_t num_tokens) {{");
        wln!(self, "    if (cache_id < 0 || cache_id >= kv_cache_count) return;");
        wln!(self, "    KVCache* c = kv_caches[cache_id];");
        wln!(self, "    for (int64_t i = 0; i < c->num_layers; i++) {{");
        wln!(self, "        if (c->layers[i].seq_len > num_tokens) c->layers[i].seq_len -= num_tokens;");
        wln!(self, "        else c->layers[i].seq_len = 0;");
        wln!(self, "    }}");
        wln!(self, "}}");
        // ─── ML10: Quantization runtime ───
        wln!(self, "");
        wln!(self, "void* p_quantize_q8(void* t, double scale, int64_t zero_point) {{");
        wln!(self, "    PTensor* pt = (PTensor*)t; if (!pt) return NULL;");
        wln!(self, "    PTensor* r = (PTensor*)malloc(sizeof(PTensor));");
        wln!(self, "    r->ndim = pt->ndim; r->len = pt->len;");
        wln!(self, "    for (int64_t i = 0; i < pt->ndim && i < 8; i++) r->shape[i] = pt->shape[i];");
        wln!(self, "    r->data = (double*)malloc(pt->len * sizeof(double));");
        wln!(self, "    for (int64_t i = 0; i < pt->len; i++) {{ double q = round(pt->data[i] / scale) + zero_point; if (q < -128) q = -128; if (q > 127) q = 127; r->data[i] = q; }}");
        wln!(self, "    return r;");
        wln!(self, "}}");
        wln!(self, "void* p_dequantize_q8(void* t, double scale, int64_t zero_point) {{");
        wln!(self, "    PTensor* pt = (PTensor*)t; if (!pt) return NULL;");
        wln!(self, "    PTensor* r = (PTensor*)malloc(sizeof(PTensor));");
        wln!(self, "    r->ndim = pt->ndim; r->len = pt->len;");
        wln!(self, "    for (int64_t i = 0; i < pt->ndim && i < 8; i++) r->shape[i] = pt->shape[i];");
        wln!(self, "    r->data = (double*)malloc(pt->len * sizeof(double));");
        wln!(self, "    for (int64_t i = 0; i < pt->len; i++) r->data[i] = (pt->data[i] - zero_point) * scale;");
        wln!(self, "    return r;");
        wln!(self, "}}");
        wln!(self, "void* p_qmatmul(void* a, void* b) {{");
        wln!(self, "    PTensor* ta = (PTensor*)a; PTensor* tb = (PTensor*)b;");
        wln!(self, "    if (!ta || !tb) return NULL;");
        wln!(self, "    int64_t m = ta->shape[0], k = ta->shape[1], n = tb->shape[1];");
        wln!(self, "    PTensor* r = (PTensor*)malloc(sizeof(PTensor));");
        wln!(self, "    r->ndim = 2; r->shape[0] = m; r->shape[1] = n; r->len = m * n;");
        wln!(self, "    r->data = (double*)calloc(m * n, sizeof(double));");
        wln!(self, "    // Issue 12: Use INT32 integer accumulation for quantized values.");
        wln!(self, "    // Quantized tensors store int8 values as doubles (clamped to [-128, 127]).");
        wln!(self, "    // The accumulation is done in int32 to avoid overflow, then rescaled.");
        wln!(self, "    // This gives the same result as float matmul but with INT8 inputs.");
        wln!(self, "    for (int64_t i = 0; i < m; i++) for (int64_t j = 0; j < n; j++) {{");
        wln!(self, "        int32_t acc = 0;");
        wln!(self, "        for (int64_t x = 0; x < k; x++) {{");
        wln!(self, "            int32_t qa = (int32_t)(ta->data[i*k+x]);  // already quantized int8");
        wln!(self, "            int32_t qb = (int32_t)(tb->data[x*n+j]);  // already quantized int8");
        wln!(self, "            acc += qa * qb;  // INT8 x INT8 -> INT32 accumulate");
        wln!(self, "        }}");
        wln!(self, "        r->data[i*n+j] = (double)acc;  // store as int32 result (caller dequantizes)");
        wln!(self, "    }}");
        wln!(self, "    return r;");
        wln!(self, "}}");
        wln!(self, "char* p_find_quant_params(void* t) {{");
        wln!(self, "    PTensor* pt = (PTensor*)t; if (!pt || pt->len == 0) return strdup(\"1,0\");");
        wln!(self, "    double mn = pt->data[0], mx = pt->data[0];");
        wln!(self, "    for (int64_t i = 1; i < pt->len; i++) {{ if (pt->data[i] < mn) mn = pt->data[i]; if (pt->data[i] > mx) mx = pt->data[i]; }}");
        wln!(self, "    double abs_max = fabs(mn) > fabs(mx) ? fabs(mn) : fabs(mx);");
        wln!(self, "    double scale = abs_max > 0.0 ? abs_max / 127.0 : 1.0;");
        wln!(self, "    int64_t zp = 0;");
        wln!(self, "    char* r = (char*)malloc(64); snprintf(r, 64, \"%.17g,%lld\", scale, (long long)zp); return r;");
        wln!(self, "}}");

        // ─── JSON builtins (Phase 5D) — simple JSON implementation ───
        wln!(self, "");
        wln!(self, "// JSON builtins — simple key-value store");
        wln!(self, "typedef struct { char** keys; char** vals; int64_t len; int64_t cap; int64_t is_array; } PJson;");
        wln!(self, "static char* _json_dump_obj(PJson* pj); // forward decl");
        wln!(self, "void _json_append(PJson* j, const char* key, const char* val) {{");
        wln!(self, "    if (j->len >= j->cap) {{ j->cap = j->cap == 0 ? 8 : j->cap * 2; j->keys = (char**)realloc(j->keys, j->cap * sizeof(char*)); j->vals = (char**)realloc(j->vals, j->cap * sizeof(char*)); }}");
        wln!(self, "    j->keys[j->len] = key ? strdup(key) : strdup(\"\"); j->vals[j->len] = val ? strdup(val) : strdup(\"\"); j->len++;");
        wln!(self, "}}");
        wln!(self, "char* p_json_parse(const char* s) {{");
        wln!(self, "    if (!s) return strdup(\"\");");
        wln!(self, "    // Simple JSON parser: extracts string and number values");
        wln!(self, "    PJson* j = (PJson*)p_json_new_object();");
        wln!(self, "    const char* p = s;");
        wln!(self, "    while (*p) {{");
        wln!(self, "        // Skip whitespace and structural chars");
        wln!(self, "        while (*p && *p != '\"' && *p != '-' && (*p < '0' || *p > '9') && *p != 't' && *p != 'f' && *p != 'n') p++;");
        wln!(self, "        if (!*p) break;");
        wln!(self, "        // Try to parse a key (string followed by colon)");
        wln!(self, "        if (*p == '\"' && p > s && p[-1] != ':') {{");
        wln!(self, "            p++; const char* kstart = p;");
        wln!(self, "            while (*p && *p != '\"') p++;");
        wln!(self, "            size_t klen = p - kstart;");
        wln!(self, "            if (*p) p++;");
        wln!(self, "            // Skip whitespace and colon");
        wln!(self, "            while (*p && *p != ':') p++;");
        wln!(self, "            if (*p) p++;");
        wln!(self, "            while (*p == ' ' || *p == '\\t') p++;");
        wln!(self, "            // Parse value");
        wln!(self, "            char* key = (char*)malloc(klen+1); memcpy(key, kstart, klen); key[klen] = 0;");
        wln!(self, "            if (*p == '\"') {{");
        wln!(self, "                p++; const char* vstart = p;");
        wln!(self, "                while (*p && *p != '\"') p++;");
        wln!(self, "                size_t vlen = p - vstart;");
        wln!(self, "                if (*p) p++;");
        wln!(self, "                char* val = (char*)malloc(vlen+1); memcpy(val, vstart, vlen); val[vlen] = 0;");
        wln!(self, "                _json_append(j, key, val); free(key); free(val);");
        wln!(self, "            }} else if (*p == 't') {{");
        wln!(self, "                _json_append(j, key, \"true\"); free(key); p += 4;");
        wln!(self, "            }} else if (*p == 'f') {{");
        wln!(self, "                _json_append(j, key, \"false\"); free(key); p += 5;");
        wln!(self, "            }} else if (*p == 'n') {{");
        wln!(self, "                _json_append(j, key, \"null\"); free(key); p += 4;");
        wln!(self, "            }} else {{");
        wln!(self, "                const char* vstart = p;");
        wln!(self, "                while (*p && *p != ',' && *p != '}' && *p != ']' && *p != ' ') p++;");
        wln!(self, "                size_t vlen = p - vstart;");
        wln!(self, "                char* val = (char*)malloc(vlen+1); memcpy(val, vstart, vlen); val[vlen] = 0;");
        wln!(self, "                _json_append(j, key, val); free(key); free(val);");
        wln!(self, "            }}");
        wln!(self, "        }} else {{");
        wln!(self, "            p++;");
        wln!(self, "        }}");
        wln!(self, "    }}");
        wln!(self, "    char* result = _json_dump_obj(j);");
        wln!(self, "    return result;");
        wln!(self, "}}");
        wln!(self, "void* p_json_new_object(void) {{");
        wln!(self, "    PJson* j = (PJson*)malloc(sizeof(PJson));");
        wln!(self, "    j->keys = NULL; j->vals = NULL; j->len = 0; j->cap = 0; j->is_array = 0;");
        wln!(self, "    return j;");
        wln!(self, "}}");
        wln!(self, "void* p_json_new_array(void) {{");
        wln!(self, "    PJson* j = (PJson*)p_json_new_object(); j->is_array = 1; return j;");
        wln!(self, "}}");
        wln!(self, "void p_json_set(void* j, const char* key, const char* val) {{ _json_append((PJson*)j, key, val); }}");
        wln!(self, "void p_json_set_int(void* j, const char* key, int64_t val) {{ char buf[32]; snprintf(buf,sizeof(buf),\"%lld\",(long long)val); _json_append((PJson*)j, key, buf); }}");
        wln!(self, "void p_json_set_float(void* j, const char* key, double val) {{ char buf[32]; snprintf(buf,sizeof(buf),\"%g\",val); _json_append((PJson*)j, key, buf); }}");
        wln!(self, "void p_json_set_bool(void* j, const char* key, int64_t val) {{ _json_append((PJson*)j, key, val ? \"true\" : \"false\"); }}");
        wln!(self, "void p_json_append(void* j, const char* val) {{ _json_append((PJson*)j, NULL, val); }}");
        wln!(self, "void p_json_append_int(void* j, int64_t val) {{ char buf[32]; snprintf(buf,sizeof(buf),\"%lld\",(long long)val); _json_append((PJson*)j, NULL, buf); }}");
        wln!(self, "void p_json_append_float(void* j, double val) {{ char buf[32]; snprintf(buf,sizeof(buf),\"%g\",val); _json_append((PJson*)j, NULL, buf); }}");
        wln!(self, "// Internal: dump PJson object to string (sorted keys, no quotes on numbers/bools)");
        wln!(self, "static char* _json_dump_obj(PJson* pj) {{");
        wln!(self, "    if (!pj) return strdup(\"{}\");");
        wln!(self, "    // Sort keys (simple insertion sort) for objects");
        wln!(self, "    if (!pj->is_array) {{");
        wln!(self, "        for (int64_t i = 1; i < pj->len; i++) {{");
        wln!(self, "            char* k = pj->keys[i]; char* v = pj->vals[i];");
        wln!(self, "            int64_t j = i - 1;");
        wln!(self, "            while (j >= 0 && strcmp(pj->keys[j], k) > 0) {{ pj->keys[j+1] = pj->keys[j]; pj->vals[j+1] = pj->vals[j]; j--; }}");
        wln!(self, "            pj->keys[j+1] = k; pj->vals[j+1] = v;");
        wln!(self, "        }}");
        wln!(self, "    }}");
        wln!(self, "    size_t cap = 64; char* result = (char*)malloc(cap); size_t pos = 0;");
        wln!(self, "    result[pos++] = pj->is_array ? '[' : '{';");
        wln!(self, "    for (int64_t i = 0; i < pj->len; i++) {{");
        wln!(self, "        if (i > 0) {{ if (pos+1>=cap){{cap*=2;result=(char*)realloc(result,cap);}} result[pos++]=','; }}");
        wln!(self, "        if (!pj->is_array) {{ size_t kl=strlen(pj->keys[i]); if (pos+kl+4>=cap){{cap=(cap+kl)*2;result=(char*)realloc(result,cap);}} result[pos++]='\"'; memcpy(result+pos,pj->keys[i],kl); pos+=kl; result[pos++]='\"'; result[pos++]=':'; }}");
        wln!(self, "        // Don't quote numbers, booleans, null");
        wln!(self, "        const char* v = pj->vals[i];");
        wln!(self, "        bool is_numeric = (*v >= '0' && *v <= '9') || *v == '-';");
        wln!(self, "        bool is_bool = strcmp(v, \"true\") == 0 || strcmp(v, \"false\") == 0;");
        wln!(self, "        bool is_null = strcmp(v, \"null\") == 0;");
        wln!(self, "        bool need_quotes = !is_numeric && !is_bool && !is_null;");
        wln!(self, "        size_t vl=strlen(v); if (pos+vl+3>=cap){{cap=(cap+vl)*2;result=(char*)realloc(result,cap);}}");
        wln!(self, "        if (need_quotes) {{ result[pos++]='\"'; memcpy(result+pos,v,vl); pos+=vl; result[pos++]='\"'; }}");
        wln!(self, "        else {{ memcpy(result+pos,v,vl); pos+=vl; }}");
        wln!(self, "    }}");
        wln!(self, "    if (pos+2>=cap){{cap+=2;result=(char*)realloc(result,cap);}}");
        wln!(self, "    result[pos++] = pj->is_array ? ']' : '}'; result[pos] = 0;");
        wln!(self, "    return result;");
        wln!(self, "}}");
        wln!(self, "// User-facing: parse JSON string and re-dump in canonical form");
        wln!(self, "char* p_json_dump(void* j) {{");
        wln!(self, "    return p_json_parse((const char*)j);");
        wln!(self, "}}");
        wln!(self, "char* p_json_dump_pretty(void* j) {{ return p_json_dump(j); }}");
        wln!(self, "char* p_json_pretty(void* j) {{");
        wln!(self, "    // Pretty-print with 2-space indentation (canonicalize first)");
        wln!(self, "    char* canonical = p_json_parse((const char*)j);");
        wln!(self, "    const char* s = canonical;");
        wln!(self, "    if (!s) return strdup(\"\");");
        wln!(self, "    size_t cap = strlen(s) * 4 + 64; char* result = (char*)malloc(cap); size_t pos = 0;");
        wln!(self, "    int indent = 0; bool in_str = false;");
        wln!(self, "    while (*s) {{");
        wln!(self, "        if (*s == '\"' && (s == (const char*)j || s[-1] != '\\\\')) in_str = !in_str;");
        wln!(self, "        if (!in_str) {{");
        wln!(self, "            if (*s == '{' || *s == '[') {{");
        wln!(self, "                result[pos++] = *s++; result[pos++] = '\\n';");
        wln!(self, "                indent++;");
        wln!(self, "                for (int i = 0; i < indent*2; i++) result[pos++] = ' ';");
        wln!(self, "                continue;");
        wln!(self, "            }}");
        wln!(self, "            if (*s == '}' || *s == ']') {{");
        wln!(self, "                result[pos++] = '\\n'; indent--;");
        wln!(self, "                for (int i = 0; i < indent*2; i++) result[pos++] = ' ';");
        wln!(self, "                result[pos++] = *s++;");
        wln!(self, "                continue;");
        wln!(self, "            }}");
        wln!(self, "            if (*s == ',') {{");
        wln!(self, "                result[pos++] = *s++; result[pos++] = '\\n';");
        wln!(self, "                for (int i = 0; i < indent*2; i++) result[pos++] = ' ';");
        wln!(self, "                continue;");
        wln!(self, "            }}");
        wln!(self, "            if (*s == ':') {{ result[pos++] = *s++; result[pos++] = ' '; continue; }}");
        wln!(self, "        }}");
        wln!(self, "        if (pos >= cap-1) {{ cap *= 2; result = (char*)realloc(result, cap); }}");
        wln!(self, "        result[pos++] = *s++;");
        wln!(self, "    }}");
        wln!(self, "    result[pos] = 0;");
        wln!(self, "    return result;");
        wln!(self, "}}");
        wln!(self, "char* p_json_string(void* j) {{");
        wln!(self, "    // Serialize a plain string as a JSON string literal (with quotes + escaping)");
        wln!(self, "    const char* s = (const char*)j;");
        wln!(self, "    if (!s) return strdup(\"\\\"\\\"\");");
        wln!(self, "    size_t cap = strlen(s) * 2 + 4; char* result = (char*)malloc(cap); size_t pos = 0;");
        wln!(self, "    result[pos++] = '\"';");
        wln!(self, "    while (*s) {{");
        wln!(self, "        if (*s == '\"' || *s == '\\\\') {{ if (pos >= cap-2) {{ cap *= 2; result = (char*)realloc(result, cap); }} result[pos++] = '\\\\'; }}");
        wln!(self, "        if (*s == '\\n') {{ if (pos >= cap-2) {{ cap *= 2; result = (char*)realloc(result, cap); }} result[pos++] = '\\\\'; result[pos++] = 'n'; s++; continue; }}");
        wln!(self, "        if (pos >= cap-1) {{ cap *= 2; result = (char*)realloc(result, cap); }}");
        wln!(self, "        result[pos++] = *s++;");
        wln!(self, "    }}");
        wln!(self, "    result[pos++] = '\"'; result[pos] = 0;");
        wln!(self, "    return result;");
        wln!(self, "}}");
        wln!(self, "const char* p_json_type(void* j) {{");
        wln!(self, "    const char* s = (const char*)j;");
        wln!(self, "    if (!s) return \"null\";");
        wln!(self, "    while (*s == ' ') s++;");
        wln!(self, "    if (*s == '{') return \"object\";");
        wln!(self, "    if (*s == '[') return \"array\";");
        wln!(self, "    if (*s == '\"') return \"string\";");
        wln!(self, "    if (*s == 't' || *s == 'f') return \"boolean\";");
        wln!(self, "    if (*s == 'n') return \"null\";");
        wln!(self, "    return \"number\";");
        wln!(self, "}}");
        wln!(self, "char* p_json_get(void* j, const char* key) {{");
        wln!(self, "    const char* s = (const char*)j;");
        wln!(self, "    if (!s || !key) return strdup(\"null\");");
        wln!(self, "    size_t klen = strlen(key);");
        wln!(self, "    const char* p = s;");
        wln!(self, "    while (*p) {{");
        wln!(self, "        if (*p == '\"') {{");
        wln!(self, "            const char* ks = p + 1;");
        wln!(self, "            const char* ke = ks;");
        wln!(self, "            while (*ke && *ke != '\"') {{ if (*ke == '\\\\' && ke[1]) ke += 2; else ke++; }}");
        wln!(self, "            if (*ke == '\"' && (size_t)(ke - ks) == klen && strncmp(ks, key, klen) == 0) {{");
        wln!(self, "                const char* c = ke + 1;");
        wln!(self, "                while (*c == ' ' || *c == '\\t') c++;");
        wln!(self, "                if (*c == ':') {{");
        wln!(self, "                    c++;");
        wln!(self, "                    while (*c == ' ' || *c == '\\t') c++;");
        wln!(self, "                    if (*c == '\"') {{");
        wln!(self, "                        const char* end = c + 1;");
        wln!(self, "                        while (*end) {{ if (*end == '\\\\' && end[1]) end += 2; else if (*end == '\"') break; else end++; }}");
        wln!(self, "                        size_t len = end - c + 1;");
        wln!(self, "                        char* result = (char*)malloc(len+1); memcpy(result, c, len); result[len] = 0;");
        wln!(self, "                        return result;");
        wln!(self, "                    }}");
        wln!(self, "                    if (*c == '{{' || *c == '[') {{");
        wln!(self, "                        char open = *c; char close = open == '{{' ? '}}' : ']';");
        wln!(self, "                        int depth = 1; const char* end = c + 1;");
        wln!(self, "                        while (*end && depth > 0) {{");
        wln!(self, "                            if (*end == '\"') {{ const char* se = end + 1; while (*se) {{ if (*se == '\\\\' && se[1]) se += 2; else if (*se == '\"') {{ end = se; break; }} else se++; }} if (*se != '\"') {{ end = se; break; }} end++; continue; }}");
        wln!(self, "                            if (*end == open) depth++;");
        wln!(self, "                            if (*end == close) depth--;");
        wln!(self, "                            if (depth > 0) end++;");
        wln!(self, "                        }}");
        wln!(self, "                        size_t len = end - c + 1;");
        wln!(self, "                        char* result = (char*)malloc(len+1); memcpy(result, c, len); result[len] = 0;");
        wln!(self, "                        char* canonical = p_json_parse(result); free(result);");
        wln!(self, "                        return canonical;");
        wln!(self, "                    }}");
        wln!(self, "                    const char* end = c;");
        wln!(self, "                    while (*end && *end != ',' && *end != '}}' && *end != ']' && *end != ' ' && *end != '\\n') end++;");
        wln!(self, "                    size_t len = end - c;");
        wln!(self, "                    char* result = (char*)malloc(len+1); memcpy(result, c, len); result[len] = 0;");
        wln!(self, "                    return result;");
        wln!(self, "                }}");
        wln!(self, "            }}");
        wln!(self, "            p = ke + 1;");
        wln!(self, "        }} else {{ p++; }}");
        wln!(self, "    }}");
        wln!(self, "    return strdup(\"null\");");
        wln!(self, "}}");
        wln!(self, "int64_t p_json_get_int(void* j, const char* key) {{ char* v = p_json_get(j, key); int64_t r = atoll(v); free(v); return r; }}");
        wln!(self, "double p_json_get_float(void* j, const char* key) {{ char* v = p_json_get(j, key); double r = atof(v); free(v); return r; }}");
        wln!(self, "int64_t p_json_get_bool(void* j, const char* key) {{ char* v = p_json_get(j, key); int64_t r = strcmp(v, \"true\") == 0; free(v); return r; }}");
        wln!(self, "void* p_json_at(void* j, int64_t idx) {{");
        wln!(self, "    const char* s = (const char*)j;");
        wln!(self, "    if (!s || idx < 0) return strdup(\"null\");");
        wln!(self, "    // Find array start");
        wln!(self, "    while (*s && *s != '[') s++;");
        wln!(self, "    if (*s != '[') return strdup(\"null\");");
        wln!(self, "    s++; // skip '['");
        wln!(self, "    int64_t cur = 0;");
        wln!(self, "    while (*s) {{");
        wln!(self, "        while (*s == ' ' || *s == '\\t') s++;");
        wln!(self, "        if (*s == ']' || !*s) return strdup(\"null\");");
        wln!(self, "        if (cur == idx) {{");
        wln!(self, "            // Found the element — extract it");
        wln!(self, "            if (*s == '\"') {{");
        wln!(self, "                const char* end = s + 1;");
        wln!(self, "                while (*end && *end != '\"') end++;");
        wln!(self, "                size_t len = end - s + 1; // include closing quote");
        wln!(self, "                char* result = (char*)malloc(len+1); memcpy(result, s, len); result[len] = 0;");
        wln!(self, "                return result;");
        wln!(self, "            }}");
        wln!(self, "            const char* end = s;");
        wln!(self, "            while (*end && *end != ',' && *end != ']') end++;");
        wln!(self, "            size_t len = end - s;");
        wln!(self, "            char* result = (char*)malloc(len+1); memcpy(result, s, len); result[len] = 0;");
        wln!(self, "            return result;");
        wln!(self, "        }}");
        wln!(self, "        // Skip this element");
        wln!(self, "        if (*s == '\"') {{");
        wln!(self, "            s++; while (*s && *s != '\"') s++; if (*s) s++;");
        wln!(self, "        }} else {{");
        wln!(self, "            while (*s && *s != ',' && *s != ']') s++;");
        wln!(self, "        }}");
        wln!(self, "        if (*s == ',') s++;");
        wln!(self, "        cur++;");
        wln!(self, "    }}");
        wln!(self, "    return strdup(\"null\");");
        wln!(self, "}}");
        wln!(self, "int64_t p_json_len(void* j) {{");
        wln!(self, "    const char* s = (const char*)j;");
        wln!(self, "    if (!s) return 0;");
        wln!(self, "    int64_t count = 0; int depth = 0; bool in_str = false;");
        wln!(self, "    while (*s) {{");
        wln!(self, "        if (*s == '\"' && (s == (const char*)j || s[-1] != '\\\\')) in_str = !in_str;");
        wln!(self, "        if (!in_str) {{");
        wln!(self, "            if (*s == '{' || *s == '[') depth++;");
        wln!(self, "            if (*s == '}' || *s == ']') depth--;");
        wln!(self, "            if (*s == ',' && depth == 1) count++;");
        wln!(self, "        }}");
        wln!(self, "        s++;");
        wln!(self, "    }}");
        wln!(self, "    return count + 1;");
        wln!(self, "}}");
        wln!(self, "void* p_json_object_get(void* j, const char* key) {{ return p_json_get(j, key); }}");

        // ─── HTTP builtins (Phase 5D) ───
        wln!(self, "");
        wln!(self, "int64_t p_http_listen(int64_t port) {{ return p_socket_listen(port); }}");
        wln!(self, "char* p_http_recv_request(int64_t fd) {{ return p_socket_recv_str(fd); }}");
        wln!(self, "void p_http_send_response(int64_t fd, int64_t status, const char* body) {{");
        wln!(self, "    char header[256];");
        wln!(self, "    const char* reason = \"OK\";");
        wln!(self, "    if (status == 200) reason = \"OK\";");
        wln!(self, "    else if (status == 201) reason = \"Created\";");
        wln!(self, "    else if (status == 204) reason = \"No Content\";");
        wln!(self, "    else if (status == 301) reason = \"Moved Permanently\";");
        wln!(self, "    else if (status == 302) reason = \"Found\";");
        wln!(self, "    else if (status == 304) reason = \"Not Modified\";");
        wln!(self, "    else if (status == 400) reason = \"Bad Request\";");
        wln!(self, "    else if (status == 401) reason = \"Unauthorized\";");
        wln!(self, "    else if (status == 403) reason = \"Forbidden\";");
        wln!(self, "    else if (status == 404) reason = \"Not Found\";");
        wln!(self, "    else if (status == 405) reason = \"Method Not Allowed\";");
        wln!(self, "    else if (status == 409) reason = \"Conflict\";");
        wln!(self, "    else if (status == 413) reason = \"Payload Too Large\";");
        wln!(self, "    else if (status == 429) reason = \"Too Many Requests\";");
        wln!(self, "    else if (status == 500) reason = \"Internal Server Error\";");
        wln!(self, "    else if (status == 501) reason = \"Not Implemented\";");
        wln!(self, "    else if (status == 502) reason = \"Bad Gateway\";");
        wln!(self, "    else if (status == 503) reason = \"Service Unavailable\";");
        wln!(self, "    else if (status == 504) reason = \"Gateway Timeout\";");
        wln!(self, "    snprintf(header, sizeof(header), \"HTTP/1.1 %lld %s\\r\\nContent-Type: text/plain\\r\\nContent-Length: %zu\\r\\n\\r\\n\", (long long)status, reason, strlen(body));");
        wln!(self, "    p_socket_write(fd, header, strlen(header));");
        wln!(self, "    p_socket_write(fd, body, strlen(body));");
        wln!(self, "}}");
        wln!(self, "char* p_http_build_response(int64_t status, const char* content_type, const char* body) {{");
        wln!(self, "    (void)content_type;");
        wln!(self, "    size_t blen = strlen(body);");
        wln!(self, "    char* resp = (char*)malloc(blen + 256);");
        wln!(self, "    const char* reason = \"OK\";");
        wln!(self, "    if (status == 200) reason = \"OK\";");
        wln!(self, "    else if (status == 201) reason = \"Created\";");
        wln!(self, "    else if (status == 204) reason = \"No Content\";");
        wln!(self, "    else if (status == 301) reason = \"Moved Permanently\";");
        wln!(self, "    else if (status == 302) reason = \"Found\";");
        wln!(self, "    else if (status == 304) reason = \"Not Modified\";");
        wln!(self, "    else if (status == 400) reason = \"Bad Request\";");
        wln!(self, "    else if (status == 401) reason = \"Unauthorized\";");
        wln!(self, "    else if (status == 403) reason = \"Forbidden\";");
        wln!(self, "    else if (status == 404) reason = \"Not Found\";");
        wln!(self, "    else if (status == 405) reason = \"Method Not Allowed\";");
        wln!(self, "    else if (status == 409) reason = \"Conflict\";");
        wln!(self, "    else if (status == 413) reason = \"Payload Too Large\";");
        wln!(self, "    else if (status == 429) reason = \"Too Many Requests\";");
        wln!(self, "    else if (status == 500) reason = \"Internal Server Error\";");
        wln!(self, "    else if (status == 501) reason = \"Not Implemented\";");
        wln!(self, "    else if (status == 502) reason = \"Bad Gateway\";");
        wln!(self, "    else if (status == 503) reason = \"Service Unavailable\";");
        wln!(self, "    else if (status == 504) reason = \"Gateway Timeout\";");
        wln!(self, "    snprintf(resp, blen+256, \"HTTP/1.1 %lld %s\\r\\nContent-Length: %zu\\r\\n\\r\\n%s\", (long long)status, reason, blen, body);");
        wln!(self, "    return resp;");
        wln!(self, "}}");
        wln!(self, "char* p_http_parse_request(const char* request) {{");
        wln!(self, "    if (!request) return strdup(\"{}\");");
        wln!(self, "    // Parse request line: METHOD PATH HTTP/VERSION");
        wln!(self, "    const char* p = request;");
        wln!(self, "    const char* line_end = strstr(p, \"\\r\\n\");");
        wln!(self, "    if (!line_end) line_end = p + strlen(p);");
        wln!(self, "    // Extract method");
        wln!(self, "    const char* sp1 = strchr(p, ' ');");
        wln!(self, "    char method[16] = {{0}};");
        wln!(self, "    if (sp1 && sp1 < line_end) {{ size_t ml = sp1 - p; if (ml > 15) ml = 15; memcpy(method, p, ml); }}");
        wln!(self, "    // Extract path");
        wln!(self, "    const char* path_start = sp1 ? sp1 + 1 : p;");
        wln!(self, "    const char* sp2 = strchr(path_start, ' ');");
        wln!(self, "    char path[1024] = {{0}};");
        wln!(self, "    if (sp2 && sp2 < line_end) {{ size_t pl = sp2 - path_start; if (pl > 1023) pl = 1023; memcpy(path, path_start, pl); }}");
        wln!(self, "    // Extract version");
        wln!(self, "    const char* ver_start = sp2 ? sp2 + 1 : p;");
        wln!(self, "    char version[16] = {{0}};");
        wln!(self, "    if (ver_start < line_end) {{ size_t vl = line_end - ver_start; if (vl > 15) vl = 15; memcpy(version, ver_start, vl); }}");
        wln!(self, "    // Strip HTTP/ prefix");
        wln!(self, "    const char* v = version;");
        wln!(self, "    if (strncmp(v, \"HTTP/\", 5) == 0) v += 5;");
        wln!(self, "    // Parse headers until empty line");
        wln!(self, "    p = line_end + 2; // skip \\r\\n");
        wln!(self, "    size_t cap = 1024; char* result = (char*)malloc(cap); size_t pos = 0;");
        wln!(self, "    pos += snprintf(result+pos, cap-pos, \"{\\\"method\\\":\\\"%s\\\",\\\"path\\\":\\\"%s\\\",\\\"version\\\":\\\"%s\\\",\\\"headers\\\":{\", method, path, v);");
        wln!(self, "    int first_hdr = 1;");
        wln!(self, "    while (*p) {{");
        wln!(self, "        const char* next_line = strstr(p, \"\\r\\n\");");
        wln!(self, "        if (!next_line) break;");
        wln!(self, "        if (next_line == p) {{ p += 2; break; }} // empty line = end of headers");
        wln!(self, "        // Find colon");
        wln!(self, "        const char* colon = strchr(p, ':');");
        wln!(self, "        if (colon && colon < next_line) {{");
        wln!(self, "            size_t kl = colon - p;");
        wln!(self, "            const char* val_start = colon + 1;");
        wln!(self, "            while (*val_start == ' ') val_start++;");
        wln!(self, "            size_t vl = next_line - val_start;");
        wln!(self, "            if (!first_hdr) pos += snprintf(result+pos, cap-pos, \",\");");
        wln!(self, "            first_hdr = 0;");
        wln!(self, "            if (pos + kl + vl + 10 >= cap) {{ cap = (cap + kl + vl) * 2; result = (char*)realloc(result, cap); }}");
        wln!(self, "            result[pos++] = '\"'; memcpy(result+pos, p, kl); pos += kl; result[pos++] = '\"'; result[pos++] = ':'; result[pos++] = '\"'; memcpy(result+pos, val_start, vl); pos += vl; result[pos++] = '\"';");
        wln!(self, "        }}");
        wln!(self, "        p = next_line + 2;");
        wln!(self, "    }}");
        wln!(self, "    pos += snprintf(result+pos, cap-pos, \"},\\\"body\\\":\\\"\");");
        wln!(self, "    // Extract body (everything after the empty line) and escape for JSON");
        wln!(self, "    if (*p) {{");
        wln!(self, "        while (*p) {{");
        wln!(self, "            if (pos >= cap-2) {{ cap *= 2; result = (char*)realloc(result, cap); }}");
        wln!(self, "            if (*p == '\"') {{ result[pos++] = '\\\\'; result[pos++] = '\"'; }}");
        wln!(self, "            else if (*p == '\\\\') {{ result[pos++] = '\\\\'; result[pos++] = '\\\\'; }}");
        wln!(self, "            else if (*p == '\\n') {{ result[pos++] = '\\\\'; result[pos++] = 'n'; }}");
        wln!(self, "            else if (*p == '\\r') {{ result[pos++] = '\\\\'; result[pos++] = 'r'; }}");
        wln!(self, "            else if (*p == '\\t') {{ result[pos++] = '\\\\'; result[pos++] = 't'; }}");
        wln!(self, "            else result[pos++] = *p;");
        wln!(self, "            p++;");
        wln!(self, "        }}");
        wln!(self, "    }}");
        wln!(self, "    pos += snprintf(result+pos, cap-pos, \"\\\"}\");");
        wln!(self, "    return result;");
        wln!(self, "}}");

        // ─── DB builtins (Phase 5D) ───
        wln!(self, "");
        wln!(self, "// DB builtins — in-memory key-value store");
        wln!(self, "typedef struct { char** keys; char** vals; int64_t len; int64_t cap; } PDB;");
        wln!(self, "void* p_db_connect(const char* conn_str) {{");
        wln!(self, "    (void)conn_str;");
        wln!(self, "    PDB* db = (PDB*)malloc(sizeof(PDB));");
        wln!(self, "    db->keys = NULL; db->vals = NULL; db->len = 0; db->cap = 0;");
        wln!(self, "    return db;");
        wln!(self, "}}");
        wln!(self, "void p_db_exec(void* db, const char* query) {{ (void)db; (void)query; }}");
        wln!(self, "void* p_db_query(void* db, const char* query) {{ (void)query; return db; }}");
        wln!(self, "char* p_db_get(void* db, const char* key) {{");
        wln!(self, "    PDB* pdb = (PDB*)db;");
        wln!(self, "    if (!pdb) return strdup(\"\");");
        wln!(self, "    for (int64_t i = 0; i < pdb->len; i++) if (strcmp(pdb->keys[i], key) == 0) return strdup(pdb->vals[i]);");
        wln!(self, "    return strdup(\"\");");
        wln!(self, "}}");
        wln!(self, "void p_db_set(void* db, const char* key, const char* val) {{");
        wln!(self, "    PDB* pdb = (PDB*)db;");
        wln!(self, "    if (!pdb) return;");
        wln!(self, "    for (int64_t i = 0; i < pdb->len; i++) if (strcmp(pdb->keys[i], key) == 0) {{ free(pdb->vals[i]); pdb->vals[i] = strdup(val); return; }}");
        wln!(self, "    if (pdb->len >= pdb->cap) {{ pdb->cap = pdb->cap == 0 ? 8 : pdb->cap * 2; pdb->keys = (char**)realloc(pdb->keys, pdb->cap * sizeof(char*)); pdb->vals = (char**)realloc(pdb->vals, pdb->cap * sizeof(char*)); }}");
        wln!(self, "    pdb->keys[pdb->len] = strdup(key); pdb->vals[pdb->len] = strdup(val); pdb->len++;");
        wln!(self, "}}");
        // ─── Memory DB implementation ───
        self.out.push_str("typedef struct { char** keys; char** vals; int64_t len; int64_t cap; } PMemDB;\n");
        wln!(self, "void* p_db_mem_open(void) {{");
        wln!(self, "    PMemDB* db = (PMemDB*)calloc(1, sizeof(PMemDB));");
        wln!(self, "    return db;");
        wln!(self, "}}");
        wln!(self, "static int64_t p_db_mem_find(PMemDB* mdb, const char* k, size_t kl) {");
        wln!(self, "    for (int64_t i = 0; i < mdb->len; i++) {");
        wln!(self, "        if (strlen(mdb->keys[i]) == kl && memcmp(mdb->keys[i], k, kl) == 0) return i;");
        wln!(self, "    }");
        wln!(self, "    return -1;");
        wln!(self, "}");
        wln!(self, "int64_t p_db_mem_exec(void* db, const char* query) {");
        wln!(self, "    PMemDB* mdb = (PMemDB*)db;");
        wln!(self, "    if (!mdb || !query) return 0;");
        wln!(self, "    const char* p = query;");
        wln!(self, "    while (*p == ' ') p++;");
        wln!(self, "    char cmd[16] = {0}; int ci = 0;");
        wln!(self, "    while (*p && *p != ' ' && ci < 15) cmd[ci++] = tolower(*p++);");
        wln!(self, "    while (*p == ' ') p++;");
        wln!(self, "    const char* kstart = p;");
        wln!(self, "    while (*p && *p != ' ') p++;");
        wln!(self, "    size_t klen = p - kstart;");
        wln!(self, "    while (*p == ' ') p++;");
        wln!(self, "    const char* vstart = p;");
        wln!(self, "    while (*p) p++;");
        wln!(self, "    size_t vlen = p - vstart;");
        wln!(self, "    if ((strcmp(cmd, \"insert\") == 0 || strcmp(cmd, \"set\") == 0) && klen > 0) {");
        wln!(self, "        char* v = (char*)malloc(vlen+1); memcpy(v, vstart, vlen); v[vlen] = 0;");
        wln!(self, "        int64_t at = p_db_mem_find(mdb, kstart, klen);");
        wln!(self, "        if (at >= 0) { free(mdb->vals[at]); mdb->vals[at] = v; return 1; }");
        wln!(self, "        if (mdb->len >= mdb->cap) { mdb->cap = mdb->cap ? mdb->cap*2 : 8; mdb->keys = (char**)realloc(mdb->keys, mdb->cap*sizeof(char*)); mdb->vals = (char**)realloc(mdb->vals, mdb->cap*sizeof(char*)); }");
        wln!(self, "        mdb->keys[mdb->len] = (char*)malloc(klen+1); memcpy(mdb->keys[mdb->len], kstart, klen); mdb->keys[mdb->len][klen] = 0;");
        wln!(self, "        mdb->vals[mdb->len] = v;");
        wln!(self, "        mdb->len++;");
        wln!(self, "        return 1;");
        wln!(self, "    }");
        wln!(self, "    return 0;");
        wln!(self, "}");
        wln!(self, "char* p_db_mem_query(void* db, const char* query) {");
        wln!(self, "    PMemDB* mdb = (PMemDB*)db;");
        wln!(self, "    if (!mdb) return strdup(\"[]\");");
        wln!(self, "    const char* w = query ? strstr(query, \"key=\") : NULL;");
        wln!(self, "    if (w) {");
        wln!(self, "        const char* k = w + 4;");
        wln!(self, "        while (*k == '\\'' || *k == '\"') k++;");
        wln!(self, "        size_t kl = 0;");
        wln!(self, "        while (k[kl] && k[kl] != ' ' && k[kl] != ';' && k[kl] != '\\'' && k[kl] != '\"') kl++;");
        wln!(self, "        int64_t at = p_db_mem_find(mdb, k, kl);");
        wln!(self, "        return strdup(at >= 0 ? mdb->vals[at] : \"\");");
        wln!(self, "    }");
        wln!(self, "    size_t cap = 64; char* result = (char*)malloc(cap); size_t pos = 0;");
        wln!(self, "    result[pos++] = '[';");
        wln!(self, "    for (int64_t i = 0; i < mdb->len; i++) {");
        wln!(self, "        if (i > 0) result[pos++] = ',';");
        wln!(self, "        size_t kl = strlen(mdb->keys[i]);");
        wln!(self, "        if (pos+kl+4 >= cap) { cap = (cap+kl)*2; result = (char*)realloc(result, cap); }");
        wln!(self, "        result[pos++] = '\"'; memcpy(result+pos, mdb->keys[i], kl); pos += kl; result[pos++] = '\"';");
        wln!(self, "    }");
        wln!(self, "    result[pos++] = ']'; result[pos] = 0;");
        wln!(self, "    return result;");
        wln!(self, "}");
        wln!(self, "void p_db_mem_close(void* db) {{");
        wln!(self, "    PMemDB* mdb = (PMemDB*)db;");
        wln!(self, "    if (mdb) {{ for (int64_t i = 0; i < mdb->len; i++) {{ free(mdb->keys[i]); free(mdb->vals[i]); }} free(mdb->keys); free(mdb->vals); free(mdb); }}");
        wln!(self, "}}");

        // ─── ECS runtime ───
        // Simple component storage: array of component tables, each table is
        // an array of (entity_id, value_ptr) pairs. Component names are matched
        // by string comparison. This is O(n) per lookup but sufficient for tests.
        wln!(self, "");
        wln!(self, "typedef struct { int64_t entity; void* value; } EcsEntry;");
        wln!(self, "typedef struct { char name[64]; EcsEntry* entries; int64_t len; int64_t cap; } EcsComponent;");
        wln!(self, "static EcsComponent* p_ecs_components = NULL;");
        wln!(self, "static int64_t p_ecs_component_count = 0;");
        wln!(self, "static int64_t p_ecs_component_cap = 0;");
        wln!(self, "static int64_t p_ecs_entity_count = 0;");
        wln!(self, "");
        wln!(self, "static EcsComponent* p_ecs_find_component(const char* name) {");
        wln!(self, "    for (int64_t i = 0; i < p_ecs_component_count; i++) {");
        wln!(self, "        if (strncmp(p_ecs_components[i].name, name, 63) == 0) return &p_ecs_components[i];");
        wln!(self, "    }");
        wln!(self, "    return NULL;");
        wln!(self, "}");
        wln!(self, "");
        wln!(self, "static EcsComponent* p_ecs_get_or_create_component(const char* name) {");
        wln!(self, "    EcsComponent* c = p_ecs_find_component(name);");
        wln!(self, "    if (c) return c;");
        wln!(self, "    if (p_ecs_component_count >= p_ecs_component_cap) {");
        wln!(self, "        p_ecs_component_cap = p_ecs_component_cap == 0 ? 8 : p_ecs_component_cap * 2;");
        wln!(self, "        p_ecs_components = (EcsComponent*)realloc(p_ecs_components, p_ecs_component_cap * sizeof(EcsComponent));");
        wln!(self, "    }");
        wln!(self, "    c = &p_ecs_components[p_ecs_component_count++];");
        wln!(self, "    strncpy(c->name, name, 63); c->name[63] = 0;");
        wln!(self, "    c->entries = NULL; c->len = 0; c->cap = 0;");
        wln!(self, "    return c;");
        wln!(self, "}");
        wln!(self, "");
        wln!(self, "int64_t __ecs_create_entity(void) {");
        wln!(self, "    return p_ecs_entity_count++;");
        wln!(self, "}");
        wln!(self, "");
        wln!(self, "int64_t __ecs_entity_count(void) {");
        wln!(self, "    return p_ecs_entity_count;");
        wln!(self, "}");
        wln!(self, "");
        wln!(self, "int64_t __ecs_has(const char* comp_name, int64_t entity) {");
        wln!(self, "    EcsComponent* c = p_ecs_find_component(comp_name);");
        wln!(self, "    if (!c) return 0;");
        wln!(self, "    for (int64_t i = 0; i < c->len; i++) {");
        wln!(self, "        if (c->entries[i].entity == entity) return 1;");
        wln!(self, "    }");
        wln!(self, "    return 0;");
        wln!(self, "}");
        wln!(self, "");
        wln!(self, "void* __ecs_get(const char* comp_name, int64_t entity) {");
        wln!(self, "    EcsComponent* c = p_ecs_find_component(comp_name);");
        wln!(self, "    if (!c) return NULL;");
        wln!(self, "    for (int64_t i = 0; i < c->len; i++) {");
        wln!(self, "        if (c->entries[i].entity == entity) return c->entries[i].value;");
        wln!(self, "    }");
        wln!(self, "    return NULL;");
        wln!(self, "}");
        wln!(self, "");
        wln!(self, "int64_t __ecs_add(const char* comp_name, int64_t entity, void* value) {");
        wln!(self, "    EcsComponent* c = p_ecs_get_or_create_component(comp_name);");
        wln!(self, "    // Check if entity already exists — update value");
        wln!(self, "    for (int64_t i = 0; i < c->len; i++) {");
        wln!(self, "        if (c->entries[i].entity == entity) { c->entries[i].value = value; return 0; }");
        wln!(self, "    }");
        wln!(self, "    // Add new entry");
        wln!(self, "    if (c->len >= c->cap) {");
        wln!(self, "        c->cap = c->cap == 0 ? 8 : c->cap * 2;");
        wln!(self, "        c->entries = (EcsEntry*)realloc(c->entries, c->cap * sizeof(EcsEntry));");
        wln!(self, "    }");
        wln!(self, "    c->entries[c->len].entity = entity;");
        wln!(self, "    c->entries[c->len].value = value;");
        wln!(self, "    c->len++;");
        wln!(self, "    return 0;");
        wln!(self, "}");
        wln!(self, "");
        wln!(self, "int64_t __ecs_remove(const char* comp_name, int64_t entity) {");
        wln!(self, "    EcsComponent* c = p_ecs_find_component(comp_name);");
        wln!(self, "    if (!c) return 0;");
        wln!(self, "    for (int64_t i = 0; i < c->len; i++) {");
        wln!(self, "        if (c->entries[i].entity == entity) {");
        wln!(self, "            c->entries[i] = c->entries[c->len - 1];");
        wln!(self, "            c->len--;");
        wln!(self, "            return 0;");
        wln!(self, "        }");
        wln!(self, "    }");
        wln!(self, "    return 0;");
        wln!(self, "}");
    }
}

pub fn generate_c(module: &IrModule) -> String {
    generate_c_opts(module, None)
}

/// `generate_c`, plus source mapping: with `line_file` set, `#line`
/// directives inside each function map the generated C back to .fd lines,
/// so `cc -g` produces debug info a debugger can follow.
pub fn generate_c_opts(module: &IrModule, line_file: Option<&str>) -> String {
    let mut gen = CCodeGen::new();
    gen.line_file = line_file.map(|f| f.replace('\\', "/"));
    gen.generate(module)
}

/// Per-module translation units (Phase B). Emits the full program once,
/// then splits on recorded boundaries: every unit gets the shared prelude
/// (includes, types, struct defs, prototypes, string constants) plus the
/// bodies of its own functions; the `main` unit also gets the tail (main
/// wrapper + runtime impl) and owns the global definitions. Other units
/// see globals as `extern` declarations — duplicated `static` globals
/// would silently fork state across TUs.
///
/// `func_modules` maps lowered function names to their origin module;
/// unknown names (comptime/derive/mono products) fall back to the base
/// name before a `__` mangled suffix, then to "main".
/// Returns units as (module_name, c_source), sorted by name.
pub fn generate_c_units(
    module: &IrModule,
    func_modules: &std::collections::HashMap<String, String>,
) -> Vec<(String, String)> {
    let mut gen = CCodeGen::new();
    let full = gen.generate(module);

    let first_fn_start = gen.fn_marks.iter().map(|(_, s, _)| *s).min().unwrap_or(gen.tail_mark);
    let flat = std::env::var_os("FIDES_INC_FLAT").is_some();
    // User-function prototypes leave the shared prelude: each unit re-emits
    // only the protos it references, so a signature edit rebuilds just the
    // units whose bodies name that fn (C2 sig-edge, C9). Effects mode off
    // (C6 escape hatch) or a single flat unit keeps them shared — every
    // unit then sees every proto, the old all-dependents behavior.
    let scope_protos = !flat && std::env::var("FIDES_INC_EFFECTS").map(|v| v != "off").unwrap_or(true);
    let mut prelude_str = full[..first_fn_start].to_string();
    let mut proto_lines: Vec<(String, String)> = Vec::new();
    if scope_protos {
        for (name, s, e) in gen.proto_marks.iter().rev() {
            proto_lines.push((name.clone(), prelude_str[*s..*e].to_string()));
            prelude_str.replace_range(*s..*e, "");
        }
        proto_lines.reverse();
    }
    let prelude = &prelude_str[..];
    let mut tail = full[gen.tail_mark..].to_string();

    // The prelude carries a few small runtime *definitions* (call-stack
    // helpers, p_set_max_recursion, ...). They must live in exactly one TU
    // or the linker sees duplicate symbols — move them to the tail (main
    // unit) and leave a prototype behind.
    let mut prelude_stripped = String::with_capacity(prelude.len());
    let mut protos = String::new();
    let mut moved_defs = String::new();
    {
        let defs = crate::inc::c_fn_defs(prelude);
        let mut cursor = 0usize;
        for (_, _, brace, e) in defs {
            // The header is the text from the last completed construct
            // (`;`, `}` or newline) to the `{`. Generated decls are one
            // line each; token stmt_start can't anchor them because bare
            // macro invocations like `P_ARITH(int8_t, i8)` have no `;`.
            let s = prelude[..brace]
                .rfind(|c| c == '\n' || c == ';' || c == '}')
                .map(|i| i + 1)
                .unwrap_or(0);
            let header = prelude[s..brace].trim();
            // `static` helpers stay: internal linkage can't cross a TU, so
            // every unit keeps its own copy (as P_VEC_UNCHECKED's callees).
            if header.starts_with("static") {
                continue;
            }
            prelude_stripped.push_str(&prelude[cursor..s]);
            // The prototype stands where the definition stood: collecting
            // them at the end of the prelude broke macros that expand into
            // calls mid-prelude (P_VEC_UNCHECKED before the vec helpers).
            prelude_stripped.push_str(header);
            prelude_stripped.push_str(";\n");
            moved_defs.push_str(&prelude[s..e]);
            moved_defs.push('\n');
            cursor = e;
        }
        prelude_stripped.push_str(&prelude[cursor..]);
        tail = format!("{}\n{}", moved_defs, tail);
    }
    let prelude = &prelude_stripped[..];

    // The unit that owns the entry point, globals definitions, and the
    // runtime tail. This is the module `main` lives in — NOT always a unit
    // literally named "main" (a file `test_caps.fd` produces a `test_caps`
    // unit and no "main" unit at all).
    let owner = if flat {
        "main".to_string()
    } else {
        func_modules.get("main").cloned().unwrap_or_else(|| "main".to_string())
    };
    let unit_of = |name: &str| -> String {
        if flat { return "main".to_string(); }
        if let Some(m) = func_modules.get(name) {
            return m.clone();
        }
        if let Some(base) = name.split("__").next() {
            if let Some(m) = func_modules.get(base) {
                return m.clone();
            }
        }
        owner.clone()
    };

    // Group function bodies by unit.
    let mut bodies: std::collections::BTreeMap<String, String> = std::collections::BTreeMap::new();
    for (name, s, e) in &gen.fn_marks {
        let unit = unit_of(name);
        bodies.entry(unit).or_default().push_str(&full[*s..*e]);
    }

    // Which _strN constants each function references — replicates
    // emit_string_consts' ordering so names match. String consts are
    // `static`: emitting them per-unit (rather than once in the shared
    // prelude) keeps a string edit from invalidating every unit.
    let mut str_value_names: std::collections::HashMap<String, String> = std::collections::HashMap::new();
    let mut fn_str_names: std::collections::HashMap<String, std::collections::BTreeSet<String>> =
        std::collections::HashMap::new();
    {
        let mut idx = 0;
        for (fname, func) in &module.functions {
            for block in &func.blocks {
                for &inst_id in &block.instructions {
                    let key = match func.instructions.get(&inst_id) {
                        Some(crate::ir::Inst::ConstStr { value }) => Some(value.clone()),
                        Some(crate::ir::Inst::ConstFnRef { name }) => Some(name.clone()),
                        _ => None,
                    };
                    if let Some(k) = key {
                        let entry = str_value_names.entry(k).or_insert_with(|| {
                            let n = format!("_str{}", idx);
                            idx += 1;
                            n
                        });
                        fn_str_names.entry(fname.clone()).or_default().insert(entry.clone());
                    }
                }
            }
        }
    }

    // Split prelude into normal lines, global definitions, and string
    // constants. Globals → extern in non-owner units (a duplicated static
    // would fork state); string consts are re-emitted per-unit below.
    let mut pre_common = String::new();
    let mut global_defs: Vec<String> = Vec::new();
    let mut global_externs: Vec<String> = Vec::new();
    let mut str_decls: std::collections::HashMap<String, String> = std::collections::HashMap::new();
    // a 0004 literal spans two lines (struct decl + #define): collected here
    let mut pending_str_name: Option<String> = None;
    let mut str_decl_text = String::new();
    for line in prelude.lines() {
        let t = line.trim_start();
        if t.starts_with("static ") && t.contains(" _g_") {
            let decl = t["static ".len()..].split_once(" = ").map(|(d, _)| d).unwrap_or(&t["static ".len()..]);
            let decl = decl.trim_end_matches(';');
            global_defs.push(format!("{};", decl));
            global_externs.push(format!("extern {};", decl));
        } else if t.starts_with("static const struct { uint64_t hdr; uint64_t len; char bytes[")
                   && t.contains("_s = { 0x4649444553545202ULL") {
            // Proposal-0004 literal: the struct declaration, and the #define
            // that names its data bytes, belong to the same unit together
            if let Some(name) = t.split("_s =").next().map(|d| d.rsplit(' ').next().unwrap_or("").to_string()) {
                pending_str_name = Some(name);
                str_decl_text.clear();
                str_decl_text.push_str(line);
                str_decl_text.push('\n');
            }
        } else if t.starts_with("#define _str") && t.contains("((const char*)&") && pending_str_name.is_some() {
            str_decl_text.push_str(line);
            if let Some(name) = pending_str_name.take() {
                str_decls.insert(name, str_decl_text.clone());
            }
        } else if t.starts_with("static const char _str") {
            if let Some(rest) = t.strip_prefix("static const char ") {
                let name = rest.split('[').next().unwrap_or("").trim().to_string();
                str_decls.insert(name, line.to_string());
            }
        } else {
            pre_common.push_str(line);
            pre_common.push('\n');
        }
    }

    // String consts referenced by each unit's functions.
    let mut unit_strs: std::collections::BTreeMap<String, std::collections::BTreeSet<String>> =
        std::collections::BTreeMap::new();
    for (name, _, _) in &gen.fn_marks {
        let unit = unit_of(name);
        if let Some(used) = fn_str_names.get(name) {
            unit_strs.entry(unit).or_default().extend(used.iter().cloned());
        }
    }

    let mut units: Vec<(String, String)> = Vec::new();
    for (name, body) in &bodies {
        let mut code = pre_common.clone();
        if scope_protos {
            // Protos for the fns this unit defines (their def lines name
            // them) plus every fn its bodies — or, for the owner, the
            // registration tail — name. One ident pass over the text; an
            // extra proto is harmless, a missing one won't link.
            let mut idents: std::collections::HashSet<&str> = std::collections::HashSet::new();
            c_collect_idents(body, &mut idents);
            if *name == owner {
                c_collect_idents(&tail, &mut idents);
            }
            let mut n_proto = 0usize;
            for (pname, ptext) in &proto_lines {
                if idents.contains(pname.as_str()) {
                    code.push_str(ptext);
                    n_proto += 1;
                }
            }
            // The effect-edge table, inspectable: unit -> protos it names.
            if std::env::var_os("FIDES_INC_DEBUG").is_some() {
                eprintln!("[inc] unit {}: {} of {} protos", name, n_proto, proto_lines.len());
            }
        }
        if let Some(used) = unit_strs.get(name) {
            for sname in used {
                if let Some(decl) = str_decls.get(sname) {
                    code.push_str(decl);
                    code.push('\n');
                }
            }
        }
        if *name == owner {
            for d in &global_defs {
                code.push_str(d);
                code.push('\n');
            }
        } else {
            for e in &global_externs {
                code.push_str(e);
                code.push('\n');
            }
        }
        code.push_str(body);
        if *name == owner {
            code.push_str(&tail);
        }
        units.push((name.clone(), code));
    }
    units
}

/// Every C identifier in `src` (runs of [A-Za-z0-9_], digit-led runs
/// skipped) — the cheap per-unit scan that scopes prototypes.
fn c_collect_idents<'a>(src: &'a str, out: &mut std::collections::HashSet<&'a str>) {
    let b = src.as_bytes();
    let ident = |c: u8| c.is_ascii_alphanumeric() || c == b'_';
    let mut i = 0usize;
    while i < b.len() {
        if ident(b[i]) && !b[i].is_ascii_digit() {
            let s = i;
            while i < b.len() && ident(b[i]) {
                i += 1;
            }
            out.insert(&src[s..i]);
        } else {
            i += 1;
        }
    }
}

/// The suffix and C type of the checked-arithmetic helpers for `ty`.
fn c_int_helper(ty: &IrType) -> Option<(&'static str, &'static str)> {
    match ty {
        IrType::I8 => Some(("i8", "int8_t")),
        IrType::I16 => Some(("i16", "int16_t")),
        IrType::I32 => Some(("i32", "int32_t")),
        IrType::I64 => Some(("i64", "int64_t")),
        IrType::U8 => Some(("u8", "uint8_t")),
        IrType::U16 => Some(("u16", "uint16_t")),
        IrType::U32 => Some(("u32", "uint32_t")),
        IrType::U64 => Some(("u64", "uint64_t")),
        _ => None,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn c_of(src: &str) -> String {
        crate::compiler::ccompile_source_with_path(src, "probe.fd").expect("the probe compiles")
    }

    const PROBE: &str = r#"
module compiler::probe;
fn main() -> i64 {
    val k = "|cr" + p_getenv("FID_C_REACH") + "|la";
    println(k);
    return 0;
}
"#;

    /// The allocator family is written before the malloc/calloc/free renames.
    /// `fid split-c` moves the renames into the one header every unit
    /// includes, where they cover the family too: its own calls must be the
    /// C library's whatever macros a unit starts with, or p_malloc asks
    /// itself for the first chunk (a stack overflow at the first allocation).
    #[test]
    fn allocator_family_keeps_the_c_library_calls() {
        let c = c_of(PROBE);
        for want in [
            "(__p_arena_chunk*)(malloc)(sizeof(__p_arena_chunk))",
            "(char*)(malloc)(__P_ARENA_CHUNK_SIZE)",
            "{ (free)(c); return NULL; }",
            "(uint64_t*)(calloc)(1, total + 8)",
            "return (malloc)((size_t)size); }",
            "(free)(b - 2); return; }",
        ] {
            assert!(c.contains(want), "the runtime lost `{want}`");
        }
    }

    /// p_getenv and p_argv give a new counted copy at each call, or NULL,
    /// and text concatenated with NULL reads as text with the empty string.
    #[test]
    fn raw_word_strings_are_fresh_copies_and_null_is_empty() {
        let c = c_of(PROBE);
        assert!(c.contains("char* p_getenv(const char* name) { const char* v = getenv(name); return v ? __p_str_copy_c(v) : NULL; }"));
        assert!(c.contains("char* p_argv(int64_t index) { if (index < 0 || index >= __p_argc) return NULL; return __p_str_copy_c(__p_argv[index]); }"));
        assert!(!c.contains("__p_str_wrap"), "one copy shared between calls is freed under a later one");
        assert!(c.contains("size_t la = a ? strlen(a) : 0, lb = b ? strlen(b) : 0;"));
        assert!(c.contains("return __p_str_copy_c(buf);"));
        assert!(c.contains("return __p_str_own_libc_c(buf);"));
    }
}
