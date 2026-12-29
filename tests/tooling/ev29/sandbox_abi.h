/* EV29 sandbox ABI: the reviewed contract for linear-memory sandboxed
 * native libraries (RLBox/wasm2c style). A sandboxed module owns one
 * contiguous region of host memory and touches nothing else: every access
 * goes through the fd_sandbox_* helpers below, which range-check against
 * the region, and host callbacks are reached only through the host-call
 * table that the generated glue installs for the duration of one call.
 *
 * Trust argument (see docs/verification/ev29-sandbox.md):
 *   - Host raw pointers are never stored in linear memory. The region base
 *     lives only in the host-side FdSandbox struct; offsets inside the
 *     region are plain uint64 displacements.
 *   - Every read, write and copy is range-checked; refusals are counted in
 *     sb->refused and leave memory untouched.
 *   - The module cannot name host memory: no helper accepts or returns a
 *     host pointer except the write/read boundary copies, whose source and
 *     destination are chosen by the host side.
 *   - Code running against the wasm form of this ABI imports only the
 *     helpers and an imported linear memory (enforced by
 *     tests/tooling/ev29/wasm_imports.py), so it cannot start threads or
 *     make syscalls.
 *
 * The first-fit heap keeps its block table on the host side (in the
 * FdSandbox struct), so the allocation count and the high-water mark are
 * directly assertable by the host.
 */
#ifndef FD_SANDBOX_ABI_H
#define FD_SANDBOX_ABI_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <string.h>

/* Result codes the generated glue returns. */
#define FD_SANDBOX_OK 0
#define FD_SANDBOX_BOUNDS 1

/* Default region size: one MiB of linear memory. */
#define FD_SANDBOX_DEFAULT_SIZE ((uint64_t)1 << 20)

/* Offset 0 is reserved as the sandbox equivalent of NULL: fd_sandbox_alloc
 * never returns it, and fd_sandbox_free ignores it. */
#define FD_SANDBOX_NULL ((uint64_t)0)

/* Host-call table. The glue installs one entry per callback parameter for
 * the duration of the call and removes it afterwards; the module passes
 * only the table index to fd_sandbox_call_host. Nested (reentrant) glue
 * calls take distinct free slots. */
#define FD_SANDBOX_NO_HOST_INDEX UINT32_MAX
#define FD_SANDBOX_HOST_TABLE_MAX 16
/* fd_sandbox_call_host returns this when the index is not installed; host
 * callbacks must never return it themselves. */
#define FD_SANDBOX_HOST_REFUSED (INT32_MIN)

/* Host-side block table for the first-fit heap (not part of the region). */
#define FD_SANDBOX_MAX_BLOCKS 512
#define FD_SANDBOX_BLOCK_ALIGN 16u

typedef int32_t (*FdSandboxHostFn)(void *user, uint64_t a, uint64_t b,
                                   uint64_t c);

typedef struct FdSandboxBlock {
    uint64_t off;
    uint64_t size;
    uint8_t live;
} FdSandboxBlock;

typedef struct FdSandboxHostEntry {
    FdSandboxHostFn fn;
    void *user;
    uint8_t live;
} FdSandboxHostEntry;

typedef struct FdSandbox {
    /* Host pointer to the contiguous region. Never stored inside the
     * region itself. */
    uint8_t *memory;
    uint64_t size;
    /* First-fit heap state (host side). blocks stay sorted by off. */
    uint64_t next_offset; /* bump end: nothing above this was handed out */
    uint64_t block_count;
    FdSandboxBlock blocks[FD_SANDBOX_MAX_BLOCKS];
    FdSandboxHostEntry host_table[FD_SANDBOX_HOST_TABLE_MAX];
    /* Counters the host asserts on. */
    uint64_t allocations_live;
    uint64_t total_allocations;
    uint64_t bytes_live;
    uint64_t peak_bytes;
    uint64_t refused; /* refused accesses (range checks, bad table use) */
    uint64_t host_calls;
    uint32_t host_installed;
    uint32_t host_depth; /* current host-call nesting depth */
} FdSandbox;

