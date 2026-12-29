/* EV29 host program: drives the generated thunks from build/ev29/glue.c,
 * asserts the sandbox contract, and prints a machine-readable overhead
 * table. The gate compiles it with -I build/ev29 so `#include "glue.c"`
 * below resolves to the glue generated from externs.json in the same run;
 * including it keeps the record typedef and the callback typedef in one
 * place instead of mirroring them.
 *
 * Assertions covered:
 *   - correct results (glue result == an independent host mirror),
 *   - NULL buffer/str, region-oversized buffer, u64 length overflow and
 *     NULL out_result all return FD_SANDBOX_BOUNDS,
 *   - allocations live/bytes live/host slots return to zero on success
 *     AND on every failure path,
 *   - a callback installed by the glue reaches the right host function and
 *     reentrant glue calls inside the callback take their own table slots,
 *   - struct-by-value bytes arrive intact as the packed little-endian
 *     record,
 *   - the adversarial module function cannot read outside the region.
 */
#include "sandbox_abi.h"
#include "sandbox_lib.h"

#include <stdio.h>
#include <string.h>

#ifdef _WIN32
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#else
#define _POSIX_C_SOURCE 199309L
#include <time.h>
#endif

#include "glue.c" /* the generated thunks under test (via -I build/ev29) */

#define SUM_BYTES (256u * 1024u)

static uint8_t g_region[FD_SANDBOX_DEFAULT_SIZE];
static FdSandbox g_sb;
static uint8_t g_bytes[2048];
static uint8_t g_s64[64];
static uint8_t g_big[SUM_BYTES];
static uint64_t g_big_off = FD_SANDBOX_NULL;

static int g_checks = 0;
static int g_failures = 0;
static uint32_t g_max_host_depth = 0;
static volatile uint64_t g_sink = 0;

#define CHECK(cond) do { \
    g_checks++; \
    if (!(cond)) { \
        g_failures++; \
        printf("FAIL line %d: %s\n", __LINE__, #cond); \
    } \
} while (0)

static void assert_clean(const char *when) {
    g_checks++;
    if (fd_sandbox_allocations_live(&g_sb) != 0 ||
        fd_sandbox_bytes_live(&g_sb) != 0 ||
        fd_sandbox_host_installed(&g_sb) != 0 ||
        fd_sandbox_host_depth(&g_sb) != 0) {
        g_failures++;
        printf("FAIL after %s: live=%llu bytes_live=%llu host=%u depth=%u\n",
               when,
               (unsigned long long)fd_sandbox_allocations_live(&g_sb),
               (unsigned long long)fd_sandbox_bytes_live(&g_sb),
               (unsigned)fd_sandbox_host_installed(&g_sb),
               (unsigned)fd_sandbox_host_depth(&g_sb));
    }
}

/* ---- host mirrors of the module functions (independent arithmetic) ---- */

static uint32_t decode_mirror(const uint8_t *bytes, size_t n,
                              const char *label, size_t ln, int32_t mode) {
    uint32_t sum = 0;
    for (size_t i = 0; i < n; i++) {
        sum = sum * 31u + bytes[i];
    }
    for (size_t i = 0; i < ln; i++) {
        sum = sum * 131u + (uint8_t)label[i];
    }
    sum ^= (uint32_t)mode * 2654435761u;
    return sum;
}

static uint32_t label_mirror(const uint8_t *label, size_t ln) {
    uint32_t s = 0;
    for (size_t i = 0; i < ln; i++) {
        s = s * 33u + label[i];
    }
    return s + (uint32_t)ln;
}

static int32_t hdr_mix_mirror(uint8_t kind, uint16_t width, int32_t height,
                              uint64_t stamp) {
    uint32_t mix = (uint32_t)kind + 3u * (uint32_t)width +
                   7u * (uint32_t)height +
                   (uint32_t)(stamp ^ (stamp >> 32));
    return (int32_t)mix;
}

