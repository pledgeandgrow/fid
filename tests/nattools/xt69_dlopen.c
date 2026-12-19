/* XT69: loads the shared library `fid build --shared` wrote from
 * tests/nattools/xt69_shared.fd with the system's dynamic linker and calls
 * every exported function with C's convention. Built by any C compiler
 * (tests/nattools/xt69_shared_check.sh: cc natively, `zig cc -target
 * aarch64-linux-gnu` for qemu-aarch64). Prints one line per check and
 * "xt69 dlopen: ok", exit 0, when every result is the expected one.
 * With `panic` as a second argument it calls xt69_fail(7) instead, which
 * panics: the library writes "Panic: xt69: bad value 7" and its trace to
 * stderr and ends the process with status 1 (the check script reads both).
 * Usage: xt69_dlopen ./libxt69.so [panic] */
#include <dlfcn.h>
#include <stdio.h>
#include <string.h>

static void *lib;
static int bad;

static void *sym(const char *name) {
    void *p = dlsym(lib, name);
    if (!p) {
        printf("FAIL dlsym %s: %s\n", name, dlerror());
        bad = 1;
    }
    return p;
}

static void want(const char *what, long long got, long long expect) {
    if (got == expect) {
        printf("ok   %s = %lld\n", what, got);
    } else {
        printf("FAIL %s = %lld, expected %lld\n", what, got, expect);
        bad = 1;
    }
}

int main(int argc, char **argv) {
    if (argc < 2) {
        printf("usage: xt69_dlopen <library>\n");
        return 2;
    }
    lib = dlopen(argv[1], RTLD_NOW | RTLD_LOCAL);
    if (!lib) {
        printf("FAIL dlopen %s: %s\n", argv[1], dlerror());
        return 1;
    }
    long long (*add)(long long, long long) = sym("xt69_add");
    double (*scale)(double, double) = sym("xt69_scale");
    long long (*mix)(int, float, long long, double, int, long long, long long, long long, long long) = sym("xt69_mix");
    long long (*sum_to)(long long) = sym("xt69_sum_to");
    long long (*calls)(void) = sym("xt69_calls");
    long long (*loaded)(void) = sym("xt69_loaded");
    const char *(*name)(long long) = sym("xt69_name");
    long long (*table)(long long, long long) = sym("xt69_table");
    long long (*c_labs)(long long) = sym("xt69_labs");
    double (*c_cbrt)(double) = sym("xt69_cbrt");
    const char *(*format)(long long, double) = sym("xt69_format");
    long long (*fail)(long long) = sym("xt69_fail");
    if (bad) {
        return 1;
    }
    if (argc > 2 && strcmp(argv[2], "panic") == 0) {
        fflush(stdout);
        printf("FAIL xt69_fail(7) returned %lld\n", fail(7));
        return 3;
    }
    /* a symbol the library does not export is not found */
    if (dlsym(lib, "twice") != NULL) {
        printf("FAIL twice is exported\n");
        bad = 1;
    }
    want("xt69_loaded()", loaded(), 145);
    want("xt69_add(40, 2)", add(40, 2), 42);
    want("xt69_add(-7, 3)", add(-7, 3), -4);
    want("xt69_scale(2.5, 4.0) * 10", (long long)(scale(2.5, 4.0) * 10.0), 105);
    want("xt69_mix(...)", mix(-1, 2.75f, 3, 4.5, -5, 6, 7, 8, 9), -1 + 2 + 3 + 4 - 5 + 6 + 7 + 8 + 9);
    want("xt69_sum_to(1000)", sum_to(1000), 500500);
    want("xt69_sum_to(100000)", sum_to(100000), 5000050000LL);
    want("strcmp(xt69_name(0), \"fides\")", strcmp(name(0), "fides"), 0);
    want("strcmp(xt69_name(1), \"shared library\")", strcmp(name(1), "shared library"), 0);
    want("xt69_table(0, 21)", table(0, 21), 42);
    want("xt69_table(1, 12)", table(1, 12), 144);
    want("xt69_table(2, 5)", table(2, 5), -5);
    want("xt69_labs(-77)", c_labs(-77), 77);
    want("xt69_cbrt(27.0) * 10", (long long)(c_cbrt(27.0) * 10.0 + 0.5), 30);
    want("strcmp(xt69_format(-42, 2.5), \"n=-42 x=2.5 calls=14\")", strcmp(format(-42, 2.5), "n=-42 x=2.5 calls=14"), 0);
    want("strcmp(xt69_format(1234567890123, 0.125), \"n=1234567890123 x=0.125 calls=15\")", strcmp(format(1234567890123LL, 0.125), "n=1234567890123 x=0.125 calls=15"), 0);
    want("xt69_calls()", calls(), 15);
    if (dlclose(lib) != 0) {
        printf("FAIL dlclose: %s\n", dlerror());
        bad = 1;
    }
    if (bad) {
        printf("xt69 dlopen: FAILED\n");
        return 1;
    }
    printf("xt69 dlopen: ok\n");
    return 0;
}