/* ---- lifecycle ------------------------------------------------------- */

static inline void fd_sandbox_init(FdSandbox *sb, uint8_t *memory,
                                   uint64_t size) {
    memset(sb, 0, sizeof(*sb));
    sb->memory = memory;
    sb->size = size;
    /* Offset 0 stays reserved as FD_SANDBOX_NULL. */
    sb->next_offset = FD_SANDBOX_BLOCK_ALIGN;
}

static inline uint64_t fd_sandbox_memory_size(const FdSandbox *sb) {
    return sb->size;
}

/* ---- counters (host-side asserts) ------------------------------------ */

static inline uint64_t fd_sandbox_allocations_live(const FdSandbox *sb) {
    return sb->allocations_live;
}

static inline uint64_t fd_sandbox_total_allocations(const FdSandbox *sb) {
    return sb->total_allocations;
}

static inline uint64_t fd_sandbox_bytes_live(const FdSandbox *sb) {
    return sb->bytes_live;
}

static inline uint64_t fd_sandbox_peak_bytes(const FdSandbox *sb) {
    return sb->peak_bytes;
}

static inline uint64_t fd_sandbox_refused(const FdSandbox *sb) {
    return sb->refused;
}

static inline uint64_t fd_sandbox_host_calls(const FdSandbox *sb) {
    return sb->host_calls;
}

static inline uint32_t fd_sandbox_host_installed(const FdSandbox *sb) {
    return sb->host_installed;
}

static inline uint32_t fd_sandbox_host_depth(const FdSandbox *sb) {
    return sb->host_depth;
}

/* ---- range-checked access (the only way in or out) ------------------- */

static inline bool fd_sandbox_range(FdSandbox *sb, uint64_t off,
                                    uint64_t size) {
    if (sb->memory == NULL || off > sb->size || size > sb->size - off) {
        sb->refused++;
        return false;
    }
    return true;
}

static inline bool fd_sandbox_write(FdSandbox *sb, uint64_t off,
                                    const void *src, uint64_t len) {
    if (!fd_sandbox_range(sb, off, len)) {
        return false;
    }
    if (len != 0) {
        memcpy(sb->memory + off, src, len);
    }
    return true;
}

static inline bool fd_sandbox_read(FdSandbox *sb, uint64_t off, void *dst,
                                   uint64_t len) {
    if (!fd_sandbox_range(sb, off, len)) {
        return false;
    }
    if (len != 0) {
        memcpy(dst, sb->memory + off, len);
    }
    return true;
}

static inline bool fd_sandbox_write_u8(FdSandbox *sb, uint64_t off,
                                       uint8_t value) {
    return fd_sandbox_write(sb, off, &value, 1);
}

static inline bool fd_sandbox_read_u8(FdSandbox *sb, uint64_t off,
                                      uint8_t *out) {
    return fd_sandbox_read(sb, off, out, 1);
}

static inline bool fd_sandbox_write_u16_le(FdSandbox *sb, uint64_t off,
                                           uint16_t value) {
    if (!fd_sandbox_range(sb, off, 2)) {
        return false;
    }
    uint8_t *p = sb->memory + off;
    p[0] = (uint8_t)value;
    p[1] = (uint8_t)(value >> 8);
    return true;
}

static inline bool fd_sandbox_read_u16_le(FdSandbox *sb, uint64_t off,
                                          uint16_t *out) {
    if (!fd_sandbox_range(sb, off, 2)) {
        return false;
    }
    const uint8_t *p = sb->memory + off;
    *out = (uint16_t)((uint16_t)p[0] | ((uint16_t)p[1] << 8));
    return true;
}

static inline bool fd_sandbox_write_u32_le(FdSandbox *sb, uint64_t off,
                                           uint32_t value) {
    if (!fd_sandbox_range(sb, off, 4)) {
        return false;
    }
    uint8_t *p = sb->memory + off;
    p[0] = (uint8_t)value;
    p[1] = (uint8_t)(value >> 8);
    p[2] = (uint8_t)(value >> 16);
    p[3] = (uint8_t)(value >> 24);
    return true;
}