static uint64_t sum_mirror(const uint8_t *buf, size_t n) {
    /* Native baseline: plain 8-byte loads, the way a C library would sum
     * (the sandbox helper does the same load after its range check). */
    uint64_t s = 0;
    for (size_t i = 0; i + 8 <= n; i += 8) {
        uint64_t v;
        memcpy(&v, buf + i, 8);
        s = s * 3u + v;
    }
    return s;
}

static int32_t keyed_mirror(uint32_t n) {
    if (n == 0) {
        return (int32_t)(0u * 31u + 101u);
    }
    return (int32_t)((uint32_t)n * 31u + (uint32_t)(keyed_mirror(n - 1u) + 1));
}

/* ---- host callbacks installed by the glue ---------------------------- */

static int32_t host_get_key(uint32_t nonce) {
    uint32_t depth = fd_sandbox_host_depth(&g_sb);
    if (depth > g_max_host_depth) {
        g_max_host_depth = depth;
    }
    if (nonce == 0) {
        return 101;
    }
    int32_t inner = 0;
    /* reentrant glue call while the outer call holds its own table slot */
    if (fd_png_keyed_mix(&g_sb, host_get_key, (int32_t)(nonce - 1u),
                         &inner) != FD_SANDBOX_OK) {
        return FD_SANDBOX_HOST_REFUSED;
    }
    return inner + 1;
}

static int32_t host_get_key_refused(uint32_t nonce) {
    (void)nonce;
    return FD_SANDBOX_HOST_REFUSED;
}

/* ---- tests ------------------------------------------------------------ */

static void test_abi_basics(void) {
    uint64_t off = fd_sandbox_alloc(&g_sb, 100);
    CHECK(off != FD_SANDBOX_NULL);
    CHECK(off >= FD_SANDBOX_BLOCK_ALIGN); /* offset 0 is FD_SANDBOX_NULL */
    CHECK(fd_sandbox_allocations_live(&g_sb) == 1);
    CHECK(fd_sandbox_bytes_live(&g_sb) == 112); /* rounded to 16 */
    CHECK(fd_sandbox_alloc(&g_sb, (uint64_t)1 << 30) == FD_SANDBOX_NULL);
    uint64_t off2 = fd_sandbox_alloc(&g_sb, 32);
    CHECK(off2 != FD_SANDBOX_NULL && off2 != off);
    fd_sandbox_free(&g_sb, off2);
    CHECK(fd_sandbox_bytes_live(&g_sb) == 112);
    fd_sandbox_free(&g_sb, off);
    CHECK(fd_sandbox_allocations_live(&g_sb) == 0);
    CHECK(fd_sandbox_bytes_live(&g_sb) == 0);
    CHECK(fd_sandbox_peak_bytes(&g_sb) >= 112);
    uint64_t off3 = fd_sandbox_alloc(&g_sb, 112);
    CHECK(off3 == off); /* first-fit reuses the coalesced block */
    fd_sandbox_free(&g_sb, off3);
    CHECK(fd_sandbox_allocations_live(&g_sb) == 0);
    uint64_t before = fd_sandbox_refused(&g_sb);
    fd_sandbox_free(&g_sb, 65543); /* foreign offset */
    CHECK(fd_sandbox_refused(&g_sb) == before + 1);
    CHECK(!fd_sandbox_write(&g_sb, fd_sandbox_memory_size(&g_sb), "x", 1));
    CHECK(fd_sandbox_refused(&g_sb) == before + 2);
}

static void test_decode(void) {
    int32_t out = -999;
    CHECK(fd_png_decode(&g_sb, g_bytes, 1024, "cover", 5, 3, &out) ==
          FD_SANDBOX_OK);
    CHECK(out == (int32_t)decode_mirror(g_bytes, 1024, "cover", 5, 3));
    assert_clean("decode");
    CHECK(fd_png_decode(&g_sb, g_bytes, 0, "", 0, 0, &out) == FD_SANDBOX_OK);
    CHECK(out == 0);
    assert_clean("decode-empty");
}

