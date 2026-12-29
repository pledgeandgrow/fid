#!/usr/bin/env python3
"""om41-runtime-inventory.py — optimisation-roadmap OM41: the inventory of
the handwritten C runtime compiler/codegen_c.fd writes (static: no build).

Every C function and file-scope variable the generator writes through
`wln(self, "...")` is found and given:
  feature    the runtime feature it belongs to (FEATURES below, by name)
  bytes      the C text of its definition, approximately (string literals)
  emitted    the generator conditions it sits under (`if g_c_... {`)
  platform   the preprocessor guards around it (#ifdef _WIN32, ...)
  calls      the features of the runtime functions its body names
  entry      whether generated program code or core can call it (a `p_`
             builtin or `__p_`/`__ecs_` name the lowering emits), or it is
             internal to the runtime
and the features get their dependency edges, sizes and counts.

  python3 tests/tooling/om41-runtime-inventory.py            # summary
  python3 tests/tooling/om41-runtime-inventory.py --table    # every symbol
  python3 tests/tooling/om41-runtime-inventory.py --md FILE  # write markdown
  python3 tests/tooling/om41-runtime-inventory.py --check    # gate
  python3 tests/tooling/om41-runtime-inventory.py --callers net  # who calls in
  python3 tests/tooling/om41-runtime-inventory.py --json FILE    # OM14: the graph as data
  python3 tests/tooling/om41-runtime-inventory.py --core         # OM49: the always-written closure
--check fails (exit 1) when a runtime function has no feature: a new
helper must be given one here, which keeps the inventory whole.
"""
import re
import sys

SRC = 'compiler/codegen_c.fd'

