/* scripts/mm-census.c — live-heap census for the memory-maturity inventories
 * (mature-roadmap MM1, MM11, MM21, MM41, MM91).
 *
 * Spliced by scripts/mm-census.sh into the generated C of a P_MEMPROF build
 * of the compiler, immediately before p_malloc, so it shares the debug
 * allocator's table (__p_mc_tab) and the memory profile's counters. It is a
 * measurement aid only: no compiler source includes it.
 *
 * Every time the live bytes requested pass the last census by 10% (and are
 * over FID_CENSUS_MIN_MB, default 64), it walks every live block and writes a
 * report to $FID_CENSUS (overwritten), so the file left at exit describes the
 * heap within 10% of its peak. Blocks are classified by their headers:
 *   str      [P_STR_RC + count | P_STR_MAGIC][len] bytes NUL  (proposal 0004)
 *   vecbuf   [P_VBUF_KEY + data][..][..] elements             (tagged buffer)
 *   vechdr   40-byte {data, len, cap, code, tid}
 *   maphdr   56-byte HashMap header
 *   other    everything else, by size
 * The report has live bytes by kind, string length buckets and duplication
 * (the bytes interning would save), duplicated Vec buffers (copy cost), and
 * live bytes by allocating Fides function (innermost frame, and the first
 * frame outside core's collection and string helpers).
 * Called with the allocation table's lock held; uses only the C allocator.
 */
