# OM214 performance-lint triage

Verified Dec 16 with `build/goal-om15/fid-linux7` after the focused
`om214-perf-lint-check.py` gate passed. The scan covered all 531 top-level
`compiler/*.fd` and `stdlib/*.fd` files. Every one of the 256 OM214 warnings
below has a triage code. These codes explain the review; they do not suppress
or allowlist a diagnostic. The raw-word false positive in `vec_get_or` was
fixed before this scan and is absent.

## Reason codes

- **L1** (15 findings): The lint visitor passes an independent `str_names` snapshot to each child because the child pre-pass appends declarations. Removing the loop clone requires a borrowed visitor-state refactor; the copies are not silently accepted.
- **L2** (2 findings): Each `for` loop gets a cloned type environment so its loop variable can be appended without changing the enclosing environment.
- **L3** (4 findings): Each match arm starts from an independent uninitialised/consumed-variable snapshot; the checker joins those states after the arms.
- **L4** (1 findings): The completed trait-method vector is cloned into the trait while the collector output remains a separate owner. This is a true positive and a candidate for a later move-based cleanup.
- **L5** (1 findings): The `before` table retains an independent pre-propagation effect-set snapshot for each rule function.
- **L6** (3 findings): Every dataset sample owns its shape. Hoisting or sharing the clone requires a shared-shape representation, not deletion of the copy.
- **M1** (209 findings): The copied local is subsequently assigned, mutably borrowed, or changed through a mutating method. It needs an owner independent of the borrowed parameter under proposal 0004/E079. The diagnostic remains useful: use `&mut` when the caller must see the change, or delay the copy to the mutating path.
- **O1** (12 findings): A same-name rebinding is the explicit ownership-transform idiom in a helper that changes and/or returns an owned collection. This is a real whole-value copy, not the rejected direct-mutation shape.
- **R1** (3 findings): Read-only loop-body bitmap copied once for one loop analysis. This is a genuine avoidable-copy finding and a candidate for a borrowed-`Vec` API; it is deliberately not suppressed.
- **R2** (1 findings): Single error-path copy of `source_path` for `enrich_errors`; a true positive and a candidate for passing the parameter directly.
- **R3** (3 findings): Read-only executable byte buffer retained in a local and then borrowed by disassembly helpers. The warning identifies a candidate for borrowing the parameter directly.
- **R4** (1 findings): The immutable private scalar is retained as an independent owned value and reused in both RFC 6979 nonce rounds. A borrowed API is possible but requires cryptographic regression coverage.
- **R5** (1 findings): The TOML text is owned by both the returned document (`src`) and the parser local. Those independent owners are deliberate; removing one copy changes ownership of the returned document.

## Every targeted finding