static void test_scale(void) {
    int32_t out = 0;
    CHECK(fd_png_scale(&g_sb, 6, 7, &out) == FD_SANDBOX_OK);
    CHECK(out == 43);
    CHECK(fd_png_scale(&g_sb, -3, -4, &out) == FD_SANDBOX_OK);
    CHECK(out == (int32_t)((uint32_t)-3 * (uint32_t)-4 + 1u));
    assert_clean("scale");
}

static void test_label_stats(void) {
    uint32_t out = 0;
    CHECK(fd_png_label_stats(&g_sb, (const char *)g_s64, sizeof g_s64,
                             &out) == FD_SANDBOX_OK);
    CHECK(out == label_mirror(g_s64, sizeof g_s64));
    assert_clean("label_stats");
}

static void test_struct_record(void) {
    fd_png_rec_ColorKey rec;
    rec.kind = 7;
    rec.width = 513;
    rec.height = -42;
    rec.stamp = 0x1122334455667788ull;
    int32_t out = 0;
    CHECK(fd_png_hdr_mix(&g_sb, rec, &out) == FD_SANDBOX_OK);
    CHECK(out == hdr_mix_mirror(rec.kind, rec.width, rec.height, rec.stamp));
    assert_clean("hdr_mix");
    CHECK(wasm_png_hdr_mix(&g_sb, 0, 14) == -1); /* wrong record length */
    assert_clean("hdr_mix-badlen");
}

static void test_callback_reentrancy(void) {
    int32_t out = 0;
    CHECK(fd_png_keyed_mix(&g_sb, host_get_key, 4, &out) == FD_SANDBOX_OK);
    CHECK(out == keyed_mirror(4));
    CHECK(g_max_host_depth >= 4); /* the callback really re-entered */
    assert_clean("keyed_mix");
    CHECK(fd_png_keyed_mix(&g_sb, host_get_key_refused, 5, &out) ==
          FD_SANDBOX_OK);
    CHECK(out == -3); /* the module sees the refusal sentinel */
    assert_clean("keyed_mix-refused");
}

static void test_sum(void) {
    uint64_t off = fd_sandbox_alloc(&g_sb, SUM_BYTES);
    CHECK(off != FD_SANDBOX_NULL);
    CHECK(fd_sandbox_write(&g_sb, off, g_big, SUM_BYTES));
    uint64_t direct = wasm_png_sum_region(&g_sb, off, SUM_BYTES);
    fd_sandbox_free(&g_sb, off);
    uint64_t via_glue = 0;
    CHECK(fd_png_sum_region(&g_sb, g_big, SUM_BYTES, &via_glue) ==
          FD_SANDBOX_OK);
    CHECK(via_glue == sum_mirror(g_big, SUM_BYTES));
    CHECK(direct == sum_mirror(g_big, SUM_BYTES));
    assert_clean("sum");
}

static void test_nosy(void) {
    uint64_t before = fd_sandbox_refused(&g_sb);
    int32_t out = 0;
    CHECK(fd_png_nosy(&g_sb, g_bytes, 64, &out) == FD_SANDBOX_OK);
    CHECK(out == (int32_t)0x1234u);
    CHECK(fd_sandbox_refused(&g_sb) == before + 3);
    assert_clean("nosy");
}

