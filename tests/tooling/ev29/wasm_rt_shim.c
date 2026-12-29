/* Minimal wasm-rt runtime for the EV29 wasm2c route. The translated
 * sandbox module imports its linear memory (host-owned) and reaches the
 * host only through the fd_sandbox_* import functions, so the runtime
 * surface it needs is tiny: initialization state, the call-stack-depth TLS
 * slot, a trap function that is never reached by a policy-conforming
 * module (all accesses are import calls), and the trap reason string.
 * This avoids linking the untrusted wabt wasm-rt-impl library.
 */
#include "wasm-rt.h"
#include <stdlib.h>

static int g_wasm_rt_initialized = 0;

void wasm_rt_init(void) {
    g_wasm_rt_initialized = 1;
}

bool wasm_rt_is_initialized(void) {
    return g_wasm_rt_initialized != 0;
}

void wasm_rt_free(void) {
    g_wasm_rt_initialized = 0;
}

void wasm_rt_init_thread(void) {
}

void wasm_rt_free_thread(void) {
}

WASM_RT_THREAD_LOCAL uint32_t wasm_rt_call_stack_depth = 0;

WASM_RT_NO_RETURN void wasm_rt_trap(wasm_rt_trap_t trap) {
    (void)trap;
    abort(); /* unreachable for a module that only touches host imports */
}

const char* wasm_rt_strerror(wasm_rt_trap_t trap) {
    switch (trap) {
        case WASM_RT_TRAP_OOB:
            return "out-of-bounds memory access";
        case WASM_RT_TRAP_INT_OVERFLOW:
            return "integer overflow";
        case WASM_RT_TRAP_DIV_BY_ZERO:
            return "integer divide by zero";
        case WASM_RT_TRAP_INVALID_CONVERSION:
            return "invalid integer to floating-point conversion";
        case WASM_RT_TRAP_EXHAUSTION:
            return "call stack exhausted";
        case WASM_RT_TRAP_UNREACHABLE:
            return "unreachable executed";
        default:
            return "unknown trap";
    }
}