| Location | Function | Triage |
|---|---|---|
| `compiler/ark.fd:990` | `ark_is_dir` | M1 |
| `compiler/ark.fd:1185` | `ark_install_path_in` | M1 |
| `compiler/ark.fd:1684` | `ark_clause_matches` | M1 |
| `compiler/ark.fd:2469` | `ark_git_resolve` | M1 |
| `compiler/ark.fd:2523` | `ark_strip_seps` | M1 |
| `compiler/ark.fd:4069` | `ark_resolve_features` | M1 |
| `compiler/ark.fd:4070` | `ark_resolve_features` | M1 |
| `compiler/asm_x86.fd:91` | `pe_asm_is_num` | M1 |
| `compiler/asm_x86.fd:121` | `pe_asm_num` | M1 |
| `compiler/asm_x86.fd:174` | `pe_asm_mem_reg` | M1 |
| `compiler/borrowck.fd:2155` | `bc_pfx_add` | M1 |
| `compiler/borrowck.fd:3825` | `bc_reborrow_through` | M1 |
| `compiler/checks.fd:931` | `peir_counted_loop` | R1 |
| `compiler/checks.fd:8947` | `pe_persist_key` | M1 |
| `compiler/cli.fd:408` | `cli_pad` | M1 |
| `compiler/codegen_c.fd:1826` | `cg_asm_named_clobbers` | M1 |
| `compiler/codegen_c.fd:6706` | `cg_explain_reach` | M1 |
| `compiler/codegen_c.fd:12474` | `cg_prof_attach` | M1 |
| `compiler/compiler.fd:1469` | `parse_error_position` | M1 |
| `compiler/compiler.fd:1667` | `enrich_note_locations` | M1 |
| `compiler/compiler.fd:1672` | `enrich_note_locations` | M1 |
| `compiler/compiler.fd:2377` | `classify_error` | M1 |
| `compiler/compiler.fd:2743` | `find_project_root` | M1 |
| `compiler/compiler.fd:2769` | `ark_project_root` | M1 |
| `compiler/compiler.fd:2840` | `ark_workspace_root_of` | M1 |
| `compiler/compiler.fd:5070` | `cb2_cur_add` | M1 |
| `compiler/compiler.fd:6940` | `lint_source` | R2 |
| `compiler/compiler.fd:8634` | `lint_perf_stmts` | M1 |
| `compiler/compiler.fd:8639` | `lint_perf_stmts` | L1 |
| `compiler/compiler.fd:8651` | `lint_perf_stmts` | L1 |
| `compiler/compiler.fd:8741` | `lint_perf_stmt` | L1 |
| `compiler/compiler.fd:8746` | `lint_perf_stmt` | L1 |
| `compiler/compiler.fd:8756` | `lint_perf_stmt` | L1 |
| `compiler/compiler.fd:8763` | `lint_perf_stmt` | L1 |
| `compiler/compiler.fd:8795` | `lint_perf_stmt` | L1 |
| `compiler/compiler.fd:8796` | `lint_perf_stmt` | L1 |
| `compiler/compiler.fd:8810` | `lint_perf_stmt` | L1 |
| `compiler/compiler.fd:8829` | `lint_perf_exprs` | L1 |
| `compiler/compiler.fd:8907` | `lint_perf_expr` | L1 |
| `compiler/compiler.fd:8941` | `lint_perf_expr` | L1 |
| `compiler/compiler.fd:8956` | `lint_perf_expr` | L1 |
| `compiler/compiler.fd:8961` | `lint_perf_expr` | L1 |
| `compiler/compiler.fd:8998` | `lint_perf_expr` | L1 |
| `compiler/compiler.fd:9571` | `serve_send_all` | M1 |
| `compiler/compiler.fd:9725` | `cc_find_impl_method_conflicts` | M1 |
| `compiler/compiler.fd:9785` | `cc_find_module_conflicts` | M1 |
| `compiler/compiler.fd:10357` | `cfg_arch_is` | M1 |
| `compiler/compiler.fd:10415` | `cfg_features_file` | M1 |
| `compiler/compiler.fd:12337` | `c_str_split_n` | M1 |
| `compiler/compiler.fd:14410` | `cc_inherit_supertraits` | L4 |
| `compiler/compiler.fd:14460` | `c_str_pad_left` | M1 |
| `compiler/cparser.fd:398` | `cp_add_include_dir` | M1 |
| `compiler/cparser.fd:2754` | `cp_number` | M1 |
| `compiler/cparser.fd:4079` | `cpx_bind_w` | M1 |
| `compiler/cparser.fd:4092` | `cpx_bind_w` | M1 |
| `compiler/cparser.fd:4802` | `cpx_instantiate` | M1 |
| `compiler/debugger.fd:1574` | `Debugger_resolve_line` | M1 |
| `compiler/debugger.fd:1926` | `Debugger_prompt` | M1 |
| `compiler/debugger.fd:2033` | `Debugger_common_command` | M1 |
| `compiler/debugger.fd:2181` | `Debugger_exec_fn` | M1 |
| `compiler/debugger.fd:3289` | `Debugger_run_dap` | M1 |
| `compiler/debugger.fd:3290` | `Debugger_run_dap` | M1 |
| `compiler/disasm.fd:2845` | `disasm_image` | R3 |
| `compiler/elf64.fd:1079` | `ElfEmitter_encode_instruction` | M1 |
| `compiler/interp.fd:9758` | `Interpreter_call_runtime` | M1 |
| `compiler/interp.fd:16274` | `ipx_io_write` | M1 |
| `compiler/interp.fd:16690` | `icf_trim_zeros` | M1 |
| `compiler/ir.fd:3597` | `pe_ir_reachable_from` | M1 |
| `compiler/ir.fd:5315` | `ir_fn_src_file` | M1 |
| `compiler/ir.fd:5352` | `ir_value_file_rec` | M1 |
| `compiler/ir.fd:5376` | `ir_fn_has_value_files` | M1 |
| `compiler/iropt.fd:3045` | `iro_iv_loop` | R1 |
| `compiler/iropt.fd:3553` | `iro_licm_loop` | R1 |
| `compiler/iropt.fd:11177` | `iro_parse_effects_field` | M1 |
| `compiler/lsp.fd:675` | `lsp_out_positions` | M1 |
| `compiler/lsp.fd:1576` | `lsp_warn_place` | M1 |
| `compiler/lsp.fd:1894` | `handle_completion` | M1 |
| `compiler/lsp.fd:6699` | `ih_type_hints` | L2 |
| `compiler/lsp.fd:6700` | `ih_type_hints` | L2 |
| `compiler/main.fd:4837` | `notebook_cell` | M1 |
| `compiler/main.fd:5966` | `build_c_units_ir` | M1 |
| `compiler/main.fd:6075` | `build_c_units` | M1 |
| `compiler/main.fd:6201` | `plink_libs` | M1 |
| `compiler/main.fd:6226` | `plink_cpp` | M1 |
| `compiler/main.fd:6372` | `link_error_report` | M1 |
| `compiler/main.fd:7830` | `audit_module_file` | M1 |
| `compiler/main.fd:7914` | `pr_pad` | M1 |
| `compiler/main.fd:8970` | `macho_disasm` | R3 |
| `compiler/main.fd:9110` | `explain_machine_code` | R3 |
| `compiler/main.fd:9646` | `entry_wrap_source` | M1 |
| `compiler/main.fd:11223` | `reduce_outcome` | M1 |
| `compiler/main.fd:11899` | `ccompile_lib` | M1 |
| `compiler/mono.fd:3189` | `mn_fill_struct_defaults` | M1 |
| `compiler/nat_ir.fd:31734` | `ng_gen_call_std` | M1 |
| `compiler/nat_thumb.fd:1019` | `th_gen_call` | M1 |
| `compiler/pdb.fd:821` | `pdb_build` | M1 |
| `compiler/pe_ir.fd:249` | `pe_ir_strs_insert_sorted` | O1 |
| `compiler/pe_ir.fd:274` | `pe_ir_sort_strs` | O1 |
| `compiler/pe_ir.fd:293` | `pe_sort_value_id_insts` | O1 |
| `compiler/pe_ir.fd:310` | `pe_sort_value_id_metas` | O1 |
| `compiler/pe_ir_enc.fd:2861` | `pe_sort_strings` | O1 |
| `compiler/pe_ir_enc.fd:3206` | `pe_push_u64` | O1 |
| `compiler/pe_ir_enc.fd:3219` | `pe_push_u32` | O1 |
| `compiler/pe_ir_enc.fd:3228` | `pe_push_u16` | O1 |
| `compiler/pe_ir_enc.fd:3235` | `pe_put_u32` | O1 |
| `compiler/pe_ir_enc.fd:3244` | `pe_push_str` | O1 |
| `compiler/pe_ir_stubs.fd:391` | `pe_strs_insert_sorted` | O1 |
| `compiler/pe_ir_stubs.fd:949` | `pe_unresolved_add` | O1 |
| `compiler/scribe.fd:1650` | `scribe_doctests` | M1 |
| `compiler/scribe.fd:2127` | `extract_module_name` | M1 |
| `compiler/tv.fd:6723` | `tvs_expect` | M1 |
| `compiler/tv.fd:7380` | `tvp_words` | M1 |
| `compiler/tv.fd:7921` | `tvp_build` | M1 |
| `compiler/tv.fd:8114` | `tvp_finish` | M1 |
| `compiler/typechecker.fd:1850` | `tc_unsafe_call_key` | M1 |
| `compiler/typechecker.fd:3159` | `tc_self_owner_base` | M1 |
| `compiler/typechecker.fd:18317` | `TypeChecker_check_alias_cycle` | M1 |
| `compiler/typechecker.fd:20732` | `tc_spec_sig` | M1 |
| `compiler/typechecker.fd:21448` | `TypeChecker_check_shared_change` | M1 |
| `compiler/typechecker.fd:22038` | `TypeChecker_budget_heap` | M1 |
| `compiler/typechecker.fd:22897` | `TypeChecker_cap_chain` | M1 |
| `compiler/typechecker.fd:23336` | `tc_crypto_module` | M1 |
| `compiler/typechecker.fd:23686` | `TypeChecker_check_regex_literal` | M1 |
| `compiler/typechecker.fd:26864` | `TypeChecker_check_stmt_inner` | L3 |
| `compiler/typechecker.fd:26865` | `TypeChecker_check_stmt_inner` | L3 |
| `compiler/typechecker.fd:32307` | `TypeChecker_check_enum_pattern` | M1 |
| `compiler/typechecker.fd:32659` | `TypeChecker_pattern_binding_types` | M1 |
| `compiler/typechecker.fd:34649` | `TypeChecker_linear_name_visible` | M1 |
| `compiler/typechecker.fd:34883` | `TypeChecker_check_match_value` | L3 |
| `compiler/typechecker.fd:34884` | `TypeChecker_check_match_value` | L3 |
| `compiler/typechecker.fd:35086` | `TypeChecker_verify_effects_through_methods` | L5 |
| `compiler/veil.fd:165` | `pad_str` | M1 |
| `compiler/veil.fd:173` | `pad_left` | M1 |
| `compiler/veil.fd:815` | `veil_run` | M1 |
| `compiler/wasm.fd:1864` | `wg_gen_call` | M1 |
| `stdlib/acme.fd:362` | `acme_dns01_name` | M1 |
| `stdlib/ble.fd:645` | `gatt_update` | M1 |
| `stdlib/coap.fd:242` | `coap_set_uri` | M1 |
| `stdlib/cookie.fd:113` | `cookie_value_ok` | M1 |
| `stdlib/cookie.fd:274` | `set_cookie_parse` | M1 |
| `stdlib/cookie.fd:492` | `cookie_hmac_sha512` | M1 |
| `stdlib/core.fd:10538` | `fstr_fmt_str` | M1 |
| `stdlib/data.fd:298` | `infer_shapes` | M1 |
| `stdlib/dataset.fd:830` | `ds_idx` | L6 |
| `stdlib/dataset.fd:1167` | `ds_csv` | L6 |
| `stdlib/dataset.fd:1226` | `ds_parquet` | L6 |
| `stdlib/determinism.fd:148` | `det_merge_sort_str` | M1 |
| `stdlib/dns.fd:41` | `dns_norm_name` | M1 |
| `stdlib/dns.fd:55` | `dns_build_query_id` | M1 |
| `stdlib/dtls.fd:251` | `dtl_cat` | M1 |
| `stdlib/dtls.fd:536` | `dtl_record_with_seq` | M1 |
| `stdlib/ecdsa.fd:443` | `ec_bytes_minus` | M1 |
| `stdlib/ecdsa.fd:461` | `ec_bytes_plus1_div4` | M1 |
| `stdlib/ecdsa.fd:932` | `ecdsa_rfc6979_k` | R4 |
| `stdlib/ext4.fd:1373` | `e4_put_inode_raw` | M1 |
| `stdlib/ext4.fd:1617` | `e4x_put_node` | M1 |
| `stdlib/ext4.fd:2355` | `e4d_put_block` | M1 |
| `stdlib/ext4.fd:3017` | `e4_split_path` | M1 |
| `stdlib/fuzz.fd:623` | `fuzz_minimize` | M1 |
| `stdlib/fuzz.fd:673` | `fuzz_simplify` | M1 |
| `stdlib/gamepad.fd:255` | `gp_parse_source` | M1 |
| `stdlib/graphql.fd:1073` | `gq_named` | M1 |
| `stdlib/graphql.fd:1488` | `gq_complete` | M1 |
| `stdlib/graphql.fd:1598` | `gql_execute` | M1 |
| `stdlib/hf_hub.fd:163` | `hf_cached` | M1 |
| `stdlib/hf_hub.fd:195` | `hf_url` | M1 |
| `stdlib/hf_hub.fd:294` | `hf_get` | M1 |
| `stdlib/http.fd:338` | `http_is_html_type` | M1 |
| `stdlib/http2.fd:2308` | `h2_h1_response` | M1 |
| `stdlib/http_client.fd:144` | `hc_parse` | M1 |
| `stdlib/http_client.fd:211` | `hc_request` | M1 |
| `stdlib/http_client.fd:215` | `hc_request` | M1 |
| `stdlib/https.fd:36` | `url_part` | M1 |
| `stdlib/https.fd:144` | `fetch_with` | M1 |
| `stdlib/i18n.fd:68` | `i18n_operands` | M1 |
| `stdlib/imap.fd:1184` | `im_body` | M1 |
| `stdlib/initrd.fd:315` | `initrd_clean` | M1 |
| `stdlib/initrd.fd:359` | `initrd_unpack` | M1 |
| `stdlib/initrd.fd:452` | `initrd_mount` | M1 |
| `stdlib/jinja.fd:2903` | `jn_split` | M1 |
| `stdlib/jose.fd:141` | `jose_cat` | M1 |
| `stdlib/jose.fd:1363` | `jose_aes_kw_wrap` | M1 |
| `stdlib/json.fd:1230` | `json_path` | M1 |
| `stdlib/jsonschema.fd:49` | `js_err` | M1 |
| `stdlib/kdf.fd:229` | `kdf_hkdf_extract` | M1 |
| `stdlib/metal.fd:643` | `mtl_vf` | M1 |
| `stdlib/migrate.fd:99` | `migrate_parse_file` | M1 |
| `stdlib/mime.fd:264` | `mime_base` | M1 |
| `stdlib/model_sign.fd:394` | `ms_version_parts` | M1 |
| `stdlib/model_sign.fd:427` | `ms_has_pre` | M1 |
| `stdlib/noise_proto.fd:101` | `noise_cat` | M1 |
| `stdlib/noise_proto.fd:315` | `noise_hmac` | M1 |
| `stdlib/noise_proto.fd:542` | `noise_pattern_with_mods` | M1 |
| `stdlib/noise_proto.fd:606` | `noise_encrypt_and_hash` | M1 |
| `stdlib/oauth2.fd:310` | `oauth2_discovery_url` | M1 |
| `stdlib/oauth2.fd:460` | `oauth2_post` | M1 |
| `stdlib/op_profile.fd:257` | `opp_pad` | M1 |
| `stdlib/opcua.fd:1394` | `ua_p_sha256` | M1 |
| `stdlib/pcap.fd:192` | `pcap_add_truncated` | M1 |
| `stdlib/power_flow.fd:231` | `pf_lu` | M1 |
| `stdlib/power_flow.fd:400` | `pf_newton_kinds` | M1 |
| `stdlib/power_flow.fd:401` | `pf_newton_kinds` | M1 |
| `stdlib/pqc.fd:514` | `mk_cat` | M1 |
| `stdlib/pqc.fd:979` | `md_cat` | M1 |
| `stdlib/push.fd:130` | `push_member` | M1 |
| `stdlib/push.fd:317` | `apns_request` | M1 |
| `stdlib/push.fd:748` | `push_parse_received` | M1 |
| `stdlib/quic_tls.fd:484` | `qhs_seal_ticket` | M1 |
| `stdlib/quic_tls.fd:516` | `qhs_cat` | M1 |
| `stdlib/regex.fd:761` | `regex_compile` | M1 |
| `stdlib/regmap.fd:646` | `regmap_pad` | M1 |
| `stdlib/router.fd:197` | `rt_split` | M1 |
| `stdlib/router.fd:221` | `rt_join` | M1 |
| `stdlib/router.fd:225` | `rt_join` | M1 |
| `stdlib/router.fd:354` | `rt_trim_slash` | M1 |
| `stdlib/secure_store.fd:107` | `secure_hmac_sha512` | M1 |
| `stdlib/secure_store.fd:143` | `secure_pbkdf2_sha512` | M1 |
| `stdlib/semver.fd:373` | `sv_pad` | M1 |
| `stdlib/semver.fd:396` | `sv_field_count` | M1 |
| `stdlib/semver.fd:528` | `sv_match_token` | M1 |
| `stdlib/senml.fd:244` | `sm_jraw` | M1 |
| `stdlib/srtp.fd:637` | `srtcp_protect_opt` | M1 |
| `stdlib/sse.fd:172` | `sse_process_line` | M1 |
| `stdlib/ssh.fd:162` | `ssh_cat` | M1 |
| `stdlib/ssh.fd:798` | `ssh_on_kexinit` | M1 |
| `stdlib/state_machine.fd:389` | `hsm_fire` | M1 |
| `stdlib/static_serve.fd:177` | `serve_normalize` | M1 |
| `stdlib/tcpip.fd:1170` | `tcp_take_data` | M1 |
| `stdlib/tensor.fd:502` | `tsp_add_suffixes` | M1 |
| `stdlib/tls13.fd:77` | `t13_hmac` | M1 |
| `stdlib/tls13.fd:130` | `tls13_early_secret` | M1 |
| `stdlib/tokenizer.fd:1521` | `tok_bert_normalize` | M1 |
| `stdlib/tokenizer.fd:1576` | `tok_normalize` | M1 |
| `stdlib/toml.fd:1311` | `tp_run` | R5 |
| `stdlib/toml.fd:1748` | `toml_table_keys` | M1 |
| `stdlib/typed_strings.fd:294` | `html_escape` | M1 |
| `stdlib/typed_strings.fd:307` | `html_attr_escape` | M1 |
| `stdlib/typed_strings.fd:334` | `json_escape` | M1 |
| `stdlib/url.fd:245` | `url_parse` | M1 |
| `stdlib/url.fd:488` | `url_ref_path` | M1 |
| `stdlib/usb_device.fd:164` | `usb_config_finish` | M1 |
| `stdlib/webgpu.fd:207` | `wgpu_vertex_format` | M1 |
| `stdlib/webrtc.fd:780` | `webrtc_hmac_sha1` | M1 |
| `stdlib/wfc.fd:368` | `wfc_propagate` | M1 |
| `stdlib/wide.fd:543` | `w128_pad18` | M1 |
| `stdlib/wireguard.fd:159` | `wg_cat` | M1 |
| `stdlib/wireguard.fd:358` | `wg_peer_new` | M1 |
| `stdlib/wireguard.fd:583` | `wg_encrypt` | M1 |
| `stdlib/world.fd:646` | `world_req_word` | M1 |
| `stdlib/world.fd:681` | `world_req_header` | M1 |
| `stdlib/wss.fd:85` | `ws_url_part` | M1 |
| `stdlib/x509.fd:1565` | `x509_ip_parse` | M1 |
| `stdlib/xml.fd:2033` | `xm_base` | M1 |
| `stdlib/yaml.fd:1259` | `yp_value` | M1 |
| `stdlib/yaml.fd:1393` | `yp_quoted` | M1 |
| `stdlib/yaml.fd:1584` | `yp_flow_value` | M1 |

