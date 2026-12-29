/* EV29 wasm2c-route host: runs the wasm2c TRANSLATION of sandbox_lib.wasm
 * (build/ev29/w2c_sandbox_lib.c, produced by the wabt wasm2c tool) inside
 * the same host-owned linear region as the native gate. The translated
 * module calls back into this file through the w2c_env_* import surface;
 * the import implementations below enforce exactly the sandbox_abi.h
 * policy: range-check every access, count refusals, reach the host only
 * through the call table. Proves the full C -> wasm -> C -> native route
 * of the roadmap entry.
 *
 * The wasm binary and the wasm2c output are build artifacts; regenerate
 * them with tests/tooling/ev29-sandbox-glue-check.sh after fetching wabt
 * (see docs/verification/ev29-sandbox.md).
 */
#include "wasm-rt.h"
#include "w2c_sandbox_lib.h"

#include <stdio.h>
#include <string.h>

#define REGION_BYTES ((uint64_t)1 << 20)
#define W2C_PASTE_INDIR(a, b) a##b
#define W2C_PASTE(a, b) W2C_PASTE_INDIR(a, b)
/* Export `name` of the generated module: MODFN(wasm_png_decode). */
#define MODFN(name) W2C_PASTE(w2c_0x24sandbox__lib0x2Ewasm_, name)
/* The generated instance type. */
typedef w2c_0x24sandbox__lib0x2Ewasm W2cModule;

static uint8_t g_region[REGION_BYTES];
static wasm_rt_memory_t g_mem;
static uint64_t g_refused = 0;
static int g_checks = 0;
static int g_failures = 0;

#define CHECK(cond) do { \
    g_checks++; \
    if (!(cond)) { \
        g_failures++; \
        printf("FAIL line %d: %s\n", __LINE__, #cond); \
    } \
} while (0)

/* The host half of the imported "env" module. */
struct w2c_env {
    char unused;
};

wasm_rt_memory_t *w2c_env_memory(struct w2c_env *env) {
    (void)env;
    return &g_mem;
}

static int mem_range_ok(uint64_t off, uint64_t len) {
    if (off > g_mem.size || len > g_mem.size - off) {
        g_refused++;
        return 0;
    }
    return 1;
}

/* ---- sandbox helper imports: byte-exact copies of the sandbox_abi.h
 * semantics, but over the wasm2c linear memory. The bool results cross as
 * wasm i32, so success is nonzero. ------------------------------------ */

u32 w2c_env_fd_sandbox_read_u8(struct w2c_env *env, u32 handle, u64 off,
                               u32 out) {
    (void)env;
    (void)handle;
    if (!mem_range_ok(off, 1) || !mem_range_ok(out, 1)) {
        return 0;
    }
    g_mem.data[out] = g_mem.data[off];
    return 1;
}

u32 w2c_env_fd_sandbox_read_u16_le(struct w2c_env *env, u32 handle, u64 off,
                                   u32 out) {
    (void)env;
    (void)handle;
    if (!mem_range_ok(off, 2) || !mem_range_ok(out, 2)) {
        return 0;
    }
    g_mem.data[out] = g_mem.data[off];
    g_mem.data[out + 1] = g_mem.data[off + 1];
    return 1;
}

u32 w2c_env_fd_sandbox_read_u32_le(struct w2c_env *env, u32 handle, u64 off,
                                   u32 out) {
    (void)env;
    (void)handle;
    if (!mem_range_ok(off, 4) || !mem_range_ok(out, 4)) {
        return 0;
    }
    for (int k = 0; k < 4; k++) {
        g_mem.data[out + (u32)k] = g_mem.data[off + (u32)k];
    }
    return 1;
}

u32 w2c_env_fd_sandbox_read_u64_le(struct w2c_env *env, u32 handle, u64 off,
                                   u32 out) {
    (void)env;
    (void)handle;
    if (!mem_range_ok(off, 8) || !mem_range_ok(out, 8)) {
        return 0;
    }
    for (int k = 0; k < 8; k++) {
        g_mem.data[out + (u32)k] = g_mem.data[off + (u32)k];
    }
    return 1;
}

u64 w2c_env_fd_sandbox_memory_size(struct w2c_env *env, u32 handle) {
    (void)env;
    (void)handle;
    return g_mem.size;
}

/* ---- host-call table (one installed slot for the keyed_mix callback) -- */

static int32_t host_key_for(uint64_t seed) {
    return (int32_t)((uint32_t)seed * 7u + 11u);
}

u32 w2c_env_fd_sandbox_call_host(struct w2c_env *env, u32 handle, u32 index,
                                 u64 a, u64 b, u64 c) {
    (void)env;
    (void)handle;
    (void)b;
    (void)c;
    if (index != 0) {
        g_refused++;
        return (u32)(int32_t)INT32_MIN; /* FD_SANDBOX_HOST_REFUSED */
    }
    return (u32)(uint32_t)host_key_for(a);
}