# feature: name prefixes (or exact names); the first match wins
FEATURES = [
    ('ecs', ['__ecs_', 'p_ecs_', 'Ecs']),
    ('bare-metal', ['p_lapic', 'p_acpi', 'p_fb_init', 'p_inb', 'p_outb', 'p_inw', 'p_outw', 'p_inl', 'p_outl', 'p_cli', 'p_sti', 'p_hlt',
                    'p_cr0', 'p_cr3', 'p_cr4', 'p_invlpg', 'p_msr', 'p_cpuid', 'p_phys', 'p_mmio', 'p_idt',
                    'p_gdt', 'p_page', 'p_serial', 'p_port', 'p_irq', 'p_iret', 'p_bare', 'p_int3',
                    'p_lidt', 'p_lgdt', 'p_rdtsc', 'p_wrmsr', 'p_rdmsr', 'p_pic', 'p_apic', 'p_cpu_']),
    ('profiling', ['__p_sp_', '__p_sf_', '__p_bench', 'p_ctx_switch_bench', 'p_prof', '__p_prof', 'p_sampler', '__p_sampl']),
    ('panic-trace', ['__p_dbg', '__p_install_crash', '__p_logical_frames', '__p_lt_', '__p_unw_', '__p_win_stack', 'p_panic', '__p_panic', '__p_trace', '__p_print_trace', '__p_fn', '__p_frames', '__p_ff',
                     'P_TF', '__p_td', 'p_stack', '__p_stack', 'p_crash', '__p_crash', 'p_catch', '__p_catch',
                     'p_abort', '__p_abort', 'p_assert', '__p_lines', '__p_line', 'p_unwind', '__p_unwind',
                     '__p_sig', 'p_signal', '__p_guard', 'p_overflow', '__p_overflow', 'p_bounds', '__p_jmp',
                     'p_try', '__p_try', 'p_recover']),
    ('checked-arith', ['p_add_', 'p_sub_', 'p_mul_', 'p_div_', 'p_rem_', 'p_neg_', 'p_shl_', 'p_shr_',
                       'p_checked', '__p_ovf', 'p_cast_', 'p_trunc']),
    ('alloc', ['__p_rg_', '__p_aslow', '__p_chunk', '__p_cls_', '__p_os_', '__p_xfree', '__p_span', '__p_list_join', '__p_zero', '__p_pool', '__p_malloc', 'p_malloc', 'p_free', 'p_realloc', 'p_calloc', '__p_block', 'p_alloc', '__p_alloc', 'p_region',
               'p_arena', '__p_arena', 'p_pool', 'p_mem', '__p_mem', 'p_leak', '__p_leak', 'p_checked_alloc',
               '__p_heap', 'p_heap', 'p_gc', 'p_rc_', '__p_rc', 'p_arc', 'p_box', '__p_box', 'p_own', 'p_drop',
               '__p_vbuf', 'p_zero', 'p_secure_zero', 'p_zeroize', 'p_send_']),
    ('vec', ['_fvec_', 'p_vec', 'PVec', '__p_vec', 'Vec_', 'p_slice', 'p_sort', '__p_sort']),
    ('map', ['p_map', 'PMap', 'p_hashmap', '__p_map', 'HashMap_', 'p_set_', 'p_hash', '__p_hash']),
    ('string', ['__p_chr1', '__p_intern', '__p_w_of_utf8', '__p_utf8_of_w', 'p_str', '__p_str', 'p_string', 'p_char', 'p_to_str', 'p_int_to', 'p_float_to', 'p_parse',
                'p_utf', 'p_format', '__p_fmt', 'p_fmt', 'p_intern', 'p_concat', 'Str_', 'p_sb_', 'p_bytes',
                'p_byte', 'p_ascii', 'p_lower', 'p_upper', 'p_trim', 'p_split', 'p_join', 'p_replace',
                'p_find', 'p_contains', 'p_starts', 'p_ends', 'p_substr', 'p_regex', 'p_base64', 'p_hex']),
    ('print', ['p_print', 'p_eprint', '__p_print', '__p_out', 'p_write_out', 'p_flush', '__p_flush', 'p_puts',
               'p_println', '__p_lock_out', 'p_out_lock', '__p_io_lock', 'p_debug_print']),
    ('json', ['_jh_', '_jb_', '_jk_', '_jp_', '_json_', '_jv_', 'p_json', '__p_json', 'JsonVal', 'p_toml', 'p_yaml', 'p_csv', 'p_xml']),
    ('file', ['__p_zc_', '__p_unix_open', 'p_munmap', 'p_msync', '__p_fopen', '__p_read_all', 'p_rmdir', 'p_file', '__p_file', 'p_dir', '__p_dir', 'p_fs', '__p_fs', 'p_path', 'p_mmap', 'p_open',
              'p_close', 'p_read', 'p_write', 'p_seek', 'p_stat', 'p_copy_file', 'p_sendfile', 'p_rename',
              'p_remove', 'p_mkdir', 'p_unlink', 'p_watch', 'p_lock_file', 'p_fd_', 'p_persist', '__p_persist',
              'p_stdin', '__p_stdin', 'p_tempfile', 'p_tmp']),
    ('ml', ['p_ag_', 'p_grad', 'p_requires_grad', 'p_checkpoint', 'p_gaussian', '__p_tp_', 'p_broadcast', 'p_all_gather', 'p_scatter', 'kv_cache', 'p_tensor', '__p_tensor', 'ag_', 'p_autograd', 'p_tp_', 'p_dp_', 'p_kv_', 'p_quant', 'p_dequant',
            'p_qmatmul', 'p_find_quant', 'p_matmul', 'p_relu', 'p_sigmoid', 'p_softmax', 'p_dropout',
            'p_send_tensor', 'p_recv_tensor', 'p_all_reduce', 'p_gpu', 'p_onnx', 'p_model', 'p_infer',
            'p_qm_']),
    ('net', ['init_winsock', 'ws_initialized', 'p_socket', '__p_socket', 'p_net', '__p_net', 'p_http', 'p_tls', 'p_dns', 'p_udp', 'p_tcp',
             'p_ws_', 'p_websocket', 'p_url', 'p_ip', 'p_poll', '__p_poll', 'p_iocp', '__p_iocp', 'p_epoll',
             'p_kqueue', 'p_wsa', '__p_wsa', 'p_inet', 'p_listen', 'p_accept', 'p_connect', 'p_send', 'p_recv']),
    ('concurrency', ['__p_ft_', '__p_gq_', '__p_lq_', '__p_mn', '__p_wks', '__p_th_', '__p_tok_', '__p_ctx_init', '__p_cpu_n', '__p_ev_', '__p_pl_', '__p_nt_', 'p_io_', '__p_rnd_', 'p_thread', '__p_thread', 'p_task', '__p_task', 'p_executor', '__p_exec', 'p_co_',
                     '__p_co', 'p_future', 'p_chan', '__p_chan', 'p_mutex', 'p_lock', 'p_rwlock', 'p_cond',
                     'p_atomic', 'p_spawn', 'p_gt_', '__p_gt', 'p_par', '__p_par', 'p_async', 'p_await',
                     'p_yield', 'p_select', 'p_sem', 'p_barrier', 'p_once', 'p_tls_', '__p_tls', 'p_scope',
                     'p_cancel', 'p_timeout', 'p_deadline', 'p_fiber', '__p_fiber', 'p_actor', 'p_worker',
                     'p_join', 'p_detach', 'p_wake', 'p_park', 'p_sched', '__p_sched', 'p_queue']),
    ('process-env', ['__p_child', '__p_proc_', '__p_stub_', 'fid_proc_', '__p_win_utf8_argv', 'dl_handle', '__p_wasi', '__p_build_version', 'p_exit', 'p_getenv', 'p_setenv', 'p_env', 'p_argv', 'p_argc', '__p_argv', '__p_argc',
                     'p_args', 'p_process', 'p_proc', 'p_spawn_process', 'p_exec', 'p_pid', 'p_getpid',
                     'p_system', 'p_shell', 'p_cwd', 'p_chdir', 'p_hostname', 'p_user', 'p_os_', 'p_platform',
                     'p_pipe', 'p_kill', 'p_wait', 'p_dl', '__p_dl', 'p_self_exe', 'p_cpu_count', 'p_ncpu']),
    ('time', ['__p_now_100ns', '__p_ms_now', 'p_clock', 'p_time', 'p_sleep', 'p_usleep', 'p_now', 'p_date', 'p_tick', 'p_monotonic',
              'p_instant', 'p_duration', 'p_timer', '__p_clock']),
    ('math', ['p_sqrt', 'p_pow', 'p_sin', 'p_cos', 'p_tan', 'p_exp', 'p_log', 'p_floor', 'p_ceil', 'p_round',
              'p_abs', 'p_fabs', 'p_min', 'p_max', 'p_math', 'p_atan', 'p_asin', 'p_acos', 'p_fmod',
              'p_isnan', 'p_isinf', 'p_f32', 'p_f64', 'p_float', 'p_int_', 'p_i64', 'p_u64', 'p_bit',
              'p_popcount', 'p_clz', 'p_ctz', 'p_rotl', 'p_rotr', 'p_bswap', 'p_simd', '__p_simd', 'p_vec4',
              'p_random', 'p_rand', 'p_os_random', 'p_rng', 'p_crc', 'p_sha', 'p_md5', 'p_crypto',
              'p_ct_', 'p_const_time']),
    ('db', ['p_db', '__p_db', 'PMemDB', 'p_sql', 'p_sqlite', 'p_kv_store']),
    ('reflect-dyn', ['p_reflect', '__p_reflect', 'p_dyn', '__p_dyn', 'p_call_ptr', 'p_make_dyn', 'p_fn_ptr',
                     'p_vtable', '__p_vt', 'fides_', 'p_lookup', 'p_by_name', 'p_register', '__p_reg']),
    ('alloc-observability', ['__p_mc_', '__p_mp_', '__p_mr_', '__p_ms_', '__p_el_', '__p_te_']),
    ('limits', ['__p_lim', '__p_limits']),
    ('secrets', ['p_sensitive', '__p_sens', '__p_sensitive']),
    ('runtime-core', ['main', '__init_globals', 'p_init', '__p_init', 'p_main', '__p_main', 'p_runtime', '__p_rt', 'p_unreachable',
                      'p_noop', 'p_identity', 'p_cast', '__p_cast', 'p_ptr', '__p_ptr', 'p_load', 'p_store',
                      'p_volatile', 'p_opaque', 'p_comptime', 'p_effect', 'p_cap', '__p_cap', 'p_sandbox',
                      '__p_sandbox', 'p_gas', '__p_gas', 'p_secret', 'p_audit', 'p_option', 'p_result',
                      'p_enum', 'p_struct', 'p_tuple', 'p_tag', 'p_env_', 'p_closure', '__p_closure', 'p_ok',
                      'p_err', 'p_some', 'p_none', 'p_eq', 'p_cmp', 'p_clone', '__p_clone', 'p_copy',
                      'p_len', 'p_is_', 'p_get', 'p_set', 'p_new', 'p_type', 'p_typeof', 'p_sizeof',
                      'P_', '__P_', 'p_c_', '__c_wrap', 'p_wrap', 'p_version', 'p_build', 'p_feature',
                      'p_debug', '__p_debug', 'p_dbg', '__p_dbg', 'p_trace', 'p_log_', 'p_warn', 'p_info']),
]