## Unrelated standalone-file lint failures

These 14 exits are not OM214 diagnostics. Several compiler modules depend on
the complete import/context assembled by `compiler/main.fd`; the full
`fid check compiler/main.fd` passed before the verified compiler was built.
The messages are recorded so the triage does not misreport them as clean files.

| File | Observed standalone diagnostic |
|---|---|
| `compiler/comptime_eval.fd` | error: Type error (module 'compiler::lower', line 16255): undefined function 'type_eq' |
| `compiler/ir_ser.fd` | error[E079]: Type error (line 3613, in 'ir_module_load'): function 'HashMap_insert' parameter 2 expects 'i64', got 'str' |
| `compiler/iropt_me.fd` | error[E041]: Type error (line 998): undefined function 'iro_line_of' |
| `compiler/lower.fd` | error[E041]: Type error (line 16255): undefined function 'type_eq' |
| `compiler/nat_asm.fd` | error[E041]: Type error (line 750): undefined function 'rv_load' |
| `compiler/nat_dwarf.fd` | error[E041]: Type error (line 2385): undefined function 'nat_elf_rd' |
| `compiler/nat_obj.fd` | error[E040]: Type error (line 3845): undefined variable 'NATFIX_ABS64' |
| `compiler/nat_sel_eval.fd` | error[E040]: Type error (line 2731): undefined variable 'NAT_RV64' |
| `compiler/parser.fd` | error[E079]: Type error: function 'Parser_new' has the name of method 'Parser.new' (a method of Parser is compiled as the function Parser_new): one would replace the other. |
| `compiler/pgo.fd` | error[E079]: Type error (line 415, in 'pgo_load_use'): function 'HashMap_insert' parameter 2 expects 'i64', got 'str' |
| `compiler/reach.fd` | error[E079]: Type error (line 1263, in 'reach_mentions_lock'): function 'HashMap_contains' parameter 2 expects 'i64', got 'str' |
| `stdlib/blas.fd` | [prof] total build: 228ms |
| `stdlib/nn_module.fd` | error[E058]: Reference error (line 510): in 'nn_load_state_dict', a reference cannot be passed to method 'load', which may keep it |
| `stdlib/train.fd` | error[E058]: Reference error (line 651): in 'train_epoch', a reference cannot be passed to method 'loss_and_grad', which may keep it |