#define __PC_STR_MAGIC 0x4649444553545201LL
#define __PC_STR_STATIC 0x4649444553545202LL
#define __PC_STR_RC 0x4649444500000000LL
#define __PC_VBUF_KEY 0x5646425546494445LL
static int64_t __pc_next = -1, __pc_min = 0, __pc_runs = 0;
static int __pc_on = -1;
typedef struct { uint64_t h; int64_t len; int64_t n; const char* s; } __pc_dup;
typedef struct { uintptr_t fn; int64_t bytes, n, str_bytes, buf_bytes; } __pc_fn;
static uint64_t __pc_fnv(const unsigned char* p, int64_t n, uint64_t h) {
    for (int64_t i = 0; i < n; i++) { h ^= p[i]; h *= 1099511628211ULL; }
    return h;
}
static __pc_dup* __pc_dup_add(__pc_dup* t, uint64_t cap, uint64_t h, int64_t len, const char* s, int* fresh) {
    uint64_t i = (h ^ (h >> 31)) & (cap - 1);
    while (t[i].n) {
        if (t[i].h == h && t[i].len == len) { t[i].n++; *fresh = 0; return &t[i]; }
        i = (i + 1) & (cap - 1);
    }
    t[i].h = h; t[i].len = len; t[i].n = 1; t[i].s = s; *fresh = 1;
    return &t[i];
}
static __pc_fn* __pc_fn_add(__pc_fn* t, uint64_t cap, uintptr_t fn) {
    uint64_t i = __p_mc_hash((void*)fn) & (cap - 1);
    for (uint64_t k = 0; k < cap; k++, i = (i + 1) & (cap - 1)) {
        if (t[i].n && t[i].fn == fn) return &t[i];
        if (!t[i].n) { t[i].fn = fn; return &t[i]; }
    }
    return NULL;
}
static int __pc_has(const uintptr_t* t, uint64_t cap, uintptr_t p) {
    if (!t) return 0;
    uint64_t j = __p_mc_hash((void*)p) & (cap - 1);
    while (t[j]) { if (t[j] == p) return 1; j = (j + 1) & (cap - 1); }
    return 0;
}
static int __pc_helper(const char* nm) {
    if (!nm) return 1;
    static const char* pre[] = { "Str_", "str_", "Vec_", "vec_", "HashMap_", "hashmap_", "p_", "core_",
                                 "Option_", "Result_", "StringBuilder_", "sb_", "string_", "int_to_str",
                                 "char_", "substr", "concat", "__", 0 };
    for (int i = 0; pre[i]; i++) if (strncmp(nm, pre[i], strlen(pre[i])) == 0) return 1;
    return 0;
}
static int __pc_cmp_fn(const void* a, const void* b) {
    int64_t x = ((const __pc_fn*)a)->bytes, y = ((const __pc_fn*)b)->bytes;
    return x < y ? 1 : x > y ? -1 : 0;
}
static int __pc_cmp_dup(const void* a, const void* b) {
    const __pc_dup* x = (const __pc_dup*)a; const __pc_dup* y = (const __pc_dup*)b;
    int64_t wx = (x->n - 1) * (x->len + 17), wy = (y->n - 1) * (y->len + 17);
    return wx < wy ? 1 : wx > wy ? -1 : 0;
}
static void __pc_write_fns(FILE* o, const char* title, __pc_fn* t, uint64_t cap, int top) {
    uint64_t m = 0;
    for (uint64_t i = 0; i < cap; i++) if (t[i].n) t[m++] = t[i];
    qsort(t, (size_t)m, sizeof(__pc_fn), __pc_cmp_fn);
    fprintf(o, "\n%s (bytes, blocks, of which str bytes, vecbuf bytes)\n", title);
    for (uint64_t i = 0; i < m && (int)i < top; i++) {
        const char* nm = t[i].fn ? __p_fn_name(t[i].fn) : "(no Fides frame)";
        fprintf(o, "%14lld %10lld %14lld %14lld  %s\n", (long long)t[i].bytes, (long long)t[i].n,
                (long long)t[i].str_bytes, (long long)t[i].buf_bytes, nm ? nm : "?");
    }
}
static void __p_census_run(void) {
    const char* path = getenv("FID_CENSUS");
    FILE* o = fopen(path, "w");
    if (!o) return;
    int64_t blocks = 0, bytes = 0;
    int64_t k_n[5] = {0}, k_b[5] = {0};
    const char* kname[5] = { "str", "vecbuf", "vechdr(40)", "maphdr(56)", "other" };
    int64_t sl_n[7] = {0}, sl_b[7] = {0};
    const char* slname[7] = { "len<=8", "len<=16", "len<=32", "len<=64", "len<=256", "len<=4096", "len>4096" };
    int64_t buf_slack = 0, hdr_len_bytes = 0;
    uint64_t dcap = 1; while (dcap < (__p_mc_used + 16) * 2) dcap <<= 1;
    __pc_dup* sd = (__pc_dup*)calloc((size_t)dcap, sizeof(__pc_dup));
    __pc_dup* bd = (__pc_dup*)calloc((size_t)dcap, sizeof(__pc_dup));
    uint64_t fcap = 1 << 16;
    __pc_fn* f0 = (__pc_fn*)calloc((size_t)fcap, sizeof(__pc_fn));
    __pc_fn* f1 = (__pc_fn*)calloc((size_t)fcap, sizeof(__pc_fn));
    int64_t sdup_bytes = 0, sdup_n = 0, s_distinct = 0, bdup_bytes = 0, bdup_n = 0;
    /* the data words of every 40-byte block (a Vec header): a block one points
       at, or 24 bytes into (a tagged buffer), is a Vec buffer */
    uint64_t pcap = dcap;
    uintptr_t* ptrs = (uintptr_t*)calloc((size_t)pcap, sizeof(uintptr_t));
    for (uint64_t i = 0; i < __p_mc_cap && ptrs; i++) {
        __p_mc_rec* r = &__p_mc_tab[i];
        if (!r->p || r->size != 40) continue;
        uintptr_t d = (uintptr_t)((const int64_t*)r->p)[0];
        if (!d || (d & 7)) continue;
        uint64_t j = __p_mc_hash((void*)d) & (pcap - 1);
        while (ptrs[j] && ptrs[j] != d) j = (j + 1) & (pcap - 1);
        ptrs[j] = d;
    }
    int64_t other_sz[9] = {0}; const char* osz[9] = { "<=16", "<=32", "<=48", "<=64", "<=128", "<=512", "<=4096", "<=65536", ">65536" };
    for (uint64_t i = 0; i < __p_mc_cap; i++) {
        __p_mc_rec* r = &__p_mc_tab[i];
        if (!r->p) continue;
        blocks++; bytes += r->size;
        const int64_t* w = (const int64_t*)r->p;
        int kind = 4;
        if (r->size >= 17 && (w[0] == __PC_STR_MAGIC || w[0] == __PC_STR_STATIC ||
                              ((w[0] & ~0xFFFFFFFFLL) == __PC_STR_RC)) &&
            w[1] >= 0 && w[1] + 17 <= r->size && ((const char*)r->p)[16 + w[1]] == 0) {
            kind = 0;
            int64_t len = w[1];
            int b = len <= 8 ? 0 : len <= 16 ? 1 : len <= 32 ? 2 : len <= 64 ? 3 : len <= 256 ? 4 : len <= 4096 ? 5 : 6;
            sl_n[b]++; sl_b[b] += r->size;
            if (sd) {
                int fresh = 0;
                uint64_t h = __pc_fnv((const unsigned char*)r->p + 16, len, 1469598103934665603ULL);
                __pc_dup_add(sd, dcap, h, len, (const char*)r->p + 16, &fresh);
                if (fresh) s_distinct++; else { sdup_n++; sdup_bytes += r->size; }
            }
        } else if ((r->size >= 24 && w[0] == (int64_t)((uint64_t)__PC_VBUF_KEY + (uint64_t)((uintptr_t)r->p + 24))) ||
                   __pc_has(ptrs, pcap, (uintptr_t)r->p) || __pc_has(ptrs, pcap, (uintptr_t)r->p + 24)) {
            kind = 1;
            int64_t off = w[0] == (int64_t)((uint64_t)__PC_VBUF_KEY + (uint64_t)((uintptr_t)r->p + 24)) ? 24 : 0;
            if (bd && r->size > off) {
                int fresh = 0;
                uint64_t h = __pc_fnv((const unsigned char*)r->p + off, r->size - off, 1469598103934665603ULL);
                __pc_dup_add(bd, dcap, h, r->size, NULL, &fresh);
                if (!fresh) { bdup_n++; bdup_bytes += r->size; }
            }
        } else if (r->size == 40) {
            kind = 2;
            /* {data, len, cap, code, tid}: the unused capacity of its tagged buffer */
            const int64_t* d = (const int64_t*)(intptr_t)w[0];
            if (d && !((uintptr_t)d & 7) && w[1] >= 0 && w[2] >= w[1] && w[2] > 0) {
                int64_t off = 24;
                __p_mc_rec* b = __p_mc_find((void*)((const char*)d - 24));
                if (!b) { b = __p_mc_find((void*)d); off = 0; }
                if (b && b->size > off) { buf_slack += (b->size - off) * (w[2] - w[1]) / w[2]; hdr_len_bytes += b->size; }
            }
        } else if (r->size == 56) {
            kind = 3;
        } else {
            int64_t s = r->size;
            int b = s <= 16 ? 0 : s <= 32 ? 1 : s <= 48 ? 2 : s <= 64 ? 3 : s <= 128 ? 4 : s <= 512 ? 5 : s <= 4096 ? 6 : s <= 65536 ? 7 : 8;
            other_sz[b] += s;
        }
        k_n[kind]++; k_b[kind] += r->size;
        __pc_fn* e0 = f0 ? __pc_fn_add(f0, fcap, r->site[0]) : NULL;
        if (e0) { e0->n++; e0->bytes += r->size; if (kind == 0) e0->str_bytes += r->size; if (kind == 1) e0->buf_bytes += r->size; }
        uintptr_t outer = 0;
        for (int s = 0; s < __P_MC_SITES; s++) if (r->site[s] && !__pc_helper(__p_fn_name(r->site[s]))) { outer = r->site[s]; break; }
        __pc_fn* e1 = f1 ? __pc_fn_add(f1, fcap, outer) : NULL;
        if (e1) { e1->n++; e1->bytes += r->size; if (kind == 0) e1->str_bytes += r->size; if (kind == 1) e1->buf_bytes += r->size; }
    }
    fprintf(o, "mm-census %lld: live %lld bytes in %lld blocks (profile live %lld, peak %lld, allocated %lld in %lld)\n",
            (long long)__pc_runs, (long long)bytes, (long long)blocks, (long long)__p_mp_live,
            (long long)__p_mp_peak, (long long)__p_mp_bytes, (long long)__p_mp_allocs);
    fprintf(o, "\nby kind (bytes, blocks, share)\n");
    for (int k = 0; k < 5; k++)
        fprintf(o, "%14lld %10lld %5.1f%%  %s\n", (long long)k_b[k], (long long)k_n[k], bytes ? 100.0 * k_b[k] / bytes : 0.0, kname[k]);
    fprintf(o, "\nstrings by length (bytes, blocks)\n");
    for (int b = 0; b < 7; b++) fprintf(o, "%14lld %10lld  %s\n", (long long)sl_b[b], (long long)sl_n[b], slname[b]);
    fprintf(o, "\nstring duplication: %lld distinct contents; %lld duplicate blocks hold %lld bytes (%.1f%% of string bytes, %.1f%% of live)\n",
            (long long)s_distinct, (long long)sdup_n, (long long)sdup_bytes,
            k_b[0] ? 100.0 * sdup_bytes / k_b[0] : 0.0, bytes ? 100.0 * sdup_bytes / bytes : 0.0);
    fprintf(o, "vec buffers: %lld duplicate-content buffers hold %lld bytes (%.1f%% of buffer bytes); unused capacity of buffers with a live header: %lld of %lld bytes\n",
            (long long)bdup_n, (long long)bdup_bytes, k_b[1] ? 100.0 * bdup_bytes / k_b[1] : 0.0,
            (long long)buf_slack, (long long)hdr_len_bytes);
    fprintf(o, "\nother blocks by size (bytes)\n");
    for (int b = 0; b < 9; b++) fprintf(o, "%14lld  %s\n", (long long)other_sz[b], osz[b]);
    if (sd) {
        uint64_t m = 0;
        for (uint64_t i = 0; i < dcap; i++) if (sd[i].n > 1) sd[m++] = sd[i];
        qsort(sd, (size_t)m, sizeof(__pc_dup), __pc_cmp_dup);
        fprintf(o, "\nmost duplicated strings (copies, length, text)\n");
        for (uint64_t i = 0; i < m && i < 40; i++) {
            fprintf(o, "%10lld %6lld  ", (long long)sd[i].n, (long long)sd[i].len);
            for (int64_t c = 0; c < sd[i].len && c < 48; c++) { char ch = sd[i].s[c]; fputc(ch >= 32 && ch < 127 ? ch : '.', o); }
            fputc('\n', o);
        }
    }
    if (f0) __pc_write_fns(o, "live bytes by allocating function (innermost Fides frame)", f0, fcap, 60);
    if (f1) __pc_write_fns(o, "live bytes by first frame outside core helpers", f1, fcap, 80);
    fclose(o);
    free(sd); free(bd); free(f0); free(f1); free(ptrs);
}
void __p_census_maybe(void) {
    if (__pc_on < 0) {
        const char* p = getenv("FID_CENSUS");
        __pc_on = (p && *p) ? 1 : 0;
        const char* mb = getenv("FID_CENSUS_MIN_MB");
        __pc_min = (mb && *mb ? atoll(mb) : 64) * 1048576LL;
        __pc_next = __pc_min;
    }
    if (!__pc_on || __p_mp_live < __pc_next) return;
    __pc_runs++;
    __p_census_run();
    __pc_next = __p_mp_live + __p_mp_live / 10;
}
