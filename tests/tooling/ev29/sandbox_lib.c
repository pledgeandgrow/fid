/* EV29 sandboxed library, wasm2c style. Written against the sandbox ABI
 * only: every memory access goes through the fd_sandbox_* helpers, no host
 * pointer is ever dereferenced or stored, and the host is reached only via
 * fd_sandbox_call_host with the table index the generated glue installed.
 * The native build gets the real contract from sandbox_abi.h; the wasm
 * build compiles this same file against the import shim, where the helpers
 * become wasm imports and the FdSandbox* parameter is an ignored handle
 * (linear memory is implicit there).
 */
#include "sandbox_abi.h"
#include "sandbox_lib.h"

/* sizeof(fd_png_rec_ColorKey): the packed little-endian record
 * { u8 kind; u16 width; i32 height; u64 stamp }. */
#define FD_PNG_COLORKEY_BYTES 15

int32_t wasm_png_decode(struct FdSandbox *sandbox, uint64_t bytes_off,
                        uint64_t bytes_len, uint64_t label_off,
                        uint64_t label_len, int32_t mode) {
    uint32_t sum = 0;
    for (uint64_t i = 0; i < bytes_len; i++) {
        uint8_t b;
        if (!fd_sandbox_read_u8(sandbox, bytes_off + i, &b)) {
            return -1;
        }
        sum = sum * 31u + (uint32_t)b;
    }
    for (uint64_t i = 0; i < label_len; i++) {
        uint8_t c;
        if (!fd_sandbox_read_u8(sandbox, label_off + i, &c)) {
            return -2;
        }
        sum = sum * 131u + (uint32_t)c;
    }
    sum ^= (uint32_t)mode * 2654435761u;
    return (int32_t)sum;
}

int32_t wasm_png_scale(struct FdSandbox *sandbox, int32_t value,
                       int32_t factor) {
    (void)sandbox;
    return (int32_t)((uint32_t)value * (uint32_t)factor + 1u);
}

uint32_t wasm_png_label_stats(struct FdSandbox *sandbox, uint64_t label_off,
                              uint64_t label_len) {
    uint32_t s = 0;
    for (uint64_t i = 0; i < label_len; i++) {
        uint8_t c;
        if (!fd_sandbox_read_u8(sandbox, label_off + i, &c)) {
            return 0;
        }
        s = s * 33u + (uint32_t)c;
    }
    return s + (uint32_t)label_len;
}

int32_t wasm_png_hdr_mix(struct FdSandbox *sandbox, uint64_t rec_off,
                         uint64_t rec_len) {
    if (rec_len != FD_PNG_COLORKEY_BYTES) {
        return -1;
    }
    uint8_t kind;
    uint16_t width;
    uint32_t height;
    uint64_t stamp;
    if (!fd_sandbox_read_u8(sandbox, rec_off + 0, &kind)) {
        return -2;
    }
    if (!fd_sandbox_read_u16_le(sandbox, rec_off + 1, &width)) {
        return -3;
    }
    if (!fd_sandbox_read_u32_le(sandbox, rec_off + 3, &height)) {
        return -4;
    }
    if (!fd_sandbox_read_u64_le(sandbox, rec_off + 7, &stamp)) {
        return -5;
    }
    uint32_t mix = (uint32_t)kind + 3u * (uint32_t)width + 7u * height +
                   (uint32_t)(stamp ^ (stamp >> 32));
    return (int32_t)mix;
}

int32_t wasm_png_keyed_mix(struct FdSandbox *sandbox, uint32_t get_key,
                           int32_t seed) {
    int32_t key = fd_sandbox_call_host(sandbox, get_key,
                                       (uint64_t)(uint32_t)seed, 0, 0);
    if (key == FD_SANDBOX_HOST_REFUSED) {
        return -3;
    }
    return (int32_t)((uint32_t)seed * 31u + (uint32_t)key);
}

uint64_t wasm_png_sum_region(struct FdSandbox *sandbox, uint64_t bytes_off,
                             uint64_t bytes_len) {
    if (bytes_len % 8u != 0) {
        return 0;
    }
    uint64_t s = 0;
    for (uint64_t i = 0; i < bytes_len; i += 8u) {
        uint64_t chunk;
        if (!fd_sandbox_read_u64_le(sandbox, bytes_off + i, &chunk)) {
            return 0;
        }
        s = s * 3u + chunk;
    }
    return s;
}

/* Adversarial probe: deliberately reads outside the region and calls a
 * host table index the glue never installed. Every attempt is refused and
 * counted; the result stays a bounded constant either way. */
int32_t wasm_png_nosy(struct FdSandbox *sandbox, uint64_t bytes_off,
                      uint64_t bytes_len) {
    uint8_t b = 0;
    uint64_t region = fd_sandbox_memory_size(sandbox);
    if (bytes_len != 0) {
        /* the one legal access: the last byte of the given buffer */
        (void)fd_sandbox_read_u8(sandbox, bytes_off + bytes_len - 1u, &b);
    }
    (void)fd_sandbox_read_u8(sandbox, region + 64u, &b);   /* past the end */
    (void)fd_sandbox_read_u8(sandbox, UINT64_MAX - 1u, &b); /* overflows */
    (void)fd_sandbox_call_host(sandbox, 99u, 0, 0, 0);      /* no such slot */
    return (int32_t)(0x1234u + (b & 0u));
}