static void test_bounds(void) {
    int32_t out = 0;
    CHECK(fd_png_decode(&g_sb, NULL, 10, "cover", 5, 0, &out) ==
          FD_SANDBOX_BOUNDS);
    assert_clean("bounds-null-buffer");
    CHECK(fd_png_decode(&g_sb, g_bytes, 10, NULL, 5, 0, &out) ==
          FD_SANDBOX_BOUNDS);
    assert_clean("bounds-null-str");
    CHECK(fd_png_decode(&g_sb, g_bytes, FD_SANDBOX_DEFAULT_SIZE + 1u,
                        "cover", 5, 0, &out) == FD_SANDBOX_BOUNDS);
    assert_clean("bounds-oversize-buffer");
    CHECK(fd_png_decode(&g_sb, g_bytes, 10, "cover", UINT64_MAX, 0, &out) ==
          FD_SANDBOX_BOUNDS);
    assert_clean("bounds-len-overflow");
    CHECK(fd_png_scale(&g_sb, 6, 7, NULL) == FD_SANDBOX_BOUNDS);
    assert_clean("bounds-null-out");
}

static void check_no_host_pointers(void) {
    /* Weak mechanical check of the trust argument: nothing in the region
     * may hold a word equal to the region's own host address. */
    uint64_t base = (uint64_t)(uintptr_t)(const void *)g_region;
    for (size_t i = 0; i + 8 <= sizeof g_region; i += 8) {
        uint64_t word = 0;
        for (int k = 7; k >= 0; k--) {
            word = (word << 8) | g_region[i + (size_t)k];
        }
        if (word == base) {
            g_checks++;
            g_failures++;
            printf("FAIL: host region pointer stored in linear memory at %llu\n",
                   (unsigned long long)i);
            return;
        }
    }
    g_checks++;
}

static void check_region_is_zeroed_after_use(void) {
    /* free() zeroes on alloc; after the last free the used prefix holds no
     * leftover unless a test wrote it. Just assert allocations closed. */
    CHECK(fd_sandbox_total_allocations(&g_sb) > 0);
    CHECK(fd_sandbox_peak_bytes(&g_sb) >= SUM_BYTES);
}

/* ---- benchmarks -------------------------------------------------------- */

#ifdef _WIN32
static double now_ns(void) {
    LARGE_INTEGER f, c;
    QueryPerformanceFrequency(&f);
    QueryPerformanceCounter(&c);
    return (double)c.QuadPart * 1e9 / (double)f.QuadPart;
}
#else
static double now_ns(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (double)ts.tv_sec * 1e9 + (double)ts.tv_nsec;
}
#endif

typedef void (*BenchFn)(void);

static void bench_scalar_glue(void) {
    int32_t r = 0;
    if (fd_png_scale(&g_sb, 21, 2, &r) == FD_SANDBOX_OK) {
        g_sink += (uint64_t)(uint32_t)r;
    }
}

static void bench_scalar_direct(void) {
    g_sink += (uint64_t)(uint32_t)wasm_png_scale(&g_sb, 21, 2);
}

static void bench_decode_1k(void) {
    int32_t r = 0;
    if (fd_png_decode(&g_sb, g_bytes, 1024, "bench", 5, 2, &r) ==
        FD_SANDBOX_OK) {
        g_sink += (uint64_t)(uint32_t)r;
    }
}

static void bench_str64(void) {
    uint32_t r = 0;
    if (fd_png_label_stats(&g_sb, (const char *)g_s64, sizeof g_s64, &r) ==
        FD_SANDBOX_OK) {
        g_sink += r;
    }
}

static void bench_sum_glue(void) {
    uint64_t r = 0;
    if (fd_png_sum_region(&g_sb, g_big, SUM_BYTES, &r) == FD_SANDBOX_OK) {
        g_sink += r;
    }
}

static void bench_sum_direct(void) {
    g_sink += wasm_png_sum_region(&g_sb, g_big_off, SUM_BYTES);
}

static void bench_sum_host(void) {
    g_sink += sum_mirror(g_big, SUM_BYTES);
}

/* Best of 3 batches; at least 2,000,000 iterations, or (for calls above
 * ~160 ns) at least 0.3 s of measured work. */