/* ---- mirrors (same as glue_check.c) ----------------------------------- */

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
    uint64_t s = 0;
    for (size_t i = 0; i + 8 <= n; i += 8) {
        uint64_t v = 0;
        for (int k = 7; k >= 0; k--) {
            v = (v << 8) | buf[i + (size_t)k];
        }
        s = s * 3u + v;
    }
    return s;
}

/* Host-side writes of test data into the region (the host owns it). */
static void put_bytes(uint64_t off, const void *src, size_t n) {
    memcpy(g_mem.data + off, src, n);
}

static void put_u64_le(uint64_t off, uint64_t v) {
    for (int k = 0; k < 8; k++) {
        g_mem.data[off + (uint64_t)k] = (uint8_t)(v >> (8 * k));
    }
}

int main(void) {
    wasm_rt_init();
    memset(g_region, 0, sizeof g_region);
    g_mem.data = g_region;
    g_mem.data_end = g_region + REGION_BYTES;
    g_mem.page_size = 65536;
    g_mem.pages = REGION_BYTES / 65536;
    g_mem.max_pages = g_mem.pages;
    g_mem.size = REGION_BYTES;
    g_mem.is64 = false;

    static W2cModule module;
    static struct w2c_env env;
    memset(&module, 0, sizeof module);
    wasm2c_0x24sandbox__lib0x2Ewasm_instantiate(&module, &env);
    MODFN(0x5F_wasm_call_ctors)(&module);

    uint8_t bytes[1024];
    uint8_t s64[64];
    uint8_t big[256 * 1024];
    for (size_t i = 0; i < sizeof bytes; i++) {
        bytes[i] = (uint8_t)(i * 7u + 3u);
    }
    for (size_t i = 0; i < sizeof s64; i++) {
        s64[i] = (uint8_t)('a' + (i % 26));
    }
    for (size_t i = 0; i < sizeof big; i++) {
        big[i] = (uint8_t)(i * 31u + 11u);
    }

    /* decode: buffers copied into the region by the host, checksum mixed */
    put_bytes(4096, bytes, sizeof bytes);
    put_bytes(8192, "cover", 5);
    u32 sum = MODFN(wasm_png_decode)(&module, 0, 4096, sizeof bytes, 8192,
                                        5, 3);
    CHECK((int32_t)sum ==
          (int32_t)decode_mirror(bytes, sizeof bytes, "cover", 5, 3));

    CHECK((int32_t)MODFN(wasm_png_scale)(&module, 0, 6, 7) == 43);

    put_bytes(16384, s64, sizeof s64);
    u32 stats = MODFN(wasm_png_label_stats)(&module, 0, 16384, sizeof s64);
    CHECK(stats == label_mirror(s64, sizeof s64));

    /* struct-by-value arrives as the packed little-endian record */
    uint64_t rec_off = 32768;
    g_mem.data[rec_off] = 7;
    g_mem.data[rec_off + 1] = 513 & 0xff;
    g_mem.data[rec_off + 2] = 513 >> 8;
    uint32_t height_le = (uint32_t)-42;
    for (int k = 0; k < 4; k++) {
        g_mem.data[rec_off + 3 + (uint64_t)k] = (uint8_t)(height_le >> (8 * k));
    }
    put_u64_le(rec_off + 7, 0x1122334455667788ull);
    int32_t mix = (int32_t)MODFN(wasm_png_hdr_mix)(&module, 0, rec_off, 15);
    CHECK(mix == hdr_mix_mirror(7, 513, -42, 0x1122334455667788ull));
    CHECK((int32_t)MODFN(wasm_png_hdr_mix)(&module, 0, rec_off, 14) == -1);

    /* callback: the module calls host slot 0; a bad slot is refused */
    int32_t keyed =
        (int32_t)MODFN(wasm_png_keyed_mix)(&module, 0, 0, 5);
    CHECK(keyed == (int32_t)((uint32_t)5 * 31u + (uint32_t)host_key_for(5)));
    uint64_t refused_before = g_refused;
    keyed = (int32_t)MODFN(wasm_png_keyed_mix)(&module, 0, 3, 1);
    CHECK(keyed == -3);
    CHECK(g_refused == refused_before + 1);

    put_bytes(131072, big, sizeof big);
    u64 total = MODFN(wasm_png_sum_region)(&module, 0, 131072, sizeof big);
    CHECK(total == sum_mirror(big, sizeof big));

    /* adversarial: reads outside the region are refused and counted */
    int32_t nosy = (int32_t)MODFN(wasm_png_nosy)(&module, 0, 4096, 64);
    CHECK(nosy == (int32_t)0x1234u);
    CHECK(g_refused == refused_before + 4); /* bad slot + 2 outside reads */

    printf("ev29-wasm2c-route: checks=%d failed=%d refused=%llu\n", g_checks,
           g_failures, (unsigned long long)g_refused);
    if (g_failures == 0) {
        printf("WASM2C ROUTE PASSED\n");
    }
    wasm_rt_free();
    return g_failures == 0 ? 0 : 1;
}
