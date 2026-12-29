/* EV29 wasm import shim: the WebAssembly form of the sandbox ABI.
 *
 * The native contract in tests/tooling/ev29/sandbox_abi.h becomes this
 * header when the library is compiled to wasm: linear memory is implicit
 * (wasm memory, imported from the host with -Wl,--import-memory), so the
 * helpers below are DECLARATIONS ONLY and every fd_sandbox_* call the
 * library makes turns into a wasm import in the "env" module. The
 * FdSandbox* parameter stays in the signatures as an ignored handle so
 * the same sandbox_lib.c compiles against both forms.
 *
 * Import policy (checked by tests/tooling/ev29/wasm_imports.py): the
 * module may import the sandbox helpers and its linear memory, nothing
 * else. No WASI, no syscalls, no thread built-ins: a module whose only
 * imports are these cannot open files, spawn threads or touch the clock.
 */
#ifndef FD_SANDBOX_ABI_WASM_H
#define FD_SANDBOX_ABI_WASM_H

#include <stdbool.h>
#include <stdint.h>

typedef struct FdSandbox FdSandbox;

/* Offset 0 stays reserved as the sandbox equivalent of NULL. */
#define FD_SANDBOX_NULL ((uint64_t)0)
#define FD_SANDBOX_NO_HOST_INDEX UINT32_MAX
/* fd_sandbox_call_host returns this for an invalid or removed slot; host
 * callbacks must never return it themselves. */
#define FD_SANDBOX_HOST_REFUSED (INT32_MIN)

extern uint64_t fd_sandbox_alloc(FdSandbox *sandbox, uint64_t size);
extern bool fd_sandbox_range(FdSandbox *sandbox, uint64_t off, uint64_t size);
extern bool fd_sandbox_write(FdSandbox *sandbox, uint64_t off,
                             const void *src, uint64_t len);
extern bool fd_sandbox_read(FdSandbox *sandbox, uint64_t off, void *dst,
                            uint64_t len);
extern bool fd_sandbox_write_u8(FdSandbox *sandbox, uint64_t off,
                                uint8_t value);
extern bool fd_sandbox_read_u8(FdSandbox *sandbox, uint64_t off,
                               uint8_t *out);
extern bool fd_sandbox_write_u16_le(FdSandbox *sandbox, uint64_t off,
                                    uint16_t value);
extern bool fd_sandbox_read_u16_le(FdSandbox *sandbox, uint64_t off,
                                   uint16_t *out);
extern bool fd_sandbox_write_u32_le(FdSandbox *sandbox, uint64_t off,
                                    uint32_t value);
extern bool fd_sandbox_read_u32_le(FdSandbox *sandbox, uint64_t off,
                                   uint32_t *out);
extern bool fd_sandbox_write_u64_le(FdSandbox *sandbox, uint64_t off,
                                    uint64_t value);
extern bool fd_sandbox_read_u64_le(FdSandbox *sandbox, uint64_t off,
                                   uint64_t *out);
extern bool fd_sandbox_memcpy(FdSandbox *sandbox, uint64_t dst, uint64_t src,
                              uint64_t len);
extern uint32_t fd_sandbox_install_host(FdSandbox *sandbox,
                                        void *fn, void *user);
extern bool fd_sandbox_remove_host(FdSandbox *sandbox, uint32_t index);
extern int32_t fd_sandbox_call_host(FdSandbox *sandbox, uint32_t index,
                                    uint64_t a, uint64_t b, uint64_t c);
extern uint64_t fd_sandbox_memory_size(FdSandbox *sandbox);

#endif /* FD_SANDBOX_ABI_WASM_H */