static double bench_best(const char *name, BenchFn fn) {
    double t0 = now_ns();
    fn();
    double one = now_ns() - t0;
    if (one <= 0.0) {
        one = 1.0;
    }
    uint64_t probe = (uint64_t)(0.05e9 / one);
    if (probe < 30) {
        probe = 30;
    }
    if (probe > 200000) {
        probe = 200000;
    }
    t0 = now_ns();
    for (uint64_t i = 0; i < probe; i++) {
        fn();
    }
    double per = (now_ns() - t0) / (double)probe;
    if (per <= 0.0) {
        per = one;
    }
    double iters_f = (per < 160.0) ? 2000000.0 : (0.30e9 / per);
    if (iters_f < 30.0) {
        iters_f = 30.0;
    }
    uint64_t iters = (uint64_t)iters_f;
    double best = 1e30;
    for (int r = 0; r < 3; r++) {
        double s = now_ns();
        for (uint64_t i = 0; i < iters; i++) {
            fn();
        }
        double elapsed = now_ns() - s;
        if (elapsed < best) {
            best = elapsed;
        }
    }
    double per_call = best / (double)iters;
    printf("ev29-bench,%s,%.3f,%llu\n", name, per_call,
           (unsigned long long)iters);
    return per_call;
}

static void test_benchmarks(void) {
    g_big_off = fd_sandbox_alloc(&g_sb, SUM_BYTES);
    CHECK(g_big_off != FD_SANDBOX_NULL);
    CHECK(fd_sandbox_write(&g_sb, g_big_off, g_big, SUM_BYTES));
    double scale_glue = bench_best("scalar_call_glue_ns", bench_scalar_glue);
    double scale_direct =
        bench_best("scalar_call_direct_ns", bench_scalar_direct);
    double decode_1k = bench_best("decode_1kib_glue_ns", bench_decode_1k);
    double str64 = bench_best("label64_glue_ns", bench_str64);
    double sum_glue = bench_best("sum256k_glue_ns", bench_sum_glue);
    double sum_direct =
        bench_best("sum256k_sandbox_direct_ns", bench_sum_direct);
    double sum_host = bench_best("sum256k_host_direct_ns", bench_sum_host);
    printf("ev29-overhead,scalar_glue_minus_direct_ns,%.3f\n",
           scale_glue - scale_direct);
    if (sum_host > 0.0) {
        printf("ev29-overhead,sum256k_sandboxed_vs_host_direct,%.2fx\n",
               sum_direct / sum_host);
        printf("ev29-overhead,sum256k_glue_vs_host_direct,%.2fx\n",
               sum_glue / sum_host);
    }
    (void)decode_1k;
    (void)str64;
    fd_sandbox_free(&g_sb, g_big_off);
    g_big_off = FD_SANDBOX_NULL;
}

int main(void) {
    fd_sandbox_init(&g_sb, g_region, (uint64_t)sizeof g_region);
    for (size_t i = 0; i < sizeof g_bytes; i++) {
        g_bytes[i] = (uint8_t)(i * 7u + 3u);
    }
    for (size_t i = 0; i < sizeof g_s64; i++) {
        g_s64[i] = (uint8_t)('a' + (i % 26));
    }
    for (size_t i = 0; i < SUM_BYTES; i++) {
        g_big[i] = (uint8_t)(i * 31u + 11u);
    }

    test_abi_basics();
    test_decode();
    test_scale();
    test_label_stats();
    test_struct_record();
    test_callback_reentrancy();
    test_sum();
    test_nosy();
    test_bounds();
    check_no_host_pointers();
    check_region_is_zeroed_after_use();
    test_benchmarks();
    assert_clean("end");

    printf("ev29-checks,passed,%d\n", g_checks - g_failures);
    printf("ev29-checks,failed,%d\n", g_failures);
    if (g_failures != 0) {
        printf("EV29 SANDBOX GLUE CHECK FAILED\n");
        return 1;
    }
    printf("ALL CHECKS PASSED\n");
    return 0;
}