C_DEF = re.compile(r'^(?:static\s+|inline\s+|extern\s+|const\s+|unsigned\s+|signed\s+|struct\s+|volatile\s+|_Thread_local\s+|__thread\s+)*'
                   r'[A-Za-z_][A-Za-z0-9_]*[\s\*]+\**\s*([A-Za-z_][A-Za-z0-9_]*)\s*\((.*)\)\s*(\{|[A-Z_]+\s*\{)?\s*(.*)$')
C_VAR = re.compile(r'^(?:static\s+|const\s+|volatile\s+|_Thread_local\s+|__thread\s+)*'
                   r'[A-Za-z_][A-Za-z0-9_]*[\s\*]+\**\s*([A-Za-z_][A-Za-z0-9_]*)\s*(\[[^\]]*\])?\s*(=|;)')
# a definition led by an attribute: `static __attribute__((target("avx2,f16c")))
# inline float f(..) {`; the attribute is not the function's name
ATTR = re.compile(r'^((?:static\s+)?)__attribute__\s*\(\((?:[^()]|\([^()]*\))*\)\)\s*')
KEYWORDS = {'if', 'while', 'for', 'switch', 'return', 'else', 'do', 'sizeof', 'case', 'typedef', 'goto'}
STR = re.compile(r'"((?:[^"\\]|\\.)*)"')