static inline bool fd_sandbox_read_u32_le(FdSandbox *sb, uint64_t off,
                                          uint32_t *out) {
    if (!fd_sandbox_range(sb, off, 4)) {
        return false;
    }
    const uint8_t *p = sb->memory + off;
    *out = (uint32_t)p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) |
           ((uint32_t)p[3] << 24);
    return true;
}

static inline bool fd_sandbox_write_u64_le(FdSandbox *sb, uint64_t off,
                                           uint64_t value) {
    if (!fd_sandbox_range(sb, off, 8)) {
        return false;
    }
    uint8_t *p = sb->memory + off;
    p[0] = (uint8_t)value;
    p[1] = (uint8_t)(value >> 8);
    p[2] = (uint8_t)(value >> 16);
    p[3] = (uint8_t)(value >> 24);
    p[4] = (uint8_t)(value >> 32);
    p[5] = (uint8_t)(value >> 40);
    p[6] = (uint8_t)(value >> 48);
    p[7] = (uint8_t)(value >> 56);
    return true;
}

static inline bool fd_sandbox_read_u64_le(FdSandbox *sb, uint64_t off,
                                          uint64_t *out) {
    if (!fd_sandbox_range(sb, off, 8)) {
        return false;
    }
    const uint8_t *p = sb->memory + off;
    *out = (uint64_t)p[0] | ((uint64_t)p[1] << 8) | ((uint64_t)p[2] << 16) |
           ((uint64_t)p[3] << 24) | ((uint64_t)p[4] << 32) |
           ((uint64_t)p[5] << 40) | ((uint64_t)p[6] << 48) |
           ((uint64_t)p[7] << 56);
    return true;
}

/* Copy inside the region: both sides are range-checked, overlap-safe. */
static inline bool fd_sandbox_memcpy(FdSandbox *sb, uint64_t dst,
                                     uint64_t src, uint64_t len) {
    if (!fd_sandbox_range(sb, dst, len) || !fd_sandbox_range(sb, src, len)) {
        return false;
    }
    if (len != 0) {
        memmove(sb->memory + dst, sb->memory + src, len);
    }
    return true;
}

/* ---- first-fit heap (host-side table, region holds no pointers) ------ */

/* Returns the offset of a zeroed block, or FD_SANDBOX_NULL on exhaustion.
 * Sizes are rounded up to FD_SANDBOX_BLOCK_ALIGN. */
static inline uint64_t fd_sandbox_alloc(FdSandbox *sb, uint64_t want) {
    if (sb->memory == NULL || want == 0) {
        return FD_SANDBOX_NULL;
    }
    uint64_t need = (want + FD_SANDBOX_BLOCK_ALIGN - 1u) &
                    ~((uint64_t)FD_SANDBOX_BLOCK_ALIGN - 1u);
    if (need < want) {
        return FD_SANDBOX_NULL; /* rounding overflowed */
    }
    for (uint64_t i = 0; i < sb->block_count; i++) {
        FdSandboxBlock *b = &sb->blocks[i];
        if (b->live || b->size < need) {
            continue;
        }
        uint64_t off = b->off;
        if (b->size > need && sb->block_count < FD_SANDBOX_MAX_BLOCKS) {
            for (uint64_t j = sb->block_count; j > i + 1; j--) {
                sb->blocks[j] = sb->blocks[j - 1];
            }
            sb->block_count++;
            FdSandboxBlock *rest = &sb->blocks[i + 1];
            rest->off = b->off + need;
            rest->size = b->size - need;
            rest->live = 0;
            b->size = need;
        }
        b->live = 1;
        memset(sb->memory + off, 0, b->size);
        sb->allocations_live++;
        sb->total_allocations++;
        sb->bytes_live += b->size;
        if (sb->bytes_live > sb->peak_bytes) {
            sb->peak_bytes = sb->bytes_live;
        }
        return off;
    }
    if (sb->next_offset <= sb->size && need <= sb->size - sb->next_offset) {
        if (sb->block_count >= FD_SANDBOX_MAX_BLOCKS) {
            return FD_SANDBOX_NULL;
        }
        FdSandboxBlock *b = &sb->blocks[sb->block_count++];
        b->off = sb->next_offset;
        b->size = need;
        b->live = 1;
        sb->next_offset += need;
        memset(sb->memory + b->off, 0, b->size);
        sb->allocations_live++;
        sb->total_allocations++;
        sb->bytes_live += b->size;
        if (sb->bytes_live > sb->peak_bytes) {
            sb->peak_bytes = sb->bytes_live;
        }
        return b->off;
    }
    return FD_SANDBOX_NULL;
}

