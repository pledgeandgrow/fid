#ifndef FIDES_COLLECTIONS_PRELUDE_H
#define FIDES_COLLECTIONS_PRELUDE_H

/* FC70: the exact declarations needed by runtime/c/collections.c when it is
 * compiled as its own translation unit. Generated C does not include this
 * file: its ordinary monolithic runtime remains self-contained. */
#include <stdbool.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

typedef struct { void** data; int64_t len; int64_t cap; int64_t code; int64_t tid; } PVec;
typedef struct { char** keys; int64_t* vals; int64_t len; int64_t cap; } PMap;

#define P_VSLOT(v, i) (((int64_t*)(void*)(v)->data)[i])

void* p_malloc(int64_t size);
void p_free(void* ptr);
void p_panic(const char* message);
void __p_vec_grow(int64_t* h);

/* These adapters are emitted only under FIDES_COLLECTIONS_EXTERNAL. They
 * keep __p_vec_ld/__p_vec_st and Vec_pop private in every ordinary C unit. */
int64_t p_fc70_vec_ld(const int64_t* h, int64_t i);
void p_fc70_vec_st(int64_t* h, int64_t i, int64_t value);
int64_t p_fc70_vec_pop(int64_t vec);

#ifdef FIDES_COLLECTIONS_STANDALONE
#define __p_vec_ld p_fc70_vec_ld
#define __p_vec_st p_fc70_vec_st
#define Vec_pop(env, vec) p_fc70_vec_pop(vec)
#define P_VEC_AT(v, i) ((v)->code ? (void*)(intptr_t)__p_vec_ld((const int64_t*)(v), (i)) : (void*)(intptr_t)P_VSLOT(v, i))
#endif

#endif