# OM49: the features a minimal hosted program (hello) needs whatever it
# does: startup and termination, the allocator and ownership counts,
# strings, Vec and map (core's own code uses them), panic with its trace,
# checked arithmetic, print, process exit/argv, and the runtime-core glue.
# Anything else written unconditionally is a service to gate (--core).
MINIMAL_CORE = {'runtime-core', 'alloc', 'string', 'vec', 'map', 'panic-trace', 'checked-arith',
                'print', 'process-env', 'limits', 'secrets', '(none)'}


def unescape(s):
    return s.replace('\\"', '"').replace('\\\\', '\\').replace('\\n', '\n').replace('\\t', '\t')


def braces(c):
    # the C line's { minus }, not counting those in string or char literals
    c = re.sub(r"'(?:\\.|[^'\\])'", "", c)
    c = re.sub(r'"(?:\\.|[^"\\])*"', '""', c)
    return c.count('{') - c.count('}')


def feature_of(name):
    for feat, prefixes in FEATURES:
        for p in prefixes:
            if name.startswith(p):
                return feat
    return None


def main():
    args = sys.argv[1:]
    text = open(SRC, encoding='utf-8').read().replace('\r\n', '\n').split('\n')
    syms = []        # dicts
    cur = None       # the symbol whose body is being read
    cur_pp = 0       # the #if depth where it started
    depth = 0        # C brace depth inside cur
    gen_conds = []   # (indent, condition) of enclosing generator ifs
    pp = []          # C preprocessor guards
    fides_fn = ''
    call_conds = {}
    for ln, line in enumerate(text, 1):
        m = re.match(r'^(pub )?fn ([A-Za-z0-9_]+)', line)
        if m:
            fides_fn = m.group(2)
            gen_conds = []
            cur = None
            continue
        ind = len(line) - len(line.lstrip(' '))
        st = line.strip()
        # generator conditions: `if <cond> {` ... `}` at the same indent
        while gen_conds and st.startswith('}') and ind <= gen_conds[-1][0]:
            gen_conds.pop()
            if st.startswith('} else'):
                break
        mi = re.match(r'^(?:\} else )?if (.+) \{$', st)
        if mi and re.search(r'\bg_c_|\bcg_|\bself\.', mi.group(1)):
            gen_conds.append((ind, mi.group(1)))
        # the conditions a generator helper is called under (OM49: the
        # tensor-parallel runtime is written by cg_emit_tp_runtime, called
        # only inside `if g_c_ml {`)
        for mc in re.finditer(r'\b(cg_[A-Za-z0-9_]+)\(self\b', line):
            call_conds.setdefault(mc.group(1), []).append(' && '.join(x[1] for x in gen_conds))
        if 'wln(self, ' not in line:
            continue
        lits = STR.findall(line[line.index('wln(self, '):])
        if not lits:
            continue
        c = unescape(lits[0])
        nbytes = sum(len(unescape(x)) for x in lits) + 1
        cs = c.strip()
        # preprocessor guards at C column 0
        if c.startswith('#if'):
            pp.append(cs)
        elif (c.startswith('#else') or c.startswith('#elif')) and pp and not pp[-1].endswith(' (else)'):
            pp[-1] = pp[-1] + ' (else)'
        elif c.startswith('#endif') and pp:
            pp.pop()
        if cur is not None:
            cur['bytes'] += nbytes
            cur['body'] += ' ' + ' '.join(unescape(x) for x in lits)
            # braces count in the first branch of an #if only: the #else
            # branch repeats the same block for another platform
            if not any(x.endswith(' (else)') for x in pp[cur_pp:]):
                depth += braces(c)
            if depth <= 0:
                cur = None
            continue
        if not c or c[0] in ' \t#/}' or cs.startswith('typedef'):
            continue
        ma = ATTR.match(c)
        if ma:
            c = ma.group(1) + c[ma.end():]
        md = C_DEF.match(c)
        if md and md.group(1) not in KEYWORDS:
            name = md.group(1)
            is_def = md.group(3) is not None
            if not is_def:
                continue  # a prototype
            sym = {'name': name, 'kind': 'fn', 'line': ln, 'gen': fides_fn, 'bytes': nbytes,
                   'emitted': ' && '.join(x[1] for x in gen_conds) or 'always',
                   'platform': ' / '.join(pp) or 'all', 'body': c}
            syms.append(sym)
            d = braces(c)
            if d > 0:
                cur, depth = sym, d
                cur_pp = len(pp)
            continue
        mv = C_VAR.match(c)
        if mv and mv.group(1) not in KEYWORDS and '(' not in c.split('=')[0]:
            syms.append({'name': mv.group(1), 'kind': 'var', 'line': ln, 'gen': fides_fn, 'bytes': nbytes,
                         'emitted': ' && '.join(x[1] for x in gen_conds) or 'always',
                         'platform': ' / '.join(pp) or 'all', 'body': ''})
    # a helper every call of which is under the same generator condition
    # writes its C under that condition too
    for s in syms:
        cc = call_conds.get(s['gen'], [])
        if s['emitted'] == 'always' and cc and all(cc) and len(set(cc)) == 1:
            s['emitted'] = '%s (via %s)' % (cc[0], s['gen'])
    # features, calls, entry points
    names = {s['name'] for s in syms if s['kind'] == 'fn'}
    for s in syms:
        s['feature'] = feature_of(s['name'])
    feat_of = {s['name']: s['feature'] for s in syms}
    for s in syms:
        called = set(re.findall(r'\b([A-Za-z_][A-Za-z0-9_]*)\s*\(', s['body'])) & names
        called.discard(s['name'])
        s['called'] = sorted(called)
        s['calls'] = sorted({feat_of[c] or '?' for c in called} - {s['feature']})
        s['entry'] = 'entry' if (s['name'].startswith('p_') or s['name'].startswith('__ecs_')
                                 or s['name'].startswith('__p_')) else 'internal'
    unassigned = [s for s in syms if s['kind'] == 'fn' and s['feature'] is None]
    feats = {}
    for s in syms:
        f = s['feature'] or '(none)'
        e = feats.setdefault(f, {'fns': 0, 'vars': 0, 'bytes': 0, 'deps': set(), 'cond': 0, 'plat': 0})
        e['fns' if s['kind'] == 'fn' else 'vars'] += 1
        e['bytes'] += s['bytes']
        e['deps'] |= set(s['calls'])
        if s['emitted'] != 'always':
            e['cond'] += 1
        if s['platform'] != 'all':
            e['plat'] += 1
    total = sum(s['bytes'] for s in syms)
    out = []
    out.append('C runtime inventory (%s): %d functions, %d variables, about %d bytes of C' % (
        SRC, sum(1 for s in syms if s['kind'] == 'fn'), sum(1 for s in syms if s['kind'] == 'var'), total))
    out.append('')
    out.append('| feature | functions | variables | bytes | conditional | platform-guarded | calls into |')
    out.append('|---|---|---|---|---|---|---|')
    for f, e in sorted(feats.items(), key=lambda kv: -kv[1]['bytes']):
        out.append('| %s | %d | %d | %d | %d | %d | %s |' % (f, e['fns'], e['vars'], e['bytes'], e['cond'], e['plat'],
                                                         ', '.join(sorted(e['deps'] - {f})) or '-'))
    if '--table' in args or '--md' in args:
        out.append('')
        out.append('| symbol | kind | feature | bytes | entry | emitted when | platform | calls into | written by |')
        out.append('|---|---|---|---|---|---|---|---|---|')
        for s in sorted(syms, key=lambda s: (s['feature'] or '~', s['name'])):
            out.append('| `%s` | %s | %s | %d | %s | %s | %s | %s | %s:%d (%s) |' % (
                s['name'], s['kind'], s['feature'] or '(none)', s['bytes'], s['entry'],
                s['emitted'].replace('|', '\\|'), s['platform'].replace('|', '\\|'),
                ', '.join(s['calls']) or '-', SRC, s['line'], s['gen']))
    # OM14: the feature graph as data (--json FILE): each feature's prefixes,
    # size, the features it calls into and the generator flags it sits
    # under; each entry point (a builtin the lowering or core can call) with
    # its feature, which is the map from language operations to features
    if '--json' in args:
        import json
        path = args[args.index('--json') + 1]
        graph = {'source': SRC, 'features': {}, 'entries': {}, 'flags': {}}
        prefixes = dict(FEATURES)
        for f, e in sorted(feats.items()):
            conds = sorted({s['emitted'] for s in syms if (s['feature'] or '(none)') == f})
            graph['features'][f] = {
                'prefixes': list(prefixes.get(f, [])), 'functions': e['fns'], 'variables': e['vars'],
                'bytes': e['bytes'], 'calls_into': sorted(e['deps'] - {f}), 'emitted_when': conds}
        for s in syms:
            if s['kind'] == 'fn' and s['entry'] == 'entry':
                graph['entries'][s['name']] = s['feature'] or '(none)'
            for fl in re.findall(r'\bg_c_[a-z_0-9]+', s['emitted']):
                graph['flags'].setdefault(fl, set()).add(s['feature'] or '(none)')
        graph['flags'] = {k: sorted(v) for k, v in sorted(graph['flags'].items())}
        open(path, 'w', encoding='utf-8').write(json.dumps(graph, indent=1, sort_keys=True) + '\n')
        print('wrote', path)
    # OM49: the runtime closure every hosted program carries: what the
    # generator writes under no condition of its own (`emitted` always),
    # per feature, split into the minimal core (startup and termination,
    # allocator, strings, ownership, panic, print) and the rest, which is
    # always written but belongs to a service hello does not use: the
    # candidates for the next gate. Platform guards are not conditions
    # here (each platform's C carries its own branch).
    if '--core' in args:
        core = {}
        for s in syms:
            if s['emitted'] != 'always':
                continue
            f = s['feature'] or '(none)'
            e = core.setdefault(f, {'fns': 0, 'vars': 0, 'bytes': 0, 'names': []})
            e['fns' if s['kind'] == 'fn' else 'vars'] += 1
            e['bytes'] += s['bytes']
            e['names'].append(s['name'])
        tot = sum(e['bytes'] for e in core.values())
        inmin = sum(e['bytes'] for f, e in core.items() if f in MINIMAL_CORE)
        out.append('')
        out.append('OM49: always-written runtime, %d bytes of C; minimal core %d, other services %d' % (
            tot, inmin, tot - inmin))
        out.append('')
        out.append('| feature | in minimal core | functions | variables | bytes |')
        out.append('|---|---|---|---|---|')
        for f, e in sorted(core.items(), key=lambda kv: (kv[0] not in MINIMAL_CORE, -kv[1]['bytes'])):
            out.append('| %s | %s | %d | %d | %d |' % (f, 'yes' if f in MINIMAL_CORE else 'no', e['fns'], e['vars'], e['bytes']))
        if '--table' in args:
            for f, e in sorted(core.items()):
                if f not in MINIMAL_CORE:
                    out.append('  %s: %s' % (f, ', '.join(sorted(e['names']))))
    if '--md' in args:
        path = args[args.index('--md') + 1]
        open(path, 'w', encoding='utf-8').write('\n'.join(out) + '\n')
        print('wrote', path)
    else:
        print('\n'.join(out))
    # --callers FEATURE: what outside FEATURE calls into it (what gating it
    # on use must also keep it for: OM43-OM46)
    if '--callers' in args:
        want = args[args.index('--callers') + 1]
        print('')
        print('callers of %s from other features:' % want)
        for s in sorted(syms, key=lambda s: s['line']):
            if s['feature'] == want:
                continue
            hit = [c for c in s.get('called', []) if feat_of.get(c) == want]
            if hit:
                print('  %s (%s, %s:%d) -> %s' % (s['name'], s['feature'], SRC, s['line'], ', '.join(hit)))
    if unassigned:
        print('\n%d runtime functions have no feature:' % len(unassigned))
        for s in unassigned[:60]:
            print('  %s (%s:%d)' % (s['name'], SRC, s['line']))
        if '--check' in args:
            print('FAIL: give each a feature in FEATURES (tests/tooling/om41-runtime-inventory.py)')
            sys.exit(1)
    if '--check' in args:
        print('PASS: every runtime function has a feature')


main()
