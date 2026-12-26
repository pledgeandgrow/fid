PVec* p_vec_new(void) {
    PVec* v = (PVec*)p_malloc(sizeof(PVec));
    v->data = NULL; v->len = 0; v->cap = 0; v->code = 0; v->tid = 0;
    return v;
}

void p_vec_push(PVec* v, void* val) {
    if (!v) return;
    if (v->cap < 0 || v->len >= v->cap) __p_vec_grow((int64_t*)v);
    if (v->code) __p_vec_st((int64_t*)v, v->len, (int64_t)(intptr_t)val);
    else P_VSLOT(v, v->len) = (int64_t)(intptr_t)val;
    v->len++;
}

void* p_vec_get(PVec* v, int64_t idx) {
    if (!v) return NULL;
    if (idx < 0 || idx >= v->len) p_panic("Vec index out of bounds");
    return P_VEC_AT(v, idx);
}

void p_vec_set(PVec* v, int64_t idx, void* val) {
    if (!v || idx < 0 || idx >= v->len) return;
    if (v->cap < 0) __p_vec_grow((int64_t*)v);
    if (v->code) __p_vec_st((int64_t*)v, idx, (int64_t)(intptr_t)val);
    else P_VSLOT(v, idx) = (int64_t)(intptr_t)val;
}

int64_t p_vec_len(PVec* v) { return v ? v->len : 0; }
bool p_vec_is_empty(PVec* v) { return v ? v->len == 0 : true; }
void p_vec_clear(PVec* v) { if (v) v->len = 0; }
#ifndef P_C_OMIT_VEC_POP
int64_t p_vec_pop(PVec* v) {
    if (!v || v->len == 0) return 0;
    return Vec_pop(0, (int64_t)(intptr_t)v);
}
#endif

PMap* p_map_new(void) {
    PMap* m = (PMap*)p_malloc(sizeof(PMap));
    m->keys = NULL; m->vals = NULL; m->len = 0; m->cap = 0;
    return m;
}

void p_map_insert(PMap* m, const char* key, int64_t val) {
    if (!m || !key) return;
    for (int64_t i = 0; i < m->len; i++) {
        if (strcmp(m->keys[i], key) == 0) { m->vals[i] = val; return; }
    }
    if (m->len >= m->cap) {
        m->cap = m->cap == 0 ? 8 : m->cap * 2;
        char** new_keys = (char**)p_malloc(m->cap * (int64_t)sizeof(char*));
        int64_t* new_vals = (int64_t*)p_malloc(m->cap * (int64_t)sizeof(int64_t));
        if (m->keys && m->len > 0) { memcpy(new_keys, m->keys, m->len * sizeof(char*)); memcpy(new_vals, m->vals, m->len * sizeof(int64_t)); }
        if (m->keys) { p_free(m->keys); }
        if (m->vals) { p_free(m->vals); }
        m->keys = new_keys;
        m->vals = new_vals;
    }
    { size_t klen = strlen(key); char* kcopy = (char*)p_malloc((int64_t)(klen + 1)); memcpy(kcopy, key, klen + 1); m->keys[m->len] = kcopy; }
    m->vals[m->len] = val;
    m->len++;
}

int64_t p_map_get(PMap* m, const char* key) {
    if (!m || !key) return 0;
    for (int64_t i = 0; i < m->len; i++) {
        if (strcmp(m->keys[i], key) == 0) return m->vals[i];
    }
    return 0;
}

bool p_map_contains(PMap* m, const char* key) {
    if (!m || !key) return false;
    for (int64_t i = 0; i < m->len; i++) {
        if (strcmp(m->keys[i], key) == 0) return true;
    }
    return false;
}

void p_map_remove(PMap* m, const char* key) {
    if (!m || !key) return;
    for (int64_t i = 0; i < m->len; i++) {
        if (strcmp(m->keys[i], key) == 0) {
            free(m->keys[i]);
            m->keys[i] = m->keys[m->len-1];
            m->vals[i] = m->vals[m->len-1];
            m->len--;
            return;
        }
    }
}

int64_t p_map_len(PMap* m) { return m ? m->len : 0; }
bool p_map_is_empty(PMap* m) { return m ? m->len == 0 : true; }
void p_map_clear(PMap* m) { if (m) m->len = 0; }

// Phase 10B: p_map_keys returns a Fides Vec (i64 pointer)
int64_t p_map_keys(PMap* m) {
    PVec* v = p_vec_new();
    for (int64_t i = 0; i < m->len; i++)
        p_vec_push(v, (void*)m->keys[i]);
    return (int64_t)v;
}

int64_t p_map_values(PMap* m) {
    PVec* v = p_vec_new();
    for (int64_t i = 0; i < m->len; i++) {
        p_vec_push(v, (void*)m->vals[i]);
    }
    return (int64_t)v;
}
