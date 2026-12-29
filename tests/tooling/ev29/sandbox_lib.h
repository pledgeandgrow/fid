/* EV29 sandboxed library: prototypes of the wasm2c-style module functions.
 * The parameter type is spelled `struct FdSandbox *` so this header works
 * against both the native contract (sandbox_abi.h) and the wasm import
 * shim (build/ev29/wasm_abi/sandbox_abi.h) without a typedef clash.
 */
#ifndef EV29_SANDBOX_LIB_H
#define EV29_SANDBOX_LIB_H

#include <stdint.h>

/* Forward declaration at file scope: keeps `struct FdSandbox *` in the
 * prototypes compatible with the typedef that sandbox_abi.h (or the wasm
 * shim) completes later. */
struct FdSandbox;

#ifdef __cplusplus
extern "C" {
#endif

int32_t wasm_png_decode(struct FdSandbox *sandbox, uint64_t bytes_off,
                        uint64_t bytes_len, uint64_t label_off,
                        uint64_t label_len, int32_t mode);
int32_t wasm_png_scale(struct FdSandbox *sandbox, int32_t value,
                       int32_t factor);
uint32_t wasm_png_label_stats(struct FdSandbox *sandbox, uint64_t label_off,
                              uint64_t label_len);
int32_t wasm_png_hdr_mix(struct FdSandbox *sandbox, uint64_t rec_off,
                         uint64_t rec_len);
int32_t wasm_png_keyed_mix(struct FdSandbox *sandbox, uint32_t get_key,
                           int32_t seed);
uint64_t wasm_png_sum_region(struct FdSandbox *sandbox, uint64_t bytes_off,
                             uint64_t bytes_len);
int32_t wasm_png_nosy(struct FdSandbox *sandbox, uint64_t bytes_off,
                      uint64_t bytes_len);

#ifdef __cplusplus
}
#endif

#endif /* EV29_SANDBOX_LIB_H */