/* Frees a block from fd_sandbox_alloc, coalescing with free neighbours.
 * A foreign or already-free offset counts as a refused access. */
static inline void fd_sandbox_free(FdSandbox *sb, uint64_t off) {
    if (off == FD_SANDBOX_NULL) {
        return;
    }
    for (uint64_t i = 0; i < sb->block_count; i++) {
        if (sb->blocks[i].off != off || !sb->blocks[i].live) {
            continue;
        }
        sb->blocks[i].live = 0;
        sb->allocations_live--;
        sb->bytes_live -= sb->blocks[i].size;
        if (i + 1 < sb->block_count && !sb->blocks[i + 1].live &&
            sb->blocks[i + 1].off == off + sb->blocks[i].size) {
            sb->blocks[i].size += sb->blocks[i + 1].size;
            memmove(&sb->blocks[i + 1], &sb->blocks[i + 2],
                    (sb->block_count - i - 2) * sizeof(FdSandboxBlock));
            sb->block_count--;
        }
        if (i > 0 && !sb->blocks[i - 1].live &&
            sb->blocks[i - 1].off + sb->blocks[i - 1].size == off) {
            sb->blocks[i - 1].size += sb->blocks[i].size;
            memmove(&sb->blocks[i], &sb->blocks[i + 1],
                    (sb->block_count - i - 1) * sizeof(FdSandboxBlock));
            sb->block_count--;
        }
        return;
    }
    sb->refused++;
}

/* ---- host-call table (callbacks cross only here) --------------------- */

/* Installs a host function for the duration of one glue call. Returns
 * FD_SANDBOX_NO_HOST_INDEX when the table is full. */
static inline uint32_t fd_sandbox_install_host(FdSandbox *sb,
                                               FdSandboxHostFn fn,
                                               void *user) {
    for (uint32_t i = 0; i < FD_SANDBOX_HOST_TABLE_MAX; i++) {
        if (!sb->host_table[i].live) {
            sb->host_table[i].live = 1;
            sb->host_table[i].fn = fn;
            sb->host_table[i].user = user;
            sb->host_installed++;
            return i;
        }
    }
    return FD_SANDBOX_NO_HOST_INDEX;
}

static inline bool fd_sandbox_remove_host(FdSandbox *sb, uint32_t index) {
    if (index >= FD_SANDBOX_HOST_TABLE_MAX || !sb->host_table[index].live) {
        sb->refused++;
        return false;
    }
    sb->host_table[index].live = 0;
    sb->host_table[index].fn = NULL;
    sb->host_table[index].user = NULL;
    sb->host_installed--;
    return true;
}

/* The module's only way to reach the host. Invalid or removed indices are
 * refused and return FD_SANDBOX_HOST_REFUSED instead of calling anything. */
static inline int32_t fd_sandbox_call_host(FdSandbox *sb, uint32_t index,
                                           uint64_t a, uint64_t b,
                                           uint64_t c) {
    if (index >= FD_SANDBOX_HOST_TABLE_MAX || !sb->host_table[index].live ||
        sb->host_table[index].fn == NULL) {
        sb->refused++;
        return FD_SANDBOX_HOST_REFUSED;
    }
    sb->host_calls++;
    sb->host_depth++;
    int32_t result =
        sb->host_table[index].fn(sb->host_table[index].user, a, b, c);
    sb->host_depth--;
    return result;
}

#endif /* FD_SANDBOX_ABI_H */
